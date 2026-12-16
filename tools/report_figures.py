#!/usr/bin/env python3
"""
MIE1050 project - figures and the alert-latency table for the final report (Group 9)

Reads data/ and data/results/, writes PNG files to docs/report/ and data/results/monday/latency.csv.
Run tools/analyze_monday.py first (it writes the tables this script reads).

  python tools/report_figures.py                 # everything
  python tools/report_figures.py signals tests   # only these

Figures: hardware, pipeline, signals, calibration, accuracy, tests, improvements. Table: latency.
"""
import re, sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

sys.path.insert(0, str(Path(__file__).parent))
import features as F
import analyze_monday as A

DATA, RES, OUT = Path("data"), Path("data/results/monday"), Path("docs/report")
BLUE, BROWN, RED, GREY, GREEN = "#1F5FBF", "#A9772F", "#C4281C", "#8A8780", "#2E7D32"
W = 6.5        # inches, the text width of the report page
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 8.5,
                     "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False, "legend.fontsize": 7,
                     "savefig.dpi": 220, "figure.dpi": 110, "font.family": "DejaVu Sans"})
CLASSES = ["NORMAL", "DROP", "TOSS", "ROUGH", "TIP", "TILT", "OPEN", "PEEK"]


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, bbox_inches="tight", pad_inches=0.04, facecolor="white"); plt.close(fig)
    print("wrote", OUT / name)


