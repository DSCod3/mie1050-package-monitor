# Lab notebook

Group 9, MIE1050. Problems found while building and testing the package monitor, what we thought was happening, what we tried, and what fixed it. Written to be reused in the report (methods, limitations, design changes).

**How to add an entry:** newest at the bottom. Use the same headings. Name the recordings in `data/` that show the problem. Write numbers, not "a lot". Keep the wrong guesses: they show how we found the cause.

Light values are raw counts from the light channel in `package_logger.ino` (higher = brighter). Acceleration is |a| in g.

## Index

| # | Date | Topic | Status |
|---|---|---|---|
| 1 | Dec 1 | Light passes through the walls of the printed box | Fixed by the blue PLA box (entry 9) |
| 2 | Dec 1-2 | Blue LED on the board lights the inside of the box | Fixed (LED taped) |
| 3 | Dec 1 | Mistyped labels shifted labels in `features.py` | Fixed |
| 4 | Dec 1 | New tools: `train_tree.py` and `export_model.py` | Done, tested on synthetic data |
| 5 | Dec 1-2 | No elastic band to hold the lid | Fixed (band found, drop-tested) |
| 6 | Dec 2 | OPEN event split in two by the band (label on the wrong half) | Worked around: band handled outside the OPEN event. MERGE_S set to 2.0 on Dec 6 (entry 10) |
| 7 | Dec 2-5 | Label the band steps as `band` (NORMAL), and stop labels taking old events | Applied Dec 5 (option B), tested on LEAK files |
| 8 | Dec 5 | S1 with the white box: the detector locks when the box rests in a new place | Fixed in `features.py` (settling rule). Must be ported to the board |
| 9 | Dec 5 | Light test of the blue PLA box (`LEAK_2_bedroom`) | Passed: flashlight 0 counts, lid off +548 |
| 10 | Dec 5-6 | S1 with the blue box: USB disconnect, toppled dropedge, split openquiet | Session joined from 2 parts; MERGE_S = 2.0; dropedge rule in the protocol |
| 11 | Dec 6 | S2 with the blue box (Gerstein Library) and the S1 -> S2 test | S1 -> S2: 100% fusion, 97.2% accel only |

---

## 1. Light passes through the walls of the printed box

**Date:** Dec 1, 2026 · **Who:** Camilo (with Claude) · **Box:** printed box draft A, no tape · **Status:** open

### What we saw

1. With the box closed and still, the light reading depended on the room:

   | Room | Box closed |
   |---|---|
   | Bedroom, low light | 822 (noise ±1) |
   | Living room | 1,008 (noise ±6) |

   That is +186 counts only from moving the closed box to a brighter room, almost the same as the +190 Dhruv measured for "lid off" on Nov 29.

2. `LEAK_0_livingroom` (closed box, then flashlight, then lid off):

   | Moment | Light | Change from rest |
   |---|---|---|
   | Closed, still | about 1,000 to 1,030 (slow drift of ±15) | 0 |
   | Phone flashlight on the lid seam and USB side | up to 1,448 | **+430** |
   | Hand near the box (shadow) | about 935 | −90 |
   | Lid off | 1,277 | **+245** |
   | Putting the lid back (shadow) | about 903 | −120 |

   `features.py` on this file: `bright` event light_rise = 438, `open` event light_rise = 253.

3. `LEAK_0_bedroom` (same test, low light): flashlight **+557**, lid off **−56** (see entry 2 for why it went down), hand shadow down to −280.

### What we thought

- First idea (from `docs/HANDOFF.md`): light leaks through the lid seam and the USB cable gap, so black tape under the lid would fix it.
- The room-to-room change with the lid closed did not fit that idea. The flashlight raised the reading even when it was not pointed at the seam. Our new idea: the printed PLA is thin and slightly translucent, so light goes through the walls and the lid themselves.

### What it means for the classifier

- The flashlight on a **closed** box (`bright`, a NORMAL event) gives a bigger light_rise than really **opening** the box. With this box the tree would confuse `bright` with `open`.
- The detector learns the light rest level while the box is still, so slow changes are absorbed. But in `carry` and `stairs` the box moves between rooms **during** the event, so light_rise can jump in a NORMAL event.
- Hand shadows show up as light_fall (−90 to −280). This is real and the same in every session, so it is fine to keep it as a feature.

### What we tried / decided

- Tape only on the lid (the HANDOFF plan) will probably not be enough, because the walls also pass light.
- Options we discussed: aluminium foil on the **outside** of the box (not inside: it conducts and could short the board), or a black PLA box.
- **Decision:** Dhruv plans to print a new box in black PLA. Camilo records session 1 on Dec 1-2 with the current box (no wall shielding) on purpose, so we can compare both boxes in the report.

### Evidence

`data/LEAK_0_livingroom.csv`, `data/LEAK_0_bedroom.csv` (both: box draft A, no tape, no band, LED **not** covered).

### For the report

Design iteration: a 3D-printed enclosure is not automatically opaque. Show the flashlight vs lid-off numbers. Compare with the black PLA box once it exists (same LEAK test).

### To do

- [ ] Same LEAK test on the black PLA box (closed in a bright room should stay near the dark level).

**Update Dec 3:** the new box Dhruv printed is **blue** PLA, not black. Camilo received it on Dec 3. By eye, it blocks outside light much better than draft A. Not measured yet: run the LEAK test on it on Dec 4 (LED taped), and use `--box "blue PLA box, LED taped"` for every recording with it. Recording moved from the night of Dec 3 to Dec 4.

---

## 2. Blue LED on the board lights the inside of the box

**Date:** Dec 1-2, 2026 (night) · **Who:** Camilo (with Claude) · **Status:** fixed

### What we saw

In `LEAK_0_bedroom` (low light), taking the lid **off** made the light go **down** (810 → 754, −56). If the box were simply a dark box, opening it should always make the light go up.

### What we thought, and the tests

**Idea A: something inside the box makes light** (screen or LED), it bounces off the lid onto the sensor, and opening the lid removes the bounce.

**Test 1, room light on/off, lid closed, LED not covered** (live reading, not saved):

| Room light | Light |
|---|---|
| On | 830 |
| Off | 754 |
| On again | 830 |

We first read this as "the light comes from outside" because the reading dropped when the room went dark, and 754 looked like the sensor's dark level. **This was wrong**: 754 was not the dark level.

**Idea B (wrong):** the translucent lid works like a diffuser that collects room light, so a closed box looks brighter than an open one in a dim room.

Camilo then pointed out a **blue LED** on the board.

**Test 2, room fully dark, lid closed → lid off → lid closed, LED not covered** (live reading):

| Box | Light |
|---|---|
| Closed | 752 |
| Lid off (held away) | **451** |
| Closed again | 753 |

With no room light, opening the lid still dropped the reading by 300. The only light source left was the LED. So Idea A was right: the LED light reflects off the inside of the lid and adds about +300 counts.

**Test 3, same as test 2, after covering the LED with black tape** (live reading):

| Box | LED uncovered | LED covered |
|---|---|---|
| Closed | 752 | **119** |
| Lid off | 451 | **332** |
| Change when opening | −300 (down) | **+213 (up)** |

Note: the room was dark but the laptop screen was on, which is probably the light that gave 332 with the lid off.

### Explanation

When the lid comes off, two things happen together: the LED reflection is lost (about −300) and room light comes in (+ whatever the room has). So the sign of the change depended on the room:

