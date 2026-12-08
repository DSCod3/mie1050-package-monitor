# Update, Dec 8 evening: S3 and S4 (eight-class sheet)

For Camilo and Dhruv. Written after the two sessions in the grad lounge (floor, demo payload in the bay, no elastic band).

## Label matching

The old rule (the label takes the last event that ended before it was typed) attached about a dozen labels per
session to the wrong event, because the box was handled between events and the lid popped. `features.py --match robust`
uses time only: an event belongs to the first line typed after it started, `x` discards its whole window, and a
label takes the last event of its window that is not a bump. Two checks follow. A label moves to an earlier event
of its window, or is dropped, when the chosen event cannot be that label (a drop with no free fall, a held tilt
with no rotation, a lid event with no light). A motion label on an event where the light rose by more than 100
counts is dropped: the lid popped. Every decision is in `data/<session>_labelmatch.csv`.

| | S3 Camilo | S4 Dhruv |
|---|---|---|
| typed lines | 89 | 91 |
| labels used | 72 (68 after 4 lid pops) | 73 |
| `x` lines | 13 | 12 |
| typos ignored | 1 | 4 |
| no event in the window | 3 (all `toss`, an `x` was typed during the event) | 2 (the first two lines) |

Lid pops without the band: S3 lines 27 and 80 (`dropwalk`), 61 (`tipflip`), 82 (`drop30`), plus the attempts that
were typed `x` on the spot. For the demo: press the lid in firmly before the drop, or expect DROP and LID OPEN together.

## The frozen four-class tree on new conditions

Tree trained on S1 + S2 only (table, band, library), tested on the new room, floor, payload and a new operator.
`peek`, `tilt` and `opendim` are not four-class labels and are left out.

| Test session | Tree | Three if statements | Textbook events | Edge cases |
|---|---|---|---|---|
| S3 Camilo | 46 of 49 (93.9%) | 47 of 49 | 20 of 20 | 26 of 29 |
| S4 Dhruv (new operator) | 50 of 55 (90.9%) | 50 of 55 | 22 of 22 | 28 of 33 |

Errors on S4, the same for the tree and the rules: `drop5` read as NORMAL (2), `dropwalk` as NORMAL (1),
`tipback` as NORMAL (1), `shake` as DROP (1).

## Eight classes

`train_fine.py` on S1 to S4, 279 events. Tested on Dhruv (71 events), trained on Camilo's three sessions:

| | Accuracy on Dhruv |
|---|---|
| hand rules, no training | 54 of 71 (76.1%) |
| depth-5 tree | 55 of 71 (77.5%) |
| random forest | 56 of 71 (78.9%) |

That is a tie: two events apart on 71. Leaving out one session at a time, over all four sessions, the rules score
88.9% and the forest 86.4%. The learned model does not beat hand rules, and with 13 to 19 events for each new class
it had little to learn from.

Where they fail on Dhruv:
- `slam` read as NORMAL (3 or 4 of 4, every method): on this floor a slam peaks at 2.1 to 6.5 g, the same as a firm set-down.
- `peek` read as OPEN (rules 6 of 8, forest 3 of 8): in this room a 1 cm peek gave +93 to +1264 counts and a full opening +1296 to +1452. The +384 line came from a darker room.
- `drop5` and `dropwalk`: free fall of 0.05 to 0.13 s, at or under the 0.095 s line.
- `tipback`: a quick tip with no still moment at 90 degrees gives a tilt of 1 degree.

TOSS is found 13 of 13 by every method: the push before the fall is 2.5 to 3.5 g, against 1.0 to 1.4 g for a drop.

## Dark room

`opendim` (lid off, room lights out, screen light only): 5 of 5 gave no light event. The light rose by 10 counts at
most, under the 25-count detection line. The lid check does not work in the dark.

## For the live page

- Keep the tree and the rules live. `--fine` is there, and it is not better.
- New flag `--open-light N`: the light rise that counts as LID OPEN in this room. At setup, lift the lid 1 cm, then take
  it off, read both light rises on the page, and set N between them. Replaying S4 with `--open-light 1280` names 8 of 8
  peeks PEEK and 6 of 6 openings OPEN (1280 was chosen after looking at S3 and S4, so that is not a test).