# ---------------------------------------------------------------- hardware
def fig_hardware():
    from PIL import Image
    im = Image.open("cad/payload/payload_in_box.png").convert("RGB").crop((330, 170, 1900, 1190))
    fig, ax = plt.subplots(figsize=(W, W * im.size[1] / im.size[0]))
    ax.imshow(im); ax.axis("off")
    notes = [((470, 300), (120, 60), "Board tray\n(course ESP32-S3 board, sensors face up)"),
             ((800, 400), (700, 150), "Ultrasonic sensor pocket,\nlooks along the payload bay"),
             ((1250, 640), (1180, 900), "Payload bay, 110 x 86.6 x 38 mm,\nwith the demo payload"),
             ((110, 480), (30, 760), "USB cable slot,\nclosed by a tongue on the lid"),
             ((1000, 235), (1020, 60), "Lid seat: flush lid with a 6 mm lip\n(lid and clips not shown)")]
    for (x, y), (tx, ty), s in notes:
        ax.annotate(s, xy=(x, y), xytext=(tx, ty), fontsize=7.5, color="#222", va="center",
                    arrowprops=dict(arrowstyle="-", color="#222", lw=0.8), bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#999", lw=0.6))
    save(fig, "fig_hardware.png")


# ---------------------------------------------------------------- pipeline
def fig_pipeline():
    fig, ax = plt.subplots(figsize=(W, 3.0)); ax.set_xlim(0, 100); ax.set_ylim(0, 46); ax.axis("off")

    def box(x, y, w, h, title, body, fc):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=1.0", fc=fc, ec="#555", lw=0.8))
        ax.text(x + w / 2, y + h - 1.8, title, ha="center", va="top", fontsize=7.2, fontweight="bold")
        ax.text(x + w / 2, y + h - 5.6, body, ha="center", va="top", fontsize=6.0, linespacing=1.35)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", color="#333", lw=1.0, shrinkA=0, shrinkB=0))

    ax.add_patch(FancyBboxPatch((36.2, 0.4), 63.4, 44.2, boxstyle="round,pad=0.2,rounding_size=1.0", fc="none", ec="#999", lw=0.8, ls="--"))
    ax.text(37.4, 43.6, "Laptop (Python), over USB", fontsize=6.4, color="#555", style="italic", va="top")
    box(0, 23, 14.5, 17.5, "Fast sensors", "Accelerometer,\n3 axes, 100 Hz\nLight sensor,\n10 Hz", "#DCE8F8")
    box(0, 2, 14.5, 17.5, "Slow sensors", "Ultrasonic range,\n5 Hz\nBME680 (T, RH,\ngas), 1 Hz", "#F3E9D8")
    box(18.5, 2, 13.5, 38.5, "Firmware", "ESP32-S3\n\nFixed 100 Hz\ntimer loop\n\nOne row per\nsample. Slow\nsensors on\ntheir own line", "#EEEEEE")
    box(38.5, 23, 17.5, 17.5, "Event detector", "Rest levels learned\nwhile still. Active on\nmotion, tilt or light.\nSettling re-learns\nthe light level", "#DCE8F8")
    box(59.5, 23, 15.5, 17.5, "15 features", "Free fall, peak g,\ntilt, tilt time,\nlight rise, impacts,\nlaunch g, ...", "#DCE8F8")
    box(78.5, 23, 19.5, 17.5, "Decision", "Early alerts from\nthresholds on the event\nso far. 300 extra trees\nname the finished\nevent (8 classes)", "#DCE8F8")
    box(38.5, 2, 36.5, 17.5, "Live states from the slow sensors", "Contents: SECURE, SHIFTED, EMPTY\nEnvironment: OK, HOT, COLD, HUMID, AIR", "#F3E9D8")
    box(78.5, 2, 19.5, 17.5, "Output", "Live page: states,\nalerts with reasons,\nevent report,\nACCEPT or INSPECT", "#E3F1E3")
    arrow(14.9, 31.7, 18.1, 31.7); arrow(14.9, 10.7, 18.1, 10.7)
    arrow(32.4, 31.7, 38.1, 31.7); arrow(32.4, 10.7, 38.1, 10.7)
    arrow(56.4, 31.7, 59.1, 31.7); arrow(75.4, 31.7, 78.1, 31.7); arrow(75.4, 10.7, 78.1, 10.7); arrow(88.2, 22.6, 88.2, 20.0)
    save(fig, "fig_pipeline.png")


# ---------------------------------------------------------------- signals: one round of the repeated demo
def fig_signals():
    A.MODEL, A.KIND = A.model()
    d = A.raw(DATA, "REP_demo"); f = A.events(DATA, "REP_demo"); lab = A.labels(DATA, "REP_demo")
    car = lab[lab.word == "carry"].board_time_ms.values
    tips = lab[lab.word == "tipside"].board_time_ms.values
    best = None
    for k in range(1, len(car)):                           # a round with exactly its seven events and nothing else (round 1 has the mislabelled tip)
        nxt = tips[tips > car[k]]
        if not len(nxt):
            continue
        allt = pd.read_csv(DATA / "REP_demo_events.csv").board_time_ms.values
        lo = allt[allt < car[k]].max() if (allt < car[k]).any() else 0          # the line typed before this carry
        g = f[(f.board_end_ms > lo) & (f.board_end_ms <= nxt[0] + 8000)]     # the tip event can close a few seconds after its label is typed
        if (g.label != "DISCARD").all() and sorted(g.label[g.label != ""]) == sorted(["carry", "tilt", "slam", "peek", "open", "drop20", "tipside"]):
            best = g[g.label != ""]; break                 # a round with its seven steps and no discarded event
    if best is None:
        raise SystemExit("no clean round found")
    ev = best; print("  round used starts at label time", int(car[k]), "labels", ev.label.tolist(), "model", ev.model.tolist(), "rules", ev.rules.tolist())
    dur_ms = (ev.duration_s * 1000).to_numpy()
    t0 = (ev.board_end_ms.to_numpy() - dur_ms).min() - 5000; t1 = ev.board_end_ms.max() + 5000
    w = d[(d.time_ms >= t0) & (d.time_ms <= t1)].copy(); w["s"] = (w.time_ms - t0) / 1000
    V = w[["ax_g", "ay_g", "az_g"]].to_numpy(); g0 = np.median(V[:150], axis=0)
    vs = np.empty_like(V); cur = g0.copy()
    for i, v in enumerate(V):
        cur = cur + 0.1 * (v - cur); vs[i] = cur
    tilt = np.degrees(np.arccos(np.clip((vs @ g0) / (np.linalg.norm(vs, axis=1) * np.linalg.norm(g0)), -1, 1)))
    fig, ax = plt.subplots(3, 1, figsize=(W, 3.5), sharex=True, gridspec_kw=dict(hspace=0.12))
    ax[0].plot(w.s, w.amag, color=BLUE, lw=0.5); ax[0].set_ylabel("|a| (g)"); ax[0].axhline(0.35, color=GREY, ls=":", lw=0.7)
    ax[0].text(w.s.max(), 0.42, "free-fall line 0.35 g", fontsize=6, color=GREY, ha="right", va="bottom")
    ax[1].plot(w.s, tilt, color=BROWN, lw=0.8); ax[1].set_ylabel("tilt (deg)"); ax[1].axhline(60, color=GREY, ls=":", lw=0.7)
    ax[1].text(w.s.min(), 63, "TIP line 60 deg", fontsize=6, color=GREY, ha="left", va="bottom")
    ax[2].plot(w.s, w.light, color=RED, lw=0.8); ax[2].set_ylabel("light (counts)"); ax[2].set_xlabel("time (s)")
    ax[2].axhline(300, color=GREY, ls=":", lw=0.7); ax[2].text(w.s.min(), 330, "fixed OPEN line 300", fontsize=6, color=GREY, ha="left", va="bottom")
    ax[0].set_ylim(0, max(4.5, min(w.amag.max() * 1.05, 9)))
    top = ax[0].get_ylim()[1]
    for r in ev.itertuples():
        s1 = (r.board_end_ms - t0) / 1000; s0 = s1 - r.duration_s
        for a in ax:
            a.axvspan(s0, s1, color="#000", alpha=0.07, lw=0)
        mid = (s0 + s1) / 2
        ax[0].text(mid, top * 1.26, r.label, ha="center", va="bottom", fontsize=6.3)
        ax[0].text(mid, top * 1.14, r.rules, ha="center", va="bottom", fontsize=6, color=GREEN if r.rules == A_truth(r.label) else RED)
        ax[0].text(mid, top * 1.02, r.model, ha="center", va="bottom", fontsize=6, color=GREEN if r.model == A_truth(r.label) else RED)
    for y, txt in ((1.26, "step done"), (1.14, "hand rules"), (1.02, "extra trees")):
        ax[0].text(-0.075, y, txt, transform=ax[0].transAxes, ha="right", va="bottom", fontsize=6, color="#444")
    save(fig, "fig_signals.png")


def A_truth(label):
    return {"carry": "NORMAL", "tilt": "TILT", "slam": "ROUGH", "peek": "PEEK", "open": "OPEN", "drop20": "DROP", "tipside": "TIP"}.get(label, "")


# ---------------------------------------------------------------- calibration, six panels
def fig_calibration():
    fig, ax = plt.subplots(2, 3, figsize=(W, 4.1), gridspec_kw=dict(hspace=0.55, wspace=0.5))
    # (a) accelerometer: magnitude at rest on each face, before and after the offset and scale correction
    cal = pd.read_csv(RES / "faces_calibration.csv").set_index("axis"); fw = pd.read_csv(RES / "faces_windows.csv")
    corr = np.sqrt(sum(((fw[f"a{k}_g"] - cal.offset_mg[k] / 1000) / cal.scale[k]) ** 2 for k in "xyz"))
    x = np.arange(len(fw)); a = ax[0, 0]
    a.plot(x, fw.mag_g, "o", color=GREY, ms=4, label="raw"); a.plot(x, corr, "o", color=BLUE, ms=4, label="corrected")
    a.axhline(1, color="k", ls="--", lw=0.7); a.set_xticks(x); a.set_xticklabels([f"{'+' if s > 0 else '-'}{k}" for k, s in zip(fw.axis, fw.sign)])
    a.set_ylabel("|a| at rest (g)"); a.set_xlabel("face down (gravity axis)"); a.set_ylim(0.955, 1.05); a.legend(loc="lower left", ncol=2, columnspacing=0.8, handletextpad=0.2)
    a.set_title("(a) Accelerometer")
    acc_after = (corr.min(), corr.max())
    # (b) ultrasonic
    u = pd.read_csv(RES / "ultra.csv"); a = ax[0, 1]
    a.errorbar(u.tape_mm, u.mean_mm, yerr=u.sd_mm, fmt="o", color=BLUE, ms=4, capsize=2, label="reading (mean, SD)")
    a.plot([25, 115], [25, 115], "k--", lw=0.7, label="ideal"); a.set_xlabel("tape distance (mm)"); a.set_ylabel("ultrasonic (mm)"); a.legend(loc="upper left")
    a.set_title("(b) Ultrasonic")
    # (c) light
    l = pd.read_csv(RES / "light.csv"); o = l[(l.condition == "open") & (l.lux > 0)]; cl = pd.read_csv(RES / "light_closed.csv"); a = ax[0, 2]
    a.semilogx(o.lux, o.counts, "o", color=RED, ms=4, label="lid off")
    a.axhline(cl["max"].max(), color=GREY, ls="--", lw=0.8, label=f"lid on (max {cl['max'].max()})")
    a.set_xlabel("phone meter (lux)"); a.set_ylabel("light sensor (counts)"); a.legend(loc="lower right", bbox_to_anchor=(1.02, 0.08)); a.set_title("(c) Light")
    # (d), (e) BME680
    e = pd.read_csv(RES / "env.csv"); k, b = np.polyfit(e.ref_T, e.bme_T, 1); a = ax[1, 0]
    a.plot(e.ref_T, e.bme_T, "o", color=BLUE, ms=4); lo, hi = 4, 27
    a.plot([lo, hi], [lo, hi], "k--", lw=0.7); a.plot([lo, hi], [k * lo + b, k * hi + b], color=BLUE, lw=0.9)
    a.text(4.5, 29, f"fit: {k:.3f} x {b:+.2f}", color=BLUE, fontsize=7); a.text(19, 13.5, "ideal", fontsize=7)
    a.set_xlabel("reference (C)"); a.set_ylabel("BME680 (C)"); a.set_title("(d) Temperature")
    a = ax[1, 1]
    a.plot(e.ref_RH, e.bme_RH, "o", color=BROWN, ms=4, label="reference as read")
    a.plot(e.RH_ref_at_bme_T, e.bme_RH, "s", mfc="none", color=BROWN, ms=4, label="reference warmed\nto the BME680 T")
    a.plot([18, 65], [18, 65], "k--", lw=0.7); a.set_xlabel("reference (% RH)"); a.set_ylabel("BME680 (% RH)"); a.set_ylim(15, 78); a.legend(loc="upper left", handletextpad=0.2, fontsize=6.3); a.set_title("(e) Humidity")
    # (f) warm-up with the lid closed
    s = A.env(DATA, "REL_still"); s = s[s.env_seq > 0]; a = ax[1, 2]
    a.plot((s.time_ms - s.time_ms.iloc[0]) / 60000, s.temp_C, color=BLUE, lw=1)
    a.set_xlabel("lid closed (min)"); a.set_ylabel("BME680 (C)"); a.set_title("(f) Closed-box warm-up")
    save(fig, "fig_calibration.png")
    print(f"  accelerometer |a| at rest after correction: {acc_after[0]:.3f} to {acc_after[1]:.3f} g")


# ---------------------------------------------------------------- accuracy
def fig_accuracy():
    import json
    p = pd.read_csv("data/results/fine/fine_predictions.csv"); j = json.load(open("data/results/fine/fine_summary.json"))
    steps = pd.read_csv(RES / "repdemo_steps.csv")
    fig = plt.figure(figsize=(W, 2.75)); gs = fig.add_gridspec(1, 3, width_ratios=[1.15, 1, 1], wspace=0.45)
    a = fig.add_subplot(gs[0])
    groups = [("New\noperator\n(n = 73)", j["held_out"]["rules"], j["held_out"]["extra"]),
              ("Leave one\nsession out\n(n = 284)", j["tests"]["session"]["rules"]["ALL"], j["tests"]["session"]["extra"]["ALL"]),
              (f"Repeated\ndemo\n(n = {int(steps.n.sum())})", 100 * steps.rules_ok.sum() / steps.n.sum(), 100 * steps.model_ok.sum() / steps.n.sum())]
    x = np.arange(len(groups))
    b1 = a.bar(x - 0.19, [g[1] for g in groups], 0.36, color=GREY, label="hand rules"); b2 = a.bar(x + 0.19, [g[2] for g in groups], 0.36, color=RED, label="extra trees")
    for bars in (b1, b2):
        for r in bars:
            a.text(r.get_x() + r.get_width() / 2, r.get_height() + 1, f"{r.get_height():.0f}", ha="center", fontsize=6.5)
    a.set_xticks(x); a.set_xticklabels([g[0] for g in groups], fontsize=6.3); a.set_ylim(0, 118); a.set_ylabel("correct class (%)"); a.set_yticks([0, 25, 50, 75, 100])
    a.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.02)); a.set_title("(a) Eight classes", pad=10)
    dh = p[p.operator == "dhruv"]
    for k, (col, name) in enumerate((("operator_rules", "(b) Hand rules"), ("operator_extra", "(c) Extra trees"))):
        a = fig.add_subplot(gs[k + 1])
        M = pd.crosstab(dh.cls8, dh[col]).reindex(index=CLASSES, columns=CLASSES, fill_value=0).to_numpy()
        a.imshow(M, cmap="Blues", vmin=0, vmax=M.max() * 1.25)
        for i in range(8):
            for q in range(8):
                if M[i, q]:
                    a.text(q, i, M[i, q], ha="center", va="center", fontsize=6, color="white" if M[i, q] > 0.6 * M.max() else "#123")
        a.set_xticks(range(8)); a.set_yticks(range(8)); a.set_xticklabels(CLASSES, rotation=90, fontsize=5.6); a.set_yticklabels(CLASSES if k == 0 else [], fontsize=5.6)
        a.set_xlabel("predicted", fontsize=6.5); a.set_title(name, fontsize=7.6)
        if k == 0: a.set_ylabel("true", fontsize=6.5)
        for sp in a.spines.values(): sp.set_visible(True); sp.set_linewidth(0.5)
        a.tick_params(length=0)
    save(fig, "fig_accuracy.png")