| Room | Lid closed | Lid off | Change (LED uncovered) |
|---|---|---|---|
| Living room | about 1,030 | 1,277 | +245 |
| Bedroom, low light | 810 | 754 | −56 |
| Dark room | 752 | 451 | −300 |

An OPEN event could look like a rise or a fall depending on the room. A black box would **not** fix this, because the LED is inside.

### Fix

A small piece of black electrical tape over the blue LED (not over the light sensor). The closed box now reads 119 in the dark, and opening the lid makes the reading go up.

This also explains why Camilo's closed-box reading (822) was different from Dhruv's (about 1,257 on Nov 29): both included the LED reflection plus room light leaking through the walls.

### Limits that remain

- In a fully dark room, opening the lid lets in no light, so a light sensor cannot see it. The demo room must have the lights on.
- Walls still pass room light (entry 1).

### Evidence

`data/LEAK_0_bedroom.csv` (sign flip). Tests 1-3 were live readings and were not saved.

**Saved "after" recording, `data/LEAK_1_bedroom.csv`** (Dec 2, 13:33, LED covered, elastic band on):

| Moment | Light | Change from rest |
|---|---|---|
| Closed, still | 375 (noise ±1) | 0 |
| Flashlight on seam and USB side | up to 1,407 | **+1,030** |
| Lid off | 827 | **+452 (up)** |
| Hand shadow | down to about 300 | −75 |

Compared with `LEAK_0_bedroom` (−56 when opening), opening the lid now makes the light go **up**. Careful when comparing the closed level: LEAK_0_bedroom was recorded at night (23:00) and LEAK_1_bedroom in the day (13:33), so room light was different. The 375 closed level (vs 119 in the dark room) is daylight passing through the walls (entry 1). The flashlight still passes through the walls (+1,030), so `bright` vs `open` is still a problem until the box is opaque.

**Saved "after" recording, `data/LEAK_1_livingroom.csv`** (Dec 2, 13:59, daylight from the window, LED covered, band on, new OPEN protocol from entry 6):

| | `LEAK_0_livingroom` (night, lamps, LED uncovered) | `LEAK_1_livingroom` (day, LED covered) |
|---|---|---|
| Closed, still | about 1,030 | 900 |
| Flashlight | +430 | +532 |
| Lid off | +245 | **+426** |
| Flashlight / lid off | 1.8x | 1.25x |

Opening now gives a much stronger signal, but the flashlight through the walls is still larger than a real opening. Absolute levels are not comparable (night with lamps vs daylight).

### Summary of all four LEAK recordings

| Recording | Room | LED | Closed | Flashlight | Lid off |
|---|---|---|---|---|---|
| `LEAK_0_livingroom` | living room, night | uncovered | ~1,030 | +430 | +245 |
| `LEAK_0_bedroom` | bedroom low light, night | uncovered | 810 | +557 | **−56** |
| `LEAK_1_bedroom` | bedroom low light, day | covered | 375 | +1,030 | +452 |
| `LEAK_1_livingroom` | living room, day | covered | 900 | +532 | +426 |

### For the report

Good example of debugging by elimination: a wrong first conclusion, a test with every other light source removed, then a fix that changed the closed-box level from 752 to 119. The LED must stay covered in every box from now on, including the black PLA box and the demo.

### To do

- [x] Record `LEAK_1_bedroom` with the LED covered.
- [x] Record `LEAK_1_livingroom` with the LED covered.
- [ ] Cover the LED in the black PLA box too (Dhruv).
- [ ] Check if any other LED on the board turns on (power, TX/RX) and also reaches the sensor.

---

## 3. Mistyped labels shifted labels in `features.py`

**Date:** Dec 1, 2026 · **Who:** Claude, found on Camilo's recording · **Status:** fixed

### What we saw

In `LEAK_0_livingroom`, Camilo typed `opne` by mistake. `capture.py` warned "not a known label" and Camilo typed `open` again. But `data/LEAK_0_livingroom_events.csv` still contains the `opne` line.

### Cause

`capture.py` writes every typed line to `_events.csv` **before** it checks the label. In `features.py`, `attach_labels` gives each line the last detected event that ended before it. So `opne` took the lid-off event and the correct `open` line found no event. In a 60-event session, one typo could move labels onto the wrong events.

### Fix

In `tools/features.py`, `attach_labels`: a line whose first word is not a known label, not `x` and not a number is skipped, with a NOTE ("not a known label, ignored"). `capture.py` is unchanged.

### Test

`features.py` on a copy of `LEAK_0_livingroom`: 2 events detected (flashlight and lid off), labelled `bright` and `open`, and the `opne` line was reported in a NOTE.

---

## 4. New tools: `train_tree.py` and `export_model.py`

**Date:** Dec 1, 2026 · **Who:** Claude · **Status:** done, tested on synthetic data only

`docs/HANDOFF.md` asks for `export_model.py`, which was not in the repository.

- `tools/train_tree.py A_features.csv B_features.csv`: depth-3 tree (class_weight balanced, random_state 0). Trains on A, tests on B, then swaps. Runs once with the 7 fusion features and once with the 5 accelerometer-only features. Prints confusion matrices and saves PNGs (confusion matrices, fusion trees) and `results_summary.csv`.
- `tools/export_model.py *_features.csv`: trains the fusion tree on all given files and writes `firmware/package_monitor/tree_model.h` with `int tree_predict(const float x[7])` as plain if/else, plus the feature and class names.

Tested with 2 synthetic sessions of 60 events. Must be run again on S1 and S2.

---

## 5. No elastic band to hold the lid

**Date:** Dec 1-2, 2026 · **Status:** fixed

The trial sheet uses one elastic band over the lid so it does not pop off on drops. Camilo had none. Tape over the seam was rejected: re-taping for every OPEN event would change the seal (and the light leak) from event to event. Options: hair tie, kitchen rubber band, string, velcro strap, or as a last resort two short tape strips on the sides (same place every time, written in `--note`). Do one test drop at 20 cm before the session.

**Fix (Dec 2):** Camilo found an elastic band. The lid stays on during drops. Note: `LEAK_0_livingroom` and `LEAK_0_bedroom` were recorded **without** the band; `LEAK_1_*` and session 1 use it. The band presses the lid down and may change the seam leak a little, so keep this in mind when comparing LEAK_0 with LEAK_1.

---

## 6. OPEN event split in two by the band (label on the wrong half)

**Date:** Dec 2, 2026 · **Who:** Claude, found on Camilo's recording · **Status:** open, fix tested on one file

### What we saw

In `LEAK_1_bedroom`, the "lid off, lid back, band back on, wait, type `open`" sequence was detected as **two** events:

| Event | Time | What it was | light_rise | Label it got |
|---|---|---|---|---|
| 2 | 29.99 to 39.18 s | Lid off and back on | 453 | none |
| 3 | 40.86 to 42.98 s | Putting the band back | 26 | `open` |

The label goes to the last event that ended before ENTER, so `open` landed on the band event (light_rise 26), and the real opening (light_rise 453) was left without a label. In training, this would teach the tree that OPEN has almost no light change.

### Cause

`detect()` in `tools/features.py` splits two active stretches when the quiet gap between them is longer than `max(MERGE_S, END_QUIET_S)` = 1.0 s. Here the gap between "lid back on" and "band on" was 1.68 s.

### What we tried

Ran `features.py` on a copy with a longer gap:

| MERGE_S | Events | `open` event light_rise |
|---|---|---|
| 1.0 (current) | 3 (open split) | 26 (wrong half) |
| 2.0 | 2 | **453** |
| 2.5 | 2 | **453** |

### Proposed fix (not applied yet)

