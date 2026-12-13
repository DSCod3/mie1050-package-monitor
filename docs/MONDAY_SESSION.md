# Monday Dec 14 data session (10 AM, Myhal)

Calibration plus the three planned tests the report needs: repeatability, reliability and sensitivity.
About 4 hours, a lot of it passive. Files pushed by 2 PM, then `python tools/analyze_monday.py` makes every
table and figure in `data/results/monday/`.

Firmware: the current `package_logger.ino` (no change). Record everything with `tools/capture.py`, not the
live page, because the analysis needs the typed labels. Every label below is one capture.py already
knows. The words after it are a note: type them on the same line, they are what the analysis reads.

    python tools/capture.py --port COMx --test NAME --operator Camilo --room "Myhal" --box "blue box large"

Type the label after the action is finished and the box is still. Type `x` after any movement that is
not a trial. `q` ends the recording.

## Thermo-hygrometer reference (runs through the whole session)

Put the thermo-hygrometer in the payload bay next to the board. Every 5 minutes during the CAL_
recordings, and every 10 minutes during REL_still, read it and type its numbers into whatever recording
is running:

    hold ref 21.4 38          (temperature in C, then humidity in %)

Do NOT type ref lines during REP_, SENS_ or BA_ recordings (they would take an event's label).

## Order

| # | Recording (--test) | What to do | Labels to type | Time |
|---|---|---|---|---|
| 1 | CAL_faces | Box on each of its 6 faces on a level table (check with a phone level), 10 s still on each | `hold +x`, `hold -x`, `hold +y`, `hold -y`, `hold +z`, `hold -z` (name the face as you like, the analysis finds the axis). 2 ref lines | 20 min |
| 2 | CAL_ultra | Lid off, flat card at 5 tape-measured distances from the sensor face, 10 s still each | `hold 30`, `hold 50`, `hold 70`, `hold 90`, `hold 110` (tape distance in mm). Ref lines | 20 min |
| 3 | CAL_light | Lid off, phone light meter next to the light sensor, 5 lighting levels (dark to bright), 10 s each. Then lid on for 30 s | `hold lux 3` ... `hold lux 800` (the phone's number), then `hold closed`. Ref lines | 15 min |
| 4 | REP_1 | Lid on. 10 drops from 20 cm, 10 tips onto the side, 10 lid openings (lid off 3 s, back on) | `drop20`, `tipside`, `open` after each one | 30 min |
| 5 | REP_demo | The 7-step demo, 5 times in a row | `carry`, `tilt`, `slam`, `peek`, `open`, `drop20`, `tipside` | 20 min |
| 6 | SENS_1 | Lid on. Room lights off then on, 5 times. Flashlight on the lid 5 s, 5 times. 10 knocks on the table next to the box | `bright lights` x5, `bright flash` x5, `knock` x10 | 15 min |
| 7 | SENS_surface | 5 set-downs and 5 drops from 20 cm on each of: table, floor, bed or couch | `setdown table`, `drop20 table`, `setdown floor`, `drop20 floor`, `setdown bed`, `drop20 bed` | 20 min |
| 8 | SENS_env | Lid off. Warm hand 3 cm from the BME680 for 30 s, breathe on it 3 times, alcohol wipe next to it for 30 s. 1 min between | `hold hand`, `hold breath`, `hold wipe` | 10 min |
| 9 | BA_light_room1, _room2, _room3 | Three rooms with different light. In each: first one 1 cm peek and one full opening as the room's reference, then 5 peeks and 5 openings | `peek cal`, `open cal`, then `peek` x5, `open` x5 | 30 min |
| 10 | BA_latch_off, BA_latch_on | 10 drops from 20 cm without the lid latch (and no band), then 10 with it | `drop20` x10 each | 15 min |
| 11 | REL_still | Lid on, box in a cooler spot (near a window), untouched for 60 min. Ref lines every 10 min. Label nothing else | ref lines only | 60 min, passive |
| 12 | REL_walk | Box in a backpack, 10-minute walk, then put it down | `carry walk` once at the end | 12 min |
| 13 | REL_usb1, _usb2, _usb3 | Start, 30 s still, `q`. Unplug the USB, plug it back in, next one | none | 5 min |

Push everything in `data/` with a short note file `data/MONDAY_notes.txt` (anything odd, who did what).

## What the analysis gives the report

| Report section | From | Result |
|---|---|---|
| 3.1 Accelerometer | CAL_faces | Offset and scale per axis, rest noise |
| 3.2 Ultrasonic | CAL_ultra | Error against the tape, fitted line, spread |
| 3.3 Temperature and humidity | every ref line | BME680 minus reference, and how it tracks the cold spot |
| 3.4 Light | CAL_light | Counts against the phone's lux, closed-box level |
| 3.5 Microphone and timing | CAL_scan_2026-12-12.txt, all recordings | Mic verified dead. Sample period, rate, late rows |
| 4.3 Repeatability | REP_1, REP_demo | Spread of free-fall time, tilt and light rise. Pass rate per demo step |
| 4.3 Sensitivity | SENS_ | False alerts per outside stimulus, drop reading per surface |
| 4.3 Reliability | REL_ | False alerts per hour, what a walk does, start-up after a replug |
| 4.4 Improvements | BA_ | Peek and open accuracy with the fixed line and with the room's own line. Lid alerts on drops with and without the latch |
