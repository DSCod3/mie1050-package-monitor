# Lab notebook

Group 9, MIE1050. Problems found while building and testing the package monitor, what we thought was happening, what we tried, and what fixed it. Written to be reused in the report (methods, limitations, design changes).

**How to add an entry:** newest at the bottom. Use the same headings. Name the recordings in `data/` that show the problem. Write numbers, not "a lot". Keep the wrong guesses: they show how we found the cause.

Light values are raw counts from the light channel in `package_logger.ino` (higher = brighter). Acceleration is |a| in g.

## Index

| # | Date | Topic | Status |
|---|---|---|---|
| 1 | Dec 1 | Light passes through the walls of the printed box | Open. Black PLA box planned |
| 2 | Dec 1-2 | Blue LED on the board lights the inside of the box | Fixed (LED taped) |
| 3 | Dec 1 | Mistyped labels shifted labels in `features.py` | Fixed |
| 4 | Dec 1 | New tools: `train_tree.py` and `export_model.py` | Done, tested on synthetic data |
| 5 | Dec 1-2 | No elastic band to hold the lid | Fixed (band found, drop-tested) |
| 6 | Dec 2 | OPEN event split in two by the band (label on the wrong half) | Worked around: band handled outside the OPEN event. MERGE_S = 2.0 still to decide |
| 7 | Dec 2-5 | Label the band steps as `band` (NORMAL), and stop labels taking old events | Applied Dec 5 (option B), tested on LEAK files |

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

