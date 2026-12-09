#!/usr/bin/env python3
"""
MIE1050 project - event detection and feature extraction on the laptop (Group 9)

Turns one recording from capture.py into one row per detected handling event, matches each
event to the label typed after it, and writes a feature table for training the decision tree.
The same logic is ported to package_core.h on the board on Dec 7, so keep it simple.

Usage
  python tools/features.py data/S1_camilo.csv                 # writes data/S1_camilo_features.csv
  python tools/features.py data/S1_camilo.csv --plot          # also data/S1_camilo_events.png
  python tools/features.py data/S1_*.csv data/S2_*.csv        # several files at once
  python tools/features.py data/S1_camilo_blue.csv data/S1_camilo_blue_part2.csv --join S1_camilo_blue_all
      # one session recorded in parts (e.g. after a USB disconnect): each part is processed on its own
      # (own board clock and rest levels), then data/S1_camilo_blue_all_features.csv holds all rows,
      # with a 'part' column. Train on the joined file. Raw files are never merged.

Detector (per sample, 100 Hz)
  The box is ARMED once it has been still for 2 s. Then a sample is ACTIVE when
    | |a| - g0 | > ACC_THR            (handling, impact, free fall)  or
    angle(a, rest gravity) > TILT_THR (tipped, even if done slowly)   or
    |light - light0| > LIGHT_THR      (lid off, light leak, shadow)
  where g0 and light0 are the running rest levels learned while idle.
  Settling (lab notebook entry 8): the closed-box light level depends on where the box rests, so
  after the box is set down in a new place |light - light0| can stay above LIGHT_THR for good and
  the detector would never go quiet. So when the box has SETTLED (accel quiet, not tilted, light
  within SETTLE_LIGHT counts and orientation steady) for SETTLE_S, light0 is re-learned and the
  event ends where the settled stretch began. If nothing moved the box during the event (|a| never
  more than MOVED_G from rest and never tilted, e.g. a lid opening), it must stay settled for
  SETTLE_SLOW_S instead, so a lid held off for a few seconds is not cut in two.
  Active samples closer than MERGE_S are one event. An event ends after END_QUIET_S of quiet.
  Events shorter than MIN_EVENT_S are dropped as noise.

Features per event (sound_ratio is kept for when a working microphone is added, and is ~1 now)
  freefall_s    longest run with |a| < 0.35 g, in seconds
  drop_cm       height implied by that free fall, h = g t^2 / 2
  peak_g        largest |a|
  tilt_deg      angle between the gravity vector before the event and after it
  tilt_max_deg  largest angle away from the pre-event gravity vector while the box is momentarily
                static (0.3 s window, |a| within 0.15 g of 1 g), so a tip and return inside one
                event still scores high, while shaking does not
  motion_rms_g  RMS of (|a| - g0) during the event
  duration_s    event length
  light_rise    highest light during the event minus light0 (counts)
  light_fall    light0 minus lowest light during the event (counts)
  sound_ratio   loudest mic_pp in the event / quiet mic level before it
Extra features (Dec 8, for compare_models.py; the frozen demo tree does not use them):
  launch_g      largest |a| in the 0.4 s before the longest free-fall moment (a push means a toss, not a drop)
  impact_g      largest |a| in the 0.3 s after it (a catch is soft, a landing is not)
  tilt_time_s   time at rest more than 25 deg from the starting orientation
  n_impacts     impacts in the event: rises of |a| above IMPACT_G, at least 0.15 s apart
  ff_runs       free-fall stretches of at least 0.03 s (a drop has one, a shake or a bounce has several)
  pre_motion_g  RMS of (|a| - g0) in the PRE_S window before the event (was the box already moving?)
  settle_s      time from the last strong movement (|a - g0| > MOVED_G) to the end of the event

Fixes: if data/<test>_fixes.csv exists (columns board_time_ms,label,reason), the typed line with
that board_time_ms is replaced by the given label before matching ('x' discards its event). The raw
_events.csv is never edited, and every fix keeps its reason.

Labels: each typed label is given to the last event that ended before it was typed and after the
previous label was typed. If no event ended in that window (e.g. a gentle band step that was not
detected), the label is not used and a NOTE is printed. If more than one event ended in the window,
the label takes the last one and a NOTE is printed (check for a split event). 'x' discards the event
it follows; type it after any movement that is not a trial event (walk back from the stairs). Unlabelled events are kept with label '' so you
can see what the detector caught, and dropped at training time.

Needs: pip install numpy pandas matplotlib
"""
import argparse, sys
from pathlib import Path
import numpy as np
import pandas as pd

