# data

One set of files per recording, written by `tools/capture.py` (or `tools/live_demo.py --save`):

- `<name>.csv` raw rows at 100 Hz (accelerometer and light), with slow `E` rows every 200 ms (ultrasonic and BME680)
- `<name>_events.csv` the labels typed after each event
- `<name>_meta.json` operator, room, box and surface
- `<name>_features.csv` one row per detected event, written by `tools/features.py`
- `trial_log.csv` one line per recording

| Prefix | What it is | Used in the report |
|---|---|---|
| `BENCH_` | Bench checks of the logger | Section 3.5 |
| `CAL_` | Calibration holds (six faces, ultrasonic, light, environment) | Section 3 |
| `S1_` to `S4_` | Labelled handling sessions, named by operator | Sections 4.1 and 4.2 |
| `LEAK_` | Early closed-box light leak checks | Development only |
| `TEST_` | First tests of the streaming firmware | Development only |
| `DEMO_` | The Dec 9 demo runs | Section 4.3 |
| `REP_`, `REL_`, `SENS_` | Repeatability, reliability and sensitivity tests | Section 4.3 |
| `BA_` | Before-and-after tests of the two improvements | Section 4.4 |

`results/` holds the analysis outputs: `fine/` (eight-class model), `monday/` (calibration and Section 4.3 tests), `s1_to_s2/` and `white_vs_blue/` (four-class tree tests).
