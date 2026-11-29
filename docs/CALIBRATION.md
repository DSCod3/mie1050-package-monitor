# Calibration and checks

Five checks. All of them use `package_logger.ino` and `tools/capture.py`, then `tools/quicklook.py` to read the numbers. Write each result in the table at the bottom.

| # | Check | How | Pass | Feeds |
|---|---|---|---|---|
| 1 | Sample timing | Serial Monitor, key `b` | Worst-case period under about 7,000 us. `quicklook` shows 100 Hz and 0 late rows over 60 s | Free-fall time is counted in samples, so the rate must be real |
| 2 | Accelerometer, six faces | `--test CAL_faces`: rest the bare tray on each of its six faces for 10 s, label each `hold` with a note (`hold +z`) | Each face reads 1 g within about 0.05 g on one axis | Tilt angle feature, and the 0.35 g free-fall threshold |
| 3 | Sealed-box light | `--test CAL_light`: lid on, 60 s untouched in normal room light. Then flashlight on the lid seam and the USB side (`bright`). Then lid off for 5 s (`open`) | Sealed SD is small against the open-lid step. Flashlight changes the reading by far less than opening does | Kalman R for the light filter, and the OPEN threshold |
| 4 | Microphone level | `--test CAL_mic`: 30 s quiet (`hold`), three claps at 30 cm (`clap`), lid off and on (`open`) | Clap `mic_pp` is at least 5 times the quiet 99th percentile. If not, press `g` for 2x or 4x gain and repeat | Sound-ratio feature. If it fails at 4x, the microphone is dropped and the system runs on two sensor types |
| 5 | Drop height | Part of session 1: the `drop10`, `drop20`, `drop30` events | Estimated height from free-fall time tracks the taped height | Reported drop height, h = g t^2 / 2 |

Checks 1, 3 and 4 need the printed box. Check 2 only needs the tray.

## Results

| Check | Date | Who | Result | Pass? |
|---|---|---|---|---|
| 1 Timing: worst-case period (us), rate (Hz), late rows | | | | |
| 2 Faces: reading on +x, -x, +y, -y, +z, -z (g) | | | | |
| 3 Light: sealed mean and SD, flashlight max, open max (counts) | | | | |
| 4 Mic: quiet 99th pct, clap max, gain used | | | | |
| 5 Drop: estimated height at 10, 20, 30 cm | | | | |

## What is not calibrated, and why

- Temperature, humidity, pressure, air quality: not used in the baseline.
- Ultrasonic range: not used in the baseline. It was calibrated in the range-sensor assignment if it is added later.
- Absolute sound level: the feature is a ratio to the quiet level measured at the start of each recording, so no absolute calibration is needed.
- Absolute light level: same idea, the feature is the rise above the sealed-box level.