FS = 100.0
ACC_THR = 0.06        # g away from rest
LIGHT_THR = 25        # counts away from rest (sealed-box noise is about 2)
TILT_THR = 20.0       # degrees away from the rest orientation (catches slow tips where |a| stays near 1 g)
ARM_S = 2.0           # still time needed before the detector starts
MERGE_S = 2.0         # active stretches closer than this are one event (1.0 until Dec 6, notebook entry 10)
END_QUIET_S = 1.0     # quiet time that ends an event
MIN_EVENT_S = 0.05
SETTLE_S = 3.0        # settled time that re-learns light0 when the box was moved or tilted in the event
SETTLE_SLOW_S = 10.0  # same, when it was not (lid opening, flashlight, shadow)
SETTLE_LIGHT = 8.0    # counts: light steadiness while settled
MOVED_G = 0.3         # g away from rest that counts as 'the box was moved'
PRE_S = 0.5           # window before an event used for gravity / light / mic baselines
FREEFALL_G = 0.35
IMPACT_G = 2.0
TILT_TIME_DEG = 25.0   # tilt_time_s counts the time the box rests more than this far from its starting orientation
G = 9.81

CLASS = {"carry": "NORMAL", "setdown": "NORMAL", "stairs": "NORMAL", "clap": "NORMAL", "bright": "NORMAL", "hold": "NORMAL", "band": "NORMAL",
         "drop10": "DROP", "drop20": "DROP", "drop30": "DROP", "dropedge": "DROP",
         "tipside": "TIP", "tipflip": "TIP", "open": "OPEN", "openquiet": "OPEN",
         "peek": "PEEK", "tilt": "TILT",
         # edge cases (Dec 8): harder versions of the four classes, to test where single thresholds break
         "dropsoft": "DROP", "drop5": "DROP", "dropwalk": "DROP", "toss": "DROP",
         "slam": "NORMAL", "shake": "NORMAL", "knock": "NORMAL",
         "tipslow": "TIP", "tipback": "TIP", "openhold": "OPEN", "opendim": "OPEN"}
# Eight classes for the learned model (train_fine.py). TOSS, ROUGH, TILT and PEEK are classes of their own here.
# opendim (lid off with the room lights out) is kept out of training: it is reported on its own as the dark-room test.
CLASS8 = {**{k: v for k, v in CLASS.items()}, "toss": "TOSS", "slam": "ROUGH", "shake": "ROUGH", "opendim": "DARK"}
CLASSES8 = ["NORMAL", "DROP", "TOSS", "ROUGH", "TIP", "TILT", "OPEN", "PEEK"]
EDGE = {"dropsoft", "drop5", "dropwalk", "toss", "slam", "shake", "knock", "tipslow", "tipback", "openhold", "opendim"}      # peek / tilt test the live-demo rules. train_tree.py only keeps NORMAL, DROP, TIP, OPEN


def load(path):
    d = pd.read_csv(path)
    d["t"] = (d["time_ms"] - d["time_ms"].iloc[0]) / 1000.0
    d["amag"] = np.sqrt(d.ax_g ** 2 + d.ay_g ** 2 + d.az_g ** 2)
    return d


def longest_run(mask):
    best = cur = 0
    for m in mask:
        cur = cur + 1 if m else 0
        best = max(best, cur)
    return best


