#!/usr/bin/env python3
"""
MIE1050 project - is a learned model better than hand-written rules? (Group 9)

On the clean S1 / S2 sessions three round-number if statements already score 100%, so the tree adds
nothing there. This script tests that question properly: every model is trained on some sessions and
tested on a session it never saw (leave one session out), and the accuracy is also split into the
CLEAN trial events and the EDGE cases (soft drops, 5 cm drops, shaking, opening while holding the box,
dim light ...), which is where single thresholds are expected to break.

Models
  rules         three hand thresholds, no training: free fall > 0.10 s -> DROP, tilt > 60 deg -> TIP,
                light rise > 300 -> OPEN, else NORMAL
  tree3         depth-3 tree on the 7 original features (the model in the live demo)
  tree3+        depth-3 tree on the original + extra features
  tree5+        depth-5 tree on the original + extra features
  forest+       random forest (300 trees) on the original + extra features
  knn+          5 nearest neighbours on the standardised original + extra features

Usage
  python tools/compare_models.py data/S1_camilo_blue_all_features.csv data/S2_camilo_blue_features.csv
  python tools/compare_models.py data/S1_camilo_blue_all_features.csv data/S2_camilo_blue_features.csv data/S3_*_features.csv data/S4_*_features.csv
Each file is one session (use the --join file for a session recorded in parts).

Writes (in --out, default data/results/compare)
  compare_summary.csv       accuracy per model and test session, all / clean / edge
  compare_per_label.csv     accuracy per model and typed label (the edge-case slide)
  compare_accuracy.png      bar chart: all vs clean vs edge, per model
  confusion_<model>.png     confusion matrix over all held-out sessions

Needs: pip install numpy pandas matplotlib scikit-learn
"""
import argparse, sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import EDGE

CLASSES = ["NORMAL", "DROP", "TIP", "OPEN"]
BASE = ["freefall_s", "peak_g", "tilt_max_deg", "motion_rms_g", "duration_s", "light_rise", "light_fall"]
EXTRA = ["n_impacts", "ff_runs", "pre_motion_g", "settle_s", "tilt_deg"]
FULL = BASE + EXTRA


def rules(f):
    return np.where(f.freefall_s > 0.10, "DROP", np.where(f.tilt_max_deg > 60, "TIP", np.where(f.light_rise > 300, "OPEN", "NORMAL")))


MODELS = {
    "rules": (None, None),
    "tree3": (BASE, lambda: DecisionTreeClassifier(max_depth=3, random_state=0, class_weight="balanced")),
    "tree3+": (FULL, lambda: DecisionTreeClassifier(max_depth=3, random_state=0, class_weight="balanced")),
    "tree5+": (FULL, lambda: DecisionTreeClassifier(max_depth=5, random_state=0, class_weight="balanced")),
    "forest+": (FULL, lambda: RandomForestClassifier(n_estimators=300, random_state=0, class_weight="balanced")),
    "knn+": (FULL, lambda: make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5))),
}


