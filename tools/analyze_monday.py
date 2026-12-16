#!/usr/bin/env python3
"""
MIE1050 project - calibration and test analysis for the Monday Dec 14 session (Group 9)

  python tools/analyze_monday.py                     # reads data/, writes data/results/monday/
  python tools/analyze_monday.py --data data --out data/results/monday

The recordings and labels are listed in docs/MONDAY_SESSION.md. Every part is optional: a recording
that is missing is reported and skipped, so this can be run while the session is still going.

Writes, per part, a CSV table and (where useful) one PNG figure, plus summary.md with every number
the report quotes. Figures use Liberation Sans (Arial metrics) to match the report.

Parts
  timing     all recordings: sample period, rate, late rows (dt > 15 ms)
  faces      CAL_faces: six-face gravity calibration, offset and scale per axis, rest noise
  ultra      CAL_ultra: ultrasonic against the tape (mm), fitted line, spread
  light      CAL_light: light counts against the phone light meter (lux), closed-box level
  env        'hold ref T RH' lines in any recording: BME680 against the reference
  rep        REP_1 and REP_demo: spread of the key features, pass rate per demo step
  sens       SENS_1, SENS_surface, SENS_env: alerts per outside stimulus, drop reading per surface
  rel        REL_still, REL_walk, REL_usb*: alerts per hour, walk, start-up after a replug
  ba         BA_light_room*, BA_latch_*: before and after for the two improvements

Alerts are counted with the hand rules (train_fine.rules) and the saved eight-class model
(data/results/fine/fine_model.joblib). An alert is any event a classifier does not call NORMAL.
"""
import argparse, re, sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F
from train_fine import rules, FEATS

G = 9.81
WIN_MS = (8000, 1000)          # a 'hold' window: from 8 s to 1 s before the label was typed
for fam in ("Liberation Sans", "Arial"):
    if any(fam in f.name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = fam; break
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})


# ---------------------------------------------------------------- helpers
def labels(data, name):
    p = data / f"{name}_events.csv"
    if not p.exists():
        return pd.DataFrame(columns=["board_time_ms", "word", "note"])
    e = pd.read_csv(p)
    e["text"] = e["label"].astype(str).str.strip()
    e["word"] = e["text"].str.split().str[0].str.lower()
    e["note"] = e["text"].str.split(n=1).str[1].fillna("").str.strip()
    return e


def raw(data, name):
    p = data / f"{name}.csv"
    return F.load(p) if p.exists() else None


def env(data, name):
    p = data / f"{name}_env.csv"
    return pd.read_csv(p) if p.exists() else None


def window(df, t_ms, col="time_ms", w=WIN_MS):
    return df[(df[col] >= t_ms - w[0]) & (df[col] <= t_ms - w[1])]


def model():
    """The saved eight-class model, or None (alerts are then counted with the rules only)."""
    try:
        import joblib
        m = joblib.load(Path("data/results/fine/fine_model.joblib"))
        return m["model"], m["kind"]
    except Exception as ex:                       # wrong sklearn version, missing file: say so and carry on
        print(f"  (saved model not loaded: {ex}. Alerts use the hand rules only.)")
        return None, None


MODEL, KIND = None, None


def events(data, name):
    """features.py on one recording: one row per detected event, labelled, with the rules and model calls."""
    d = raw(data, name)
    if d is None:
        return None
    ev, g0s, l0s = F.detect(d)
    f = F.features(d, ev, g0s, l0s)
    if f.empty:
        return f
    f, _ = F.attach_labels_robust(f, data / f"{name}_events.csv")
    lab = labels(data, name)
    # keep the note of the label each event took (the word is in f.label)
    f["note"] = ""
    for i, r in f.iterrows():
        if r["label"] in ("", "DISCARD"):
            continue
        after = lab[lab.board_time_ms >= r["board_end_ms"]]
        if len(after):
            f.loc[i, "note"] = after.iloc[0]["note"]
    f["rules"] = rules(f)
    f["model"] = MODEL.predict(f[FEATS].values) if MODEL is not None else ""
    return f


def save(fig, out, name):
    fig.tight_layout(); fig.savefig(out / name); plt.close(fig)


def fmt(x, n=3):
    return "" if pd.isna(x) else f"{x:.{n}g}" if abs(x) < 1000 else f"{x:,.0f}"