def detect(d):
    """Return a list of (i0, i1) sample index pairs, inclusive, one per event."""
    a = d["amag"].to_numpy(); L = d["light"].to_numpy(dtype=float)
    V = d[["ax_g", "ay_g", "az_g"]].to_numpy()
    n = len(d); arm_n = int(ARM_S * FS)
    gv = np.median(V[:arm_n], axis=0); vs = gv.copy()   # rest gravity vector, smoothed current vector
    cos_thr = np.cos(np.radians(TILT_THR))
    # rest levels: slow running averages that only update while the box is quiet
    g0 = np.median(a[:arm_n]); l0 = np.median(L[:arm_n])
    active = np.zeros(n, bool); g0s = np.empty(n); l0s = np.empty(n)
    still = 0; armed = False
    fast_n, slow_n = int(SETTLE_S * FS), int(SETTLE_SLOW_S * FS)
    run = 0; lref = L[0]; vref = vs.copy(); moved = False      # settled-stretch length, its light and orientation
    for i in range(n):
        g0s[i], l0s[i] = g0, l0
        vs += 0.1 * (V[i] - vs)
        tilted = (vs @ gv) / (np.linalg.norm(vs) * np.linalg.norm(gv) + 1e-9) < cos_thr
        accq = abs(a[i] - g0) <= ACC_THR
        act = (not accq) or abs(L[i] - l0) > LIGHT_THR or tilted
        if not armed:
            still = still + 1 if not act else 0
            if still >= arm_n:
                armed = True
            g0 += 0.02 * (a[i] - g0); l0 += 0.02 * (L[i] - l0); gv += 0.02 * (V[i] - gv)
            continue
        if accq and abs(L[i] - lref) <= SETTLE_LIGHT and np.linalg.norm(vs - vref) < 0.03:
            run += 1
        else:
            run = 0; lref = L[i]; vref = vs.copy()
        if not act:
            moved = False
        elif abs(a[i] - g0) > MOVED_G or tilted:
            moved = True
        if act and accq and not tilted and run >= (fast_n if moved else slow_n):
            k0 = i - run + 1                                    # settled in a new light level: re-learn, end the event at k0
            l0 = float(np.median(L[k0:i + 1])); active[k0:i] = False; l0s[k0:i + 1] = l0
            act = False; moved = False
        active[i] = act
        if not act:
            g0 += 0.002 * (a[i] - g0); l0 += 0.002 * (L[i] - l0); gv += 0.002 * (V[i] - gv)
    events, i = [], 0
    merge_n, quiet_n = int(MERGE_S * FS), int(END_QUIET_S * FS)
    idx = np.flatnonzero(active)
    if len(idx) == 0:
        return [], g0s, l0s
    start = prev = idx[0]
    for k in idx[1:]:
        if k - prev > max(merge_n, quiet_n):
            events.append((start, prev)); start = k
        prev = k
    events.append((start, prev))
    events = [(s, e) for s, e in events if (e - s + 1) / FS >= MIN_EVENT_S]
    return events, g0s, l0s