def load(path):
    f = pd.read_csv(path)
    missing = [c for c in FULL if c not in f.columns]
    if missing:
        sys.exit(f"{path}: no column(s) {missing}. Re-run tools/features.py on the recording (Dec 8 version).")
    f = f[f["cls"].isin(CLASSES)].copy()
    f["session"] = Path(path).stem.replace("_features", "")
    f["edge"] = f["label"].isin(EDGE)
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default="data/results/compare")
    a = ap.parse_args()
    data = pd.concat([load(p) for p in a.files], ignore_index=True)
    sessions = list(dict.fromkeys(data["session"]))
    if len(sessions) < 2:
        sys.exit("Need at least two sessions (files).")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    print(f"{len(data)} labelled events in {len(sessions)} sessions: "
          + ", ".join(f"{s} ({(data.session == s).sum()}, {int(data[data.session == s].edge.sum())} edge)" for s in sessions))

    preds = {m: pd.Series(index=data.index, dtype=object) for m in MODELS}
    for test in sessions:
        tr, te = data[data.session != test], data[data.session == test]
        for m, (feats, make) in MODELS.items():
            if make is None:
                preds[m].loc[te.index] = rules(te)
            else:
                clf = make().fit(tr[feats].values, tr["cls"].values)
                preds[m].loc[te.index] = clf.predict(te[feats].values)

    rows, per_label = [], []
    for m in MODELS:
        ok = preds[m] == data["cls"]
        for s in sessions + ["ALL"]:
            sel = data.session == s if s != "ALL" else pd.Series(True, index=data.index)
            r = {"model": m, "test_session": s, "n": int(sel.sum()), "acc_all": ok[sel].mean()}
            for part, mask in (("clean", ~data.edge), ("edge", data.edge)):
                k = sel & mask
                r[f"n_{part}"] = int(k.sum()); r[f"acc_{part}"] = ok[k].mean() if k.any() else np.nan
            rows.append(r)
        for lab, g in data.groupby("label"):
            per_label.append({"model": m, "label": lab, "class": g["cls"].iloc[0], "edge": lab in EDGE, "n": len(g),
                              "acc": round(ok[g.index].mean(), 3)})
        cm = confusion_matrix(data["cls"], preds[m], labels=CLASSES)
        fig, ax = plt.subplots(figsize=(4.5, 4))
        ConfusionMatrixDisplay(cm, display_labels=CLASSES).plot(ax=ax, cmap="Blues", colorbar=False)
        ax.set_title(f"{m}, every session held out in turn\naccuracy {ok.mean():.0%} (n={len(data)})")
        fig.tight_layout(); fig.savefig(out / f"confusion_{m}.png", dpi=150); plt.close(fig)

    summ = pd.DataFrame(rows)
    summ.round(4).to_csv(out / "compare_summary.csv", index=False)
    pl = pd.DataFrame(per_label).pivot_table(index=["label", "class", "edge", "n"], columns="model", values="acc").reset_index()
    pl = pl[["label", "class", "edge", "n"] + list(MODELS)].sort_values(["edge", "class", "label"])
    pl.to_csv(out / "compare_per_label.csv", index=False)

    tot = summ[summ.test_session == "ALL"].set_index("model")
    print("\nAccuracy, each session tested by models trained on the others:")
    print(tot[["n", "acc_all", "n_clean", "acc_clean", "n_edge", "acc_edge"]].round(3).to_string())
    print("\nPer test session (acc_all):")
    print(summ[summ.test_session != "ALL"].pivot(index="model", columns="test_session", values="acc_all").round(3).to_string())
    print("\nPer label:")
    print(pl.to_string(index=False))

    fig, ax = plt.subplots(figsize=(8, 3.8))
    x = np.arange(len(MODELS)); w = 0.27
    for j, (col, name) in enumerate((("acc_all", "all"), ("acc_clean", "clean trials"), ("acc_edge", "edge cases"))):
        v = tot.loc[list(MODELS), col].to_numpy(float)
        bars = ax.bar(x + (j - 1) * w, np.nan_to_num(v), w, label=name)
        for xb, val in zip(x + (j - 1) * w, v):
            if not np.isnan(val):
                ax.text(xb, val + 0.01, f"{val:.0%}", ha="center", fontsize=7)
    ax.set_xticks(x); ax.set_xticklabels(list(MODELS)); ax.set_ylim(0, 1.1); ax.set_ylabel("accuracy on unseen sessions")
    ax.set_title("Hand rules vs learned models (leave one session out)"); ax.legend(fontsize=8, loc="lower right")
    fig.tight_layout(); fig.savefig(out / "compare_accuracy.png", dpi=150); plt.close(fig)
    print(f"\nWrote {out}/compare_summary.csv, compare_per_label.csv, compare_accuracy.png and confusion_*.png")


if __name__ == "__main__":
    main()
