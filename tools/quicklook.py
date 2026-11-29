#!/usr/bin/env python3
"""
MIE1050 project - quick look at one recording (Group 9)

Plots |a|, light and microphone loudness against time with the typed labels, and prints the
numbers the bench check and the calibration need: real sample rate, noise at rest, light and
microphone baselines over the first 2 s.

Usage:  python tools/quicklook.py data/S1_dhruv.csv            (writes data/S1_dhruv_quicklook.png)
Needs:  pip install numpy pandas matplotlib
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

path = Path(sys.argv[1])
d = pd.read_csv(path)
t = (d["time_ms"] - d["time_ms"].iloc[0]) / 1000.0
a = np.sqrt(d["ax_g"] ** 2 + d["ay_g"] ** 2 + d["az_g"] ** 2)
light = d["light"][d["light_seq"].diff().fillna(1) != 0]            # rows that carry a new light reading
tl = t[light.index]
still = t < 2.0
dt = d["dt_us"].iloc[1:]
print(f"{path.name}: {len(d)} rows, {t.iloc[-1]:.1f} s")
print(f"  sample rate {1e6 / dt.mean():.2f} Hz, late rows (dt > 15 ms) {(dt > 15000).sum()}, longest gap {dt.max() / 1000:.1f} ms")
print(f"  first 2 s: |a| mean {a[still].mean():.4f} g, SD {a[still].std() * 1000:.1f} mg   (should be about 1 g)")
g = d.loc[still, ["ax_g", "ay_g", "az_g"]].mean()
print(f"  gravity vector at rest: ({g['ax_g']:.3f}, {g['ay_g']:.3f}, {g['az_g']:.3f}) g")
ls = light[tl < 2.0]
print(f"  light, first 2 s: mean {ls.mean():.1f} counts, SD {ls.std():.2f}   whole file: {light.min()} to {light.max()}")
print(f"  mic_pp, first 2 s: mean {d.loc[still, 'mic_pp'].mean():.1f}, 99th pct {d.loc[still, 'mic_pp'].quantile(0.99):.0f}   whole file max {d['mic_pp'].max()}")
low = a < 0.35
runs = (low != low.shift()).cumsum()[low]
if len(runs):
    longest = runs.value_counts().max()
    print(f"  longest run with |a| < 0.35 g: {longest} samples = {longest / 100:.2f} s -> free-fall height about {0.5 * 9.81 * (longest / 100) ** 2 * 100:.0f} cm")

ev = None
ep = path.with_name(path.stem + "_events.csv")
if ep.exists():
    ev = pd.read_csv(ep); ev["t"] = (ev["board_time_ms"] - d["time_ms"].iloc[0]) / 1000.0

fig, ax = plt.subplots(3, 1, figsize=(13, 7.5), sharex=True)
ax[0].plot(t, a, lw=0.6, color="#1f5fa8"); ax[0].axhline(0.35, color="#c0392b", lw=0.6, ls="--"); ax[0].set_ylabel("|a| (g)")
ax[1].plot(tl, light, lw=0.8, color="#b7791f"); ax[1].set_ylabel("light (counts)")
ax[2].plot(t, d["mic_pp"].rolling(50, min_periods=1).max(), lw=0.7, color="#2e7d32"); ax[2].set_ylabel("mic_pp, 0.5 s max (counts)"); ax[2].set_xlabel("time (s)")
if ev is not None:
    for _, e in ev.iterrows():
        for k in ax: k.axvline(e["t"], color="#888", lw=0.5, ls=":")
        ax[0].text(e["t"], ax[0].get_ylim()[1], str(e["label"]).split()[0], rotation=90, va="top", ha="right", fontsize=7)
ax[0].set_title(f"{path.name} - labels are typed AFTER each event")
fig.tight_layout()
outp = path.with_name(path.stem + "_quicklook.png"); fig.savefig(outp, dpi=110)
print(f"  figure: {outp}")