def features(d, ev, g0s, l0s):
    rows = []
    pre_n = int(PRE_S * FS)
    for k, (s, e) in enumerate(ev):
        seg = d.iloc[s:e + 1]
        p0 = max(0, s - pre_n); before = d.iloc[p0:s] if s > p0 else d.iloc[s:s + 1]
        q1 = min(len(d), e + 1 + pre_n); after = d.iloc[e + 1:q1] if q1 > e + 1 else d.iloc[e:e + 1]
        gb = before[["ax_g", "ay_g", "az_g"]].mean().to_numpy(); ga = after[["ax_g", "ay_g", "az_g"]].mean().to_numpy()
        cosang = np.clip(gb @ ga / (np.linalg.norm(gb) * np.linalg.norm(ga) + 1e-9), -1, 1)
        g0, l0 = g0s[s], l0s[s]
        ff = longest_run((seg["amag"] < FREEFALL_G).to_numpy()) / FS
        win = d.iloc[s:q1][["ax_g", "ay_g", "az_g", "amag"]].rolling(30, min_periods=10)
        mean = win.mean(); sd = d.iloc[s:q1]["amag"].rolling(30, min_periods=10).std()
        vec = mean[["ax_g", "ay_g", "az_g"]].to_numpy(); nv = np.linalg.norm(vec, axis=1)
        static = (np.abs(nv - 1.0) < 0.15) & (sd.to_numpy() < 0.05)
        if static.any():
            c = (vec[static] @ gb) / (nv[static] * np.linalg.norm(gb) + 1e-9)
            ang = np.degrees(np.arccos(np.clip(c, -1, 1)))
            tilt_max = float(ang.max()); tilt_time = float((ang > TILT_TIME_DEG).sum()) / FS
        else:
            tilt_max = 0.0; tilt_time = 0.0
        quiet_mic = max(before["mic_pp"].mean(), 1.0)
        am = seg["amag"].to_numpy()
        up = np.flatnonzero((am[1:] > IMPACT_G) & (am[:-1] <= IMPACT_G)) + 1
        n_imp, last = 0, -10**9
        for j in up:
            if j - last >= int(0.15 * FS):
                n_imp += 1; last = j
        runs, cur = 0, 0
        for v in np.append(am < FREEFALL_G, False):
            if v: cur += 1
            else:
                if cur >= 3: runs += 1
                cur = 0
        strong = np.flatnonzero(np.abs(am - g0) > MOVED_G)
        settle = (len(am) - 1 - strong[-1]) / FS if len(strong) else 0.0
        pre_rms = float(np.sqrt(np.mean((before["amag"].to_numpy() - g0) ** 2))) if len(before) else 0.0
        # the push just before the longest free-fall moment and the hit just after it (0 when there is no free fall)
        below = np.append(am < FREEFALL_G, False); best_len = best_end = cur = 0
        for i, v in enumerate(below):
            if v: cur += 1
            else:
                if cur > best_len: best_len, best_end = cur, i
                cur = 0
        if best_len >= 3:
            a_all = d["amag"].to_numpy(); r0, r1 = s + best_end - best_len, s + best_end      # free fall is a_all[r0:r1]
            launch = float(a_all[max(0, r0 - int(0.4 * FS)):r0].max()) if r0 > 0 else 0.0
            impact = float(a_all[r1:min(len(a_all), r1 + int(0.3 * FS))].max()) if r1 < len(a_all) else 0.0
        else:
            launch = impact = 0.0
        rows.append(dict(event=k + 1, t_start=round(seg["t"].iloc[0], 2), t_end=round(seg["t"].iloc[-1], 2),
                         board_end_ms=int(seg["time_ms"].iloc[-1]),
                         freefall_s=round(ff, 3), drop_cm=round(0.5 * G * ff ** 2 * 100, 1),
                         peak_g=round(seg["amag"].max(), 3), tilt_deg=round(np.degrees(np.arccos(cosang)), 1), tilt_max_deg=round(tilt_max, 1),
                         motion_rms_g=round(np.sqrt(np.mean((seg["amag"] - g0) ** 2)), 4),
                         duration_s=round((e - s + 1) / FS, 2),
                         light_rise=round(max(seg["light"].max() - l0, 0.0), 1), light_fall=round(max(l0 - seg["light"].min(), 0.0), 1),
                         sound_ratio=round(seg["mic_pp"].max() / quiet_mic, 2),
                         n_impacts=n_imp, ff_runs=runs, pre_motion_g=round(pre_rms, 4), settle_s=round(settle, 2),
                         launch_g=round(launch, 3), impact_g=round(impact, 3), tilt_time_s=round(tilt_time, 2)))
    return pd.DataFrame(rows)