# ---------------------------------------------------------------- parts
def part_timing(data, out, S):
    rows = []
    for p in sorted(data.glob("*.csv")):
        n = p.stem
        if not re.match(r"(CAL|REP|SENS|BA|REL)_", n) or "dt_us" not in pd.read_csv(p, nrows=0).columns:      # raw recordings only (CAL_env and SENS_env are recordings too)
            continue
        d = pd.read_csv(p, usecols=["time_ms", "dt_us"])
        dt = d.dt_us.iloc[1:]
        rows.append(dict(recording=n, rows=len(d), minutes=round((d.time_ms.iloc[-1] - d.time_ms.iloc[0]) / 60000, 1),
                         mean_dt_us=round(dt.mean(), 1), sd_dt_us=round(dt.std(), 1), max_dt_us=int(dt.max()),
                         rate_hz=round(1e6 / dt.mean(), 2), late_rows=int((dt > 15000).sum())))
    if not rows:
        return "no recordings yet"
    t = pd.DataFrame(rows); t.to_csv(out / "timing.csv", index=False)
    allrows, late = t.rows.sum(), t.late_rows.sum()
    S.append(f"**Sample timing.** {len(t)} recordings, {allrows:,} samples, {t.minutes.sum():.0f} min. "
             f"Mean period {np.average(t.mean_dt_us, weights=t.rows):.1f} us (rate {1e6 / np.average(t.mean_dt_us, weights=t.rows):.2f} Hz), "
             f"worst {t.max_dt_us.max():,} us, {late} late rows (period over 15 ms).")
    return t.to_string(index=False)


def part_faces(data, out, S):
    d, lab = raw(data, "CAL_faces"), labels(data, "CAL_faces")
    lab = lab[(lab.word == "hold") & ~lab.note.str.startswith("ref")]
    if d is None or lab.empty:
        return "CAL_faces missing"
    rows = []
    for _, r in lab.iterrows():
        w = window(d, r.board_time_ms)
        if len(w) < 100:
            continue
        m = w[["ax_g", "ay_g", "az_g"]].mean().to_numpy(); s = w[["ax_g", "ay_g", "az_g"]].std().to_numpy()
        ax = int(np.argmax(np.abs(m)))
        rows.append(dict(face=r.note or "?", axis="xyz"[ax], sign=int(np.sign(m[ax])), reading_g=m[ax], mag_g=np.linalg.norm(m),
                         ax_g=m[0], ay_g=m[1], az_g=m[2], noise_mg=1000 * s.mean(), n=len(w)))
    t = pd.DataFrame(rows)
    if t.empty:
        return "CAL_faces: no still windows found"
    t.to_csv(out / "faces_windows.csv", index=False)
    cal = []
    for a in "xyz":
        p = t[(t.axis == a) & (t.sign > 0)].reading_g; n = t[(t.axis == a) & (t.sign < 0)].reading_g
        if len(p) and len(n):
            up, dn = p.mean(), n.mean()
            cal.append(dict(axis=a, plus_g=up, minus_g=dn, offset_mg=1000 * (up + dn) / 2, scale=(up - dn) / 2,
                            scale_error_pct=100 * ((up - dn) / 2 - 1)))
    c = pd.DataFrame(cal); c.to_csv(out / "faces_calibration.csv", index=False)
    noise = t.noise_mg.mean()
    if len(c):
        S.append("**Accelerometer (six faces).** " + ", ".join(
            f"{r.axis}: offset {r.offset_mg:+.0f} mg, scale {r.scale:.3f} ({r.scale_error_pct:+.1f}%)" for r in c.itertuples())
                 + f". Rest noise {noise:.1f} mg (SD per axis, mean of the faces). "
                 + f"Magnitude at rest {t.mag_g.min():.3f} to {t.mag_g.max():.3f} g before correction.")
    fig, ax = plt.subplots(figsize=(6, 3))
    for i, r in enumerate(c.itertuples()):
        ax.bar(i - 0.18, r.plus_g - 1, 0.36, color="#1F5FBF", label="+1 g face" if i == 0 else None)
        ax.bar(i + 0.18, -r.minus_g - 1, 0.36, color="#A9772F", label="-1 g face" if i == 0 else None)
    ax.axhline(0, color="k", lw=0.8); ax.set_xticks(range(len(c))); ax.set_xticklabels([f"{a} axis" for a in c.axis])
    ax.set_ylabel("reading minus 1 g (g)"); ax.legend(fontsize=8, frameon=False)
    save(fig, out, "faces.png")
    return c.round(4).to_string(index=False)


