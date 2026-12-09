# Update, Dec 9: a bigger model, tested the same way

For Camilo and Dhruv. Question: the demo tree has three splits. Does a more complex model do better?

## What was added

- `train_fine.py`: a third learned model, extra trees (300 extremely randomised trees, `min_samples_leaf=2`, balanced class weights), next to
  the depth-5 tree and the random forest. All three use the same 15 features.
- `train_fine.py`: a paired test. Both classifiers score the same events, so the script counts the events only one of them gets right and runs
  an exact two-sided binomial (McNemar) test on those. "Beats" now needs p < 0.05. One standard error alone was too generous.
- `live_demo.py --fine`: when `--open-light` is set, the room's level decides PEEK or OPEN for the learned model too. A lid class with no light
  rise the detector could see falls back to the tree's answer.

## Eight classes (284 events)

| Model | New operator, Dhruv (73) | Leave one session out (284) | Train on Dhruv, test on Camilo (211) |
|---|---|---|---|
| Hand rules, no training | 56 (76.7%) | 89.1% | 93.4% |
| Depth-5 tree | 58 (79.5%) | 79.2% | 73.0% |
| Random forest, 300 trees | 58 (79.5%) | 85.9% | 67.3% |
| Extra trees, 300 trees | 60 (82.2%) | 87.3% | 72.5% |

Extra trees against the rules on Dhruv: 7 events only the model gets right, 3 only the rules, p = 0.34. Ahead, not significant.
Over 20 runs with other random seeds and leaf sizes it scored 59 to 62 of 73, always above the rules' 56.
Most of the gain is `peek`: the model had seen that room's light in S3, and the rules use a fixed +300 line.

Also tried once in a notebook, same split, default settings, not in the script: gradient boosting 61 of 73, logistic regression 56,
SVM (RBF) 53, k nearest neighbours (k = 5) 55. Leave one session out: 83% to 87%. None is clearly better.

## Four classes (251 events)

Trained on Camilo's three sessions, tested on Dhruv (56): depth 3, 4 and 5 trees 50, random forest 50 to 53, extra trees 51,
gradient boosting 50, logistic regression 50, SVM 51, kNN 51. The frozen depth-3 tree from S1 + S2 gets 51. More depth buys nothing
here: the three cues already separate the four classes, and the misses are physically ambiguous (a 5 cm drop, a hard set-down).

## Through the live engine

Dhruv's session replayed through `live_demo.py`, models trained on Camilo's sessions only, `--open-light 1280`:

| | Right, of 73 | Demo-type steps |
|---|---|---|
| Tree and rules (as tested Dec 8) | 53 | carry 3/5, tilt 8/8, peek 9/9, open 6/6, drop20 2/2, shake 4/5, toss shown as DROP |
| With `--fine` (extra trees names the finished event) | 61 | carry 4/5, tilt 7/8, peek 9/9, open 6/6, drop20 2/2, shake 4/5, toss 9/9 |

The whole difference is the nine tosses, which the rule path shows as DROP. `--fine` changes the label only after the event ends.
The early alerts (FREE FALL, TILTED, SNEAK PEEK, LID OPEN) still come from the tree's thresholds.

## Recommendation

The simple tree is enough for four classes. For eight classes the ensemble is the best learned model and is level with the hand rules.
`--fine` is safe to show if it passes the seven demo steps once on the real board in the room. If not, leave the flag off.
