# PARCEL: package handling monitor

MIE1050 Design of Intelligent Sensor Networks, Fall 2026, University of Toronto.
Group 9: Camilo Upegui and Dhruv Sharma.

The course sensor board (ESP32-S3) sits in a 3D-printed box next to a payload bay. A laptop program cuts the sensor stream into handling events, names each one, and turns the package verdict from **ACCEPT** to **INSPECT** with the reason and the time. It also shows live states for the lid, the contents and the environment.

| Output | Classes | Sensors |
|---|---|---|
| Handling event | NORMAL, DROP (with height), TOSS, ROUGH, TIP, TILT, OPEN, PEEK | Accelerometer (BMA400, 100 Hz) and light (photoresistor, 10 Hz) |
| Contents | SECURE, SHIFTED, EMPTY | Ultrasonic range sensor (5 Hz) |
| Environment | OK, HOT, COLD, HUMID, AIR | BME680 (1 Hz) |

The on-board microphone reads a fixed 0.50 V and is not used.

## Results in brief

- Hand thresholds raise an alert about 0.25 s after an event starts. An extra-trees model (300 trees, 15 features, 284 labelled events) names the finished event.
- On an operator the model never trained on, 82% of 73 events were named correctly. In a new room, 85% of 40 demo steps were named correctly.
- Every accuracy figure is held out: one session or one operator is left out at a time and predicted by a model trained on the rest.

The full method, calibration and test results are in the final report.

## Repository layout

| Folder | Contents |
|---|---|
| `firmware/package_logger/` | Arduino sketch for the board. Streams the accelerometer and light at a fixed 100 Hz, and the ultrasonic and BME680 every 200 ms, over USB serial |
| `tools/` | Python: recording, event detection, features, models, live demo page, analysis and report figures (table below) |
| `data/` | Every recording with its typed labels and feature tables, plus `results/` with the analysis outputs (see `data/README.md`) |
| `cad/` | Box body, lid, payload parts (STEP and STL), dimensioned drawing and the CadQuery scripts that generate them (see `cad/README.md`) |
| `docs/TRIAL_SHEET.md` | The event list and protocol followed in every labelled session |
| `docs/report/` | Figures used in the report |

| Script | What it does |
|---|---|
| `tools/capture.py` | Records the serial stream and the labels typed after each event |
| `tools/quicklook.py` | Plots one recording and prints the sample rate and rest levels |
| `tools/features.py` | Detects events and computes the 15 features per event |
| `tools/train_tree.py`, `tools/compare_models.py` | Four-class tree and the comparison of hand rules against learned models |
| `tools/train_fine.py` | Eight-class models, held-out tests and the saved extra-trees model |
| `tools/live_demo.py` + `live_demo.html` | Live page in the browser: streaming detector, alerts, live states and the verdict |
| `tools/analyze_monday.py` | Calibration, repeatability, reliability, sensitivity and before-and-after results |
| `tools/report_figures.py` | Report figures and the alert-latency table |
| `tools/export_model.py` | Exports a depth-3 tree to a C header |

## Running it

    pip install -r requirements.txt

1. **Board.** Open `firmware/package_logger/package_logger.ino` in the Arduino IDE (board: ESP32S3 Dev Module). Install the SparkFun BMA400, Adafruit ADS1X15, Adafruit BME680, Adafruit ST7735 and ST7789, and Adafruit GFX libraries, then upload.
2. **Live demo.** With the board on USB:

       python tools/live_demo.py --port COM3 --fine

   then open http://localhost:8000. Without the board, replay a recording:

       python tools/live_demo.py --replay data/S4_dhruv_fine.csv --speed 4 --fine

3. **Reproduce the results.**

       python tools/features.py data/S3_camilo_fine.csv data/S4_dhruv_fine.csv
       python tools/train_fine.py data/S1_camilo_blue_all_features.csv data/S2_camilo_blue_features.csv data/S3_camilo_fine_features.csv data/S4_dhruv_fine_features.csv
       python tools/analyze_monday.py
       python tools/report_figures.py

## License

MIT, see `LICENSE`.
