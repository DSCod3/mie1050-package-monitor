# Demo plan (Dec 9)

## Update Dec 7 (evening): live states, anytime tree, contents and environment

Branch `dhruv/live-states`. Written without the board: the page and the detector were tested on replays
(S1, S2 and a synthetic file), the firmware only passed a syntax check. **Flash and test before trusting it.**

**Why:** with the board, the label only appeared when the event had ended (2 s of quiet, and for a lid left
off about 10 s). Now the page has two layers:

| Layer | What it shows | How fast |
|---|---|---|
| Live state | motion (AT REST / IN TRANSIT / FREE FALL), orientation (UPRIGHT / TILTED / TIPPED OVER), lid (CLOSED / PEEK / OPEN), contents (SECURE / SHIFTED / EMPTY), environment (OK / HOT / COLD / HUMID / AIR) | 0.1 s (0.3 s for TILTED and PEEK) |
| Anytime tree | the same features and the same tree thresholds, tested on the event so far, 4 times per second. A crossed threshold raises the alert at once | about 0.25 s after the threshold is crossed |
| Finished event | the depth-3 tree, exactly as before (`--check` still passes, S2 replay still 71/71) | when the event ends |

On the S1 + S2 replays the alert comes a median of 7.7 s (OPEN), 7.3 s (TIP) and 2.3 s (DROP) earlier than the old label.

Any alert turns the **package verdict** from ACCEPT to INSPECT until "New package" is pressed.

**Rules, not trained classes** (no labelled data yet, say so in the demo):
- **TILTED:** above `--tilt-warn` (35 deg) for `--tilt-hold` (2 s). On the 75 NORMAL events of S1 + S2 this gives 0 false alarms
  (hand carrying reaches 43 deg, but only for a moment). 30 deg for 1.5 s would give 2. The tree's TIP (above 66 deg) is unchanged.
- **ROUGH HANDLING (added Dec 7, night):** no drop by the tree, but an impact above `--rough-g` (7 g) or `--rough-impacts` (3) impacts above 2 g in one event (shaking).
  On S1 + S2 the non-drop events stay under 5.4 g, except three firm S1 setdowns (8.3, 9.7, 9.9 g), which this rule now flags. No non-drop event has 3 impacts.
  Both numbers are provisional: there is no `slam` or `shake` recording yet, and the accelerometer clips at 16 g. In the 4-class comparison `slam` and `shake` stay NORMAL.
