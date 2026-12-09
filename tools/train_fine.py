#!/usr/bin/env python3
"""
MIE1050 project - the eight-class learned model (Group 9)

  python tools/train_fine.py data/S1_camilo_blue_all_features.csv data/S2_camilo_blue_features.csv \
                             data/S3_camilo_edge_features.csv data/S4_dhruv_edge_features.csv

The four-class tree (NORMAL, DROP, TIP, OPEN) can be replaced by three if statements. This script trains on
eight classes that overlap on any single feature, so that the boundaries have to be learned:

  NORMAL  carry, setdown, knock, ...          TIP    tipside, tipflip, tipslow, tipback
  DROP    drop10/20/30, drop5, dropsoft, ...  TILT   tilt (about 45 deg, held)
  TOSS    toss (thrown up and caught)         OPEN   open, openhold, opendim
  ROUGH   shake, slam                         PEEK   peek

It compares three things on data the model did not train on:
  rules    hand-written thresholds with round numbers, no training (the rule layer of the live page plus a
           physics rule for a toss: a push above 1.5 g just before the free fall)
  tree5    one decision tree, depth 5, on the 15 features
  forest   300 trees on the same features

Two tests:
  leave one session out    train on the other sessions, test on this one
  leave one operator out   train on everybody else, test on this person (needs two operators). The number
                           that decides is the operator with the least data: a new person the model never saw.

Then it trains the chosen model on all the data and saves it for the live page:
  python tools/live_demo.py --port COMx --fine

Writes to data/results/fine/: fine_model.joblib, fine_summary.json, fine_accuracy.png, fine_confusion.png,
fine_tree.txt and fine_predictions.csv.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import joblib
from math import comb
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import CLASS8, CLASSES8

FEATS = ["freefall_s", "peak_g", "tilt_max_deg", "motion_rms_g", "duration_s", "light_rise", "light_fall",
         "n_impacts", "ff_runs", "pre_motion_g", "settle_s", "tilt_deg", "launch_g", "impact_g", "tilt_time_s"]


def rules(f):
    """Hand thresholds, round numbers, in the order the live page applies them. No training."""
    out = np.full(len(f), "NORMAL", dtype=object)
    tilt = (f.tilt_max_deg > 35) & (f.tilt_time_s >= 2.0)
    peek = f.light_rise >= 25
    rough = (f.peak_g > 7) | (f.n_impacts >= 3)
    opened = f.light_rise > 300
    tip = f.tilt_max_deg > 60
    fall = f.freefall_s > 0.10
    out[tilt.values] = "TILT"; out[peek.values] = "PEEK"; out[rough.values] = "ROUGH"; out[opened.values] = "OPEN"; out[tip.values] = "TIP"
    out[(fall & (f.launch_g <= 1.5)).values] = "DROP"; out[(fall & (f.launch_g > 1.5)).values] = "TOSS"
    return out


MODELS = {
    "rules": None,
    "tree5": lambda: DecisionTreeClassifier(max_depth=5, min_samples_leaf=2, random_state=0, class_weight="balanced"),
    "forest": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=2, random_state=0, class_weight="balanced"),
    # extremely randomised trees: like the forest, but each split threshold is drawn at random, which smooths the class borders on small data
    "extra": lambda: ExtraTreesClassifier(n_estimators=300, min_samples_leaf=2, random_state=0, class_weight="balanced"),
}
LEARNED = ("tree5", "forest", "extra")


def mcnemar(ok_a, ok_b):
    """Paired test for two classifiers on the same events: exact two-sided binomial test on the events only one of them gets right."""
    only_a, only_b = int((ok_a & ~ok_b).sum()), int((~ok_a & ok_b).sum())
    n, k = only_a + only_b, min(only_a, only_b)
    p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0
    return only_a, only_b, p


def load(path):
    f = pd.read_csv(path)
    missing = [c for c in FEATS if c not in f.columns]
    if missing:
        raise SystemExit(f"{path}: columns {missing} are missing. Run tools/features.py on the recording again (the feature list grew on Dec 8).")
    f["cls8"] = f["label"].map(CLASS8)
    f = f[f["cls8"].isin(CLASSES8)].copy()
    name = Path(path).stem.replace("_features", "")
    parts = name.split("_")
    f["session"] = name
    f["operator"] = parts[1] if len(parts) > 1 else "unknown"
    return f


def held_out(data, group, name):
    """Predictions for every event from a model that did not see that event's group."""
    pred = pd.Series(index=data.index, dtype=object)
    for g in sorted(data[group].unique()):
        tr, te = data[data[group] != g], data[data[group] == g]
        if name == "rules":
            pred.loc[te.index] = rules(te)
        else:
            m = MODELS[name](); m.fit(tr[FEATS].values, tr["cls8"].values); pred.loc[te.index] = m.predict(te[FEATS].values)
    return pred