# ---------------------------------------------------------------- repeated demo and environment stimuli
def fig_tests():
    steps = pd.read_csv(RES / "repdemo_steps.csv")
    fig, ax = plt.subplots(1, 2, figsize=(W, 2.35), gridspec_kw=dict(width_ratios=[1, 1.25], wspace=0.32))
    a = ax[0]; x = np.arange(len(steps))
    a.bar(x - 0.19, steps.rules_ok, 0.36, color=GREY, label="hand rules"); a.bar(x + 0.19, steps.model_ok, 0.36, color=RED, label="extra trees")
    a.plot(x, steps.n, "_", color="k", ms=16, mew=1, label="times done")
    a.set_xticks(x); a.set_xticklabels(steps.step, rotation=30, ha="right"); a.set_ylabel("named correctly"); a.set_ylim(0, 8.2); a.set_yticks(range(0, 7)); a.legend(loc="upper center", ncol=3, columnspacing=0.8, handlelength=1.2)
    a.set_title("(a) Demo sequence repeated 6 times", pad=10)
    e, lab = A.env(DATA, "SENS_env"), A.labels(DATA, "SENS_env"); e = e[e.env_seq > 0]; lab = lab[lab.word == "hold"]
    t0 = lab.board_time_ms.min() - 75000; e = e[e.time_ms >= t0]; s = (e.time_ms - t0) / 1000
    a = ax[1]; a2 = a.twinx(); a2.spines["right"].set_visible(True)
    a.plot(s, e.rh_pct, color=BLUE, lw=1); a2.plot(s, e.gas_ohm / 1000, color=BROWN, lw=1)
    a.set_ylabel("humidity (% RH)", color=BLUE); a2.set_ylabel("gas resistance (kOhm)", color=BROWN); a.set_xlabel("time (s)")
    top = a.get_ylim()[1]
    for r in lab.itertuples():
        x1 = (r.board_time_ms - t0) / 1000
        a.axvline(x1, color="#444", ls=":", lw=0.8); a.text(x1 + (-3 if r.note == "hand" else 3 if r.note == "breath" else 0), top, r.note, ha="right" if r.note == "hand" else "left" if r.note == "breath" else "center", va="bottom", fontsize=6.5)
    a.set_title("(b) Environment stimuli, lid off", pad=10)
    save(fig, "fig_tests.png")