def part_ultra(data, out, S):
    e, lab = env(data, "CAL_ultra"), labels(data, "CAL_ultra")
    lab = lab[(lab.word == "hold") & lab.note.str.match(r"^\d+(\.\d+)?$")]
    if e is None or lab.empty:
        return "CAL_ultra missing"
    rows = []
    for _, r in lab.iterrows():
        w = window(e, r.board_time_ms); w = w[w.us_mm > 0]
        if len(w):
            rows.append(dict(tape_mm=float(r.note), mean_mm=w.us_mm.mean(), sd_mm=w.us_mm.std(), n=len(w),
                             error_mm=w.us_mm.mean() - float(r.note), dropouts=int((window(e, r.board_time_ms).us_mm <= 0).sum())))
    t = pd.DataFrame(rows)
    if t.empty:
        return "CAL_ultra: no echoes in the windows"
    k, b = np.polyfit(t.tape_mm, t.mean_mm, 1) if len(t) > 1 else (np.nan, np.nan)
    t.to_csv(out / "ultra.csv", index=False)
    S.append(f"**Ultrasonic in the bay.** {len(t)} distances, {int(t.n.sum())} readings. Error against the tape "
             f"{t.error_mm.min():+.1f} to {t.error_mm.max():+.1f} mm (mean absolute {t.error_mm.abs().mean():.1f} mm), "
             f"spread (SD) up to {t.sd_mm.max():.1f} mm. Fit: reading = {k:.3f} x tape {b:+.1f} mm.")
    fig, ax = plt.subplots(figsize=(4.5, 3.5))
    ax.errorbar(t.tape_mm, t.mean_mm, yerr=t.sd_mm, fmt="o", color="#1F5FBF", capsize=3, label="ultrasonic (mean, SD)")
    x = np.array([t.tape_mm.min(), t.tape_mm.max()]); ax.plot(x, x, "k--", lw=0.8, label="ideal")
    if not np.isnan(k):
        ax.plot(x, k * x + b, color="#A9772F", lw=1, label=f"fit {k:.3f}x {b:+.1f}")
    ax.set_xlabel("tape distance (mm)"); ax.set_ylabel("ultrasonic reading (mm)"); ax.legend(fontsize=8, frameon=False)
    save(fig, out, "ultra.png")
    return t.round(2).to_string(index=False)


def part_light(data, out, S):
    d, lab = raw(data, "CAL_light"), labels(data, "CAL_light")
    lab = lab[lab.word == "hold"]
    if d is None or lab.empty:
        return "CAL_light missing"
    rows = []
    for _, r in lab.iterrows():
        m = re.match(r"lux\s+([\d.]+)", r.note); closed = r.note.startswith("closed")
        if not (m or closed):
            continue
        w = window(d, r.board_time_ms)
        rows.append(dict(condition="closed" if closed else "open", lux=float(m.group(1)) if m else np.nan,
                         counts=w.light.mean(), sd=w.light.std(), n=w.light_seq.nunique()))
    t = pd.DataFrame(rows)
    if t.empty:
        return "CAL_light: no lux lines"
    t.to_csv(out / "light.csv", index=False)
    o = t[t.condition == "open"].dropna(subset=["lux"]); o = o[o.lux > 0]
    fit = ""
    if len(o) > 1:
        k, b = np.polyfit(np.log10(o.lux), o.counts, 1)
        r2 = np.corrcoef(np.log10(o.lux), o.counts)[0, 1] ** 2
        fit = f" Counts rise by {k:.0f} per tenfold increase in light (R^2 {r2:.3f}, approximate because the phone meter is not a calibrated instrument)."
    cl = t[t.condition == "closed"]
    # lid-closed recordings: SENS_1 (lit room, room lights switched, flashlight on the lid) and REL_still (2 h untouched)
    crow = []
    for name, what in (("SENS_1", "lit room, lights switched and flashlight on the lid"), ("REL_still", "2 h untouched")):
        c = raw(data, name)
        if c is not None:
            crow.append(dict(recording=name, conditions=what, minutes=round(len(c) / 6000, 1), min=int(c.light.min()),
                             median=float(c.light.median()), max=int(c.light.max())))
    ct = pd.DataFrame(crow)
    if len(ct):
        ct.to_csv(out / "light_closed.csv", index=False)
    closed_txt = (f" Closed box: {cl.counts.mean():.0f} counts (SD {cl.sd.mean():.1f})." if len(cl) else "")
    if len(ct):
        closed_txt += " Lid closed: " + " | ".join(f"{r.recording} ({r.conditions}, {r.minutes:g} min): {r.min} to {r.max} counts" for r in ct.itertuples()) + "."
    S.append(f"**Light sensor.** {len(o)} open-box levels from {o.lux.min():g} to {o.lux.max():g} lux read {o.counts.min():.0f} to {o.counts.max():.0f} counts."
             + fit + closed_txt)
    fig, ax = plt.subplots(figsize=(4.5, 3.5))
    ax.semilogx(o.lux, o.counts, "o", color="#1F5FBF", label="lid off")
    if len(cl):
        ax.axhline(cl.counts.mean(), color="#A9772F", ls="--", lw=1, label="lid on")
    elif len(ct):
        ax.axhline(ct["max"].max(), color="#A9772F", ls="--", lw=1, label=f"lid on (max {ct['max'].max()} counts)")
    ax.set_xlabel("phone light meter (lux)"); ax.set_ylabel("light sensor (counts)"); ax.legend(fontsize=8, frameon=False)
    save(fig, out, "light.png")
    return t.round(1).to_string(index=False) + ("\n\n" + ct.to_string(index=False) if len(ct) else "")