def attach_labels(f, events_path):
    f["label"] = ""; f["cls"] = ""
    if not events_path.exists() or f.empty:
        return f, []
    lab = pd.read_csv(events_path)
    notes, used = [], set()
    fixes_path = events_path.with_name(events_path.name.replace("_events.csv", "_fixes.csv"))
    if fixes_path.exists():
        for _, fx in pd.read_csv(fixes_path).iterrows():
            hit = lab["board_time_ms"] == fx["board_time_ms"]
            if hit.sum() != 1:
                notes.append(f"fix at {fx['board_time_ms']} ms matches {int(hit.sum())} lines, not applied"); continue
            notes.append(f"fix: '{lab.loc[hit, 'label'].iloc[0]}' at {fx['board_time_ms']} ms -> '{fx['label']}' ({fx['reason']})")
            lab.loc[hit, "label"] = fx["label"]
    prev_ms = -np.inf                     # time of the previous valid label line: a label only looks after it
    for _, r in lab.iterrows():
        text = str(r["label"]).strip(); word = text.split()[0].lower() if text else ""
        if word != "x" and word not in CLASS and not word.isdigit():   # typo: capture.py rejected it, the retyped line follows
            notes.append(f"label '{text}' at {r['board_time_ms']} ms is not a known label, ignored"); continue
        t_ms = r["board_time_ms"]
        cand = f[(f["board_end_ms"] <= t_ms) & (f["board_end_ms"] > prev_ms) & (~f.index.isin(used))]
        prev_ms = t_ms
        if cand.empty:
            notes.append(f"label '{text}' at {t_ms} ms has no detected event since the previous label, not used"); continue
        if len(cand) > 1:
            skipped = ", ".join(str(e) for e in f.loc[cand.index[:-1], "event"])
            notes.append(f"label '{text}' at {t_ms} ms: {len(cand)} events since the previous label, took the last; "
                         f"event(s) {skipped} left unlabelled (split event or movement without an 'x'?)")
        j = cand.index[-1]; used.add(j)
        if word == "x":
            f.loc[j, "label"] = "DISCARD"; continue
        f.loc[j, "label"] = word; f.loc[j, "cls"] = CLASS.get(word, "BLIND" if word.isdigit() else "?")
    return f, notes


def _blip(r):
    return r.duration_s < 1.0 and r.freefall_s < 0.05 and r.tilt_max_deg < 20 and r.light_rise < 25


def _possible(word, r):
    """What the event must contain for the label to be physically possible. Loose on purpose, and only where the
    physics leaves no doubt: a drop or a toss has a free fall, a held tilt or tip has a rotation, a lid event in a
    lit room has light. No test for carry, setdown, knock, slam, shake, tipback and opendim."""
    if word.startswith("drop"): return r.freefall_s >= 0.05
    if word == "toss": return r.freefall_s >= 0.10
    if word == "tilt": return r.tilt_max_deg >= 25
    if word in ("tipside", "tipflip", "tipslow"): return r.tilt_max_deg >= 60
    if word in ("open", "openquiet", "openhold", "peek"): return r.light_rise >= 25
    return True


LID_LABELS = {"open", "openquiet", "openhold", "opendim", "peek", "bright", "band"}
LID_MOVED = 100.0     # counts: light rise in an event whose label has nothing to do with the lid = the lid popped or shifted