# ---------------------------------------------------------------- improvements: room light line, lid clips
def ba_events():
    A.MODEL, A.KIND = A.model()
    rows = []
    for name, room in (("BA_light_room1", "Lounge (bright)"), ("BA_light_room2", "Bedroom (one lamp)")):
        f = A.events(DATA, name); lab = A.labels(DATA, name); d = A.raw(DATA, name)
        L = f[f.label.isin(["peek", "open"])].copy(); L["side"] = L.note.str.extract(r"(toward|away)", expand=False).fillna("")
        sp = DATA / f"{name}_sides.csv"
        if sp.exists():
            sd = pd.read_csv(sp).set_index("board_end_ms").side; L.loc[L.board_end_ms.isin(sd.index), "side"] = L.board_end_ms.map(sd)
        cal = L[L.note.str.startswith("cal")]
        line = float(np.sqrt(cal[cal.label == "peek"].light_rise.iloc[0] * cal[cal.label == "open"].light_rise.iloc[0]))
        for r in L.itertuples():
            rows.append(dict(room=room, action=r.label, side=r.side, cal=r.note.startswith("cal"), rise=r.light_rise, detected=True, line=line))
        prev = 0                                                    # peeks with no event: rise read from the raw light
        ends = set(np.round(L.board_end_ms))
        used = pd.read_csv(DATA / f"{name}_labelmatch.csv") if (DATA / f"{name}_labelmatch.csv").exists() else None
        for r in lab.itertuples():
            if r.word == "peek" and used is not None and "not used" in str(used[used.board_time_ms == r.board_time_ms].decision.iloc[0]):
                seg = d[(d.time_ms > prev) & (d.time_ms <= r.board_time_ms)]
                rows.append(dict(room=room, action="peek", side="away" if "away" in r.note else "toward", cal=False,
                                 rise=max(seg.light.max() - seg.light.quantile(0.1), 1), detected=False, line=line))
            prev = r.board_time_ms
    return pd.DataFrame(rows)