- Set `MERGE_S = 2.0` in `features.py`, and use the same value in the board detector on Dec 7. In the trial protocol the box is still for at least 2 s **plus** the typing time between events, so separate events should not merge. Check this on S1 (no labelled event should get two labels).
- The raw recordings are not affected: features can be computed again with any MERGE_S, so session 1 can be recorded now and the value chosen afterwards.
- Protocol help: put the band back right after the lid, in one motion, then wait 3 s before typing.

### OPEN protocol with the band (decided Dec 2)

Putting the band back means lifting the box a little. In `LEAK_1_bedroom` this added a peak of 2.6 g and about 12 degrees of tilt to the OPEN event. Camilo asked whether to lift the box before opening instead. Decision: no. Lifting first would add motion **before** the opening and make OPEN look more like `carry` or `setdown`. The tree should find OPEN from light; some handling at the end is realistic (a person opening a package also moves it). What matters is doing it the same way every time:

Removing the band also needs a small lift or tilt (Camilo, Dec 2), so OPEN has handling at the start and at the end.

1. Box on the table, still.
2. Lift or tilt the box slightly, **keeping it under about 20 degrees (the TIP threshold)**, remove the band, set the box down.
3. Without a long pause, take the lid off, hold it away for about 3 s, put it back.
4. Without a pause, lift the box slightly (level), put the band on, set it down gently.
5. Wait about 3 s, type `open`. `openquiet` is the same sequence, done slowly and quietly.

Steps 2 to 4 as one continuous motion (no still gap over about 1 s) keep it as one event even with MERGE_S = 1.0.

**Update, same day: this did not work in practice.** Camilo tried it in a `LEAK_1_livingroom` attempt: putting the band back quickly in one motion is hard, and the attempt went wrong. That recording was deleted (it was never committed) and will be recorded again.

### OPEN protocol, final (Dec 2): band handled outside the event

The band is only needed so the lid does not pop off during **drops**. It does not have to be part of the OPEN event. New protocol for `open` and `openquiet`:

1. Remove the band calmly, set the box down, **wait about 3 s still**.
2. **The event:** take the lid off without moving the box, about 3 s off, put it back.
3. **Wait about 3 s still**, type `open` (or `openquiet`).
4. Put the band back calmly, set the box down, **wait about 3 s** before the next event.

Why it works: removing and putting back the band create small **unlabelled** events, which are dropped at training time. The label goes to the last event before ENTER, which is only the lid opening. The OPEN features are now mostly light, with almost no acceleration, and the band can take as long as needed.

This changes `docs/TRIAL_SHEET.md`, which says "An OPEN event includes taking the band off and putting it back". Dhruv to confirm. Possible downside for the report: in real life a person opening a package also handles it, so these OPEN events are "cleaner" than real ones. The blind session on Dec 7 should use the same protocol so training and testing match.

**Test (`LEAK_1_livingroom`):** 4 events detected: flashlight (`bright`, light_rise 532), band off (no label, light_fall 132, tilt 6 degrees), **lid off (`open`, light_rise 426, peak 1.14 g, tilt 0.6 degrees)**, band on (no label, tilt 12 degrees). The label landed on the clean opening.

With this protocol the OPEN split problem above should not happen. MERGE_S = 2.0 may still be useful for other events; decide after S1.

### For the report

Segmentation parameter chosen from data: show the split event and the merged event. Decision needs Dhruv's OK because it changes the detector that is ported to the board.

---

## 7. Label the band steps as `band` (NORMAL), and stop labels taking old events

**Date:** Dec 2-5, 2026 · **Status:** applied Dec 5 (option B), tested on the LEAK recordings

### Dhruv's proposal

Instead of leaving the band steps unlabelled, add `band` as a NORMAL label in `capture.py` (LABELS) and `features.py` (CLASS), and type `band` after taking the band off and after putting it back. Reason: at the demo the board also sees the band steps and gives each one a decision, so the tree should learn they are harmless. In `LEAK_1_livingroom` the band steps had hand shadows (light_fall 132 to 254), tilt of 6 to 12 degrees and peaks up to 1.42 g, so without training examples the tree could call them INSPECT. Same steps in the blind session; update `docs/TRIAL_SHEET.md`. Dhruv agrees to keep MERGE_S = 1.0 and decide after S1.

Effect: 20 more NORMAL events per session (2 per OPEN), so NORMAL goes from 25 to 45 and a session takes 5 to 10 minutes longer. `train_tree.py` already uses class_weight balanced.

### Problem found while reviewing it

The `features.py` docstring says a label gets the last event that ended before it **and after the previous label**, but `attach_labels` does not check the second part. If a band step is too gentle to be detected, the `band` label takes an older unlabelled event.

A first proposed fix (only look at events after the previous label) is **not enough**. Camilo pointed out that the walk back from the stairs happens **after** the `stairs` label, so it would still be taken:

    stairs [ENTER] -> walk back (no label) -> band off (too gentle, not detected) -> band [ENTER]

### Plan agreed with Camilo (sent to Dhruv, waiting for his answer)

1. Every movement gets a label: trial sheet events get their label, band steps get `band`, any other movement (walk back from stairs, moving the box) gets `x`. No unlabelled events are left to be taken.
2. In `attach_labels`, a label can only take an event after the previous label; if there is none, print a NOTE and do not use the label.

If an `x` is forgotten, the damage is small: the walk and the band are both NORMAL, so the class is still right.

### Open questions

- Blind session: the board will also give decisions for the band steps, but the blind key has only 12 events. Decide how to score them (ignore, or count INSPECT on a band step as a false alarm).

### Next steps (planned for the evening of Dec 2, with the black PLA box)

- [x] Apply the change if Dhruv agrees (and test on the LEAK recordings). Done Dec 5, see below.
- [ ] Short pilot session of about 25 events to test the whole process before the full sessions.
- [ ] Full sessions S1 and S2.

### Decision and change (Dec 5)

Two options were on the table before S1: **A**, type `x` after the band steps (they are discarded and the tree never sees them), or **B**, Dhruv's `band` label plus the label window. Camilo chose **B**, together with step 1 of the plan: `x` after any other movement that is not a trial event (walk back from the stairs, moving the box). The two parts work together: the `x` closes the walk, and the window stops a later label from reaching back past it.

Changes:

- `tools/capture.py`: `band` added to LABELS (NORMAL); usage text explains `band` and the `x` rule.
- `tools/features.py`: `band` added to CLASS. In `attach_labels`, a label can only take an event that ended **after the previous valid label line** (typos do not count) and before its own ENTER. If no event ended in that window, the label is not used and a NOTE is printed. New NOTE when **more than one** event ended in the window: the label takes the last one and the others stay unlabelled, which flags a split event (entry 6) or a movement without an `x`.
- `docs/TRIAL_SHEET.md`: rule 6 rewritten (band outside OPEN, `band` before and after), new rule 8 (`x` after any movement not on the sheet), `band` row in the label table, session time 45 to 55 minutes.
- `train_tree.py` and `export_model.py` work on the class, so they need no change.

### Test

1. **All four LEAK recordings, old vs new `features.py`:** same events, same labels, same features. The only difference is two new NOTEs, and both are right:
   - `LEAK_1_bedroom`: "`open`: 2 events since the previous label, took the last; event 2 left unlabelled". This is the split OPEN from entry 6; the new NOTE would have found it automatically.
   - `LEAK_1_livingroom`: the same NOTE for event 2, the band-off step, which had no label in that recording (before `band` existed).