def attach_labels_robust(f, events_path):
    """Label matching for sessions where the box is handled between events (--match robust, written Dec 8 for S3/S4).

    The first sessions used: the label takes the last event that ended before it was typed. With the payload in the
    box and no elastic band that rule breaks: a short bump after the real event takes the label, and a label typed
    while the detector still holds the event open finds nothing.

    Rule here, by time only. Each typed line (label or x) looks at the events that started before it was typed and
    that no earlier line has taken:
      1. It prefers events that had ended when it was typed (0.5 s of grace). If there is none, it takes the event
         that was still going on.
      2. x discards those events. An event still going on when x is typed stays for the next line, unless x had
         nothing else to discard.
      3. A label takes the last of those events that is not a bump (shorter than 1 s with no free fall, tilt or
         light). `knock` takes the last one, bump or not. The earlier events of the window are left unlabelled.
    Then one check, which can only move or remove a label, never invent one:
      4. If that event cannot be the label (see _possible), the label moves to the nearest earlier event of the
         window that can. If none can, the label is not used.
    A motion label on an event where the light rose by more than LID_MOVED counts is kept, and marked in the audit
    file: the lid lifted on the landing. The <test>_fixes.csv file is applied first, as in the first sessions.
    Every decision is written to <test>_labelmatch.csv."""
    f["label"] = ""; f["cls"] = ""
    if not events_path.exists() or f.empty:
        return f, []
    lab = pd.read_csv(events_path)
    start_ms = (f["board_end_ms"] - (f["t_end"] - f["t_start"]) * 1000.0).to_numpy(); end_ms = f["board_end_ms"].to_numpy()
    notes, audit = [], []
    fixes_path = events_path.with_name(events_path.name.replace("_events.csv", "_fixes.csv"))
    lab["raw"] = lab["label"].astype(str); lab["fix"] = ""
    if fixes_path.exists():                 # the hand-written fixes come first, and each one is carried into the audit file
        for _, fx in pd.read_csv(fixes_path).iterrows():
            hit = lab["board_time_ms"] == fx["board_time_ms"]
            if hit.sum() != 1:
                notes.append(f"fix at {fx['board_time_ms']} ms matches {int(hit.sum())} lines, not applied"); continue
            notes.append(f"fix: '{lab.loc[hit, 'label'].iloc[0]}' at {fx['board_time_ms']} ms -> '{fx['label']}' ({fx['reason']})")
            lab.loc[hit, "label"] = fx["label"]; lab.loc[hit, "fix"] = f"{fixes_path.name}: {fx['reason']}"
    taken = np.zeros(len(f), bool)
    for n, (_, r) in enumerate(lab.iterrows(), 1):
        text = str(r["label"]).strip(); word = text.split()[0].lower() if text else ""; T = r["board_time_ms"]
        if word != "x" and word not in CLASS:
            audit.append(dict(line=n, board_time_ms=T, typed=text, events="", decision="not a known label, ignored")); continue
        pool = np.flatnonzero(~taken & (start_ms < T))
        done = pool[end_ms[pool] <= T + 500]
        win = done if len(done) else pool
        ids = ",".join(str(int(f["event"].iloc[j])) for j in win)
        taken[win] = True                       # an event still going on stays in the pool when the line had finished events to take
        if word == "x":
            f.iloc[win, f.columns.get_loc("label")] = "DISCARD"
            audit.append(dict(line=n, board_time_ms=T, typed=text, events=ids, decision=f"x: {len(win)} event(s) discarded")); continue
        real = [j for j in win if word == "knock" or not _blip(f.iloc[j])]
        if not real:
            audit.append(dict(line=n, board_time_ms=T, typed=text, events=ids, decision="no event in its window, not used")); continue
        pick, moved = real[-1], ""
        if not _possible(word, f.iloc[pick]):
            ok = [j for j in real[:-1] if _possible(word, f.iloc[j])]
            if not ok:
                e = f.iloc[pick]
                audit.append(dict(line=n, board_time_ms=T, typed=text, events=ids, decision=f"no event of its window can be a {word} (event {int(e['event'])}: free fall {e['freefall_s']} s, "
                                  f"tilt {e['tilt_max_deg']} deg, light +{e['light_rise']}), not used")); continue
            moved = f" (moved from event {int(f['event'].iloc[pick])}, which cannot be a {word})"; pick = ok[-1]
        e = f.iloc[pick]
        lid = f" [lid lifted: light +{e['light_rise']:.0f} during a {word}]" if word not in LID_LABELS and e["light_rise"] > LID_MOVED else ""
        f.iloc[pick, f.columns.get_loc("label")] = word; f.iloc[pick, f.columns.get_loc("cls")] = CLASS.get(word, "?")
        audit.append(dict(line=n, board_time_ms=T, typed=text, events=ids, decision=f"event {int(e['event'])}{moved}{lid}"))
    a = pd.DataFrame(audit)
    a["typed_raw"] = lab["raw"].to_numpy()[a["line"].to_numpy() - 1]; a["fix"] = lab["fix"].to_numpy()[a["line"].to_numpy() - 1]
    a = a[["line", "board_time_ms", "typed_raw", "typed", "fix", "events", "decision"]]
    a.to_csv(events_path.with_name(events_path.name.replace("_events.csv", "_labelmatch.csv")), index=False)
    used = a["decision"].str.match(r"event \d+").sum()
    notes.append(f"robust matching: {len(lab)} typed lines, {int(used)} labels used, {int(a['decision'].str.contains('lid lifted').sum())} with the lid lifted, "
                 f"{int(a['decision'].str.contains('not used').sum())} not used, {int((a['typed'].str.split().str[0].str.lower() == 'x').sum())} x lines, {int(a['fix'].ne('').sum())} lines changed by the fixes file. See {events_path.stem.replace('_events', '')}_labelmatch.csv")
    return f, notes