def fig_improvements():
    t = ba_events(); t = t[~t.cal]
    fig, ax = plt.subplots(1, 2, figsize=(W, 2.5), gridspec_kw=dict(width_ratios=[1.55, 1], wspace=0.3))
    a = ax[0]; cats = []; rng = np.random.default_rng(0)
    for room in t.room.unique():
        for act, side in (("peek", "away"), ("peek", "toward"), ("open", "")):
            cats.append((room, act, side))
    for i, (room, act, side) in enumerate(cats):
        g = t[(t.room == room) & (t.action == act) & ((t.side == side) | (act == "open"))]
        xj = i + rng.uniform(-0.13, 0.13, len(g)); col = RED if act == "open" else BLUE
        a.scatter(xj[g.detected.values], g.rise[g.detected], s=16, color=col, zorder=3)
        a.scatter(xj[~g.detected.values], g.rise[~g.detected], s=16, facecolors="none", edgecolors=col, zorder=3)
    for k, room in enumerate(t.room.unique()):
        line = t[t.room == room].line.iloc[0]
        a.plot([3 * k - 0.4, 3 * k + 2.4], [line, line], color=GREEN, lw=1.2); a.text(3 * k - 0.4, line * 1.1, f"room line {line:.0f}", color=GREEN, fontsize=6.3, ha="left", va="bottom")
        a.text(3 * k + 1, 6000, room, ha="center", fontsize=7, fontweight="bold")
    a.axhline(300, color="k", ls="--", lw=0.8); a.text(2.42, 318, "fixed line 300", fontsize=6.3, va="bottom", ha="right")
    a.axhline(25, color=GREY, ls=":", lw=0.8); a.text(2.42, 26.5, "detection line 25", fontsize=6.3, color=GREY, va="bottom", ha="right")
    a.axvline(2.5, color="#ccc", lw=0.6)
    a.set_yscale("log"); a.set_ylim(1.5, 9000); a.set_xlim(-0.5, 5.5); a.set_xticks(range(6))
    a.set_xticklabels([f"{act}\n{side}".strip() for _, act, side in cats], fontsize=6.8); a.set_ylabel("light rise (counts)")
    a.set_title("(a) Peek and open in two rooms", pad=4)
    a = ax[1]; A.MODEL, A.KIND = A.model()
    for i, name in enumerate(("BA_latch_off", "BA_latch_on")):
        f = A.events(DATA, name); D = f[f.freefall_s >= 0.1]
        a.scatter(i + rng.uniform(-0.12, 0.12, len(D)), D.light_rise, s=16, color=[RED, BLUE][i], zorder=3)
    a.axhline(25, color=GREY, ls=":", lw=0.8); a.axhline(300, color="k", ls="--", lw=0.8)
    a.set_yscale("symlog", linthresh=3); a.set_ylim(-0.5, 2000); a.set_yticks([0, 1, 10, 100, 1000]); a.set_yticklabels(["0", "1", "10", "100", "1000"])
    a.set_xlim(-0.6, 1.6); a.set_xticks([0, 1]); a.set_xticklabels(["clips off\n(11 drops)", "clips on\n(11 drops)"]); a.set_ylabel("light rise at the landing (counts)")
    a.text(1.55, 330, "OPEN line 300", fontsize=6.3, ha="right", va="bottom"); a.text(1.55, 27.5, "detection line 25", fontsize=6.3, color=GREY, ha="right", va="bottom")
    a.set_title("(b) Lid clips, 20 cm drops", pad=4)
    save(fig, "fig_improvements.png")


