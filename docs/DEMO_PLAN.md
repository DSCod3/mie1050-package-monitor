# Demo plan (Dec 9)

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
