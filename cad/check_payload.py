#!/usr/bin/env python3
"""
MIE1050 project - checks for the demo payload (Group 9). Run before printing.

  python check_payload.py [out_dir]

Builds the parts with build_payload.py and checks, against the box body and lid STEP files:
  1. every part is one valid solid
  2. SECURE layout: overlap volume and smallest gap for every pair (parts, body, lid)
  3. side clearance to the bay walls (parts lifted 2 mm so the floor contact does not hide it)
  4. SHIFTED: crate B out, the pad and its cargo slid along the bay in 2 mm steps
  5. insertion: every part lowered straight down from 40 mm above, lid off
  6. closing: the lid lowered onto the loaded box
  7. the print plate: parts do not touch each other
  8. every STL is a closed mesh (each edge shared by exactly two triangles)
Exits with code 1 if anything fails.
"""
import io
import sys
import struct
import contextlib
from pathlib import Path
import numpy as np
import cadquery as cq
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
import build_payload as B

HERE = Path(__file__).resolve().parent
BAY_ORIGIN = (53.11, -41.04, -6.0)          # bay corner (sensor wall, v = 0, floor) in box coordinates, LARGE variant
TOL = 1e-3                                  # mm3: anything above this counts as an overlap
fails = []


def vol(a, b):
    return a.intersect(b).Volume()


def gap(a, b):
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped); d.Perform(); return d.Value()


def check(ok, text):
    print(("  ok   " if ok else "  FAIL ") + text)
    if not ok:
        fails.append(text)


def stl_open_edges(path):
    data = Path(path).read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    tri = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=n, offset=84)["v"]
    pts, idx = np.unique(np.round(tri.reshape(-1, 3), 4), axis=0, return_inverse=True)
    f = idx.reshape(-1, 3)
    e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), axis=1)
    _, counts = np.unique(e, axis=0, return_counts=True)
    return n, int((counts != 2).sum())


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "payload")
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        parts, inst = B.main(out)
    body = cq.importers.importStep(str(HERE / "package_box_body.step")).val()
    lid = cq.importers.importStep(str(HERE / "package_box_lid.step")).val()
    T = cq.Location(BAY_ORIGIN)
    placed = {n: ch.obj.val().located(ch.loc).moved(T) for n, ch in inst.objects.items() if n != inst.name}
    names = list(placed)
    up = lambda s, dz: s.moved(cq.Location((0, 0, dz)))
    along = lambda s, du: s.moved(cq.Location((du, 0, 0)))

    print("1. parts")
    for n, p in parts.items():
        v = p.val(); bb = v.BoundingBox()
        check(v.isValid() and len(p.solids().vals()) == 1, f"{n}: one valid solid, {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm")

    print("2. SECURE layout, in the box with the lid on")
    for n in names:
        vb, vl, gl = vol(placed[n], body), vol(placed[n], lid), gap(placed[n], lid)
        check(vb < TOL and vl < TOL, f"{n}: overlap with body {vb:.3f} mm3, with lid {vl:.3f} mm3, gap to lid {gl:.2f} mm")
    worst = (9e9, "")
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = placed[names[i]], placed[names[j]]
            v, g = vol(a, b), gap(a, b)
            if v > TOL:
                check(False, f"{names[i]} and {names[j]} overlap by {v:.3f} mm3")
            seated = {names[i], names[j]} == {"pad", names[j]} and names[j].startswith("cargo") or (names[i] == "pad" and names[j].startswith("cargo"))
            if not seated and g < worst[0]:
                worst = (g, f"{names[i]} to {names[j]}")
    check(True, f"no two parts overlap. Smallest gap between parts that are not seated on each other: {worst[0]:.2f} mm ({worst[1]})")

    print("3. side clearance to the bay walls (parts lifted 2 mm)")
    for n in ("A", "B", "pad"):
        g = gap(up(placed[n], 2.0), body)
        check(g >= B.CLR - 0.01, f"{n}: {g:.2f} mm to the nearest wall")

    print("4. SHIFTED: crate B out, pad and cargo slide toward the sensor")
    movers = [n for n in names if n == "pad" or n.startswith("cargo")]
    travel = (B.BAY_U - B.CLR - B.PAD_L) - (B.CLR + B.A_L + 0.1)
    worst_v = 0.0
    for du in np.append(np.arange(0, travel, 2.0), travel):
        for n in movers:
            s = along(placed[n], -du)
            worst_v = max(worst_v, vol(s, body), vol(s, lid), vol(s, placed["A"]))
    check(worst_v < TOL, f"slide of {travel:.1f} mm: largest overlap with body, lid or crate A {worst_v:.3f} mm3")
    print(f"       target wall at {B.BAY_U - B.CLR - B.PAD_L:.1f} mm from the sensor wall when SECURE, {B.CLR + B.A_L + 0.1:.1f} mm when SHIFTED")

    print("5. insertion from above, lid off")
    for n in names:
        w = max(vol(up(placed[n], dz), body) for dz in np.arange(0, 41, 2.0))
        check(w < TOL, f"{n}: largest overlap with the body on the way down {w:.3f} mm3")

    print("6. closing the lid on the loaded box")
    w = max(vol(placed[n], up(lid, dz)) for n in names for dz in np.arange(0, 13, 2.0))
    check(w < TOL, f"largest overlap between the lid and any part while it comes down {w:.3f} mm3")

    print("7. print plate")
    plate = cq.importers.importStep(str(out / "payload_print_plate.step")).val()
    sol = plate.Solids()
    pb = plate.BoundingBox()
    gmin = min(gap(sol[i], sol[j]) for i in range(len(sol)) for j in range(i + 1, len(sol)))
    check(len(sol) == 8 and gmin > 3.0, f"{len(sol)} solids, {pb.xlen:.0f} x {pb.ylen:.0f} x {pb.zlen:.0f} mm, closest pair {gmin:.1f} mm apart, all on z = {pb.zmin:.1f}")
    check(all(abs(s.BoundingBox().zmin) < 1e-6 for s in sol), "every part sits flat on the plate")

    print("8. STL meshes")
    for f in sorted(out.glob("payload_*.stl")):
        n, bad = stl_open_edges(f)
        check(bad == 0, f"{f.name}: {n} triangles, {bad} open or shared-by-3 edges")

    print()
    if fails:
        print(f"{len(fails)} CHECK(S) FAILED:"); [print("  -", t) for t in fails]; sys.exit(1)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