2. **Synthetic case, the walk-back problem** (copy of `LEAK_1_livingroom` with a made-up label file: event 1 = `stairs`, event 2 = walk back, a `band` line where no event was detected, event 3 = `open`, event 4 = band on):

   | Label lines | Event 2 (walk) | The undetected `band` line | Event 4 |
   |---|---|---|---|
   | with `x` after the walk (new code) | DISCARD | NOTE "no detected event since the previous label, not used" | `band` |
   | without `x` (new code) | `band` (wrong event, but same class NORMAL) | took the walk | `band` |
   | old code | `band` was rejected as an unknown label | | |

   So the `x` is what protects the walk; without it the damage stays inside NORMAL, as expected.

### Still open

- Blind session: the board also gives decisions for the band steps, and in `--blind` mode only numbers are typed. Decide how to score the band steps (ignore, or count INSPECT on one as a false alarm).

---

## 8. S1 with the white box: the detector locks when the box rests in a new place

**Date:** Dec 5, 2026 · **Who:** Camilo recorded, Claude analysed · **Box:** draft A unshielded, LED taped, elastic band · **Status:** fixed in `features.py`; the board detector (Dec 7) needs the same rule

Recording: `data/S1_camilo_white.csv` (17:34, 2,064 s, 206,358 rows at exactly 100 Hz, no gaps). Room `bedroom, low light, night`, mat `laptop sleeve`. 101 typed lines: 96 valid labels, 20 of them `x`, 4 typos (`lap`, `drop20x`, `openquit`, `bamd`).

### What we saw

`features.py` (as committed in `021c912`) found only **26 events** for 96 labels. Event 1 lasted **770 s** (95 to 865 s) and covered dozens of trial events. Only 19 labels found an event; about 80 got the NOTE "no detected event since the previous label".

### Cause

With the white box closed and still, the light depends on **where the box rests**, because room light passes through the walls (entry 1). Median light in the 2.5 s before each label:

| Where the box rests | Light, closed and still |
|---|---|
| Table | 1,070 to 1,210 |
| Laptop sleeve (drop spot) | 590 to 670 |
| After `carry` | 180 to 370 |
| After `stairs` (stairwell) | 40 to 50 |

The detector learns the light rest level (`l0`) **only while the box is quiet**, and a sample is active when `|light - l0| > 25`. After the box rests in a new place the light is 500 to 1,100 counts away from `l0`, so the box never counts as quiet again and `l0` never updates: the detector stays active until the box happens to come back to a place with the old level. A new problem: the LEAK tests never moved the box between places.

The orientation rest vector has the same lock in principle (it also updates only while quiet), but in this session the box always rested flat (`az` = +1.02 g before every label), so it did not cause the problem.

### Prototype fix (scratch copy, not in the repository)

Re-learn the light rest level once the box has **settled**: accelerometer quiet, light within 8 counts and orientation steady for T seconds. Then the event ends where the settled stretch began (so the label typed 2 to 3 s later still finds it), and `l0` becomes the new level. Versions tried:

| Version | Rule | Labelled | NOTE no event | NOTE >1 event |
|---|---|---|---|---|
| committed | none | 19 | ~80 | 1 |
| v1, T = 3 s | re-learn light and orientation | 74 | 3 | 19 |
| v1, T = 5 s | same | 72 | 8 | 6 |
| v2, T = 4 s | light only, never while tilted | 73 | 5 | 8 |
| v4, T = 3 s | light only; T = 3 s if the box was moved (\|a\| more than 0.3 g from rest, or tilted) during the event, 10 s if not | 71 | 6 | 8 |

Why T matters: the lid was off for **2.6 to 4.9 s** in the 10 OPEN events. A short T for every event splits OPEN (lid off, box still, light stable). A long T merges an event with the next one when the box rested in a new place for less than T. v4 uses the fact that a change of place needs a lift (peak well above 1 g) while an OPEN with the new protocol barely moves the box (peak 1.08 to 1.22 g). v1 also split TIP events (box still on its side longer than T, orientation re-learned), so the later versions never re-learn while tilted.

LEAK files with v4: same events and labels as before.

### Remaining NOTEs with v4 (T = 3 s), case by case

| Time | Label | What happened | Cause |
|---|---|---|---|
| 465, 588, 1706, 1925 s | `tipflip`, `tipside` | 2 events since the previous label | Box carried back from the drop spot to the table with no `x` (light +485 to +524 on the extra event) |
| 1897 s | `drop20` | 3 events since the previous label | The only `openquiet` was typed `openquit`, capture.py rejected it, and it was not retyped. That OPEN is unlabelled |
| 388, 1369 s | `open`, `tipside` | 2 events | Small handling before the event (hand shadow, light_fall 144 and 252) with no `x` |
| 1633 s | `open` | 2 events, label on the wrong half | Lid-off part split from the lid-back part: the labelled half has light_rise 0. Must be fixed or dropped before training |
| 1053, 1350, 1798 s | `tipside`, `setdown` | no event | Event merged with the next one (next event started less than 10 s after a gentle event that left the light at a new level) |
| 64 s | `hold` | no event | Expected: `hold` is a still baseline and never makes an event |
| 81, 856 s | `clap` | no event | Expected: two claps do not move the box past 0.06 g. Correct behaviour for the demo (no alarm), but `clap` gives no training rows |

### Features per label (v4, T = 3 s, medians)

| Label | n | freefall_s | peak_g | tilt_max_deg | light_rise | light_fall |
|---|---|---|---|---|---|---|
| drop10 | 4 | 0.12 | 8.2 | 8.7 | 0 | 537 |
| drop20 | 5 | 0.18 to 0.20 | 12.3 | 9.1 | 0 | 569 |
| drop30 | 4 | 0.22 | 14.1 | 9.1 | 0 | 578 |
| dropedge | 2 | 0.12 | 10.6 | 14.3 | 0 | 781 |
| tipside | 5 | 0.00 | 1.8 | 89.6 | 0 | 386 |
| tipflip | 4 | 0.02 | 3.5 | 177.2 | 0 | 628 |
| open | 9 | 0.00 | 1.14 | 0.7 | 285 | 428 |
| bright | 3 | 0.00 | 1.03 | 0.1 | 378 | 25 |
| stairs | 4 | 0.00 | 1.45 | 14.2 | 283 | 293 |
| carry | 8 | 0.00 | 2.29 | 19.8 | 24 | 834 |
| setdown | 3 | 0.00 | 2.21 | 3.8 | 0 | 317 |
| band | 18 | 0.00 | 1.40 | 9.9 | 0 | 394 |

- **DROP separates cleanly:** free fall 0.12 / 0.18 to 0.20 / 0.22 s for 10 / 20 / 30 cm, every other event 0.04 s or less. `drop_cm` reads low (7 / 16 / 24 cm), probably because the release is not a clean free fall at first; fine for the tree. Highest reading 15.84 g on `az` (range is +/-16 g): no clipping on the laptop sleeve, but close.
- **TIP separates cleanly:** tilt_max 88 to 178 degrees, every other event 20 degrees or less (carry reaches 19.8).
- **Setdown:** Camilo felt the first setdowns were too high. None has free fall (0.00 to 0.01 s, peak 1.8 to 2.3 g), so they are not drops.
- **OPEN vs `bright`:** with the white box the flashlight on a closed box gives **more** light_rise (320 to 389) than opening (268 to 303), as in entry 1. `stairs` also reaches 566 to 603 when the box comes back into the light.
- **light_fall is mostly "where the box landed":** drops land on the sleeve, which is about 500 counts darker than the table, so every drop has light_fall about 570. This is room geometry, not something a DROP does. A tree could learn it and fail in another room.

