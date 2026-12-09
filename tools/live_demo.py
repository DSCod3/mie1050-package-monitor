#!/usr/bin/env python3
"""
MIE1050 project - live demo page (Group 9)

Reads the raw CSV stream from package_logger.ino (or replays a recorded session), runs the same
event detector as features.py sample by sample, classifies each finished event with the depth-3
fusion tree, and serves a page at http://localhost:8000 for the room screens:
live |a|, tilt and light, a big NORMAL / DROP / TIP / OPEN label per event, why the tree decided it,
the free-fall height for drops, and a running shipping report.

Usage
  python tools/live_demo.py --port COM3                                   # live, board on USB
  python tools/live_demo.py --port COM3 --save DEMO_dec9                  # also saves the raw stream to data/
  python tools/live_demo.py --replay data/S2_camilo_blue.csv              # backup: replay a session at real speed
  python tools/live_demo.py --replay data/S2_camilo_blue.csv --speed 3 --start 60
  python tools/live_demo.py --check data/S2_camilo_blue.csv               # test: streaming detector == features.py
Then open http://localhost:8000 in the browser (F11 for full screen).

The tree is trained at start-up on --train (default: S1 blue + S2 blue, the candidate tree in the lab
notebook) and printed, so you can check it uses light_rise for OPEN.
In replay mode the label typed during the recording is shown next to each decision.

Two layers (Dec 7, after the first test with the board showed the event label came too late):
  1. LIVE STATE, 10 times per second, no waiting for the event to end:
       motion       AT REST / IN TRANSIT / FREE FALL
       orientation  UPRIGHT / TILTED (above --tilt-warn for 0.3 s) / TIPPED OVER (above the tree's tilt threshold)
       ROUGH HANDLING in the headline for 3 s after a hard impact or shaking without a drop
       lid          CLOSED / PEEK (some light, below the tree's OPEN threshold) / OPEN
       contents     SECURE / SHIFTED / EMPTY, from the ultrasonic distance into the payload bay
       environment  OK / HOT / COLD / HUMID / AIR, from the BME680 (temperature, humidity, gas resistance)
  2. ANYTIME TREE: while an event is still going on, the features of the event so far are computed
     4 times per second with the same features.py code and tested against the tree's own thresholds
     (free fall, tilt, light). The three features are running maxima, so a threshold that is crossed stays
     crossed: the alert can be raised at once and the final decision cannot take it back.
     When the event ends, the tree classifies it exactly as before (that part is unchanged and --check
     still compares it with features.py).
Alerts are kept until "New package" is pressed, and any alert turns the verdict from ACCEPT to INSPECT.
PEEK, TILTED, ROUGH, contents and environment are threshold RULES on top of the tree, not trained classes:
there is no labelled data for them yet (record 'peek' and 'tilt' events with capture.py to test them).

The slow sensors come from the board as extra lines (E,time_ms,us_mm,temp_C,rh_pct,press_Pa,gas_ohm,env_seq).
With the old firmware there are no E lines and the contents / environment tiles just say "no data".
Contents calibration: with the bay EMPTY press "set empty" on the page, with the payload in press
"set loaded". Both are saved in tools/demo_config.json. The loaded distance is also taken by itself
2 s after start-up and on "New package".

Needs: pip install pyserial numpy pandas scikit-learn
"""
import argparse, collections, json, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.tree import export_text

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F
from train_tree import FUSION, load as load_features, train

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_TRAIN = ["data/S1_camilo_blue_all_features.csv", "data/S2_camilo_blue_features.csv"]
COLS = ["time_ms", "ax_g", "ay_g", "az_g", "light", "mic_pp"]
GAP_N = int(max(F.MERGE_S, F.END_QUIET_S) * F.FS)      # quiet samples after which an event is finished
ENV_COLS = ["time_ms", "us_mm", "temp_C", "rh_pct", "press_Pa", "gas_ohm", "env_seq"]
CONFIG = HERE / "demo_config.json"
FF_T0 = 0.0185          # s added to the measured free fall before h = g t^2 / 2 (fitted on the 26 drop10/20/30 events
                        # of S1 + S2 blue: 11 / 21 / 27 cm instead of 8 / 18 / 23 cm. Training data, not a blind test)
MAJOR_DROP_CM = 15.0
PEEK_THR = F.LIGHT_THR  # counts above the closed-box light level: the detector sees it, the tree does not call it OPEN
DEFAULT_THR = {"freefall_s": 0.095, "tilt_max_deg": 66.0, "light_rise": 384.0}


def tree_thresholds(clf):
    """The first threshold the tree uses for each physical cue (so the live rules use the trained numbers)."""
    thr = dict(DEFAULT_THR)
    t = clf.tree_
    seen = set()
    for k in range(t.node_count):
        if t.children_left[k] != -1:
            name = FUSION[t.feature[k]]
            if name in thr and name not in seen:
                thr[name] = float(t.threshold[k]); seen.add(name)
    return thr, sorted(set(DEFAULT_THR) - seen)


def drop_cm(freefall_s):
    return 0.5 * F.G * (freefall_s + FF_T0) ** 2 * 100 if freefall_s > 0 else 0.0