def part_env(data, out, S):
    rows = []
    for p in sorted(data.glob("*_events.csv")):
        name = p.stem.replace("_events", "")
        if not re.match(r"(CAL|REP|SENS|BA|REL)_", name):
            continue
        lab, e = labels(data, name), env(data, name)
        if e is None:
            continue
        e = e[e.env_seq > 0]
        for _, r in lab[(lab.word == "hold") & lab.note.str.startswith("ref")].iterrows():
            nums = re.findall(r"-?\d+(?:\.\d+)?", r.note)
            if len(nums) < 2:
                continue
            # the reading is typed after looking at the thermometer, and the board is often moved right after it,
            # so the board is averaged over the 45 s BEFORE the label only
            w = e[(e.time_ms >= r.board_time_ms - 45000) & (e.time_ms <= r.board_time_ms)]
            if len(w):
                s5 = e[(e.time_ms >= r.board_time_ms - 180000) & (e.time_ms <= r.board_time_ms)]   # 3 min before the reading
                slope = np.polyfit(s5.time_ms / 60000, s5.temp_C, 1)[0] if len(s5) > 10 else np.nan
                rows.append(dict(recording=name, board_ms=r.board_time_ms, ref_T=float(nums[0]), ref_RH=float(nums[1]),
                                 bme_T=w.temp_C.mean(), bme_RH=w.rh_pct.mean(), bme_slope_C_per_min=slope))
    t = pd.DataFrame(rows)
    if t.empty:
        return "no 'hold ref' lines yet"
    t["dT"] = t.bme_T - t.ref_T; t["dRH"] = t.bme_RH - t.ref_RH
    t["condition"] = np.where(t.ref_T >= 15, "indoor", "outdoor")
    t["settled"] = t.bme_slope_C_per_min.abs() < 0.1       # board temperature changing by less than 0.1 C per minute
    # the same air warmed to the BME680's temperature: same vapour pressure, so RH scales by the saturation pressures (Magnus)
    psat = lambda T: 6.112 * np.exp(17.62 * T / (243.12 + T))
    t["RH_ref_at_bme_T"] = t.ref_RH * psat(t.ref_T) / psat(t.bme_T)
    t["dRH_selfheat"] = t.bme_RH - t.RH_ref_at_bme_T
    t.to_csv(out / "env.csv", index=False)
    per = t.groupby("condition").agg(n=("dT", "size"), dT=("dT", "mean"), dT_sd=("dT", "std"), dRH=("dRH", "mean")).reset_index()
    k, b = np.polyfit(t.ref_T, t.bme_T, 1) if t.ref_T.nunique() > 1 else (np.nan, np.nan)
    resid = t.bme_T - (t.ref_T + t.dT.mean())
    S.append(f"**BME680 against the reference ({len(t)} readings, reference {t.ref_T.min():g} to {t.ref_T.max():g} C).** Temperature: BME680 minus reference {t.dT.mean():+.2f} C "
             f"(range {t.dT.min():+.2f} to {t.dT.max():+.2f}). Humidity: {t.dRH.mean():+.1f} points (range {t.dRH.min():+.1f} to {t.dRH.max():+.1f}). "
             + " | ".join(f"{r.condition} ({r.n}): {r.dT:+.2f} C, {r.dRH:+.1f} RH points" for r in per.itertuples()) + ". "
             + (f"Fit: BME680 = {k:.3f} x reference {b:+.2f} C. " if not np.isnan(k) else "")
             + f"After subtracting the mean offset the readings scatter by {resid.std():.2f} C (SD). "
             + f"{int((~t.settled).sum())} of {len(t)} readings were taken while the board was still changing by 0.1 C per minute or more. "
             + f"If the reference air is warmed to the BME680's own temperature (same water content, Magnus formula), the humidity difference becomes "
               f"{t.dRH_selfheat.mean():+.1f} points (range {t.dRH_selfheat.min():+.1f} to {t.dRH_selfheat.max():+.1f}). "
             "The reference is rated about +/-1 C and +/-2 to 3% RH, so differences inside that are not resolved. "
             "A steady positive temperature offset is the board's self-heating, and the warmer air at the sensor also reads drier.")
    fig, ax = plt.subplots(1, 2, figsize=(7, 3))
    ax[0].plot(t.ref_T, t.bme_T, "o", color="#1F5FBF"); lo, hi = min(t.ref_T.min(), t.bme_T.min()) - 1, max(t.ref_T.max(), t.bme_T.max()) + 1
    ax[0].plot([lo, hi], [lo, hi], "k--", lw=0.8, label="ideal")
    if not np.isnan(k):
        ax[0].plot([lo, hi], [k * lo + b, k * hi + b], color="#1F5FBF", lw=1, label=f"fit {k:.3f}x {b:+.2f}")
    ax[0].set_xlabel("reference (C)"); ax[0].set_ylabel("BME680 (C)"); ax[0].legend(fontsize=8, frameon=False)
    ax[1].plot(t.ref_RH, t.bme_RH, "o", color="#A9772F", label="against reference")
    ax[1].plot(t.RH_ref_at_bme_T, t.bme_RH, "s", mfc="none", color="#A9772F", label="reference warmed to BME680 T")
    lo, hi = min(t.ref_RH.min(), t.bme_RH.min(), t.RH_ref_at_bme_T.min()) - 2, max(t.ref_RH.max(), t.bme_RH.max()) + 2
    ax[1].plot([lo, hi], [lo, hi], "k--", lw=0.8); ax[1].set_xlabel("reference (% RH)"); ax[1].set_ylabel("BME680 (% RH)"); ax[1].legend(fontsize=8, frameon=False)
    save(fig, out, "env.png")
    return t.round(2).to_string(index=False)


