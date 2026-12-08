#!/usr/bin/env python3
"""
MIE1050 project - package logger capture (Group 9: Camilo Upegui, Dhruv Sharma)

Records the CSV stream from package_logger.ino into one file per session and stamps a label
after each event. Same idea as the elevator capture.py, with the labels changed.

Usage
-----
  python tools/capture.py --port COM3 --test S1_dhruv --operator Dhruv --room "MY480 hallway"
  python tools/capture.py --port COM3 --test BLIND_1 --operator Camilo --room "MY480" --blind
  python tools/capture.py --port COM3 --test BENCH --operator Dhruv --room desk --seconds 60   (bench check)

While recording
  1. Seal the box, put it down, keep it still for the first 2 s (the script says when).
  2. Do ONE event, put the box down, wait 2 s.
  3. Type the label of the event that just ended and press ENTER:
        carry  setdown  stairs  clap  bright            (NORMAL)
        drop10  drop20  drop30  dropedge                (DROP, height in cm, measured with a tape)
        tipside  tipflip                                (TIP)
        open  openquiet                                 (OPEN, then close and re-seal before the next event)
        dropsoft drop5 dropwalk toss  shake  slam  knock  (edge cases and the eight-class session, see docs/TRIAL_SHEET.md)
        tipslow  tipback  openhold  opendim  peek  tilt
        hold                                            (nothing happened: sealed-box baseline)
        band                                            (NORMAL: elastic band taken off or put back, before/after OPEN)
        x                                               (discard the event that just ended; also type it after any
                                                         movement that is not a trial event, e.g. walking back from
                                                         the stairs, so a later label cannot take that movement)
     A note can follow the label, e.g.  drop20 landed on a corner
     In --blind mode type only a number (1, 2, 3 ...). The performer keeps the order sheet.
  4. After the last label type q and ENTER, then open the box.

Files written to --outdir (default data/)
  <test>.csv          raw rows: time_ms,dt_us,ax_g,ay_g,az_g,light,light_seq,mic_raw,mic_pp
  <test>_events.csv   wall_time_s,board_time_ms,label   (saved the moment ENTER is pressed)
  <test>_meta.json    operator, room, box, mat, date, blind
  trial_log.csv       one line per recording

Needs pyserial (pip install pyserial).
"""
import argparse, csv, difflib, json, math, sys, threading, time
from pathlib import Path

try:
    import serial
except ImportError:
    sys.exit("pyserial is missing: pip install pyserial")

HEADER = "time_ms,dt_us,ax_g,ay_g,az_g,light,light_seq,mic_raw,mic_pp".split(",")
LABELS = {"carry": "NORMAL", "setdown": "NORMAL", "stairs": "NORMAL", "clap": "NORMAL", "bright": "NORMAL", "hold": "NORMAL",
          "band": "NORMAL", "peek": "PEEK", "tilt": "TILT",     # peek / tilt: for testing the live-demo rules, not tree classes
          "dropsoft": "DROP", "drop5": "DROP", "dropwalk": "DROP", "toss": "DROP",   # edge cases (Dec 8), see TRIAL_SHEET.md
          "slam": "NORMAL", "shake": "NORMAL", "knock": "NORMAL",
          "tipslow": "TIP", "tipback": "TIP", "openhold": "OPEN", "opendim": "OPEN",
          "drop10": "DROP", "drop20": "DROP", "drop30": "DROP", "dropedge": "DROP",
          "tipside": "TIP", "tipflip": "TIP", "open": "OPEN", "openquiet": "OPEN"}


def parse_args():
    p = argparse.ArgumentParser(description="Capture the package_logger.ino CSV stream")
    p.add_argument("--port", required=True, help="Serial port, e.g. COM3 or /dev/ttyUSB0")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--test", required=True, help="Session name used for the files, e.g. S1_dhruv")
    p.add_argument("--seconds", type=float, default=7200, help="Longest recording (q + ENTER stops earlier)")
    p.add_argument("--operator", default="", help="Who handles the box")
    p.add_argument("--room", default="", help="Where, e.g. 'MY480 hallway'")
    p.add_argument("--box", default="printed box draft A", help="Which box and lid")
    p.add_argument("--mat", default="", help="What the box is dropped on")
    p.add_argument("--blind", action="store_true", help="Blind session: labels are numbers only")
    p.add_argument("--note", default="")
    p.add_argument("--outdir", default="data")
    return p.parse_args()


def listener(events, stop, latest_ms, events_path, blind):
    n = 0
    while not stop.is_set():
        try:
            text = input().strip()
        except (EOFError, KeyboardInterrupt):
            return
        if text.lower() in ("q", "quit", "stop"):
            print("  [stopping...]"); stop.set(); return
        if not text:
            continue
        n += 1
        ev = (time.time(), latest_ms[0], text)
        events.append(ev)
        with open(events_path, "a", newline="") as f:      # saved now, not at the end
            csv.writer(f).writerow(ev)
        word = text.split()[0].lower()
        if word == "x":
            print(f"  [saved: the event before {latest_ms[0]} ms will be DISCARDED]")
        elif blind:
            print(f"  [saved: blind event {text} at {latest_ms[0]} ms]" if word.isdigit() else f"  ['{text}' is not a number. Blind sessions take numbers only. Type it again.]")
        elif word in LABELS:
            print(f"  [saved: {word} ({LABELS[word]}) at {latest_ms[0]} ms]   count so far: {sum(1 for e in events if e[2].split()[0].lower() == word)}")
        else:
            close = difflib.get_close_matches(word, list(LABELS) + ["x"], n=2, cutoff=0.6)
            hint = f" Did you mean: {' or '.join(close)} ?" if close else ""
            bar = "  " + "!" * 72
            print("\n".join(["", bar,
                             f"  !!  '{word}' is NOT a known label and was NOT used.{hint}",
                             "  !!  Type the correct label NOW, before the next event.",
                             f"  !!  Known: {' '.join(LABELS)}",
                             bar, ""]))