class StreamDetector:
    """features.detect(), one sample at a time. Calls on_event(i0, i1) when an event is finished."""

    def __init__(self, on_event):
        self.on_event = on_event
        self.buf = {c: [] for c in COLS}
        self.amag, self.active, self.g0s, self.l0s = [], [], [], []
        self.tilt_now = 0.0
        self.n_done = 0                     # samples run through the detector
        self.ready = False
        self.cur_start = self.cur_last = None
        self.state = "waiting"              # waiting (for 2 s still), armed, event

    def add(self, row):
        for c in COLS:
            self.buf[c].append(row[c])
        self.amag.append(float(np.sqrt(row["ax_g"] ** 2 + row["ay_g"] ** 2 + row["az_g"] ** 2)))
        self.active.append(False); self.g0s.append(0.0); self.l0s.append(0.0)
        arm_n = int(F.ARM_S * F.FS)
        if not self.ready:
            if len(self.amag) < arm_n:
                return
            V = np.column_stack([self.buf["ax_g"][:arm_n], self.buf["ay_g"][:arm_n], self.buf["az_g"][:arm_n]])
            self.gv = np.median(V, axis=0); self.vs = self.gv.copy()
            self.g0 = float(np.median(self.amag[:arm_n])); self.l0 = float(np.median(self.buf["light"][:arm_n]))
            self.cos_thr = np.cos(np.radians(F.TILT_THR))
            self.still = 0; self.armed = False
            self.fast_n, self.slow_n = int(F.SETTLE_S * F.FS), int(F.SETTLE_SLOW_S * F.FS)
            self.run = 0; self.lref = float(self.buf["light"][0]); self.vref = self.vs.copy(); self.moved = False
            self.ready = True
        while self.n_done < len(self.amag):
            self._step(self.n_done); self.n_done += 1

    def _step(self, i):
        a, L = self.amag[i], float(self.buf["light"][i])
        V = np.array([self.buf["ax_g"][i], self.buf["ay_g"][i], self.buf["az_g"][i]])
        self.g0s[i], self.l0s[i] = self.g0, self.l0
        self.vs += 0.1 * (V - self.vs)
        c = (self.vs @ self.gv) / (np.linalg.norm(self.vs) * np.linalg.norm(self.gv) + 1e-9)
        self.tilt_now = float(np.degrees(np.arccos(np.clip(c, -1, 1))))
        tilted = c < self.cos_thr
        accq = abs(a - self.g0) <= F.ACC_THR
        act = (not accq) or abs(L - self.l0) > F.LIGHT_THR or tilted
        if not self.armed:
            self.still = self.still + 1 if not act else 0
            if self.still >= int(F.ARM_S * F.FS):
                self.armed = True; self.state = "armed"
            self.g0 += 0.02 * (a - self.g0); self.l0 += 0.02 * (L - self.l0); self.gv += 0.02 * (V - self.gv)
            return
        if accq and abs(L - self.lref) <= F.SETTLE_LIGHT and np.linalg.norm(self.vs - self.vref) < 0.03:
            self.run += 1
        else:
            self.run = 0; self.lref = L; self.vref = self.vs.copy()
        if not act:
            self.moved = False
        elif abs(a - self.g0) > F.MOVED_G or tilted:
            self.moved = True
        if act and accq and not tilted and self.run >= (self.fast_n if self.moved else self.slow_n):
            k0 = i - self.run + 1
            self.l0 = float(np.median(self.buf["light"][k0:i + 1]))
            for k in range(k0, i):
                self.active[k] = False
            for k in range(k0, i + 1):
                self.l0s[k] = self.l0
            act = False; self.moved = False
            self._recompute_last(k0)
        self.active[i] = act
        if act:
            if self.cur_start is None:
                self.cur_start = i
            elif i - self.cur_last > GAP_N:
                self._finish(); self.cur_start = i
            self.cur_last = i
        elif self.cur_last is not None and i - self.cur_last > GAP_N:
            self._finish()
        self.state = "event" if self.cur_start is not None else "armed"
        if not act:
            self.g0 += 0.002 * (a - self.g0); self.l0 += 0.002 * (L - self.l0); self.gv += 0.002 * (V - self.gv)

    def _recompute_last(self, k0):
        if self.cur_start is None:
            return
        k = k0 - 1
        while k >= self.cur_start and not self.active[k]:
            k -= 1
        if k < self.cur_start:
            self.cur_start = self.cur_last = None
        else:
            self.cur_last = k

    def _finish(self):
        s, e = self.cur_start, self.cur_last
        self.cur_start = self.cur_last = None
        if (e - s + 1) / F.FS >= F.MIN_EVENT_S:
            self.on_event(s, e)

    def frame(self, s, e):
        """DataFrame around one event, in the shape features.features() expects, plus the index offset."""
        pre = int(F.PRE_S * F.FS)
        o, q = max(0, s - pre), min(len(self.amag), e + 1 + pre)
        d = pd.DataFrame({c: self.buf[c][o:q] for c in COLS})
        d["t"] = (d["time_ms"] - self.buf["time_ms"][0]) / 1000.0
        d["amag"] = self.amag[o:q]
        return d, o, np.array(self.g0s[o:q]), np.array(self.l0s[o:q])


def explain(clf, x):
    """The tree's path for one event, as readable steps."""
    t, node, steps = clf.tree_, 0, []

    def leaf_classes(k):
        if t.children_left[k] == -1:
            return {int(t.value[k][0].argmax())}
        return leaf_classes(t.children_left[k]) | leaf_classes(t.children_right[k])

    while t.children_left[node] != -1 and len(leaf_classes(node)) > 1:   # skip splits whose leaves all agree
        name, thr = FUSION[t.feature[node]], t.threshold[node]
        v = x[t.feature[node]]
        steps.append({"feature": name, "value": round(float(v), 3), "thr": round(float(thr), 3), "op": "<=" if v <= thr else ">"})
        node = t.children_left[node] if v <= thr else t.children_right[node]
    return steps


class Hub:
    """Messages for the page. Points are kept for 30 s, events for the whole run."""

    def __init__(self):
        self.cond = threading.Condition()
        self.seq = 0
        self.msgs = []                      # (seq, json text)
        self.points = []                    # recent point batches, for a page that connects late
        self.events = []
        self.status = {"type": "status", "state": "starting", "source": "", "rows": 0}
        self.latest = {}

    def push(self, msg):
        with self.cond:
            self.seq += 1
            if msg["type"] == "points":
                self.points.append(msg); self.points = self.points[-300:]
            elif msg["type"] == "event":
                self.events.append(msg)
            elif msg["type"] == "status":
                self.status = msg
            elif msg["type"] in ("live", "alerts", "setup", "progress"):
                self.latest[msg["type"]] = msg
            elif msg["type"] == "reset":
                self.events = []; self.latest.pop("progress", None)
            self.msgs.append((self.seq, json.dumps(msg))); self.msgs = self.msgs[-2000:]
            self.cond.notify_all()

    def snapshot(self):
        with self.cond:
            return self.seq, [self.status] + self.points + list(self.latest.values()) + self.events