def part_rep(data, out, S):
    res = []
    f = events(data, "REP_1")
    if f is not None and len(f):
        f.to_csv(out / "rep1_events.csv", index=False)
        L = f[f.label.isin(["drop20", "tipside", "open"])]
        rows = []
        for lab, col in (("drop20", "freefall_s"), ("drop20", "peak_g"), ("tipside", "tilt_max_deg"), ("open", "light_rise")):
            v = L[L.label == lab][col]
            if len(v):
                rows.append(dict(event=lab, feature=col, n=len(v), mean=v.mean(), sd=v.std(), cv_pct=100 * v.std() / abs(v.mean()) if v.mean() else np.nan,
                                 min=v.min(), max=v.max()))
        d20 = L[L.label == "drop20"].freefall_s
        if len(d20):
            h = 100 * G * d20 ** 2 / 2
            rows.append(dict(event="drop20", feature="height_cm (g t^2/2)", n=len(h), mean=h.mean(), sd=h.std(), cv_pct=100 * h.std() / h.mean(), min=h.min(), max=h.max()))
        t = pd.DataFrame(rows); t.to_csv(out / "rep1_spread.csv", index=False); res.append(t.round(3).to_string(index=False))
        acc = {c: (L[c] == L.label.map(F.CLASS8)).mean() for c in ("rules", "model") if (L[c] != "").all()}
        S.append(f"**Repeatability (REP_1, one operator).** " + " | ".join(
            f"{r.event} {r.feature}: {r.mean:.3g} +/- {r.sd:.2g} (CV {r.cv_pct:.0f}%, n {r.n})" for r in t.itertuples())
                 + ". Correct class: " + ", ".join(f"{k} {100 * v:.0f}%" for k, v in acc.items()) + f" of {len(L)} events.")
    f = events(data, "REP_demo")
    if f is not None and len(f):
        f.to_csv(out / "repdemo_events.csv", index=False)
        L = f[f.label.ne("") & f.label.ne("DISCARD")].copy(); L["truth"] = L.label.map(F.CLASS8)
        steps = ["carry", "tilt", "slam", "peek", "open", "drop20", "tipside"]
        rows = []
        for s in steps:
            g = L[L.label == s]
            if len(g):
                rows.append(dict(step=s, truth=g.truth.iloc[0], n=len(g), rules_ok=int((g.rules == g.truth).sum()),
                                 model_ok=int((g.model == g.truth).sum()) if MODEL is not None else np.nan))
        t = pd.DataFrame(rows); t.to_csv(out / "repdemo_steps.csv", index=False); res.append(t.to_string(index=False))
        S.append(f"**Demo run repeated ({int(t.n.sum())} steps).** Hand rules right on {int(t.rules_ok.sum())}"
                 + (f", {KIND} model on {int(t.model_ok.sum())}" if MODEL is not None else "") + ". Per step in repdemo_steps.csv.")
    return "\n\n".join(res) if res else "REP_ recordings missing"


def alerts_table(f, by="label"):
    g = f[f.label.ne("DISCARD")].copy()
    g["what"] = (g.label + " " + g.note).str.strip().replace("", "(no label)")
    rows = []
    for w, x in g.groupby("what"):
        rows.append(dict(stimulus=w, events=len(x), rules_alerts=int((x.rules != "NORMAL").sum()),
                         model_alerts=int((x.model != "NORMAL").sum()) if MODEL is not None else np.nan,
                         rules_calls=", ".join(f"{k} {v}" for k, v in x.rules.value_counts().items())))
    return pd.DataFrame(rows)


