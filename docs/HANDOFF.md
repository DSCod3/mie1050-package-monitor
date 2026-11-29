# Handoff to Camilo, week of Nov 30

Dhruv is closed from Nov 30 to Dec 6 (tutorial Dec 3, two finals Dec 4, JLPT Dec 6) and back on Mon Dec 7.

## Decisions from the Nov 29 bench test

| Item | Result | Decision |
|---|---|---|
| Logger timing | 100.0 Hz, 0 late rows over 45 s | Done |
| Accelerometer | Shake to 10.5 g, tip seen | Used |
| Light | Sealed about 1,257 counts, noise 2. Lid off +190 counts. Flashlight on the closed lid reached about +180, a light leak | Used, after the leak fix below |
| On-board microphone (ADS1015 ch 0) | Flat for the whole recording, confirmed dead | Out of the classifier |

**The classifier uses accelerometer and light only.** That is two sensor types, which meets the requirement. A new microphone, if one arrives, is a demo add-on only, because adding it to the classifier after session 1 means re-recording sessions 1 and 2.

## Before session 1: fix the light leak (15 min)

1. Cover the whole underside of the lid with black electrical tape, and tape around the lid seam and the gap around the USB cable.
2. Record 30 s: still, flashlight on the lid seam and USB side for 10 s, then lid off for 3 s.
   `python tools/capture.py --port COM5 --test LEAK_1 --operator Camilo --room "room" --mat table --seconds 30`
3. `python tools/quicklook.py data/LEAK_1.csv`. Pass: the flashlight moves the light reading by less than about 30 counts while lid-off still jumps by well over 100.
4. If it still leaks, tell Dhruv the same day. Keep the tape exactly the same for every session after this.

## Your week, about 9 hours

| When | Task | Time | Done when |
|---|---|---|---|
| By Tue Dec 1 | Leak fix, then session 1 (60 events, `docs/TRIAL_SHEET.md`) | 1.5 h | `data/S1_camilo.csv` and its `_events.csv` pushed |
| By Wed Dec 2 | Session 2, a friend handling the box, different room or surface | 1 h | `data/S2_*.csv` pushed |
| By Fri Dec 4 | Feature tables with `tools/features.py`, then a depth-3 tree: train on S1, test on S2, then swap | 3 h | Confusion matrix both ways, plus "accelerometer only" for the fusion comparison |
| By Sun Dec 6 | Figures and the first slide draft | 2 h | Three figures, seven slides with placeholders |
| By Sun Dec 6 | Export the trees to `tree_model.h` with `export_model.py` | 1 h | Header pushed |

Gate on Wed Dec 2: if `features.py` shows that drops, tips and openings do not separate in S1 and S2, message Dhruv that day. A 10-minute call is fine.

## Recording and feature commands

    python tools/capture.py --port COM5 --test S1_camilo --operator Camilo --room "where" --mat "what the box lands on"
    python tools/quicklook.py data/S1_camilo.csv
    python tools/features.py data/S1_camilo.csv --plot
    git add data
    git commit -m "Session 1"
    git push

`features.py` prints one row per detected event with the label it matched. Check that every label found an event (no NOTE lines) and look at `S1_camilo_events.png`. Train on these features (sound_ratio stays out):

    freefall_s, peak_g, tilt_max_deg, motion_rms_g, duration_s, light_rise, light_fall

`drop_cm` is for the report and the demo display, not for the tree.

## Optional: an external microphone (demo add-on only)

Only if it is wired and logging by Wed Dec 2. Otherwise drop it.

- Get an analog mic breakout that runs on 3.3 V (MAX9814 or MAX4466 type), with headers already soldered, plus female-to-female jumper wires. No external power supply is needed.
- Do not solder anything onto the course board. Wire the breakout to a header pin the board already exposes for a spare ADS1015 input or an ESP32 analog pin, plus 3V3 and GND. Check the pinout sheet first.
- In Serial Monitor press `c` (channel scan) while clapping. The channel whose span jumps is the mic. Press `m` until the logger uses that channel.
- It shows sound on the demo screen. It is not a classifier input.

## If something breaks

| Problem | Do this |
|---|---|
| No data rows | Close the Arduino Serial Monitor. Check the COM port. Press the board's reset button |
| Many late rows | In the sketch set `MIC_BURST` to 2, upload again, press `b` |
| A label has "no detected event before it" | The event was too gentle, or the label was typed before the box settled. Redo that event and type `x` for the bad one |
| Lid pops off on drops | Second elastic band. Do not glue it, OPEN events need it to come off |
| Board resets on impact | Stop dropping. Check the USB plug. Drop from 20 cm max and note it |

## Dhruv after Dec 6

| When | Task |
|---|---|
| Mon Dec 7 | `package_monitor.ino`: the `features.py` detector ported to the board, the tree, the decision, display and buzzer. Blind session together. Freeze |
| Tue Dec 8 | Rehearsal, twice, timed |
| Wed Dec 9 | Demo |