class Engine:
    """Feeds the detector, classifies finished events with the tree, and keeps the live state and the alerts."""

    def __init__(self, hub, clf, truth=None, opt=None):
        self.hub, self.clf, self.truth = hub, clf, truth or {}
        self.opt = opt or argparse.Namespace(tilt_warn=35.0, tilt_hold=2.0, rough_g=7.0, rough_impacts=3, temp_min=5.0, temp_max=35.0, rh_rise=15.0, gas_drop=0.30, us_tol=8.0)
        self.thr, missing = tree_thresholds(clf)
        self.open_override = getattr(self.opt, "open_light", None) is not None
        if self.open_override:              # --open-light: the room is brighter than where the tree was trained
            self.thr["light_rise"] = float(self.opt.open_light)
        self.fine = getattr(self.opt, "fine_obj", None)
        self.cfg = {"empty_mm": None, "loaded_mm": None}
        if CONFIG.exists():
            try: self.cfg.update(json.loads(CONFIG.read_text()))
            except Exception: pass
        self.cmds = []                      # from the page (other thread): "reset", "cal_empty", "cal_loaded"
        self.n = 0
        self.alerts, self.alert_id = [], 0
        self.new_detector()
        self.hub.push({"type": "setup", "thr": self.thr, "tilt_warn": self.opt.tilt_warn, "tilt_hold": self.opt.tilt_hold,
                       "peek": PEEK_THR, "major_cm": MAJOR_DROP_CM, "defaults_used": missing,
                       "fine": bool(self.fine), "fine_kind": self.fine["kind"] if self.fine else ""})
        self.push_alerts()

    # ---------------- detector life cycle
    def new_detector(self):
        self.det = StreamDetector(self.on_event)
        self.pending, self.t_last_push, self.t_last_prog = [], 0.0, 0.0
        self.dark = None                    # closed-box light level: the lowest rest level seen
        self.moving = collections.deque(maxlen=70); self.in_transit = False
        self.ff_run = self.tilt_run = self.tip_run = self.peek_run = self.closed_run = 0
        self.ev_start = None; self.ev_tilt_run = self.ev_peek_run = 0; self.ev_tilt_peak = 0.0
        self.drop_wall = self.rough_wall = 0.0
        self.lid_state, self.ev_lid_ep = "CLOSED", getattr(self, "lid_ep", 0)   # one lid alert per opening, not per event
        self.lid_ep = getattr(self, "lid_ep", 0)
        self.us = collections.deque(maxlen=5); self.us_last_ms = None; self.auto_tare = True
        self.c_state, self.c_since, self.c_episode = "NO DATA", 0.0, 0
        self.env, self.env0, self.gas_hist, self.gas_low, self.e_episode = None, None, collections.deque(maxlen=90), 0, 0
        self.prov = None

    # ---------------- alerts
    def alert(self, key, group, kind, text, sev="inspect", refresh=False):
        """One alert per (key, group). A more serious kind replaces it (TILTED -> TIPPED, PEEK -> OPEN).
        The same kind only replaces the text with refresh=True (the drop height while the box is still falling)."""
        rank = {"PEEK": 1, "OPEN": 2, "TILTED": 1, "TIPPED": 2, "SHIFTED": 1, "EMPTY": 2}
        for a in self.alerts:
            if a["key"] == [str(key), group]:
                if a["text"] == text or rank.get(kind, 1) < rank.get(a["kind"], 1): return
                if a["kind"] == kind and not refresh: return
                a.update(kind=kind, text=text, sev=sev); self.push_alerts(); return
        self.alert_id += 1
        self.alerts.append({"id": self.alert_id, "key": [str(key), group], "kind": kind, "text": text, "sev": sev,
                            "wall": time.strftime("%H:%M:%S")})
        print(f"  ALERT {kind}: {text}")
        self.push_alerts()

    def push_alerts(self):
        self.hub.push({"type": "alerts", "verdict": "INSPECT" if self.alerts else "ACCEPT", "alerts": list(self.alerts)})

    def check_tree_alerts(self, f, key):
        """The tree's own thresholds, tested on the features of the event so far (or of the finished event)."""
        if f["freefall_s"] > self.thr["freefall_s"]:
            h = drop_cm(float(f["freefall_s"]))
            self.alert(key, "drop", "DROP", f"Dropped about {h:.0f} cm ({'MAJOR' if h >= MAJOR_DROP_CM else 'minor'}), free fall {f['freefall_s']:.2f} s", refresh=True)
            if self.prov != "DROP": self.drop_wall = time.monotonic()
        elif f["peak_g"] > self.opt.rough_g or f["n_impacts"] >= self.opt.rough_impacts:      # rule: hard, but not a drop
            n0 = len(self.alerts)
            text = (f"Shaken: {int(f['n_impacts'])} impacts, up to {f['peak_g']:.1f} g, no drop" if f["n_impacts"] >= self.opt.rough_impacts
                    else f"Hard impact of {f['peak_g']:.1f} g without a drop (limit {self.opt.rough_g:g} g)")
            self.alert(key, "rough", "ROUGH", text, refresh=True)
            if len(self.alerts) > n0: self.rough_wall = time.monotonic()
        if f["tilt_max_deg"] > self.thr["tilt_max_deg"]:
            self.alert(key, "orient", "TIPPED", f"Tipped over, {f['tilt_max_deg']:.0f} deg from upright")
        if f["light_rise"] > self.thr["light_rise"]:
            self.alert(("lid", self.ev_lid_ep), "lid", "OPEN", f"Lid opened, light +{f['light_rise']:.0f} counts")

    def fine_alerts(self, cls, f, s):
        """Bring the alert list in line with the learned model's class for the finished event.
        The early alert came from thresholds on the event so far. A shake or a toss crosses the free-fall line, so its DROP alert is renamed here."""
        if cls == "TOSS":
            self.alert(s, "drop", "TOSS", f"Tossed and caught: free fall {f['freefall_s']:.2f} s after a {f['launch_g']:.1f} g push (learned model)", refresh=True)
        elif cls == "ROUGH":
            text = f"Rough handling: {int(f['n_impacts'])} impact(s), up to {f['peak_g']:.1f} g, no real drop (learned model)"
            if any(a["key"] == [str(s), "drop"] for a in self.alerts): self.alert(s, "drop", "ROUGH", text, refresh=True)
            else: self.alert(s, "rough", "ROUGH", text, refresh=True)
        elif cls == "DROP":
            h = drop_cm(float(f["freefall_s"]))
            self.alert(s, "drop", "DROP", f"Dropped about {h:.0f} cm ({'MAJOR' if h >= MAJOR_DROP_CM else 'minor'}), free fall {f['freefall_s']:.2f} s", refresh=True)
        elif cls == "TIP":
            self.alert(s, "orient", "TIPPED", f"Tipped over, {f['tilt_max_deg']:.0f} deg from upright")
        elif cls == "TILT":
            self.alert(s, "orient", "TILTED", f"Tilted {f['tilt_max_deg']:.0f} deg for {f['tilt_time_s']:.1f} s (learned model)", refresh=True)
        elif cls == "OPEN":
            self.alert(("lid", self.ev_lid_ep), "lid", "OPEN", f"Lid opened, light +{f['light_rise']:.0f} counts")
        elif cls == "PEEK":
            self.alert(("lid", self.ev_lid_ep), "lid", "PEEK", f"Lid lifted a little (peek), light +{f['light_rise']:.0f} counts")

    # ---------------- finished event: the tree, unchanged
    def on_event(self, s, e):
        d, o, g0s, l0s = self.det.frame(s, e)
        f = F.features(d, [(s - o, e - o)], g0s, l0s).iloc[0]
        x = [float(f[c]) for c in FUSION]
        tree_cls = str(self.clf.predict(np.array([x]))[0])
        if self.open_override and tree_cls == "OPEN" and f["light_rise"] <= self.thr["light_rise"]:
            tree_cls = "NORMAL"             # under the room's OPEN level: the rules below call it PEEK
        self.check_tree_alerts(f, s)
        cls = tree_cls                      # shown class: the tree, refined by three rules when the tree says NORMAL
        prob = None
        if self.fine:                       # --fine: the learned eight-class model names the finished event and corrects its alert
            xf = np.array([[float(f[c]) for c in self.fine["features"]]])
            cls = str(self.fine["model"].predict(xf)[0]); prob = float(self.fine["model"].predict_proba(xf).max())
            if cls in ("OPEN", "PEEK") and f["light_rise"] < PEEK_THR:
                cls, prob = tree_cls, None          # a lid class needs light: without a rise the detector could see, keep the tree's answer
            elif self.open_override and cls in ("OPEN", "PEEK"):
                cls = "OPEN" if f["light_rise"] > self.thr["light_rise"] else "PEEK"      # --open-light: this room's level decides peek or open, not the rooms the model was trained in
            self.fine_alerts(cls, f, s)
        elif tree_cls == "NORMAL":
            if f["peak_g"] > self.opt.rough_g or f["n_impacts"] >= self.opt.rough_impacts:
                cls = "ROUGH"
            elif PEEK_THR <= f["light_rise"] <= self.thr["light_rise"]:
                cls = "PEEK"; self.alert(("lid", self.ev_lid_ep), "lid", "PEEK", f"Lid lifted a little (peek), light +{f['light_rise']:.0f} counts")
            elif self.ev_start == s and self.ev_tilt_run / F.FS >= self.opt.tilt_hold:
                cls = "TILT"; self.alert(s, "orient", "TILTED", f"Tilted {self.ev_tilt_peak:.0f} deg for {self.ev_tilt_run / F.FS:.1f} s (limit {self.opt.tilt_warn:.0f} deg)", refresh=True)
        self.n += 1; self.prov = None
        msg = {"type": "event", "n": self.n, "cls": cls, "tree_cls": tree_cls, "model": "learned" if self.fine else "tree", "p": prob, "t_start": float(f["t_start"]), "t_end": float(f["t_end"]),
               "wall": time.strftime("%H:%M:%S"), "board_end_ms": int(f["board_end_ms"]),
               "freefall_s": float(f["freefall_s"]), "drop_cm": round(drop_cm(float(f["freefall_s"])), 1), "peak_g": float(f["peak_g"]), "n_impacts": int(f["n_impacts"]),
               "tilt_max_deg": float(f["tilt_max_deg"]), "motion_rms_g": float(f["motion_rms_g"]),
               "duration_s": float(f["duration_s"]), "light_rise": float(f["light_rise"]), "light_fall": float(f["light_fall"]),
               "tilt_hold_s": round(self.ev_tilt_run / F.FS, 1) if self.ev_start == s else 0.0,
               "why": explain(self.clf, x), "truth": self.truth.get(int(f["board_end_ms"]), "")}
        self.hub.push(msg)
        self.hub.push({"type": "progress", "active": False})
        extra = f"   (typed: {msg['truth']})" if msg["truth"] else ""
        print(f"  event {self.n:3d} at {msg['t_end']:7.1f} s: {cls:6s}  freefall {msg['freefall_s']:.2f} s  tilt {msg['tilt_max_deg']:5.1f}  light +{msg['light_rise']:.0f}{extra}")

    # ---------------- event still going on: same features, same thresholds, 4 times per second
    def progress(self):
        s, e = self.det.cur_start, self.det.cur_last
        if s is None or e is None or e - s < 3:
            return
        d, o, g0s, l0s = self.det.frame(s, e)
        f = F.features(d, [(s - o, e - o)], g0s, l0s).iloc[0]
        cls = str(self.clf.predict(np.array([[float(f[c]) for c in FUSION]]))[0])
        if self.open_override and cls == "OPEN" and f["light_rise"] <= self.thr["light_rise"]:
            cls = "NORMAL"
        self.check_tree_alerts(f, s)
        self.prov = cls
        self.hub.push({"type": "progress", "active": True, "cls": cls, "freefall_s": float(f["freefall_s"]),
                       "drop_cm": round(drop_cm(float(f["freefall_s"])), 1), "tilt_max_deg": float(f["tilt_max_deg"]),
                       "light_rise": float(f["light_rise"]), "duration_s": float(f["duration_s"])})

    # ---------------- slow sensors (E lines)
    def add_env(self, e):
        if e["us_mm"] is not None:
            self.us.append(e["us_mm"] if e["us_mm"] > 0 else None)
            self.us_last_ms = e["time_ms"]
        if e.get("env_seq", 0) > 0 and (self.env is None or e["env_seq"] != self.env["env_seq"]):
            self.env = e
            if self.env0 is None: self.env0 = dict(e)
            if e["gas_ohm"] > 0: self.gas_hist.append(e["gas_ohm"])

    def contents(self):
        vals = [v for v in self.us if v is not None]
        if not self.us:
            return "NO DATA", None, ""
        if len(vals) < 3:
            return "NO ECHO", None, "no echo"
        d = float(np.median(vals)); tol = self.opt.us_tol
        empty, loaded = self.cfg.get("empty_mm"), self.cfg.get("loaded_mm")
        if self.auto_tare and self.det.ready and getattr(self.det, "armed", False) and len(vals) == 5 and max(vals) - min(vals) <= tol:
            self.cfg["loaded_mm"] = loaded = round(d, 1); self.auto_tare = False      # tare when the box is armed
        if empty is not None and abs(d - empty) <= tol:
            return "EMPTY", d, f"{d:.0f} mm = empty bay"
        if loaded is None:
            return "NOT SET", d, f"{d:.0f} mm"
        if abs(d - loaded) <= tol:
            return "SECURE", d, f"{d:.0f} mm"
        return "SHIFTED", d, f"{d:.0f} mm, {d - loaded:+.0f} mm from start"

    def environment(self):
        e = self.env
        if e is None:
            return "NO DATA", "", {}
        o, state, notes = self.opt, "OK", []
        vals = {"temp_C": e["temp_C"], "rh_pct": e["rh_pct"], "press_hPa": round(e["press_Pa"] / 100, 1), "gas_kohm": round(e["gas_ohm"] / 1000, 1),
                "dh_m": round((self.env0["press_Pa"] - e["press_Pa"]) / 12.0, 1)}          # about 12 Pa per metre near sea level
        key = ("env", self.e_episode)
        if e["temp_C"] > o.temp_max:
            state = "HOT"; self.alert(key, "temp", "TEMP", f"Temperature {e['temp_C']:.1f} C, above {o.temp_max:.0f} C")
        elif e["temp_C"] < o.temp_min:
            state = "COLD"; self.alert(key, "temp", "TEMP", f"Temperature {e['temp_C']:.1f} C, below {o.temp_min:.0f} C")
        if e["rh_pct"] - self.env0["rh_pct"] > o.rh_rise:
            state = "HUMID"; self.alert(key, "rh", "HUMID", f"Humidity {e['rh_pct']:.0f} %, up {e['rh_pct'] - self.env0['rh_pct']:.0f} % since the start")
        g = list(self.gas_hist)
        if len(g) >= 40:                                                    # 30 s of warm-up + a 10 s gap before 'now'
            base = float(np.median(g[:-10])); ratio = e["gas_ohm"] / base if base > 0 else 1.0
            vals["gas_pct"] = round(100 * (ratio - 1))
            self.gas_low = self.gas_low + 1 if ratio < 1 - o.gas_drop else 0
            if self.gas_low >= 3:
                state = "AIR"; self.alert(key, "gas", "AIR", f"Air quality: gas resistance {100 * (1 - ratio):.0f} % below its level a minute ago (vapour in the box)")
        else:
            vals["gas_pct"] = None; notes.append("gas sensor warming up")
        return state, " ".join(notes), vals

    # ---------------- every sample
    def board_restarted(self):
        """The board clock went back: it rebooted without the USB port closing (seen Dec 7 when the box was lifted).
        Just before a reboot the accelerometer fades to ~0 g, which looks like free fall, so the alerts of the event
        that was cut are taken back and a fresh detector starts."""
        cut = self.det.cur_start
        if cut is not None:
            self.alerts = [a for a in self.alerts if a["key"][0] != str(cut)]
            self.push_alerts()
        msg = "board restarted (power or USB glitch): the cut event and its alerts were dropped. Keep the box still 2 s."
        print("  " + msg); self.hub.push({"type": "board", "text": "# " + msg})
        self.new_detector()
        self.hub.push({"type": "progress", "active": False})

    def add(self, row):
        if self.det.buf["time_ms"] and row["time_ms"] < self.det.buf["time_ms"][-1] - 1000:
            self.board_restarted()
        self.det.add(row)
        det = self.det
        i = len(det.amag) - 1
        a, light = det.amag[i], row["light"]
        if det.ready:
            cs = det.cur_start
            if cs != self.ev_start:
                self.ev_start = cs; self.ev_lid_ep = self.lid_ep; self.ev_tilt_run = self.ev_peek_run = 0; self.ev_tilt_peak = 0.0; self.tilt_run = self.peek_run = 0
            if getattr(det, "armed", False):
                self.dark = det.l0 if self.dark is None else min(self.dark, det.l0)
            dark = self.dark if self.dark is not None else det.l0
            self.moving.append(abs(a - det.g0) > F.ACC_THR)
            self.ff_run = self.ff_run + 1 if a < F.FREEFALL_G else 0
            self.tip_run = self.tip_run + 1 if det.tilt_now > self.thr["tilt_max_deg"] else 0
            if det.tilt_now > self.opt.tilt_warn:
                self.tilt_run += 1; self.ev_tilt_run = max(self.ev_tilt_run, self.tilt_run); self.ev_tilt_peak = max(self.ev_tilt_peak, det.tilt_now)
            else:
                self.tilt_run = 0
            rise = light - dark
            self.closed_run = self.closed_run + 1 if rise < PEEK_THR else 0
            if PEEK_THR <= rise <= self.thr["light_rise"]:
                self.peek_run += 1; self.ev_peek_run = max(self.ev_peek_run, self.peek_run)
            else:
                self.peek_run = 0
        self.pending.append((row["time_ms"], a, det.tilt_now, light, det.state == "event"))
        now = time.monotonic()
        if det.cur_start is not None and now - self.t_last_prog >= (0.25 if i - det.cur_start < 6000 else 1.0):
            self.progress(); self.t_last_prog = now
        if now - self.t_last_push >= 0.1:
            self.flush(); self.t_last_push = now

    def live(self):
        det = self.det
        armed = det.ready and getattr(det, "armed", False)
        if not armed:
            return {"type": "live", "head": "KEEP STILL", "hcls": "IDLE", "sub": "learning the rest levels (2 s)", "tiles": {}}
        dark = self.dark if self.dark is not None else det.l0
        light = self.pending[-1][3] if self.pending else det.buf["light"][-1]
        rise = light - dark
        key = det.cur_start if det.cur_start is not None else "idle"
        # motion
        mv = list(self.moving)                                  # in transit: 8 moving samples in 0.5 s. Back to rest: 0.7 s without any
        if sum(mv[-50:]) >= 8: self.in_transit = True
        elif not any(mv): self.in_transit = False
        motion = "FREE FALL" if self.ff_run >= 5 else "IN TRANSIT" if self.in_transit else "AT REST"
        # orientation: shown after 0.3 s, alert after tilt_hold
        tilt = det.tilt_now
        orient = "TIPPED OVER" if self.tip_run >= 30 else "TILTED" if self.tilt_run >= 30 else "UPRIGHT"
        if det.cur_start is not None and self.tilt_run / F.FS >= self.opt.tilt_hold and self.tip_run < 30:
            self.alert(key, "orient", "TILTED", f"Tilted {self.ev_tilt_peak:.0f} deg for more than {self.opt.tilt_hold:g} s (limit {self.opt.tilt_warn:.0f} deg)")
        # lid: against the closed-box level, so it stays right while the lid is left off
        # An opening lasts until the light has been back at the closed level for 0.3 s, so the lid passing through
        # the peek band on its way down, or a lid that is not seated, does not count as closed (or as a new peek).
        if rise > self.thr["light_rise"]: lid = "OPEN"
        elif rise >= PEEK_THR: lid = "OPEN" if self.lid_state == "OPEN" else "PEEK" if self.peek_run >= 30 else self.lid_state
        else: lid = "CLOSED" if self.closed_run >= 30 else self.lid_state
        if lid == "CLOSED" and self.lid_state != "CLOSED":
            self.lid_ep += 1                                    # the lid is back on: the next opening is a new alert
        self.lid_state = lid
        if lid == "OPEN":
            self.alert(("lid", self.lid_ep), "lid", "OPEN", f"Lid opened, light +{rise:.0f} counts")
        elif lid == "PEEK" and det.cur_start is not None and self.peek_run >= 50:
            self.alert(("lid", self.lid_ep), "lid", "PEEK", f"Lid lifted a little (peek), light +{rise:.0f} counts")
        # contents
        c_state, c_mm, c_text = self.contents()
        nowm = time.monotonic()
        if c_state != self.c_state:
            self.c_state, self.c_since = c_state, nowm
            if c_state == "SECURE": self.c_episode += 1
        if c_state in ("SHIFTED", "EMPTY") and nowm - self.c_since >= 1.5:
            self.alert(("contents", self.c_episode), "contents", c_state,
                       "Contents missing: the payload bay reads empty" if c_state == "EMPTY" else f"Contents moved ({c_text})")
        # environment
        e_state, e_note, e_vals = self.environment()
        # headline: the most serious thing that is true right now
        if motion == "FREE FALL": head, hcls = "FREE FALL", "DROP"
        elif nowm - self.drop_wall < 3.0: head, hcls = "DROPPED", "DROP"
        elif nowm - self.rough_wall < 3.0: head, hcls = "ROUGH HANDLING", "ROUGH"
        elif lid == "OPEN": head, hcls = "LID OPEN", "OPEN"
        elif lid == "PEEK": head, hcls = "SNEAK PEEK", "PEEK"
        elif orient == "TIPPED OVER": head, hcls = "TIPPED OVER", "TIP"
        elif orient == "TILTED": head, hcls = f"TILTED {tilt:.0f}°", "TILT"
        elif motion == "IN TRANSIT": head, hcls = "IN TRANSIT", "TRANSIT"
        elif c_state == "EMPTY": head, hcls = "EMPTY", "TIP"
        else: head, hcls = "AT REST", "NORMAL"
        parts = [motion.lower(), "upright" if orient == "UPRIGHT" else f"{orient.lower()} {tilt:.0f}°", f"lid {lid.lower()}"]
        if c_state not in ("NO DATA", "NOT SET"): parts.append(f"contents {c_state.lower()}")
        return {"type": "live", "head": head, "hcls": hcls, "sub": " · ".join(parts),
                "tiles": {"motion": [motion, f"|a| {det.amag[-1]:.2f} g"], "orient": [orient, f"{tilt:.0f}° from start"],
                          "lid": [lid, f"light +{max(rise, 0):.0f}"], "contents": [c_state, c_text],
                          "env": [e_state, e_note]},
                "env": e_vals, "cfg": self.cfg, "us_mm": c_mm}

    def run_cmds(self):
        while self.cmds:
            c = self.cmds.pop(0)
            vals = [v for v in self.us if v is not None]
            d = round(float(np.median(vals)), 1) if len(vals) >= 3 else None
            if c == "reset":
                self.alerts = []; self.n = 0; self.env0 = dict(self.env) if self.env else None; self.gas_low = 0
                self.c_episode += 1; self.e_episode += 1; self.drop_wall = self.rough_wall = 0.0
                if d is not None: self.cfg["loaded_mm"] = d
                self.hub.push({"type": "reset"}); self.push_alerts(); print("  New package: alerts cleared.")
            elif c in ("cal_empty", "cal_loaded") and d is not None:
                self.cfg["empty_mm" if c == "cal_empty" else "loaded_mm"] = d
                try: CONFIG.write_text(json.dumps(self.cfg, indent=1))
                except Exception as ex: print("  could not save", CONFIG, ex)
                print(f"  contents calibration: {c[4:]} = {d} mm  (saved in {CONFIG.name})")
                self.hub.push({"type": "board", "text": f"# contents calibration: {c[4:]} = {d} mm"})
            elif c in ("cal_empty", "cal_loaded"):
                self.hub.push({"type": "board", "text": "# contents calibration: no ultrasonic reading yet"})

    def flush(self):
        self.run_cmds()
        if not self.pending:
            return
        t0 = self.det.buf["time_ms"][0]
        live = self.live()
        pts = []
        for k in range(0, len(self.pending), 4):                # 25 points per second
            blk = self.pending[k:k + 4]
            ms, a, tilt, light, ev = max(blk, key=lambda p: abs(p[1] - 1.0))   # keep the spikes
            pts.append([round((blk[-1][0] - t0) / 1000.0, 2), round(a, 3), round(blk[-1][2], 1), blk[-1][3], int(any(p[4] for p in blk))])
        self.pending = []
        self.hub.push({"type": "points", "p": pts})
        self.hub.push(live)
        self.hub.push({"type": "status", "state": self.det.state, "source": self.hub.status.get("source", ""), "rows": len(self.det.amag)})