def part_sens(data, out, S):
    res = []
    f = events(data, "SENS_1")
    if f is not None and len(f):
        t = alerts_table(f)
        lab = labels(data, "SENS_1"); lab = lab[lab.word.isin(F.CLASS.keys()) & (lab.word != "x")]
        typed = (lab.word + " " + lab.note).str.strip().value_counts()
        for stim, n in typed.items():          # a stimulus the detector never reacted to has no event row: list it with zeros
            if stim not in set(t.stimulus):
                t = pd.concat([t, pd.DataFrame([dict(stimulus=stim, events=0, rules_alerts=0, model_alerts=0 if MODEL is not None else np.nan, rules_calls="no event detected")])], ignore_index=True)
        t.insert(1, "applied", t.stimulus.map(typed).fillna(0).astype(int))
        t.to_csv(out / "sens1.csv", index=False); res.append(t.to_string(index=False))
        S.append("**Sensitivity, lid closed (SENS_1).** " + " | ".join(f"{r.stimulus}: applied {r.applied} times, {r.events} events detected, {r.rules_alerts} rule alerts" for r in t.itertuples()) + ".")
    f = events(data, "SENS_surface")
    if f is not None and len(f):
        L = f[f.label.isin(["setdown", "drop20"])].copy(); L["surface"] = L.note.str.split().str[0]
        L["height_cm"] = 100 * G * L.freefall_s ** 2 / 2
        t = L.groupby(["surface", "label"]).agg(n=("label", "size"), peak_g=("peak_g", "mean"), freefall_s=("freefall_s", "mean"),
                                                height_cm=("height_cm", "mean"), rules_alerts=("rules", lambda s: int((s != "NORMAL").sum()))).reset_index()
        t.to_csv(out / "sens_surface.csv", index=False); res.append(t.round(3).to_string(index=False))
        S.append("**Surfaces (SENS_surface).** " + " | ".join(f"{r.label} on {r.surface}: peak {r.peak_g:.1f} g, height {r.height_cm:.0f} cm, {r.rules_alerts} of {r.n} flagged"
                                                          for r in t.itertuples()) + ".")
    e, lab = env(data, "SENS_env"), labels(data, "SENS_env")
    if e is not None and len(lab):
        rows = []
        e = e[e.env_seq > 0]
        for _, r in lab[lab.word == "hold"].iterrows():
            base = e[(e.time_ms < r.board_time_ms - 40000) & (e.time_ms > r.board_time_ms - 70000)]
            peak = e[(e.time_ms >= r.board_time_ms - 40000) & (e.time_ms <= r.board_time_ms + 10000)]
            if len(base) and len(peak):
                rows.append(dict(stimulus=r.note, dT_C=peak.temp_C.max() - base.temp_C.mean(), dRH=peak.rh_pct.max() - base.rh_pct.mean(),
                                 gas_drop_pct=100 * (1 - peak.gas_ohm.min() / base.gas_ohm.mean())))
        t = pd.DataFrame(rows)
        if len(t):
            t.to_csv(out / "sens_env.csv", index=False); res.append(t.round(2).to_string(index=False))
            S.append("**Environment stimuli (SENS_env).** " + " | ".join(f"{r.stimulus}: {r.dT_C:+.1f} C, {r.dRH:+.1f} RH points, gas resistance down {r.gas_drop_pct:.0f}%" for r in t.itertuples()) + ".")
    return "\n\n".join(res) if res else "SENS_ recordings missing"