# ---------------------------------------------------------------- alert latency
def latency():
    """When would the live page raise the alert? The page tests the features of the event so far 4 times per second.
    Here the same features are computed on a growing part of each labelled event (0.05 s steps) to find the moment the
    threshold is crossed, and that moment is rounded up to the page's next 0.25 s check."""
    rows = []
    for name in ("REP_1", "REP_demo", "BA_latch_off", "BA_latch_on"):
        d = F.load(DATA / f"{name}.csv"); ev, g0s, l0s = F.detect(d); f = F.features(d, ev, g0s, l0s)
        f, _ = F.attach_labels_robust(f, DATA / f"{name}_events.csv")
        for (i0, i1), (_, r) in zip(ev, f.iterrows()):
            want = {"drop20": "DROP", "tipside": "TIP", "open": "OPEN"}.get(r.label)
            if not want:
                continue
            hit = None
            for k in range(i0 + 5, i1 + 1, 5):
                ff = F.features(d, [(i0, k)], g0s, l0s).iloc[0]
                if (ff.freefall_s > 0.10) if want == "DROP" else (ff.tilt_max_deg > 60) if want == "TIP" else (ff.light_rise > 300):
                    hit = k; break
            rows.append(dict(recording=name, alert=want, crossed_s=np.nan if hit is None else (hit - i0) / 100,
                             label_s=(i1 - i0) / 100 + F.MERGE_S))
    t = pd.DataFrame(rows); t["alert_s"] = np.ceil(t.crossed_s / 0.25) * 0.25; t["earlier_s"] = t.label_s - t.alert_s
    g = t.groupby("alert").agg(events=("alert_s", "size"), missed=("crossed_s", lambda s: int(s.isna().sum())), alert_median_s=("alert_s", "median"),
                               alert_p90_s=("alert_s", lambda s: s.quantile(0.9)), label_median_s=("label_s", "median"), earlier_median_s=("earlier_s", "median")).round(2).reset_index()
    g.to_csv(RES / "latency.csv", index=False); print(g.to_string(index=False))


PARTS = dict(hardware=fig_hardware, pipeline=fig_pipeline, signals=fig_signals, calibration=fig_calibration, accuracy=fig_accuracy,
             tests=fig_tests, improvements=fig_improvements, latency=latency)

if __name__ == "__main__":
    for p in (sys.argv[1:] or list(PARTS)):
        print(f"--- {p}"); PARTS[p]()
