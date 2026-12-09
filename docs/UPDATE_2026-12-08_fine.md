# Update, Dec 8 evening: S3 and S4 (eight-class sheet)

For Camilo and Dhruv. Written after the two sessions in the grad lounge (floor, demo payload in the bay, no elastic band).

## Label matching

Camilo's `_fixes.csv` files are applied as they are. On top of them, `features.py --match robust` replaces the old
rule (the label takes the last event that ended before it was typed), which breaks when the box is handled between
events. Each typed line looks at the events that started before it and that no earlier line has taken. It prefers
events that had ended when it was typed (0.5 s of grace), takes the last one that is not a bump, and moves or drops
a label only when the event cannot be that label (a drop with no free fall, a held tilt with no rotation, a lid
event with no light). Every decision is in `data/<session>_labelmatch.csv`.

Against the old rule with the same fixes:
- S4: the same 75 labels on the same 75 events.
- S3: 64 labels the same. Four more are recovered: `openhold` (event 29) and `tilt` (events 71, 95), typed a few
  hundredths of a second before the detector closed the event, and one `tilt` that an `x` had swallowed. Two moved
  to the right event: `carry` from a 0.8 s bump (85) to the 9.6 s carry (84), and `toss` from event 18 to event 19,
  which ended as the label was typed.

### Camilo's fixes, line by line

`data/S3_camilo_fine_fixes.csv` (5 lines) and `data/S4_dhruv_fine_fixes.csv` (4 lines) are read before any matching,
and each fixed line carries its reason into the `fix` column of the audit file. All nine land where the fix says:

| Session | Typed | Fixed to | Result |
|---|---|---|---|
| S3 | `dropo30` | `drop30` | event 129 (free fall 0.21 s), the lid lifted, +117 |
| S3 | `drop30` (retyped) | `x` | bump 131 discarded, event 129 keeps its label |
| S3 | `dropwalk` | `x` | merged event 44 (+828) discarded, with bump 43 |
| S3 | `toss` | `x` | nothing left to take, event 44 is already out |
| S3 | `tipslow` | `x` | events 133 and 134 out of training (discarded, not re-targeted) |
| S4 | `tosstoss` | `toss` | event 40 (free fall 0.42 s) |
| S4 | `peekx` | `peek` | event 41 (light +201) |
| S4 | `dropsoftdropsoft` | `dropsoft` | event 76 (free fall 0.21 s) |
| S4 | `dropsoft` (retyped) | `x` | bump 77 discarded |

Result: S3 68 events in eight classes plus 3 `opendim`, S4 73 plus 2. With S1 and S2: 284 events.

Lid lifts without the band, kept as labelled (Camilo's note): S3 `dropwalk` +409, `drop30` +117, `tipflip` +174,
and the merged event 44 (+828, discarded). None in S4. For the demo: press the lid in firmly before the drop, or
expect DROP and LID OPEN together.

## The frozen four-class tree on new conditions

Tree trained on S1 + S2 only (table, band, library), tested on the new room, floor, payload and a new operator.
`peek`, `tilt` and `opendim` are not four-class labels and are left out.

| Test session | Tree | Three if statements | Textbook events | Edge cases |
|---|---|---|---|---|
| S3 Camilo | 49 of 52 (94.2%) | 50 of 52 | 22 of 22 | 27 of 30 |
| S4 Dhruv (new operator) | 51 of 56 (91.1%) | 51 of 56 | 22 of 22 | 29 of 34 |

Errors on S4, the same for the tree and the rules: `drop5` read as NORMAL (2), `dropwalk` as NORMAL (1),
`tipback` as NORMAL (1), `shake` as DROP (1).

## Eight classes

`train_fine.py` on S1 to S4, 284 events. Tested on Dhruv (73 events), trained on Camilo's three sessions:

| | Accuracy on Dhruv |
|---|---|
| hand rules, no training | 56 of 73 (76.7%) |
| depth-5 tree | 58 of 73 (79.5%) |
| random forest | 58 of 73 (79.5%) |

That is a tie: two events apart on 73, with a standard error of about 5 points. Leaving out one session at a time
over all four sessions, the rules score 89.1%, the forest 85.9% and the tree 79.2%. The learned model does not beat
hand rules. It had 15 to 19 events for each new class to learn from.

Where they fail on Dhruv:
- `slam` read as NORMAL (3 or 4 of 4, every method): on this floor a slam peaks at 2.1 to 6.5 g, the same as a firm set-down.
- `peek` read as OPEN (rules 6 of 9, forest 3 of 9, tree 0): in this room a 1 cm peek gave +93 to +1264 counts and a full
  opening +1296 to +1452. The +384 line came from a darker room.
- `drop5` and `dropwalk`: free fall of 0.05 to 0.13 s, at or under the 0.095 s line.
- `tipback`: a quick tip with no still moment at 90 degrees gives a tilt of 1 degree.

TOSS is found 15 of 15 by every method: the push before the fall is 2.5 to 3.5 g, against 1.0 to 1.4 g for a drop.

## Dark room

`opendim` (lid off, room lights out, screen light only): 5 of 5 gave no light event. The light rose by 10 counts at
most, under the 25-count detection line. The lid check does not work in the dark.

## For the live page

- Keep the tree and the rules live. `--fine` is there, and it is not better.
- New flag `--open-light N`: the light rise that counts as LID OPEN in this room. At setup, lift the lid 1 cm, then take
  it off, read both light rises on the page, and set N between them. Replaying S4 with `--open-light 1280` names every
  peek PEEK and every opening OPEN (1280 was chosen after looking at S3 and S4, so that is not a test).
