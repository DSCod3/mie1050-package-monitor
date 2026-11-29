# data

One set of files per recording, written by `tools/capture.py`:

- `<test>.csv` raw rows at 100 Hz
- `<test>_events.csv` the labels typed after each event
- `<test>_meta.json` who, where, which box, which mat
- `trial_log.csv` one line per recording

Naming: `BENCH_<name>` for bench checks, `CAL_<what>` for calibration holds, `S1_<name>` and `S2_<name>` for the labelled sessions, `BLIND_1` for the blind session.

Commit the recordings. They are small (about 5 MB per hour) and the report needs them.
