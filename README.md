# MIE1050 project: package handling monitor

Group 9, Camilo Upegui and Dhruv Sharma. Demo Wed Dec 9, report due Dec 16.

The course sensor board sits in a printed box with a payload bay. It watches how the box is handled and decides ACCEPT or INSPECT, with a reason: DROPPED (with estimated height), TIPPED or OPENED. Two sensor types are fused: accelerometer and light. The on-board microphone was found dead on Nov 29 and is out of the classifier.

## Where things are

| Folder | Contents | Status |
|---|---|---|
| `firmware/package_logger/` | Raw logger, 100 Hz, for data collection | Runs on the board (100.0 Hz, 0 late rows). Keys `c` and `m` added Nov 29, not yet run |
| `firmware/package_monitor/` | Detector, features, tree and decision on the board | Not started. Needs session 1 data first |
| `tools/capture.py` | Records the serial stream and the typed labels | Used for the Nov 29 bench checks |
| `tools/features.py` | Detects events, extracts features, matches labels | Tested on BENCH_2 and synthetic tip and drop data |
| `tools/quicklook.py` | Plots one recording, prints rate and baselines | Tested on a synthetic recording |
| `docs/TRIAL_SHEET.md` | Event list and the order for each session | Ready |
| `docs/CALIBRATION.md` | Five checks and a results table | Ready |
| `docs/HANDOFF.md` | What Camilo needs for the week of Nov 29 | Ready |
| `cad/` | Box body and lid (STEP, STL, drawing, generator script) | Draft C, large variant. Not printed or fit-checked yet |
| `data/` | Recordings | Empty |

## Quick start

    pip install -r requirements.txt

1. Arduino IDE: open `firmware/package_logger/package_logger.ino`, board "ESP32S3 Dev Module", install the SparkFun BMA400, Adafruit ADS1X15, Adafruit ST7735 and ST7789, and Adafruit GFX libraries. Upload.
2. Serial Monitor at 115200. Check the `#` start-up lines, then press `b` and read the worst-case period.
3. Close the Serial Monitor. Record:

       python tools/capture.py --port COM3 --test BENCH_dhruv --operator Dhruv --room desk --seconds 60
       python tools/quicklook.py data/BENCH_dhruv.csv

## Signal chain

    accelerometer 100 Hz, +/-16 g  --\
    light 10 Hz (median + Kalman)  ---+--> event detector --> 7 features --> depth-3 tree --> ACCEPT / INSPECT + reason
    (microphone: out, dead on board)       (start 5 sigma,    freefall_s, peak_g, tilt_max_deg, NORMAL / DROP / TIP / OPEN
                                            stop 2 sigma)     motion_rms_g, duration_s,
                                                              light_rise, light_fall

The detector and the tree export are reused from the elevator pattern-recognition assignment. The light filter is reused from the digital-filter assignment.

## Rules

- One recording per session name. Never overwrite a file in `data/`.
- Commit data the day it is recorded.
- The classifier is frozen on Mon Dec 7. After that, only fixes that the rehearsal forces.