def plot(d, ev, f, out):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 1, figsize=(13, 5.5), sharex=True)
    ax[0].plot(d.t, d.amag, lw=0.6, color="#1f5fa8"); ax[0].set_ylabel("|a| (g)")
    ax[1].plot(d.t, d.light, lw=0.8, color="#b7791f"); ax[1].set_ylabel("light (counts)"); ax[1].set_xlabel("time (s)")
    for (s, e), (_, r) in zip(ev, f.iterrows()):
        for k in ax:
            k.axvspan(d.t.iloc[s], d.t.iloc[e], color="#2e7d32", alpha=0.15)
        ax[0].text(d.t.iloc[s], ax[0].get_ylim()[1] * 0.95, f"{r['event']} {r['label']}", fontsize=7, va="top")
    ax[0].set_title(f"{out.stem}: detected events shaded, label shown after the event number")
    fig.tight_layout(); fig.savefig(out, dpi=110)


def main():
    ap = argparse.ArgumentParser(description="Detect events and extract features from capture.py recordings")
    ap.add_argument("files", nargs="+"); ap.add_argument("--plot", action="store_true")
    ap.add_argument("--match", choices=["last", "robust"], default="last", help="how typed labels find their event: 'last' as in sessions 1 and 2, "
                    "'robust' for sessions with handling between events (see attach_labels_robust)")
    ap.add_argument("--join", metavar="NAME", help="also write NAME_features.csv with the rows of all files (one session in parts)")
    a = ap.parse_args()
    parts = []
    for p in a.files:
        path = Path(p)
        if path.name.endswith(("_events.csv", "_features.csv")) or path.name == "trial_log.csv":
            continue
        d = load(path)
        ev, g0s, l0s = detect(d)
        f = features(d, ev, g0s, l0s)
        f, notes = (attach_labels_robust if a.match == "robust" else attach_labels)(f, path.with_name(path.stem + "_events.csv"))
        out = path.with_name(path.stem + "_features.csv"); f.to_csv(out, index=False)
        parts.append(f.assign(part=path.stem))
        print(f"\n{path.name}: {len(d)} rows, {d.t.iloc[-1]:.1f} s, {len(f)} events -> {out.name}")
        if not f.empty:
            cols = ["event", "t_start", "t_end", "label", "freefall_s", "drop_cm", "peak_g", "tilt_deg", "tilt_max_deg", "motion_rms_g", "duration_s", "light_rise", "light_fall"]
            print(f[cols].to_string(index=False))
            labelled = f[f.label.ne("") & f.label.ne("DISCARD")]
            print(f"labelled {len(labelled)}, unlabelled {int((f.label == '').sum())}, discarded {int((f.label == 'DISCARD').sum())}")
            if len(labelled):
                print("per class:", labelled.cls.value_counts().to_dict())
        for n in notes:
            print("  NOTE:", n)
        if a.plot:
            png = path.with_name(path.stem + "_events.png"); plot(d, ev, f, png); print("  figure:", png.name)
    if a.join and parts:
        j = pd.concat(parts, ignore_index=True)
        j = j[["part"] + [c for c in j.columns if c != "part"]]
        out = Path(a.files[0]).with_name(a.join + "_features.csv"); j.to_csv(out, index=False)
        lab = j[j.label.ne("") & j.label.ne("DISCARD")]
        print(f"\njoined {len(parts)} parts -> {out.name}: {len(j)} events, labelled {len(lab)}")
        if len(lab):
            print("per class:", lab.cls.value_counts().to_dict())


if __name__ == "__main__":
    main()