def part_rel(data, out, S):
    res = []
    d = raw(data, "REL_still")
    if d is not None:
        f = events(data, "REL_still")
        hours = (d.time_ms.iloc[-1] - d.time_ms.iloc[0]) / 3.6e6
        if f is not None and len(f):     # lid lifts to read the thermometer and the move to the cold spot are not false alerts
            lab = labels(data, "REL_still"); marks = lab[(lab.word == "x") | ((lab.word == "hold") & lab.note.str.startswith("ref"))].board_time_ms.values
            near = np.array([((marks >= e) & (marks <= e + 60000)).any() for e in f.board_end_ms.values]) if len(marks) else np.zeros(len(f), bool)
            res.append(f"REL_still: {int(near.sum())} events within 60 s before a ref reading or x were left out (lid lifts, the move)")
            f = f[~near]
        n_ev = 0 if f is None else len(f)
        ra = 0 if not n_ev else int((f.rules != "NORMAL").sum()); ma = 0 if not n_ev or MODEL is None else int((f.model != "NORMAL").sum())
        res.append(f"REL_still: {hours:.2f} h, {n_ev} events detected, {ra} rule alerts, {ma} model alerts")
        dt = d.dt_us.iloc[1:]
        res.append(f"REL_still: light {int(d.light.min())} to {int(d.light.max())} counts, |a| {d.amag.mean():.3f} g (SD {1000 * d.amag.std():.1f} mg), "
                   f"rate {1e6 / dt.mean():.2f} Hz, {int((dt > 15000).sum())} late rows")
        es = env(data, "REL_still")
        if es is not None and len(es[es.env_seq > 0]):
            es = es[es.env_seq > 0]
            res.append(f"REL_still: BME680 {es.temp_C.min():.1f} to {es.temp_C.max():.1f} C, {es.rh_pct.min():.1f} to {es.rh_pct.max():.1f} % RH")
        S.append(f"**Reliability, untouched box (REL_still).** {hours * 60:.0f} min: {n_ev} events detected, {ra / hours:.1f} rule alerts per hour"
                 + (f", {ma / hours:.1f} model alerts per hour" if MODEL is not None else "")
                 + f". Sample rate {1e6 / dt.mean():.2f} Hz with {int((dt > 15000).sum())} late rows in {len(d)} samples. "
                 f"Resting acceleration {d.amag.mean():.3f} g with {1000 * d.amag.std():.1f} mg noise (SD). Light {int(d.light.min())} to {int(d.light.max())} counts with the lid closed.")
    f = events(data, "REL_walk")
    if f is not None:
        t = alerts_table(f) if len(f) else pd.DataFrame()
        calls = f.rules.value_counts().to_dict() if len(f) else {}
        res.append(f"REL_walk: {len(f)} events, rules calls {calls}")
        S.append(f"**Walk in a backpack (REL_walk).** {len(f)} events detected, rule calls: " + ", ".join(f"{k} {v}" for k, v in calls.items()) + ".")
    rows = []
    for p in sorted(data.glob("REL_usb*.csv")):
        if not re.fullmatch(r"REL_usb\d+", p.stem):
            continue
        d = F.load(p); dt = d.dt_us.iloc[1:]
        first = d[d.t < 2.0]
        rows.append(dict(recording=p.stem, seconds=round(d.t.iloc[-1], 1), rate_hz=round(1e6 / dt.mean(), 2), late=int((dt > 15000).sum()),
                         rest_g=round(first.amag.mean(), 3), rest_light=round(first.light.mean(), 1)))
    if rows:
        t = pd.DataFrame(rows); t.to_csv(out / "rel_usb.csv", index=False); res.append(t.to_string(index=False))
        S.append(f"**Start-up after a USB replug ({len(t)} times).** Rate {t.rate_hz.min()} to {t.rate_hz.max()} Hz, {t.late.sum()} late rows, "
                 f"rest level {t.rest_g.min()} to {t.rest_g.max()} g in the first 2 s.")
    return "\n\n".join(res) if res else "REL_ recordings missing"


