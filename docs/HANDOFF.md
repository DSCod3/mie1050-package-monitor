# Handoff to Camilo, Sunday Nov 29

Dhruv is closed from Nov 30 to Dec 6 (tutorial Dec 3, two finals Dec 4, JLPT Dec 6) and is back on Mon Dec 7. This page is everything needed to keep the project moving in that week.

## What you get on Sunday

- The board in its tray, the printed box and lid, a USB cable, an elastic band, a tape measure
- This repository
- Session 1 already recorded together (about 45 minutes of the meeting)

## Your week, about 8 hours

| When | Task | Time | Done when |
|---|---|---|---|
| Sun Nov 29, together | Calibration checks 1 to 4, then session 1 (60 events) | 1.5 h | `data/S1_*.csv` committed, `docs/CALIBRATION.md` table filled |
| By Wed Dec 2 | Session 2 alone or with a friend handling the box, different room or surface | 1 h | `data/S2_*.csv` committed |
| By Fri Dec 4 | Features and tree on the laptop: run the laptop replay of `package_core.h` on S1 and S2 to get one feature row per event, then a depth-3 tree, train on S1 and test on S2, then swap | 3 h | Confusion matrix for both directions, and the same for "no mic" and "accel only" |
| By Sun Dec 6 | Slides, first draft (structure is in the plan doc) | 1.5 h | 6 slides with placeholders for the final numbers |
| By Sun Dec 6 | Export the three trees to `tree_model.h` with `export_model.py` | 1 h | Header file committed |

`package_core.h` (detector and 7 features) is Dhruv's. He commits it by Sunday night, written against the first real recording. If it is not in the repo by Monday, compute the 7 features in your own notebook from the definitions in the plan doc and say so, and Dhruv ports them on Dec 7.

Gate on Wed Dec 2: if `quicklook` shows that drops, tips and openings are not clearly separable by eye in S1 and S2, message Dhruv that day. A 10-minute call is fine during his closed week. Bigger changes are not.

## What Dhruv does

| When | Task |
|---|---|
| Sat Nov 28 | Box printed, logger flashed and bench-checked, repo created |
| Sun Nov 29 | Session 1 with you, hand over the board, commit `package_core.h` that evening |
| Mon Dec 7 | `package_monitor.ino`: detector, features, your tree, decision, display and buzzer. Blind session with you. Freeze |
| Tue Dec 8 | Rehearsal, twice, timed |
| Wed Dec 9 | Demo |

## Recording a session

    python tools/capture.py --port COM3 --test S2_camilo --operator Camilo --room "where" --mat "what the box lands on"

Follow `docs/TRIAL_SHEET.md`. Type the label after each event. `x` discards the last event. `q` stops.

Then:

    python tools/quicklook.py data/S2_camilo.csv
    git add data && git commit -m "Session 2" && git push

## If something breaks

| Problem | Do this |
|---|---|
| No data rows | Close the Arduino Serial Monitor. Check the port name. Press the board's reset button |
| Many late rows, or rate below 100 Hz | In the sketch set `MIC_BURST` to 2, upload again, press `b` |
| `mic_pp` does not move on a clap | Press `g` in the Serial Monitor for more gain. If still flat at 4x, carry on without the microphone and tell Dhruv |
| Light barely changes when the lid comes off | Record in a brighter room. Check that the sensor is not covered by a wire |
| Lid pops off on drops | Second elastic band. Do not glue or tape it shut, OPEN events need it to come off |
| Board resets on impact | Stop dropping. Check the USB plug. Lower the drop height to 20 cm and note it |