def parse_env(line):
    """E,time_ms,us_mm,temp_C,rh_pct,press_Pa,gas_ohm,env_seq  ->  dict, or None."""
    p = line.split(",")
    if len(p) != 8:
        return None
    try:
        return {"time_ms": int(p[1]), "us_mm": float(p[2]), "temp_C": float(p[3]), "rh_pct": float(p[4]),
                "press_Pa": float(p[5]), "gas_ohm": float(p[6]), "env_seq": int(p[7])}
    except ValueError:
        return None


def parse_row(parts, header):
    r = dict(zip(header, parts))
    return {"time_ms": int(r["time_ms"]), "ax_g": float(r["ax_g"]), "ay_g": float(r["ay_g"]), "az_g": float(r["az_g"]),
            "light": int(float(r["light"])), "mic_pp": int(float(r["mic_pp"]))}


def run_serial(engine, hub, port, baud, save):
    import serial
    header = "time_ms,dt_us,ax_g,ay_g,az_g,light,light_seq,mic_raw,mic_pp".split(",")
    out = None
    if save:
        p = ROOT / "data" / f"{save}.csv"
        if p.exists():
            sys.exit(f"{p} already exists. Use a new --save name.")
        out = open(p, "w", newline="", buffering=1); out.write(",".join(header) + "\n")
        out_env = open(p.with_name(f"{save}_env.csv"), "w", newline="", buffering=1); out_env.write(",".join(ENV_COLS) + "\n")
        print(f"Saving the raw stream to {p} (and the E lines to {save}_env.csv)")
    while True:
        try:
            ser = serial.Serial(port, baud, timeout=1)
        except serial.SerialException as ex:
            hub.push({"type": "status", "state": "no board", "source": port, "rows": 0, "error": str(ex)})
            print(f"Cannot open {port}: {ex}. Retrying in 2 s (close the Arduino Serial Monitor?)"); time.sleep(2); continue
        print(f"{port} open. KEEP THE BOX STILL for 2 s.")
        hub.push({"type": "status", "state": "waiting", "source": port, "rows": 0})
        try:
            while True:
                line = ser.readline().decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                if line.startswith("#"):
                    print("  [board]", line); hub.push({"type": "board", "text": line}); continue
                if line.startswith("time_ms,"):
                    header = line.split(","); continue
                if line.startswith("E,"):
                    e = parse_env(line)
                    if e:
                        if out: out_env.write(line[2:] + "\n")
                        engine.add_env(e)
                    continue
                parts = line.split(",")
                if len(parts) != len(header):
                    continue
                try:
                    row = parse_row(parts, header)
                except (ValueError, KeyError):
                    continue
                if out:
                    out.write(line + "\n")
                engine.add(row)
        except serial.SerialException as ex:
            # The board resets and restarts its clock when the port reopens, so start a fresh detector.
            print(f"Lost {port}: {ex}. Reconnecting..."); hub.push({"type": "board", "text": f"# USB lost: {ex}. Reconnecting."})
            try: ser.close()
            except Exception: pass
            engine.new_detector()
            time.sleep(1)