### Protocol notes from Camilo

- Two of the three `openquiet` were done and labelled as `open` (mix-up), the third was lost to the `openquit` typo. This session has 0 `openquiet` rows.
- The first setdowns felt too high (no free fall, see above).
- Before each drop the box was turned on the table to face the wall with the height marks. Turning flat does not change gravity (no tilt), but it changes which wall faces the lamp, so it also changes the closed light level.

### Options and decision (Dec 5)

| Group | Options | Chosen |
|---|---|---|
| A. Detector | 1: settling rule v4 (3 s if moved or tilted, 10 s if not). 2: fixed 4 s (simpler, splits OPEN with the lid off more than about 4 s). 3: no code change, rely on the blue box (any leftover light difference over 25 counts between places would lock it again) | **A1** |
| B. Protocol | 1: one base for everything (mat on the table under the height marks; carry is a loop back to the base; only stairs leaves it). 2: keep as is and remember the `x` | **B1** |
| C. Typos | 1: louder warning in capture.py with a suggestion. 2: `openquiet` highlighted on the iPad page | **C1 and C2** |

### Changes

- `tools/features.py`: settling rule v4 in `detect()` (new constants `SETTLE_S` = 3.0, `SETTLE_SLOW_S` = 10.0, `SETTLE_LIGHT` = 8 counts, `MOVED_G` = 0.3 g). Light rest level only; the orientation rest level is never re-learned while tilted, so TIP events are not split.
- `tools/features.py`: optional `data/<test>_fixes.csv` (`board_time_ms,label,reason`) replaces a typed line before matching. The raw `_events.csv` is never edited, and every fix is printed as a NOTE with its reason.
- `data/S1_camilo_white_fixes.csv`: `openquit` -> `openquiet` (Camilo: it was the only openquiet), the split `open` at 1633 s -> `x`, the `carry` at 1088 s merged with the tipside before it (tilt_max 88) -> `x`.
- `tools/capture.py`: a rejected label now prints a large warning block with the closest known labels (`openquit` -> openquiet, `bamd` -> band, `lap` -> clap, `drop20x` -> drop20).
- `docs/TRIAL_SHEET.md`: rule 1 (one base), 3 s still before and after every event, `carry` as a loop back to the base, `stairs` ends with the walk back and `x`, `tipside` any side except the USB cable side and a different side each time, `openquiet` warning.
- iPad trial sheet page: base and 3 s in the cycle text, `openquiet` rows and the "next" card in a different colour with "QUIET".

### Result after the fix

`features.py` on `S1_camilo_white`: 102 events, **70 labelled** (NORMAL 37, DROP 15, TIP 9, OPEN 9 = 8 `open` + 1 `openquiet`), 22 discarded (20 `x` + 2 fixes), 10 unlabelled. LEAK files unchanged. Still to review by hand before training: the events left unlabelled by "2 events since the previous label" are dropped automatically, and in every case checked the labelled one was the right event.

### Other labels checked

- **carry** (7 after the fix): 10 to 14 s, peak 2.0 to 3.6 g, no free fall, tilt_max 16 to 27 degrees (walking tilts the box past the 20 degree detector threshold, but far from TIP at 88 or more). Light alternated between falls of about 1,100 and rises of about 760: the box was carried into darker or brighter parts of the room and left there. With the base and the loop this should go away.
- **stairs** (4): 10 to 26 s, peak 1.4 to 3.2 g, tilt_max 12 to 18 degrees. Light changes of 560 to 1,030 (stairwell at about 45 counts).
- **band** (18 of 18 typed): peak 1.2 to 3.0 g, tilt_max 5 to 16 degrees (the lift stayed under the 20 degree TIP threshold, as the protocol asks), light_rise 0, light_fall 98 to 708 (hand shadow). Separates from OPEN by light_rise (0 vs about 285).
- **tipside**: 4 of 5 onto the same side face (gravity on -y), 1 onto +x. The features use only the angle (about 90 degrees for any side), so the side does not matter to the tree; using different sides makes the data closer to the demo.

### Test of the new protocol (Dec 5, 19:01, white box, deleted afterwards)

A 3.5 min throwaway recording (`TRY_base_white`, files deleted after the check) with the base protocol and the new detector: 12 events in the order drop20, tipside, band, open, band, carry, band, openquiet, band, setdown, tipflip, bright.

- **12 of 12 labels on the right event**, 0 unlabelled, 0 discarded, no "no event" or "2 events" NOTE.
- **Rest light stayed between 597 and 632** for the whole test (the box always rested on the base). In S1 it jumped between 40 and 1,210.
- `openquit` and `openquet` (typed on purpose and by mistake) were rejected with the new warning; `openquiet` was then typed and landed on the slow opening (light_rise 375).
- light_fall of drop20 was 93 (S1: about 570), so it no longer measures where the box landed.
- **New: the drop20 impact clipped the accelerometer** (`az` = 15.99 g, the top of the +/-16 g range, for one sample). The base is the laptop sleeve on the **table**, harder than where the S1 drops landed. drop30 will clip more. DROP is still found by free fall (0.19 s here), but `peak_g` stops growing with height. Note for the report.
- setdown on the sleeve gave peak 5.4 g (S1: 1.8 to 2.3 g) with no free fall (0.01 s): it was set down firmly. carry reached tilt_max 47 degrees (S1: 16 to 27), still far from TIP (88 or more).
- bright gave light_rise 872 vs open 383: the white box walls again (entry 1).

### Protocol questions answered (Dec 5)

- **Drops from the base:** lifting the box from the base to the height mark (even with a small sideways move) and releasing it is **one** DROP event: no `x` before the release. Do not hold the box still in the air to "wait 3 s": a hand is never still for the detector (it only makes the event longer). What matters is that the box lands where it started.
- **Long pause between events:** no `x` needed. A box that does not move makes no event, however long the pause. `x` is only for a movement that is not on the sheet. The only rule is 3 s still before the next event.
- **tipside and the USB cable:** the cable made the box lean when on its side. Holding the cable up loosely is fine (no pulling); prefer the faces next to the cable face. A lean of a few degrees does not matter (TIP is 88 degrees or more, the detector threshold is 20).
- **Light in the session room:** S1 is recorded in one room with constant light (bedroom, night, ceiling light), the same for the white and the blue box, so the two boxes can be compared. Light variety comes from S2 (another room and day). Training in low light and testing in bright light is the safer direction for OPEN (opening gives a larger light_rise in a bright room) but can give false alarms on NORMAL events with light changes (`bright`, `carry` into a brighter place), more with the white box. Outdoor sunlight was never measured: run a LEAK test outside before any outdoor test.

### Summary of Dec 5 (for the report)

1. Session S1 with the white box (draft A, LED taped) recorded: 34 min, 96 valid labels.
2. Found that the detector locks when the closed-box light level changes with the place (40 to 1,210 counts in one room with the white box). Only 19 of 96 labels found an event.
3. Fixed with a settling rule (re-learn the light rest level after 3 s settled if the box was moved, 10 s if not). 70 labelled events after the fix; LEAK files unchanged.
4. Changed the protocol to one base for all events, which also removes the "where it landed" effect from light_fall and most `x` lines.
5. Verified both with a 12-event test: 12 of 12 labels correct, rest light within 597 to 632.
6. DROP and TIP separate cleanly in S1 (free fall and tilt). OPEN vs `bright` is still confused with the white box (light through the walls).
7. New limit found: drops on the table base reach the +/-16 g accelerometer limit (drop20: one clipped sample).

