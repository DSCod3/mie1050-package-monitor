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

Needs: pip install pyserial numpy pandas scikit-learn
"""
import argparse, json, sys, threading, time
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

    def push(self, msg):
        with self.cond:
            self.seq += 1
            if msg["type"] == "points":
                self.points.append(msg); self.points = self.points[-300:]
            elif msg["type"] == "event":
                self.events.append(msg)
            elif msg["type"] == "status":
                self.status = msg
            self.msgs.append((self.seq, json.dumps(msg))); self.msgs = self.msgs[-2000:]
            self.cond.notify_all()

    def snapshot(self):
        with self.cond:
            return self.seq, [self.status] + self.points + self.events


class Engine:
    def __init__(self, hub, clf, truth=None, save=None):
        self.hub, self.clf, self.truth = hub, clf, truth or {}
        self.det = StreamDetector(self.on_event)
        self.pending, self.n, self.save = [], 0, save
        self.t_last_push = 0.0

    def on_event(self, s, e):
        d, o, g0s, l0s = self.det.frame(s, e)
        f = F.features(d, [(s - o, e - o)], g0s, l0s).iloc[0]
        x = [float(f[c]) for c in FUSION]
        cls = str(self.clf.predict(np.array([x]))[0])
        self.n += 1
        msg = {"type": "event", "n": self.n, "cls": cls, "t_start": float(f["t_start"]), "t_end": float(f["t_end"]),
               "wall": time.strftime("%H:%M:%S"), "board_end_ms": int(f["board_end_ms"]),
               "freefall_s": float(f["freefall_s"]), "drop_cm": float(f["drop_cm"]), "peak_g": float(f["peak_g"]),
               "tilt_max_deg": float(f["tilt_max_deg"]), "motion_rms_g": float(f["motion_rms_g"]),
               "duration_s": float(f["duration_s"]), "light_rise": float(f["light_rise"]), "light_fall": float(f["light_fall"]),
               "why": explain(self.clf, x), "truth": self.truth.get(int(f["board_end_ms"]), "")}
        self.hub.push(msg)
        extra = f"   (typed: {msg['truth']})" if msg["truth"] else ""
        print(f"  event {self.n:3d} at {msg['t_end']:7.1f} s: {cls:6s}  freefall {msg['freefall_s']:.2f} s  tilt {msg['tilt_max_deg']:5.1f}  light +{msg['light_rise']:.0f}{extra}")

    def add(self, row):
        self.det.add(row)
        i = len(self.det.amag) - 1
        self.pending.append((row["time_ms"], self.det.amag[i], self.det.tilt_now, row["light"], self.det.state == "event"))
        now = time.monotonic()
        if now - self.t_last_push >= 0.1:
            self.flush(); self.t_last_push = now

    def flush(self):
        if not self.pending:
            return
        t0 = self.det.buf["time_ms"][0]
        pts = []
        for k in range(0, len(self.pending), 4):                # 25 points per second
            blk = self.pending[k:k + 4]
            ms, a, tilt, light, ev = max(blk, key=lambda p: abs(p[1] - 1.0))   # keep the spikes
            pts.append([round((blk[-1][0] - t0) / 1000.0, 2), round(a, 3), round(blk[-1][2], 1), blk[-1][3], int(any(p[4] for p in blk))])
        self.pending = []
        self.hub.push({"type": "points", "p": pts})
        self.hub.push({"type": "status", "state": self.det.state, "source": self.hub.status.get("source", ""), "rows": len(self.det.amag)})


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
        out = open(p, "w", newline=""); out.write(",".join(header) + "\n")
        print(f"Saving the raw stream to {p}")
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
            engine.det = StreamDetector(engine.on_event); engine.pending = []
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
    while True:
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
            engine.add(r)
        engine.flush()
        print("Replay finished.")
        hub.push({"type": "board", "text": "# replay finished"})
        if not loop:
            return
        time.sleep(5)
        engine.det = StreamDetector(engine.on_event); engine.pending = []
        hub.push({"type": "reset"})


def make_handler(hub, page):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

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

    hub = Hub()
    truth = {}
    if a.replay:
        path = Path(a.replay)
        truth = truth_labels(path)
    engine = Engine(hub, clf, truth)
    if a.port:
        hub.status["source"] = a.port
        threading.Thread(target=run_serial, args=(engine, hub, a.port, a.baud, a.save), daemon=True).start()
    else:
        hub.status["source"] = f"replay {path.name}"
        threading.Thread(target=run_replay, args=(engine, hub, path, a.speed, a.start, a.loop), daemon=True).start()

    srv = ThreadingHTTPServer(("127.0.0.1", a.http), make_handler(hub, HERE / "live_demo.html"))
    srv.daemon_threads = True
    print(f"\n>>> Open http://localhost:{a.http} in the browser (F11 = full screen). Ctrl+C here to stop. <<<\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