def truth_labels(path):
    """board_end_ms -> label typed during the recording (replay only)."""
    ev_path = path.with_name(path.stem + "_events.csv")
    if not ev_path.exists():
        return {}
    d = F.load(path); ev, g0s, l0s = F.detect(d)
    f, _ = F.attach_labels(F.features(d, ev, g0s, l0s), ev_path)
    return {int(r.board_end_ms): str(r.label) for r in f.itertuples() if r.label and r.label != "DISCARD"}


def run_replay(engine, hub, path, speed, start, loop):
    d = pd.read_csv(path)
    if start > 0:   # keep the first 2 s (the detector needs them to arm), then jump
        t = (d.time_ms - d.time_ms.iloc[0]) / 1000.0
        d = pd.concat([d[t < F.ARM_S], d[t >= start]], ignore_index=True)
    rows = [{"time_ms": int(r.time_ms), "ax_g": float(r.ax_g), "ay_g": float(r.ay_g), "az_g": float(r.az_g),
             "light": int(r.light), "mic_pp": int(r.mic_pp)} for r in d.itertuples()]
    env_path = path.with_name(path.stem + "_env.csv")
    env = pd.read_csv(env_path).to_dict("records") if env_path.exists() else []
    if env:
        print(f"Slow sensors from {env_path.name} ({len(env)} lines)")
    while True:
        k_env = 0
        hub.push({"type": "status", "state": "waiting", "source": f"replay {path.name} x{speed:g}", "rows": 0})
        print(f"Replaying {path.name} ({len(rows) / F.FS:.0f} s) at x{speed:g}")
        t_wall = time.monotonic(); t_board = rows[0]["time_ms"]; skip = 0
        for k, r in enumerate(rows):
            if k > 0 and r["time_ms"] - rows[k - 1]["time_ms"] > 1000:   # the --start jump
                skip += r["time_ms"] - rows[k - 1]["time_ms"] - 10
            due = t_wall + (r["time_ms"] - t_board - skip) / 1000.0 / speed
            wait = due - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            while k_env < len(env) and env[k_env]["time_ms"] <= r["time_ms"]:
                engine.add_env(env[k_env]); k_env += 1
            engine.add(r)
        engine.flush()
        print("Replay finished.")
        hub.push({"type": "board", "text": "# replay finished"})
        if not loop:
            return
        time.sleep(5)
        engine.new_detector(); engine.cmds.append("reset")