def main():
    a = parse_args()
    out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)
    data_path, events_path, meta_path = out / f"{a.test}.csv", out / f"{a.test}_events.csv", out / f"{a.test}_meta.json"
    if data_path.exists():
        sys.exit(f"{data_path} already exists. Use a new session name.")
    while not a.operator: a.operator = input("Operator (who handles the box): ").strip()
    while not a.room: a.room = input("Room / place: ").strip()
    if not a.mat: a.mat = input("Drop surface (e.g. yoga mat on tile), ENTER to skip: ").strip()
    meta = {"operator": a.operator, "room": a.room, "box": a.box, "mat": a.mat, "blind": bool(a.blind), "note": a.note,
            "date": time.strftime("%Y-%m-%d"), "start_time": time.strftime("%H:%M")}

    ser = serial.Serial(a.port, a.baud, timeout=1)       # opening the port resets the board, keep its boot lines
    json.dump(meta, open(meta_path, "w"), indent=2)
    with open(events_path, "w", newline="") as f:
        csv.writer(f).writerow(["wall_time_s", "board_time_ms", "label"])

    print("Port open, waiting for data...\n>>> KEEP THE BOX STILL for the first 2 seconds <<<")
    header, rows, bad, late = None, 0, 0, 0
    events, latest_ms, stop = [], [0], threading.Event()
    threading.Thread(target=listener, args=(events, stop, latest_ms, events_path, a.blind), daemon=True).start()
    amax, lmin, lmax, mmax = 0.0, 10**9, -10**9, 0        # per-second summary for the status line
    t0 = time.time()
    try:
        env_f = None
        with open(data_path, "w", newline="") as f:
            w = csv.writer(f)
            while time.time() - t0 < a.seconds and not stop.is_set():
                line = ser.readline().decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                if line.startswith("#"):
                    print(f"  [board] {line}"); continue
                if line.startswith("E,"):                # slow sensors (ultrasonic, BME680): their own file
                    if env_f is None:
                        env_f = open(data_path.with_name(a.test + "_env.csv"), "w", newline="", buffering=1)
                        env_f.write("time_ms,us_mm,temp_C,rh_pct,press_Pa,gas_ohm,env_seq\n")
                    env_f.write(line[2:] + "\n"); continue
                if line.startswith("time_ms,"):
                    if header is None:
                        header = line.split(","); w.writerow(header)
                    continue
                parts = line.split(",")
                if header is None:
                    if len(parts) != len(HEADER): continue
                    header = HEADER; w.writerow(header); print("  (board header not seen, using the known header)")
                if len(parts) != len(header):
                    bad += 1; continue
                try:
                    ms, dt = int(parts[0]), int(parts[1])
                    ax, ay, az = float(parts[2]), float(parts[3]), float(parts[4])
                    light, mpp = int(parts[5]), int(parts[8])
                except ValueError:
                    bad += 1; continue
                latest_ms[0] = ms
                w.writerow(parts); rows += 1
                if dt > 15000: late += 1
                amax = max(amax, math.sqrt(ax * ax + ay * ay + az * az)); lmin = min(lmin, light); lmax = max(lmax, light); mmax = max(mmax, mpp)
                if rows == 200: print("  2 s of stillness recorded. Start the first event.")
                if rows % 100 == 0:
                    f.flush()
                    print(f"  t={rows / 100:5.0f}s late={late} bad={bad} | max|a| {amax:5.2f} g | light {lmin}..{lmax} | mic_pp max {mmax:4d} | labels {len(events)}   ", end="\r")
                    amax, lmin, lmax, mmax = 0.0, 10**9, -10**9, 0
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        stop.set(); ser.close()

    if header is None:
        for p in (data_path, events_path, meta_path): p.unlink(missing_ok=True)
        sys.exit("No data rows received. Is package_logger.ino flashed, the Arduino Serial Monitor closed, and the port right?")

    log_path = out / "trial_log.csv"; new = not log_path.exists()
    with open(log_path, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["test", "file", "samples", "bad", "late_rows", "seconds", "operator", "room", "box", "mat", "blind", "labels", "note", "started"])
        w.writerow([a.test, data_path.name, rows, bad, late, round(time.time() - t0, 1), a.operator, a.room, a.box, a.mat, int(a.blind),
                    len(events), a.note, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t0))])
    kept = [e for e in events if e[2].split()[0].lower() != "x"]
    print(f"\nSaved {rows} samples to {data_path} ({bad} malformed, {late} late rows)")
    print(f"{len(kept)} labels and {len(events) - len(kept)} discards in {events_path}. Check this matches the trial sheet.")
    print(f"Rate over the whole recording: {rows / max(time.time() - t0, 1e-9):.1f} rows/s (expected 100)")
    if not a.blind:
        counts = {}
        for e in kept: counts[e[2].split()[0].lower()] = counts.get(e[2].split()[0].lower(), 0) + 1
        print("Per label:", "  ".join(f"{k} {v}" for k, v in sorted(counts.items())))


if __name__ == "__main__":
    main()