- **PEEK:** light between +25 counts (the detector's own light threshold) and the tree's OPEN threshold (+384). No event of S1 + S2 falls in this band
  (closed-box events reach +1 at most, openings start at +767), so the band is empty in the training data.
- **Contents:** ultrasonic distance into the payload bay. "set empty" with the bay empty, "set loaded" with the payload in (also taken by itself at start-up).
  SHIFTED = more than `--us-tol` (8 mm) from the start. EMPTY = within 8 mm of the empty distance. Untested: the bay is small and the echo may be messy.
- **Environment:** BME680 once per second. HOT / COLD outside `--temp-min/--temp-max` (5 to 35 C), HUMID = +15 % since the start,
  AIR = gas resistance 30 % under its level a minute ago (needs about 40 s of warm-up). The pressure is shown with the height change it implies (12 Pa per metre).

**To record test events for the rules:** labels `peek` and `tilt` were added to capture.py and features.py (train_tree.py ignores them).

**Firmware (`package_logger.ino`):** the CSV row is unchanged. The slow sensors go out on their own line 5 times per second:
`E,time_ms,us_mm,temp_C,rh_pct,press_Pa,gas_ohm,env_seq`. capture.py saves them in `<test>_env.csv`, live_demo.py `--save NAME` in `NAME_env.csv`.
After flashing: open the Serial Monitor, press `b` (rate check prints the ping time and the BME680 values), check there are no `# OVERTIME` lines,
then close the monitor. Keys `u` and `e` switch the ultrasonic and the BME680 off if they cause late rows. The gas heater warms the BME680 by a few degrees.

**First test with the board (15 min):**
1. Flash, press `b`, look at the E lines.
2. `python tools/live_demo.py --port COMx --save TEST_dec8`, open http://localhost:8000.
3. Payload = the tape measure, strapped down. Watch the distance in the Contents tile for 30 s at rest: it should stay within about 3 mm.
   If it jumps around, the rounded case is the likely reason and we print a flat block instead.
   Bay empty: "set empty". Payload in: "set loaded". Take the payload out: EMPTY within 2 s?
4. Carry (IN TRANSIT), tilt 45 deg for 3 s (TILTED), slam it down and shake it (ROUGH HANDLING), lift the lid 1 cm (SNEAK PEEK), lid off (LID OPEN), drop 20 cm (FREE FALL, then DROPPED).
5. Alcohol wipe or hand sanitiser next to the open box for 10 s (AIR), breathe into it (HUMID).

## Update Dec 7 (night): is the tree needed at all?

Checked on S1 + S2 with `tools/compare_models.py` (every session tested by models trained on the other):

| Model | S1 held out | S2 held out |
|---|---|---|
| Three hand rules, round numbers, no training (free fall > 0.10 s, tilt > 60 deg, light > 300) | 100% | 100% |
| Depth-3 tree, 7 features (the demo model) | 87.5% | 100% |
| Random forest, 12 features | 95.8% | 100% |

So on clean trial events the learned models add nothing. The classes are far apart (closest pair: firm setdown 0.08 s of
free fall, drop10 0.11 s). That is a property of our protocol, not of package handling. The edge-case session in
`docs/TRIAL_SHEET.md` is there to find where the thresholds break. We report whatever comes out, also if the rules win.
`features.py` now also writes n_impacts, ff_runs, pre_motion_g and settle_s. The 7 original features, the labels and the
demo tree are unchanged (checked: old columns identical, `--check` passes, S1 -> S2 still 100%).

---

Earlier notes (Dec 7, afternoon):

Status (Dec 7): **ideas 1 and 2 are built** in `tools/live_demo.py` + `tools/live_demo.html`. Not yet tried with the board.

## How to run it

```
python tools/live_demo.py --port COM3 --save DEMO_dec9          # live, also saves the raw stream
python tools/live_demo.py --replay data/S2_camilo_blue.csv       # backup, real speed (--speed 3, --start 60, --loop)
```

Then open http://localhost:8000 and press F11.

- The laptop does the classification. It reads the raw CSV stream that package_logger.ino already sends, runs the
  features.py detector sample by sample, and uses the depth-3 tree trained at start-up on S1 blue + S2 blue
  (143 events: free fall > 0.095 s -> DROP, tilt > 66 deg -> TIP, light_rise > 384 -> OPEN, else NORMAL).
  So it does not depend on a decision format from the board. Lines from the board that start with `#` are shown at the bottom.
- `--check file.csv` compares the streaming detector with features.py. On Dec 7 it matched exactly (same events and
  features) on S1 blue (both parts), S2 blue, S1 white, LEAK_1, LEAK_2 and BENCH_2.
- Replaying S2 gives 71/71 correct against the typed labels. That is training data, so it only shows the pipeline works.
- The page shows "typed: drop20" with a tick or a cross in replay mode only.
- The event label appears about 2 s after the box is set down, because the detector waits MERGE_S = 2 s of quiet.
- The drop height from free fall reads low (drop30 gives 16 to 28 cm), so present it as "about".
- If the USB cable drops, the program reconnects by itself and starts a new detector (keep the box still 2 s).

## Context

- The demo is live, in front of the class, and there are screens in the room.
- The board has an LCD, but it is **inside the closed box**, so nobody can see it. Seeing what the sensor "thinks" needs another display.

## Idea 1: a live web page on the laptop

A small local web page (or Python window), shown on the room screens, fed by the board over USB serial:

- live plots of |a|, tilt and light;
- a big label for each finished event: **NORMAL / DROP / TIP / OPEN**, in colour;
- for drops, the estimated height from free fall (h = g t² / 2), e.g. "DROP ~20 cm";
- a running "shipping report" (list of events with time), shown at the end.

What it needs from the board: the decision for each event printed on serial (class, and ideally the features), in addition to the raw CSV stream. The format still needs to be agreed with Dhruv after the detector is ported.

## Idea 2: replay mode (backup)

The same page can replay a recorded session (e.g. `S2_camilo_blue.csv`) as if it were live, using `features.py` and the trained tree on the laptop. If the board or the cable fails during the demo, there is still something to show.

## Idea 3: a short demo script (about 3 min)

1. The box still: nothing happens.
2. `carry` → NORMAL.
3. Drop from 20 cm → DROP (~20 cm).
4. `tipside` → TIP.
5. Lid off → OPEN.
6. Flashlight on the box → nothing (why the opaque box was needed).
7. Optional: show the white box and the "no motion = OPEN" shortcut story (LAB_NOTEBOOK entries 10 and 11).

## Risks to plan for

- The room must have the lights on: in the dark, opening the lid gives no light signal.
- Give the USB cable slack; it disconnected once during S1.
- Drop onto the laptop sleeve, never onto a hard floor.
- Record a backup video before Dec 9.

## Other ideas to make the project deeper (for the report, if there is time)

- A blind session with "trick" events: a knock on the table, a small push, opening the lid while holding the box, a drop onto something soft, a slow 45 degree tilt, a 5 cm drop.
- Drop height estimation from free fall, with the error against 10/20/30 cm. The peak g is no use for this, because the accelerometer clips at ±16 g.
- A learning curve (how many training events are needed), sensor ablation, and a comparison of the tree with kNN and logistic regression.
- Low power: BMA400 wake-on-motion, measure current, estimate battery life.
- An event log on the board (time-stamped events in memory).