### Still open

- Port the settling rule to `package_core.h` with the rest of the detector (Dec 7). Dhruv needs to know: it changes when events end.
- Decide whether to keep `light_fall` after the blue box session (in this session it mostly measured where the box landed).
- `clap` never makes an event, so it gives no training rows. Correct for the demo; mention it in the report.

### For the report

A detector that learns its baseline only while idle can lock after a lasting change. The white box made the closed light level depend on the place (40 to 1,210 counts), which exposed it. Show the 770 s event and the light-level table.

---

## 9. Light test of the blue PLA box

**Date:** Dec 5, 2026, 22:59 · **Who:** Camilo (with Claude) · **Box:** blue PLA box (printed by Dhruv), board mounted with screws, blue LED taped, elastic band on the lid · **Room:** bedroom, night, ceiling light on (same light as `S1_camilo_white`) · **Base:** laptop sleeve on the table · **Status:** passed

### Procedure

`data/LEAK_2_bedroom.csv`, 52.6 s. Box closed and still on the base, then: phone flashlight about 1 cm from every wall, the lid, the lid seam and the USB cable hole (box not touched); 3 s still; band off; lid off about 5 s and back on; band on; 3 s still.

No labels were typed (`LEAK_2_bedroom_events.csv` has only the header), so the steps below are read from the signals. This does not matter for a light test, but labels must be typed in S1.

### Result (per-second light, raw counts)

| Moment | Time | Light | Change from rest |
|---|---|---|---|
| Closed, still | 0 to 23 s | 2 (2 to 3) | 0 |
| Flashlight on walls, seam and cable hole | inside 0 to 23 s | 2 to 3 | **0** |
| Band off (accel 1.43 g, no light change) | 24 to 25 s | 2 | 0 |
| Lid off | 31 to 36 s | 550 | **+548** |
| Lid back on | 38 to 41 s | 460, then 23 | |
| Slow return after closing | 41 to 50 s | 15, 9, 7, 5, 4, 3 | +1 at the end |
| Band on (accel 1.70 g, no light change) | 45 to 47 s | 4 | 0 |

`features.py` found 3 events: band off (light_rise 0), lid off (light_rise 549, tilt 0.1 degrees, 10.1 s long), band on (light_rise 0).

### Comparison with the white box (same room and light)

| | White box (draft A, LED taped) | Blue PLA box |
|---|---|---|
| Closed, still | 590 to 1,210 (depends on the place, entry 8) | **2** |
| Flashlight (`bright`) | +378 median in S1 (up to +1,030 in `LEAK_1_bedroom`) | **0** |
| Lid off (`open`) | +285 median in S1 | **+548** |
| Flashlight / lid off | 1.3x (flashlight wins) | **0** |

### What this means

1. The blue box blocks the outside light: entry 1 (light through the walls) is fixed. `bright` can no longer look like OPEN, and the closed light level should no longer depend on where the box sits, so the detector lock of entry 8 should not happen with this box (the settling rule stays as a safety net).
2. Opening gives almost twice the light_rise of the white box in the same room.
3. Band off and band on made no light change at all, so they cannot be confused with OPEN by light.
4. After the lid goes back on, the reading takes about 10 s to fall from 23 to 3. This is below the detector threshold (LIGHT_THR 25) and within SETTLE_LIGHT (8 counts) after about 2 s, so it does not affect events.
5. With a closed level of 2 counts, the sensor is near its floor. In a fully dark room opening gives no signal (already a known limit, entry 2): the demo room must have the lights on.

### Also found: the microphone channel is flat in every recording

`mic_raw` stays at 250 to 251 and `mic_pp` at 0 to 1 in `LEAK_1_livingroom`, `S1_camilo_white` and `LEAK_2_bedroom`, even during drops and claps. The tree does not use the microphone, so nothing breaks, but the mic is either not connected, not powered, or read on the wrong pin. Check with Dhruv before the report says anything about sound.

### Next

- Record `S1_camilo_blue` with the same protocol and labels typed after each event.
- Re-check `light_fall` and `bright` with the blue data.

---

## 10. S1 with the blue box: USB disconnect, toppled dropedge, split openquiet

**Date:** Dec 5, 23:18 to 23:49 (analysis Dec 6) · **Who:** Camilo (with Claude) · **Box:** blue PLA box, board mounted with screws, LED taped, elastic band on the lid · **Room:** bedroom, night, ceiling light (same as `S1_camilo_white`) · **Base:** laptop sleeve on the table, one-base protocol (entry 8) · **Status:** done

### 1. The USB cable disconnected at sheet #40

The board disconnected when Camilo picked the box up for the carry at sheet #40 (the last 9 s of the file are an unlabelled event that starts as a lift, tilt 11 to 23 degrees). Most likely the cable was pulled. Nothing recorded was lost: `capture.py` flushes the data every second and writes each label the moment ENTER is pressed. It did stop without writing the `trial_log.csv` line; that line was added by hand (late rows counted from the file: 0).

