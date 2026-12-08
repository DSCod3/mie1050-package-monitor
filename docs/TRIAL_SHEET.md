# Trial sheet

Group 9, MIE1050 project. Print this page or keep it open beside the laptop.

## Rules for every event

1. **One base for everything:** the mat (laptop sleeve) on the table, right under the height marks on the wall. The box rests on the base before and after every event, always facing the same way, so it is never turned or carried back between events. Only `stairs` leaves the base (lab notebook, entry 8).
2. The box is sealed, on the base, and still for 3 s before the event starts.
3. Do one event only.
4. Put the box down on the base and wait 3 s without touching it (the detector needs 3 s still to learn the new light level).
5. The person at the laptop types the label and presses ENTER. Type `x` instead if the event went wrong, then repeat it.
6. After any OPEN event, check that the lid is fully seated before the next event.
7. Keep one elastic band around the box and over the lid for every event, and the board LED covered with black tape. The band is **not** part of an OPEN event (lab notebook, entries 6 and 7). For `open` and `openquiet`:
   1. Take the band off calmly, set the box down, wait about 3 s, type `band`.
   2. The event: take the lid off without moving the box, about 3 s off, put it back. Wait about 3 s, type `open` (or `openquiet`).
   3. Put the band back on calmly, set the box down, wait about 3 s, type `band`.
8. Drops are flat, onto the mat, 30 cm at most. Stop the session if the lid pops off twice or anything rattles loose.
9. Every movement gets a line. Any movement that is not on the sheet (walking back from the stairs, moving the box, fixing the cable) gets `x`, so a later label cannot take it.

## Labels

| Label | Class | What to do |
|---|---|---|
| `carry` | NORMAL | Pick up from the base, walk a loop of about 10 steps at normal pace, put it back on the base gently. |
| `setdown` | NORMAL | Lift about 20 cm and set down firmly on the table, the way a courier would. No free fall. |
| `stairs` | NORMAL | Carry up or down one flight of stairs, put down gently. Type `stairs`. Carry it back to the base, wait 3 s, type `x`. |
| `clap` | NORMAL | Box stays on the table. Clap twice about 30 cm above it, or drop a book beside it. |
| `bright` | NORMAL | Box stays closed. Shine a phone flashlight over the lid and the USB side for 3 s. With the blue box this makes no event (no light gets in); type `bright` anyway, it is ignored. |
| `drop10` | DROP | Flat drop onto the base from 10 cm (bottom of box to mat, measured with the tape on the wall). |
| `drop20` | DROP | Flat drop onto the mat from 20 cm. |
| `drop30` | DROP | Flat drop onto the mat from 30 cm. This is the highest drop allowed. |
| `dropedge` | DROP | Drop from 20 cm so one bottom edge lands first. If the box topples onto a side, do not type yet: stand it back up calmly on the base, wait 3 s, then type `dropedge` (the whole thing is one DROP event). |
| `tipside` | TIP | Tip the box onto a side face and leave it there for 3 s, then stand it back up. Any side except the USB cable side; use a different side each time. |
| `tipflip` | TIP | Turn the box upside down, leave it for 3 s, then turn it back. |
| `open` | OPEN | Box stays on the table. Lift the lid fully off for 3 s, put it back, press it down. |
| `openquiet` | OPEN | Same, but lift the lid off as slowly and quietly as you can. Not the same as `open`: check which one is next. |
| `hold` | NORMAL | Nothing. Box sealed and untouched for 60 s. Used for the baselines. |
| `band` | NORMAL | Taking the elastic band off before an OPEN event, or putting it back after. Not in the order tables: two per OPEN (rule 6). |

Session totals: 25 NORMAL, 15 DROP, 10 TIP, 10 OPEN = 60 events, plus 20 `band` events (NORMAL) around the 10 OPEN events. A session takes about 45 to 55 minutes.

## Session 1 (`--test S1_<name>`)

Start with one `hold` (60 s sealed and still). Then follow the order below. Tick each one off.