def main():
    ap = argparse.ArgumentParser(description="Train and test the eight-class model")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default="data/results/fine")
    ap.add_argument("--model", choices=["auto", "tree5", "forest", "extra"], default="auto", help="model to save for the live page (auto: the better one on held-out data)")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    data = pd.concat([load(p) for p in a.files], ignore_index=True)
    present = [c for c in CLASSES8 if (data.cls8 == c).any()]
    print(f"{len(data)} labelled events, {data.session.nunique()} sessions, operators: {', '.join(sorted(data.operator.unique()))}")
    print(pd.crosstab(data.session, data.cls8).reindex(columns=present).to_string())
    absent = [c for c in CLASSES8 if c not in present]
    if absent:
        print(f"\nNOTE: no events yet for {', '.join(absent)}. The model cannot predict a class it has never seen.")
    thin = [c for c in present if (data.cls8 == c).sum() < 8]
    if thin:
        print(f"NOTE: fewer than 8 events for {', '.join(thin)}. Treat their scores as rough.")

    tests = [("session", "leave one session out")]
    if data.operator.nunique() >= 2:
        tests.append(("operator", "leave one operator out"))
    else:
        print("NOTE: one operator only, so there is no new-person test yet.")
    summary = {"events": int(len(data)), "sessions": sorted(data.session.unique()), "classes": present, "features": FEATS, "tests": {}}
    preds = {}
    for group, title in tests:
        print(f"\n=== {title} ===")
        rows = {}
        for name in MODELS:
            p = held_out(data, group, name); preds[(group, name)] = p
            ok = (p == data.cls8)
            row = {g: round(100 * ok[data[group] == g].mean(), 1) for g in sorted(data[group].unique())}
            row["ALL"] = round(100 * ok.mean(), 1)
            rows[name] = row
        tab = pd.DataFrame(rows).T
        print(tab.to_string())
        summary["tests"][group] = rows
        recall = pd.DataFrame({name: {c: round(100 * (preds[(group, name)][data.cls8 == c] == c).mean(), 0) for c in present} for name in MODELS})
        recall.insert(0, "n", [int((data.cls8 == c).sum()) for c in present])
        print("\nper class, % of its events found:"); print(recall.to_string())
        summary["tests"][group + "_recall"] = recall.to_dict()

    key = "operator" if data.operator.nunique() >= 2 else "session"
    # the number that decides: with two operators, the one with the least data is "the new person" (the model trains on everybody else)
    col = data.operator.value_counts().idxmin() if key == "operator" else "ALL"
    score = {n: summary["tests"][key][n][col] for n in MODELS}
    best = a.model if a.model != "auto" else max(LEARNED, key=lambda n: score[n])
    n_test = int((data.operator == col).sum()) if key == "operator" else len(data)
    se = 100 * np.sqrt(score["rules"] / 100 * (1 - score["rules"] / 100) / n_test)       # one standard error of an accuracy on n_test events
    diff = score[best] - score["rules"]
    # the same events are scored by both, so the fair test is paired: count the events only one of the two gets right
    mask = (data.operator == col).values if key == "operator" else np.ones(len(data), bool)
    truth = data.cls8.values[mask]
    only_m, only_r, pval = mcnemar(preds[(key, best)][mask] == truth, preds[(key, "rules")][mask] == truth)
    verdict = ("learned_better" if diff > 0 else "rules_better") if pval < 0.05 else ("tie" if abs(diff) <= se else ("learned_ahead" if diff > 0 else "rules_ahead"))
    wins = verdict == "learned_better"
    print(f"\nHeld-out accuracy ({'new operator: ' + col if key == 'operator' else 'new session'}): " + ", ".join(f"{n} {v}%" for n, v in score.items()))
    print(f"Saved model: {best}. {diff:+.1f} points against the hand rules on {n_test} events (one standard error is about {se:.1f} points). "
          f"Paired: {only_m} events only the model gets right, {only_r} only the rules, exact p = {pval:.2f}. " +
          {"learned_better": "It beats the hand rules (p < 0.05).",
           "learned_ahead": "It is AHEAD of the hand rules, but not significantly: report it as promising, not proven. It was also the best of several models tried on this same test.",
           "tie": "That is a TIE: the difference is inside the noise.",
           "rules_ahead": "The hand rules are ahead, not significantly.",
           "rules_better": "It does NOT beat the hand rules (p < 0.05)."}[verdict])

    final = MODELS[best](); final.fit(data[FEATS].values, data["cls8"].values)
    joblib.dump({"model": final, "kind": best, "features": FEATS, "classes": list(final.classes_), "trained_on": sorted(data.session.unique()),
                 "held_out": score, "test": key, "tested_on": col}, out / "fine_model.joblib")
    tree = MODELS["tree5"](); tree.fit(data[FEATS].values, data["cls8"].values)
    (out / "fine_tree.txt").write_text(export_text(tree, feature_names=FEATS, decimals=3))
    n_leaves, used = tree.get_n_leaves(), sorted({FEATS[i] for i in tree.tree_.feature if i >= 0})
    print(f"\nDepth-5 tree on all data: {n_leaves} leaves, uses {len(used)} features: {', '.join(used)}  (text in {out / 'fine_tree.txt'})")
    if best in ("forest", "extra"):
        imp = pd.Series(final.feature_importances_, index=FEATS).sort_values(ascending=False)
        print(f"{best} feature importance: " + ", ".join(f"{k} {v:.2f}" for k, v in imp.head(8).items()))
        summary["importance"] = {k: round(float(v), 3) for k, v in imp.items()}
    summary.update(paired=dict(only_model=only_m, only_rules=only_r, p=round(pval, 3)), saved_model=best, held_out=score, test=key, tested_on=col, learned_beats_rules=bool(wins), verdict=verdict, n_test=n_test, standard_error=round(float(se), 1), tree_leaves=int(n_leaves), tree_features=used)
    (out / "fine_summary.json").write_text(json.dumps(summary, indent=1))
    data.assign(**{f"{g}_{n}": p for (g, n), p in preds.items()})[["session", "operator", "label", "cls8"] + [f"{g}_{n}" for (g, n) in preds]].to_csv(out / "fine_predictions.csv", index=False)

    groups = sorted(data[key].unique()) + ["ALL"]
    fig, ax = plt.subplots(figsize=(10, 4.6)); w = 0.2
    for j, (name, col) in enumerate(zip(MODELS, ("#A9A69F", "#1F5FBF", "#A9772F", "#C5281C"))):
        vals = [summary["tests"][key][name][g] for g in groups]
        b = ax.bar(np.arange(len(groups)) + (j - 1.5) * w, vals, w, label={"rules": "hand rules (no training)", "tree5": "depth-5 tree", "forest": "random forest (300 trees)", "extra": "extra trees (300 trees)"}[name], color=col)
        for r, v in zip(b, vals):
            ax.text(r.get_x() + r.get_width() / 2, v + 1, f"{v:.0f}", ha="center", fontsize=9)
    ax.set_xticks(range(len(groups))); ax.set_xticklabels([f"tested on\n{g}" for g in groups[:-1]] + ["all held-out\nevents"])
    ax.set_ylim(0, 115); ax.set_ylabel("accuracy on unseen data (%)"); ax.legend(loc="lower right", fontsize=9)
    ax.set_title(f"Eight classes, {'leave one operator out' if key == 'operator' else 'leave one session out'}", loc="left")
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig(out / "fine_accuracy.png", dpi=150); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.6))
    for ax, name in zip(axes, ("rules", best)):
        cm = confusion_matrix(data.cls8, preds[(key, name)], labels=present)
        ConfusionMatrixDisplay(cm, display_labels=present).plot(ax=ax, cmap="Blues", colorbar=False, xticks_rotation=45)
        ax.set_title(f"{name}: {score[name]}% on held-out events")
    fig.tight_layout(); fig.savefig(out / "fine_confusion.png", dpi=150); plt.close(fig)
    print(f"figures and model in {out}/")


if __name__ == "__main__":
    main()