The session was finished in a second file, `S1_camilo_blue_part2` (sheet #40 to #80). The board clock restarts when the port is opened again, so the two raw files cannot simply be pasted together.

**Options:** (a) process each part on its own and join only the feature tables; (b) build one raw file by shifting the second clock. **Decision: (a).** Option (b) makes up a continuous time that did not exist. `features.py` got a `--join NAME` option: each file is processed with its own clock and rest levels, then `NAME_features.csv` holds all rows with a `part` column. Raw files are never merged.

```
python tools/features.py data/S1_camilo_blue.csv data/S1_camilo_blue_part2.csv --join S1_camilo_blue_all
```

Train and test on `S1_camilo_blue_all_features.csv`. To avoid this next time, leave more slack in the cable for carry and drops.

### 2. Both dropedges toppled the box onto its side

In both dropedges the box landed on an edge and fell onto a side (tilt about 90 degrees). It stayed there 9 to 11 s, then Camilo stood it back up. The detector does not end an event while the box is tilted (settling needs "not tilted", entry 8), so drop, topple and standing it up are **one** event (13 to 14 s, free fall 0.15 to 0.18 s, peak 12.5 to 15.1 g, tilt_max 89 to 92 degrees).

The labels missed it both times:
- Part 1: `dropedge` was typed while the box was still on its side, so it took an earlier small movement (event 32, peak 1.2 g, no free fall). The `x` typed after standing the box up then discarded the real drop.
- Part 2: `dropedge` was typed while the box was on its side and found no finished event; the `x` after it discarded the drop.

**Options:** (a) count the whole event (drop + topple + standing up) as `dropedge`; (b) discard both and drop from lower so it does not topple; (c) let the detector end an event when the box stays still on its side about 6 s (risks splitting `tipside`, which is 3 s on its side, and must be ported to the board). **Decision: (a).** A package that is dropped and ends on its side is a real case, and free fall still marks it as a DROP.

Fixes (in `data/S1_camilo_blue_fixes.csv` and `data/S1_camilo_blue_part2_fixes.csv`):

| File | Line (board ms) | Typed | Fixed to | Why |
|---|---|---|---|---|
| part 1 | 2541692 | `dropedge` | `x` | it landed on event 32, a small movement before the drop |
| part 1 | 2549333 | `x` | `dropedge` | event 33 is the toppled dropedge |
| part 2 | 424702 | `x` | `dropedge` | event 18 is the toppled dropedge |

Protocol change (TRIAL_SHEET and the iPad page): if a dropedge topples, do not type yet. Stand the box back up calmly on the base, wait 3 s, then type `dropedge`.

Note for the tree: these two DROP rows have tilt_max about 90 degrees, like TIP. Free fall (0.15 s or more) separates them from every TIP event (0 s).

### 3. A slow openquiet was split in two (MERGE_S)

Part 2, sheet `openquiet` at 581633 ms: the lid was off for 7 s (light 940), then put back slowly. The light fell back to rest at 528.6 s and the last press of the lid came 1.3 s later (peak 1.19 g). With MERGE_S = 1.0 these were two events, and the label took the second one (light_rise 8). This is the same problem as entry 6.

**Test of MERGE_S = 2.0 on every recording:**
- Part 2: the openquiet becomes one event with light_rise 942.5; two tiny bumps at 624 s also merge (that event was discarded with `x` anyway).
- `S1_camilo_white`: the same 70 labels on the same events. Only two durations change (8.2 to 11.1 s and 8.7 to 10.5 s).
- `LEAK_1_bedroom`: the OPEN split of entry 6 is now one event (light_rise 453) and the `open` label lands on it.
- LEAK_0, LEAK_1_livingroom and LEAK_2: no change.

**Decision: MERGE_S = 2.0** (`features.py`). Dhruv must use the same value in `package_core.h`. With the 3 s still waits of the protocol, separate trial events never come closer than 2 s.

### 4. Other notes

- `bandopen` (part 1) was typed **after** the open: "band" and "open" ran together without ENTER, then `open` was typed again. So `open` correctly takes the opening, and the band-off step before it (event 5) stays unlabelled. A fix to `band` was tried and removed, because the line comes after both events.
- `bright` (3 times) and `clap` (3 times) made no event: with the blue box the flashlight does not get in (entry 9). They give no training rows.
- `hold` made no event, as before.
- Two typos (`stairrs`, `tipdide`) were rejected by `capture.py` and typed again correctly.
- The `clap` at sheet #27 was skipped. It makes no event, so nothing is lost.

### Result: `S1_camilo_blue_all_features.csv`

86 events, **72 labelled** (NORMAL 37, DROP 15, TIP 10, OPEN 10), 12 discarded, 2 unlabelled.

Medians per label, blue box (white box, same room, in brackets):

| Label | n | free fall s | peak g | tilt_max deg | light_rise | light_fall | duration s |
|---|---|---|---|---|---|---|---|
| band | 19 | 0 | 1.25 | 11.3 | 0 | 0.3 (394) | 2.2 |
| carry | 8 | 0 | 1.90 | 20.7 | 0 | 0 (603) | 17.6 |
| setdown | 6 | 0.02 | 6.87 (2.21) | 3.8 | 0.3 | 0 | 1.5 |
| stairs | 4 | 0 | 2.04 | 12.9 | 0 (283) | 0 | 8.4 |
| drop10 | 4 | 0.12 | 6.87 | 3.8 | 0 | 0.1 (537) | 2.1 |
| drop20 | 5 | 0.19 | 13.22 | 4.5 | 0 | 0 | 2.3 |
| drop30 | 4 | 0.22 | 14.62 (max 16.55) | 4.7 | 0 | 0 | 2.4 |
| dropedge | 2 | 0.16 | 13.79 | 90.2 | 0.4 | 0.2 | 13.7 |
| tipside | 6 | 0 | 1.78 | 92.2 | 0 | 0 | 7.0 |
| tipflip | 4 | 0 | 2.18 | 178.2 | 0 | 0 | 7.9 |
| open | 7 | 0 | 1.20 | 0.8 | **961 (288)** | 0 | 6.6 |
| openquiet | 3 | 0 | 1.16 | 0.4 | **943 (282)** | 0 | 8.9 |

What the blue box changed:
1. **OPEN is now separated by light alone.** light_rise is 931 to 970 for every opening and 0 to 8 for every other event.
2. **light_fall is about 0 for everything.** With the white box it was 200 to 780 (hand shadows and where the box sat). It carries no information now, so it is a candidate to drop from the tree.
3. Drops on the table base reach the +/-16 g limit (drop30 max 16.55 g), as in entry 8.

**New risk: firm setdowns look like small drops.** Camilo set the box down much harder than with the white box (peak 6.9 g vs 2.2 g). Three setdowns show a short free fall (0.03, 0.06 and 0.08 s); drop10 is 0.11 to 0.13 s. The gap is small, so watch setdown vs drop10 in the tree. For S2 and the blind session, set the box down firmly but without letting go.

### First trees (Dec 6, exploratory, not the planned S1 -> S2 test)

Depth-3 tree, class_weight balanced, 7 fusion features. Each run takes seconds.

**Tree trained on `S1_camilo_blue_all`** (72 events):

```
light_rise > 466                          -> OPEN
light_rise <= 466, freefall_s > 0.09      -> DROP
light_rise <= 466, freefall_s <= 0.09:
    tilt_max_deg > 66                     -> TIP
    tilt_max_deg <= 66                    -> NORMAL
```

One clear physical reason per class. Leave-one-out accuracy inside the session: **98.6%** (71 of 72). The only miss is a toppled dropedge called TIP; free fall still marks it as a drop, but with only two such examples the tree does not always learn it.

**Tree trained on `S1_camilo_white`**: it does not use light at all. It finds OPEN as "tilt_max at most 2.2 degrees and no free fall", meaning an event where the box did not move. Leave-one-out 91.4%. All 6 misses are events where the box did not move: `bright` and `clap` called OPEN, and one `open` called NORMAL. This is a shortcut. The white box gave no clean light feature, so the tree learned "no movement means OPEN".

**Cross-box test (blue and white, same room):**

| Train | Test | Fusion | Accel only |
|---|---|---|---|
| blue | white | 80.0% | 90.0% |
| white | blue | 94.4% | 94.4% |

- blue -> white: all 9 white OPEN events were called NORMAL. The blue tree's threshold (light_rise > 466) sits above the white box openings (about 285). **The light threshold depends on the box and on the room light.** In a dimmer room than the bedroom, an opening in the blue box may also fall under 466: S2 must test this (`LEAK_2_bedroom` gave +548 in the same room, near the threshold).
- Accel only did better on blue -> white (90%) only because of the same "no movement" shortcut.
- white -> blue: 94.4%. Two dropedges were called TIP, one setdown DROP, one NORMAL OPEN.

For the report: with the blue box the tree uses light for OPEN and accel for DROP and TIP, as designed. With the white box it took a shortcut. The real test is still train S1, test S2 in another room and light.

### Still open

- Run a LEAK test (or a few `open` events) in the S2 room first: if lid-off light_rise is near or below about 470 there, the S1 threshold will miss openings.
- Port MERGE_S = 2.0 and the settling rule (entry 8) to `package_core.h` (Dhruv, Dec 7).
- Decide whether to keep `light_fall` (about 0 for every event with the blue box).
- The microphone channel is flat (entry 9): ask Dhruv.
- Make `capture.py` write the `trial_log.csv` line even when the port disconnects.

---

## 11. S2 with the blue box and the S1 -> S2 test

**Date:** Dec 6, 2026, 17:27 · **Who:** Camilo (with Claude) · **Box:** blue PLA box, LED taped, elastic band on the lid · **Room:** Gerstein Library (U of T), indoor lights, evening · **Base:** laptop sleeve, same as S1 · **Status:** done

### Recording

`data/S2_camilo_blue.csv`, 24.8 min, 148,937 rows (0 malformed, 0 late), 102 typed lines, session 2 order of the trial sheet. Camilo says the light was similar to the S1 bedroom; opening the lid gave light_rise 974 to 1,004 for `open` (S1: 931 to 970), so the two rooms are close in light. **S2 is therefore a new place and day, but not a real test of a darker room.**

`capture.py` was started with the placeholders `<room>` and `<surface>` typed literally. The room and mat were set by hand in `S2_camilo_blue_meta.json` and `trial_log.csv` (Dec 6).

### Label check

99 events. After fixes: **71 labelled (NORMAL 38, DROP 15, TIP 9, OPEN 9)**, 20 discarded, 8 unlabelled.

- Camilo followed the S1 lessons. Setdowns were soft (peak 1.6 to 4.4 g, no free fall; S1: up to 9.9 g with free fall up to 0.08 s). No dropedge toppled (tilt_max 5 and 42 degrees). The cable did not disconnect.
- `clap` (4 times) and `bright` (3 times) made no event, as expected with the blue box.

Fixes (`data/S2_camilo_blue_fixes.csv`):

| Line (board ms) | Typed | Fixed to | Why |
|---|---|---|---|
| 117272 | `hold` | `x` | it took a 0.1 s bump before the hold; a sealed, untouched box makes no event |
| 1163722 | `open` | `x` | ENTER came 0.2 s **before** the opening (event 73) ended, while the light was still falling, so it found no event |
| 1249712 | `tipside` | `x` | it took a 0.05 s bump (event 79) 2.5 s after the real tipside (event 78) |

For the last two, the fixes file can only change the text of a line, not which event it goes to. **Options:** (a) add an optional `event` column to the fixes file (small code change, recovers 1 OPEN and 1 TIP); (b) discard both lines. **Decision: (b)**, no more code changes now. Events 73 and 78 stay unlabelled and are not used. Cost: 2 of 73 events.

Lesson for the blind session: wait the 3 s still **after** closing the lid before pressing ENTER. A label typed before its event ends finds nothing.

### Train S1 -> test S2 (the planned test)

Depth-3 tree, class_weight balanced. Figures in `data/results/s1_to_s2/`.

| Train | Test | Fusion (7 features) | Accel only (5) |
|---|---|---|---|
| `S1_camilo_blue_all` (72) | `S2_camilo_blue` (71) | **100%** | 97.2% |
| `S2_camilo_blue` (71) | `S1_camilo_blue_all` (72) | 87.5% | 91.7% |

- **S1 -> S2: every event correct with fusion.** The S1 tree is the one from entry 10 (light_rise > 466 = OPEN, free fall > 0.09 s = DROP, tilt_max > 66 = TIP). Accel only misses 2 OPEN. Before the two label fixes, S1 -> S2 was 98.6%; its only miss was the 0.05 s bump labelled `tipside`, a label error, not a tree error.
- **S2 -> S1 is worse, and the reason matters.** The S2 tree is:

```
motion_rms_g > 0.49                        -> DROP
motion_rms_g <= 0.05                       -> OPEN
otherwise tilt_max_deg > 66                -> TIP, else NORMAL
```

  It uses **no light**: in S2, "almost no motion" separates OPEN as well as light does, and the tree picked it (the same shortcut as the white-box tree, entry 10). It also finds DROP by motion instead of free fall, because the S2 setdowns were soft. On S1 it calls 3 firm setdowns DROP, 2 toppled dropedges TIP, and 3 low-motion NORMAL events OPEN.
- Accel only (91.7%) beats fusion (87.5%) in this direction only because of that shortcut.

### Why the S2 tree learned "no motion = OPEN" (explained)

A decision tree does not know what opening a box is. It only sees the numbers of each event and picks, at each step, the threshold that best separates the classes **in its training data**. If two features separate a class equally well, it can pick either; nothing tells it which one has a physical reason.

motion_rms_g per class (RMS of |a| minus rest gravity during the event):

| Class | S1 blue (min / median / max) | S2 blue (min / median / max) |
|---|---|---|
| OPEN | 0.011 / 0.018 / 0.030 | 0.012 / 0.022 / 0.035 |
| NORMAL | 0.035 / 0.125 / 1.039 | 0.063 / 0.149 / 0.322 |
| TIP | 0.044 / 0.096 / 0.113 | 0.070 / 0.121 / 0.178 |
| DROP | 0.435 / 0.975 / 1.362 | 0.665 / 1.125 / 1.484 |

In the protocol, the box stays on the table and nobody touches it while the lid comes off, so **openings are always the quietest events**. With the blue box, `bright` and `clap` make no event, so nothing else quiet is left in the data. In both sessions OPEN can be separated two ways: by light (light_rise about 950 vs at most 8) or by motion (OPEN at most 0.035 g).

- **S1:** the motion gap is tiny: OPEN at most 0.030, the three gentlest `band` steps 0.035, 0.047 and 0.049. The tree picked light.
- **S2:** the motion gap is wider (OPEN at most 0.035, nothing else under 0.063). The tree picked `motion_rms_g <= 0.05`.
- **S2 tree tested on S1:** the three gentle S1 band steps (0.035 to 0.049) fall under its 0.05 threshold and are called OPEN. Those are the 3 "NORMAL -> OPEN" errors.

Correction: an earlier explanation to Camilo (in chat) said the motion rule "failed" in S1. It did not: it also separated S1, by a margin of only 0.005 g. Which rule the tree picks is partly chance (ties between equally good splits).

Why this matters outside the lab: "no motion = OPEN" would call OPEN on any gentle event with no light change (a knock on the table, a light push, vibration), and would miss an opening done while holding the box. Light is the real cue. Two ways to protect against it: (1) check which feature the exported tree uses for OPEN; (2) add quiet NORMAL events to training (e.g. a gentle push or a tap on the table next to the box) so "no motion" stops being unique to openings.

### Tree on S1 + S2 together (candidate for the board)

143 events, leave-one-out accuracy 98.6%:

```
freefall_s > 0.09                          -> DROP
freefall_s <= 0.09:
    tilt_max_deg > 66                      -> TIP
    tilt_max_deg <= 66, light_rise > 384   -> OPEN
    else                                   -> NORMAL
```

This tree uses the physical cue for each class (free fall, tilt, light), like the S1 tree. It is the better candidate for `export_model.py` and the demo. Before exporting any tree, check that it uses light_rise for OPEN, not motion.

### For the report

1. Main result: train S1, test S2 (new place, new day): 100% with fusion, 97.2% accel only (n = 71).
2. The training session matters. A session where every opening is also the only "no motion" event lets the tree skip the light sensor (S2 tree, white-box tree). Varied handling in training (firm setdowns, toppled drops) gave the most physical tree (S1).
3. Limits: one operator, two rooms with similar light, 71 to 72 events per session. A darker room was not tested; the OPEN threshold (384 to 466) is about 40 to 50% of the lid-off light seen here.

### Still open

- Blind session (same protocol, numbers only).
- Export the S1 + S2 tree with `export_model.py` once Dhruv's board detector matches `features.py` (settling rule, MERGE_S = 2.0).
- Optional: a quick open test in a darker room to see how close it comes to the threshold.


## 12. Live demo page (Dec 7)

Built `tools/live_demo.py` and `tools/live_demo.html` for the Dec 9 demo (see docs/DEMO_PLAN.md). The laptop reads the
raw stream, runs the features.py detector one sample at a time, and classifies each event with the S1 + S2 tree.
- Streaming detector = features.py: same events and same features on 7 recordings (`--check`).
- Replay of S2: 71/71 correct (training data, so this only checks the pipeline).
- Not yet run with the board connected.