| # | Label | Done | # | Label | Done | # | Label | Done |
|---|---|---|---|---|---|---|---|---|
| 1 | `clap` |   | 21 | `clap` |   | 41 | `setdown` |   |
| 2 | `drop20` |   | 22 | `bright` |   | 42 | `clap` |   |
| 3 | `clap` |   | 23 | `dropedge` |   | 43 | `open` |   |
| 4 | `tipside` |   | 24 | `stairs` |   | 44 | `carry` |   |
| 5 | `setdown` |   | 25 | `bright` |   | 45 | `openquiet` |   |
| 6 | `open` |   | 26 | `drop20` |   | 46 | `dropedge` |   |
| 7 | `tipside` |   | 27 | `tipside` |   | 47 | `tipside` |   |
| 8 | `open` |   | 28 | `carry` |   | 48 | `drop20` |   |
| 9 | `drop10` |   | 29 | `openquiet` |   | 49 | `open` |   |
| 10 | `tipflip` |   | 30 | `tipside` |   | 50 | `setdown` |   |
| 11 | `setdown` |   | 31 | `carry` |   | 51 | `setdown` |   |
| 12 | `stairs` |   | 32 | `carry` |   | 52 | `drop30` |   |
| 13 | `tipflip` |   | 33 | `carry` |   | 53 | `drop20` |   |
| 14 | `bright` |   | 34 | `carry` |   | 54 | `openquiet` |   |
| 15 | `drop30` |   | 35 | `setdown` |   | 55 | `drop20` |   |
| 16 | `stairs` |   | 36 | `tipside` |   | 56 | `tipflip` |   |
| 17 | `tipflip` |   | 37 | `drop10` |   | 57 | `open` |   |
| 18 | `drop10` |   | 38 | `carry` |   | 58 | `drop30` |   |
| 19 | `stairs` |   | 39 | `drop30` |   | 59 | `open` |   |
| 20 | `open` |   | 40 | `carry` |   | 60 | `drop10` |   |

## Session 2, a different day, a different person handling the box (`--test S2_<name>`)

Start with one `hold` (60 s sealed and still). Then follow the order below. Tick each one off.

| # | Label | Done | # | Label | Done | # | Label | Done |
|---|---|---|---|---|---|---|---|---|
| 1 | `carry` |   | 21 | `drop20` |   | 41 | `open` |   |
| 2 | `tipflip` |   | 22 | `drop30` |   | 42 | `open` |   |
| 3 | `tipside` |   | 23 | `stairs` |   | 43 | `stairs` |   |
| 4 | `setdown` |   | 24 | `tipside` |   | 44 | `tipside` |   |
| 5 | `carry` |   | 25 | `stairs` |   | 45 | `drop10` |   |
| 6 | `clap` |   | 26 | `open` |   | 46 | `carry` |   |
| 7 | `open` |   | 27 | `drop30` |   | 47 | `carry` |   |
| 8 | `bright` |   | 28 | `drop20` |   | 48 | `carry` |   |
| 9 | `stairs` |   | 29 | `open` |   | 49 | `drop10` |   |
| 10 | `drop20` |   | 30 | `setdown` |   | 50 | `drop10` |   |
| 11 | `openquiet` |   | 31 | `tipflip` |   | 51 | `openquiet` |   |
| 12 | `tipflip` |   | 32 | `drop10` |   | 52 | `drop20` |   |
| 13 | `dropedge` |   | 33 | `tipside` |   | 53 | `carry` |   |
| 14 | `tipside` |   | 34 | `setdown` |   | 54 | `clap` |   |
| 15 | `openquiet` |   | 35 | `tipside` |   | 55 | `open` |   |
| 16 | `clap` |   | 36 | `setdown` |   | 56 | `open` |   |
| 17 | `carry` |   | 37 | `tipflip` |   | 57 | `dropedge` |   |
| 18 | `bright` |   | 38 | `drop30` |   | 58 | `bright` |   |
| 19 | `setdown` |   | 39 | `clap` |   | 59 | `carry` |   |
| 20 | `setdown` |   | 40 | `drop20` |   | 60 | `drop30` |   |

## Blind session (`--test BLIND_1 --blind`)

Twelve events, three per class, done after the classifier is frozen.

1. The person handling the box writes their own order of 12 on paper (3 NORMAL, 3 DROP, 3 TIP, 3 OPEN, any sub-type) and does not show it.
2. The person at the laptop types only the event number (1 to 12) after each event.
3. Afterwards, copy the paper order into `data/blind_key_BLIND_1.csv` with columns `event,label`. Score the board's decisions against it.