def make_handler(hub, page, engine):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            cmd = self.path.strip("/").replace("cmd/", "")
            if cmd in ("reset", "cal_empty", "cal_loaded"):
                engine.cmds.append(cmd)
                self.send_response(204); self.end_headers()
            else:
                self.send_error(404)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                body = page.read_bytes()
                self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store"); self.send_header("Content-Length", str(len(body)))
                self.end_headers(); self.wfile.write(body); return
            if self.path != "/stream":
                self.send_error(404); return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream"); self.send_header("Cache-Control", "no-store")
            self.end_headers()
            seq, snap = hub.snapshot()
            try:
                self.wfile.write(("data: " + json.dumps({"type": "hello"}) + "\n\n").encode())
                for m in snap:
                    self.wfile.write(("data: " + json.dumps(m) + "\n\n").encode())
                self.wfile.flush()
                while True:
                    with hub.cond:
                        hub.cond.wait_for(lambda: hub.seq > seq, timeout=5)
                        new = [m for s, m in hub.msgs if s > seq]
                        seq = hub.seq
                    if new:
                        self.wfile.write("".join(f"data: {m}\n\n" for m in new).encode())
                    else:
                        self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                return
    return H


def check(path):
    """Replay a file through the streaming detector as fast as possible and compare with features.py."""
    d = F.load(path); ev, g0s, l0s = F.detect(d)
    batch = F.features(d, ev, g0s, l0s)
    got = []
    det = StreamDetector(lambda s, e: got.append((s, e)))
    for r in d.itertuples():
        det.add({"time_ms": int(r.time_ms), "ax_g": r.ax_g, "ay_g": r.ay_g, "az_g": r.az_g, "light": int(r.light), "mic_pp": int(r.mic_pp)})
    if det.cur_start is not None:
        got.append((det.cur_start, det.cur_last))          # the batch run closes the last event at the end of the file
    rows = []
    for s, e in got:
        fr, o, gs, ls = det.frame(s, e)
        rows.append(F.features(fr, [(s - o, e - o)], gs, ls).iloc[0])
    stream = pd.DataFrame(rows)
    same_ev = [tuple(map(int, x)) for x in ev] == [tuple(map(int, x)) for x in got]
    cols = ["freefall_s", "peak_g", "tilt_max_deg", "motion_rms_g", "duration_s", "light_rise", "light_fall"]
    same_f = same_ev and np.allclose(batch[cols].to_numpy(float), stream[cols].to_numpy(float))
    print(f"{path.name}: features.py {len(ev)} events, streaming {len(got)} events, "
          f"same events: {same_ev}, same features: {same_f}")
    if not same_ev:
        a, b = set(map(tuple, ev)), set(got)
        print("  only in features.py:", sorted(a - b)[:10]); print("  only in streaming:", sorted(b - a)[:10])
    return same_ev and same_f