def part_ba(data, out, S):
    """Before and after: room-light calibration (BA_light_roomN) and the lid clips (BA_latch_off, BA_latch_on)."""
    res, rows, side_rows = [], [], []
    for p in sorted(data.glob("BA_light_room*.csv")):
        name = p.stem
        if not re.fullmatch(r"BA_light_room\d+", name):
            continue
        f = events(data, name)
        if f is None or f.empty:
            continue
        lab = labels(data, name)
        L = f[f.label.isin(["peek", "open"])].copy()
        L["side"] = L.note.str.extract(r"(toward|away)", expand=False).fillna("")
        sp = data / f"{name}_sides.csv"            # sides typed after the session (inferred, with the reason in the file)
        if sp.exists():
            sd = pd.read_csv(sp).set_index("board_end_ms").side
            L.loc[L.board_end_ms.isin(sd.index), "side"] = L.board_end_ms.map(sd)
        cal = L[L.note.str.startswith("cal")]; test = L[~L.note.str.startswith("cal")]
        pk, op = cal[cal.label == "peek"].light_rise, cal[cal.label == "open"].light_rise
        line_new = float(np.sqrt(max(pk.iloc[0], 1) * max(op.iloc[0], 1))) if len(pk) and len(op) else np.nan
        typed = lab[lab.word.isin(["peek", "open"]) & ~lab.note.str.startswith("cal")]      # what was done, detected or not
        typed_side = typed.note.str.extract(r"(toward|away)", expand=False).fillna("")
        old = np.where(test.light_rise > 300, "OPEN", "PEEK")
        new = np.where(test.light_rise > line_new, "OPEN", "PEEK") if not np.isnan(line_new) else old
        test = test.assign(truth=test.label.str.upper(), old=old, new=new)
        room = name.replace("BA_light_", "")
        rows.append(dict(room=room, done=len(typed), detected=len(test), cal_peek=round(pk.iloc[0]) if len(pk) else np.nan,
                         cal_open=round(op.iloc[0]) if len(op) else np.nan, line_old=300, line_new=round(line_new),
                         old_ok=int((test.old == test.truth).sum()), new_ok=int((test.new == test.truth).sum())))
        for (lb, sdn), g in test.groupby(["label", "side"]):
            n_done = int(((typed.word == lb) & (typed_side == sdn)).sum()) if sdn else int((typed.word == lb).sum())
            side_rows.append(dict(room=room, action=lb, side=sdn or "-", done=max(n_done, len(g)), detected=len(g),
                                  rise_min=round(g.light_rise.min()), rise_max=round(g.light_rise.max()),
                                  old_ok=int((g.old == g.truth).sum()), new_ok=int((g.new == g.truth).sum())))
        for sdn in typed_side[typed.word == "peek"].unique():       # actions done with no event at all
            if sdn and not ((test.label == "peek") & (test.side == sdn)).any():
                w = raw(data, name); n_done = int(((typed.word == "peek") & (typed_side == sdn)).sum())
                mx = []
                prev = 0
                for _, r in lab.iterrows():
                    if r.word == "peek" and sdn in r.note:
                        seg = w[(w.time_ms > prev) & (w.time_ms <= r.board_time_ms)]
                        mx.append(seg.light.max() - seg.light.quantile(0.1))
                    prev = r.board_time_ms
                side_rows.append(dict(room=room, action="peek", side=sdn, done=n_done, detected=0, rise_min=round(min(mx)), rise_max=round(max(mx)),
                                      old_ok=0, new_ok=0))
    if rows:
        t = pd.DataFrame(rows); t.to_csv(out / "ba_light.csv", index=False); res.append(t.to_string(index=False))
        ts = pd.DataFrame(side_rows); ts.to_csv(out / "ba_light_sides.csv", index=False); res.append(ts.to_string(index=False))
        done, det = int(t.done.sum()), int(t.detected.sum())
        S.append(f"**Room-light calibration (before and after).** {done} peeks and openings done in {len(t)} rooms, {det} detected as events. "
                 f"Peek or open called right with the fixed 300-count line: {t.old_ok.sum()} of {done}. "
                 f"With each room's own line (geometric mean of one reference peek and one reference opening): {t.new_ok.sum()} of {done}. "
                 + " | ".join(f"{r.room} {r.action} {r.side}: {r.detected} of {r.done} detected, rise {r.rise_min} to {r.rise_max} counts" for r in ts.itertuples()) + ".")
    rows = []
    for name in ("BA_latch_off", "BA_latch_on"):
        f = events(data, name)
        if f is None or f.empty:
            continue
        D = f[f.freefall_s >= 0.1]                 # every drop, labelled or not (a lid pop can end the event after the label was typed)
        rows.append(dict(latch=name.split("_")[-1], drops=len(D), labelled=int((f.label == "drop20").sum()),
                         freefall_s=round(D.freefall_s.mean(), 3), peak_g=round(D.peak_g.mean(), 2), peak_g_sd=round(D.peak_g.std(), 2),
                         light_in=int((D.light_rise >= 25).sum()), open_level=int((D.light_rise > 300).sum()), max_rise=round(D.light_rise.max(), 0)))
    if rows:
        t = pd.DataFrame(rows); t.to_csv(out / "ba_latch.csv", index=False); res.append(t.to_string(index=False))
        S.append("**Lid clips (before and after), same floor and height.** " + " | ".join(
            f"clips {r.latch}: {r.light_in} of {r.drops} drops let light in (rise of 25 counts or more), {r.open_level} reached the OPEN level, "
            f"impacts {r.peak_g} g (SD {r.peak_g_sd})" for r in t.itertuples()) + ".")
    return "\n\n".join(res) if res else "BA_ recordings missing"


def main():
    global MODEL, KIND
    ap = argparse.ArgumentParser(description="Calibration and test analysis for the Monday session")
    ap.add_argument("--data", default="data"); ap.add_argument("--out", default="data/results/monday")
    ap.add_argument("--parts", nargs="+", default=["timing", "faces", "ultra", "light", "env", "rep", "sens", "rel", "ba"])
    a = ap.parse_args()
    data, out = Path(a.data), Path(a.out); out.mkdir(parents=True, exist_ok=True)
    MODEL, KIND = model()
    S = ["# Monday session results\n", "Every number below comes from tools/analyze_monday.py. Tables are in this folder.\n"]
    for p in a.parts:
        print(f"\n=== {p} ===")
        try:
            print(globals()[f"part_{p}"](data, out, S))
        except Exception as ex:
            print(f"  {p} failed: {type(ex).__name__}: {ex}")
            S.append(f"**{p}: failed** ({type(ex).__name__}: {ex})")
    full = set(a.parts) == set(ap.get_default("parts"))
    name = "summary.md" if full else "summary_" + "_".join(a.parts) + ".md"   # a partial run never overwrites the full summary
    (out / name).write_text("\n\n".join(S) + "\n")
    print(f"\nSummary: {out / name}")


if __name__ == "__main__":
    main()