## Edge-case session (`--test S3_<name>_edge`, added Dec 8)

Why: on the clean S1 and S2 events three round-number if statements score 100%, so the tree is not needed
there. These events are harder versions of the four classes. They show where single thresholds break, and
`tools/compare_models.py` then compares the hand rules with the learned models on them.

Same rules as before: start and end on the base, 3 s still before and after, type the label after the event,
`x` after anything that is not on the sheet. Band off before the session (these events do not use the band),
except for `peek`, `openhold` and `opendim`, where the band is already off.

| Label | Class | How to do it |
|---|---|---|
| `dropsoft` | DROP | Drop 20 cm onto a folded jacket or a pillow on the base |
| `drop5` | DROP | Drop 5 cm onto the base |
| `dropwalk` | DROP | Walk three steps with the box, drop it 20 cm onto the base without stopping first |
| `toss` | DROP | Toss it up about 15 cm and catch it, then put it down gently |
| `slam` | NORMAL (rule: ROUGH) | Put it down hard, from the hand, without letting go |
| `shake` | NORMAL (rule: ROUGH) | Lift it and shake it up and down hard for 2 s, put it down gently |
| `knock` | NORMAL | Knock twice on the table next to the box. If no event is detected the label is not used: that is fine |
| `tipslow` | TIP | Lay it on its side slowly, taking about 5 s, leave it 3 s, stand it back up |
| `tipback` | TIP | Tip it onto its side and straight back up, within 2 s |
| `openhold` | OPEN | Pick the box up and take the lid off while holding it, lid back on, put it down |
| `opendim` | OPEN | Room lights off (screen light only), lid off 3 s, lid on |
| `peek` | PEEK (rule) | Lift one edge of the lid about 1 cm for 3 s, close it |
| `tilt` | TILT (rule) | Tilt the box to about 45 degrees, hold 3 s, set it flat |

`peek` and `tilt` test the live-demo rules. `train_tree.py` and `compare_models.py` ignore them.
`slam` and `shake` are NORMAL for the four-class comparison, and the live page should show them as ROUGH HANDLING.

Order (seed 8, 3 of each case plus 6 clean events):

| # | Label | Done | # | Label | Done | # | Label | Done |
|---|---|---|---|---|---|---|---|---|
| 1 | `toss` |   | 16 | `open` |   | 31 | `tilt` |   |
| 2 | `drop5` |   | 17 | `tipslow` |   | 32 | `openhold` |   |
| 3 | `opendim` |   | 18 | `peek` |   | 33 | `dropsoft` |   |
| 4 | `tipside` |   | 19 | `shake` |   | 34 | `tipback` |   |
| 5 | `tipslow` |   | 20 | `tilt` |   | 35 | `slam` |   |
| 6 | `tilt` |   | 21 | `dropsoft` |   | 36 | `opendim` |   |
| 7 | `knock` |   | 22 | `dropwalk` |   | 37 | `shake` |   |
| 8 | `knock` |   | 23 | `openhold` |   | 38 | `drop20` |   |
| 9 | `peek` |   | 24 | `carry` |   | 39 | `drop5` |   |
| 10 | `tipback` |   | 25 | `openhold` |   | 40 | `dropsoft` |   |
| 11 | `shake` |   | 26 | `dropwalk` |   | 41 | `slam` |   |
| 12 | `drop5` |   | 27 | `knock` |   | 42 | `dropwalk` |   |
| 13 | `toss` |   | 28 | `opendim` |   | 43 | `tipback` |   |
| 14 | `peek` |   | 29 | `setdown` |   | 44 | `tipslow` |   |
| 15 | `toss` |   | 30 | `carry` |   | 45 | `slam` |   |

Afterwards:

```
python tools/features.py data/S3_<name>_edge.csv --plot
python tools/compare_models.py data/S1_camilo_blue_all_features.csv data/S2_camilo_blue_features.csv data/S3_<name>_edge_features.csv
python tools/live_demo.py --replay data/S3_<name>_edge.csv --speed 4      # ticks and crosses for the live page
```

A second operator (S4, Dhruv) repeating this sheet gives the test that matters most: a person the models never saw.