def main():
    ap = argparse.ArgumentParser(description="Live demo page for the package monitor")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--port", help="serial port of the board, e.g. COM3")
    src.add_argument("--replay", metavar="CSV", help="recorded session to replay instead of the board")
    src.add_argument("--check", nargs="+", metavar="CSV", help="test the streaming detector against features.py and exit")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--speed", type=float, default=1.0, help="replay speed (1 = real time)")
    ap.add_argument("--start", type=float, default=0.0, help="replay: start at this many seconds into the file")
    ap.add_argument("--loop", action="store_true", help="replay: start again at the end")
    ap.add_argument("--save", metavar="NAME", help="live: also save the raw stream to data/NAME.csv")
    ap.add_argument("--train", nargs="+", default=DEFAULT_TRAIN, help="feature tables the tree is trained on")
    ap.add_argument("--http", type=int, default=8000, help="web page port")
    ap.add_argument("--open-light", type=float, default=None, metavar="COUNTS",
                    help="light rise that counts as LID OPEN, in place of the tree's own threshold (about +384). The light level depends on the room: "
                         "in the grad lounge (S3, S4) a 1 cm peek gave +93 to +1264 and a full opening +1296 to +1452. Lift the lid 1 cm and take it off once "
                         "at setup, read the two light rises on the page, and set this between them")
    ap.add_argument("--fine", nargs="?", const="data/results/fine/fine_model.joblib", metavar="MODEL",
                    help="name finished events with the learned eight-class model from train_fine.py (default file: data/results/fine/fine_model.joblib). "
                         "The alerts during an event still come from the tree's thresholds")
    ap.add_argument("--tilt-warn", type=float, default=35.0, help="TILTED above this angle (deg). 35 deg for 2 s gave 0 false alarms in the 75 NORMAL events of S1+S2, 30 deg for 1.5 s gave 2")
    ap.add_argument("--tilt-hold", type=float, default=2.0, help="seconds above --tilt-warn before the TILTED alert")
    ap.add_argument("--rough-g", type=float, default=7.0, help="ROUGH HANDLING: an impact above this many g without a drop. In S1+S2 the non-drop events stay under 5.4 g, "
                    "except three firm S1 setdowns (8.3 to 9.9 g). Provisional until the slam / shake events are recorded")
    ap.add_argument("--rough-impacts", type=int, default=3, help="ROUGH HANDLING: this many impacts above 2 g in one event without a drop (shaking). No non-drop event of S1+S2 has 3")
    ap.add_argument("--temp-min", type=float, default=5.0); ap.add_argument("--temp-max", type=float, default=35.0)
    ap.add_argument("--rh-rise", type=float, default=15.0, help="humidity rise (percent points) since the start that raises the HUMID alert")
    ap.add_argument("--gas-drop", type=float, default=0.30, help="fall of the gas resistance (fraction of its level a minute ago) that raises the AIR alert")
    ap.add_argument("--us-tol", type=float, default=8.0, help="mm the ultrasonic distance may differ from the start before SHIFTED")
    a = ap.parse_args()

    if a.check:
        ok = all([check(Path(p)) for p in a.check])
        sys.exit(0 if ok else 1)

    tables = [load_features(ROOT / p if not Path(p).is_absolute() else p) for p in a.train]
    ftab = pd.concat(tables, ignore_index=True)
    clf = train(ftab, FUSION)
    print(f"Tree trained on {len(ftab)} events from {', '.join(Path(p).name for p in a.train)}:")
    print(export_text(clf, feature_names=FUSION, decimals=3))
    if "light_rise" not in [FUSION[i] for i in clf.tree_.feature if i >= 0]:
        print("WARNING: this tree does not use light_rise. It may find OPEN by 'no motion' (lab notebook entry 11).")

    a.fine_obj = None
    if a.fine:
        import joblib
        mp = Path(a.fine) if Path(a.fine).is_absolute() else ROOT / a.fine
        try:                                # a saved model only loads with the scikit-learn version that wrote it, so test it before trusting it
            a.fine_obj = joblib.load(mp)
            a.fine_obj["model"].predict_proba(np.zeros((1, len(a.fine_obj["features"]))))
        except Exception as err:
            import train_fine as TF
            tabs = [ROOT / "data" / f"{s}_features.csv" for s in ("S1_camilo_blue_all", "S2_camilo_blue", "S3_camilo_fine", "S4_dhruv_fine")]
            print(f"Could not use {mp.name} ({type(err).__name__}). Training the eight-class model now from {len(tabs)} feature tables.")
            fd = pd.concat([TF.load(p) for p in tabs], ignore_index=True)
            fm = TF.MODELS["extra"](); fm.fit(fd[TF.FEATS].values, fd["cls8"].values)
            a.fine_obj = {"model": fm, "kind": "extra", "features": TF.FEATS, "classes": list(fm.classes_), "trained_on": sorted(fd.session.unique()), "held_out": {"extra": "not tested in this run"}}
        print(f"Learned model for finished events: {a.fine_obj['kind']}, classes {', '.join(a.fine_obj['classes'])}, "
              f"trained on {', '.join(a.fine_obj['trained_on'])}, held-out accuracy {a.fine_obj['held_out'].get(a.fine_obj['kind'])}%")
    hub = Hub()
    truth = {}
    if a.replay:
        path = Path(a.replay)
        truth = truth_labels(path)
    engine = Engine(hub, clf, truth, a)
    print(f"Live thresholds from the tree: free fall > {engine.thr['freefall_s']:.3f} s, tilt > {engine.thr['tilt_max_deg']:.0f} deg, "
          f"light > +{engine.thr['light_rise']:.0f}. Rules: tilt warning > {a.tilt_warn:g} deg for {a.tilt_hold:g} s, peek > +{PEEK_THR:g}, "
          f"rough > {a.rough_g:g} g or {a.rough_impacts} impacts without a drop.")
    if a.port:
        hub.status["source"] = a.port
        threading.Thread(target=run_serial, args=(engine, hub, a.port, a.baud, a.save), daemon=True).start()
    else:
        hub.status["source"] = f"replay {path.name}"
        threading.Thread(target=run_replay, args=(engine, hub, path, a.speed, a.start, a.loop), daemon=True).start()

    srv = ThreadingHTTPServer(("127.0.0.1", a.http), make_handler(hub, HERE / "live_demo.html", engine))
    srv.daemon_threads = True
    print(f"\n>>> Open http://localhost:{a.http} in the browser (F11 = full screen). Ctrl+C here to stop. <<<\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
