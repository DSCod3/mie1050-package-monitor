#!/usr/bin/env python3
"""
MIE1050 project - train and cross-test the depth-3 decision tree (Group 9)

Reads the *_features.csv tables written by features.py, trains a depth-3 tree on one session and
tests it on the other, then swaps. Runs the same thing with accelerometer features only, for the
fusion comparison in the report.

Usage
  python tools/train_tree.py data/S1_camilo_features.csv data/S2_friend_features.csv
  python tools/train_tree.py A_features.csv B_features.csv --out data/results   # where figures go

Writes (in --out, default data/)
  confusion_<train>_to_<test>_<featureset>.png   one per direction and feature set
  tree_<train>_fusion.png                        the trained fusion trees, for the slides
  results_summary.csv                            accuracy table for the report

Needs: pip install numpy pandas matplotlib scikit-learn
"""
import argparse
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.tree import DecisionTreeClassifier, plot_tree
from sklearn.metrics import confusion_matrix, accuracy_score, ConfusionMatrixDisplay

FUSION = ["freefall_s", "peak_g", "tilt_max_deg", "motion_rms_g", "duration_s", "light_rise", "light_fall"]
ACC_ONLY = ["freefall_s", "peak_g", "tilt_max_deg", "motion_rms_g", "duration_s"]
CLASSES = ["NORMAL", "DROP", "TIP", "OPEN"]
DEPTH = 3
SEED = 0


def load(path):
    f = pd.read_csv(path)
    f = f[f["cls"].isin(CLASSES)].copy()   # drops unlabelled events and 'x'
    if f.empty:
        raise SystemExit(f"{path}: no labelled events. Run features.py on the recording first.")
    return f


def session_name(path):
    return Path(path).stem.replace("_features", "")


def train(f, feats):
    clf = DecisionTreeClassifier(max_depth=DEPTH, random_state=SEED, class_weight="balanced")
    clf.fit(f[feats].values, f["cls"].values)
    return clf


def run(train_path, test_path, out):
    a, b = load(train_path), load(test_path)
    na, nb = session_name(train_path), session_name(test_path)
    rows = []
    for setname, feats in (("fusion", FUSION), ("acc_only", ACC_ONLY)):
        clf = train(a, feats)
        pred = clf.predict(b[feats].values)
        acc = accuracy_score(b["cls"], pred)
        cm = confusion_matrix(b["cls"], pred, labels=CLASSES)
        print(f"\n== train {na} -> test {nb}, {setname} ({len(feats)} features): accuracy {acc:.1%}")
        print(pd.DataFrame(cm, index=[f"true {c}" for c in CLASSES], columns=CLASSES).to_string())
        fig, ax = plt.subplots(figsize=(4.5, 4))
        ConfusionMatrixDisplay(cm, display_labels=CLASSES).plot(ax=ax, cmap="Blues", colorbar=False)
        ax.set_title(f"{na} → {nb}, {setname}\naccuracy {acc:.0%} (n={len(b)})")
        fig.tight_layout(); fig.savefig(out / f"confusion_{na}_to_{nb}_{setname}.png", dpi=150); plt.close(fig)
        if setname == "fusion":
            fig, ax = plt.subplots(figsize=(12, 6))
            plot_tree(clf, feature_names=feats, class_names=list(clf.classes_), filled=True, rounded=True,
                      impurity=False, fontsize=8, ax=ax)
            fig.tight_layout(); fig.savefig(out / f"tree_{na}_fusion.png", dpi=150); plt.close(fig)
            used = [feats[i] for i, v in enumerate(clf.feature_importances_) if v > 0]
            print("features the tree uses:", ", ".join(used))
        rows.append({"train": na, "test": nb, "features": setname, "n_train": len(a), "n_test": len(b),
                     "accuracy": round(acc, 4)})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a"); ap.add_argument("b")
    ap.add_argument("--out", default="data")
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rows = run(args.a, args.b, out) + run(args.b, args.a, out)
    summary = pd.DataFrame(rows)
    summary.to_csv(out / "results_summary.csv", index=False)
    print("\n" + summary.to_string(index=False))
    print(f"\nFigures and results_summary.csv written to {out}/")


if __name__ == "__main__":
    main()
