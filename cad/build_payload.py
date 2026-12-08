#!/usr/bin/env python3
"""
MIE1050 project - demo payload for the LARGE package box (Group 9)

A small "shipment" that fits the 110 x 86.6 x 38 mm payload bay and gives the ultrasonic sensor
a flat, hard target, so the contents states can be shown on purpose:

  launch pad   50 mm long, full bay width. Its front "blast wall" faces the sensor: that wall is the
               ultrasonic target. Five pegs hold the cargo.
  cargo        3 rockets, 1 wine bottle, 1 protein shaker. Each pushes onto a peg and is 29 mm tall,
               so with the lid on (4 mm above them) they cannot leave their 5 mm pegs.
  crate A      40 mm spacer ("FRAGILE"), sits between the sensor wall and the launch pad, on the side
               of the bay that the divider hides from the sensor. It keeps the target outside the
               sensor's blind zone.
  crate B      20 mm spacer ("DO NOT REMOVE"). With A and B in, the pad cannot move: SECURE, target at
               about 60 mm. Take B out and the pad can slide 20 mm when the box is tilted: SHIFTED,
               target at about 40 mm. Take the pad out: EMPTY.

Bay coordinates used here: u along the bay (0 = sensor wall, 110 = far wall), v across (0..86.6),
w up from the bay floor (0..38). The two transducers are at v = 48.9 and 70.9, w = 16.7.
The divider hides v < 40 from the sensor up to w = 31, so the spacers (v 0.5..34.5, 26 high) are in its shadow.

Usage:  python build_payload.py out_dir
Writes one STL and one STEP per part, payload_print_plate.stl / .step (everything laid out for one print)
and payload_installed.step (parts in place, bay coordinates).
Check the result with check_payload.py (interference, clearances, insertion, closed meshes).
Print: PLA, 0.4 mm nozzle, 0.16 or 0.20 mm layers, no supports, as oriented.
"""
import sys
from pathlib import Path
import cadquery as cq

BAY_U, BAY_V, BAY_W = 110.0, 86.6, 38.0
CLR = 0.5                       # per side to the bay walls (loose on purpose: the pad has to slide)
PAD_L, A_L, B_L = 49.6, 40.0, 19.2          # 108.8 in a 110 bay
PAD_V = BAY_V - 2 * CLR         # 85.6
DECK_T, WALL_T, WALL_H = 5.0, 2.4, 27.0
RIM_T, RIM_H = 2.0, 9.0
PEG_D, PEG_H, HOLE_D, HOLE_H = 6.0, 5.0, 6.5, 5.6      # 0.5 mm on diameter: cargo lifts off with two fingers
SP_V, SP_H = 34.0, 26.0         # spacer width and height
ITEM_H = 29.0
PEGS = [(15.0, 16.0), (15.0, 43.0), (15.0, 70.0), (35.0, 29.5), (35.0, 56.5)]      # (u from the wall face, v)
FONT = "DejaVu Sans"


def launch_pad():
    p = cq.Workplane("XY").box(PAD_L, PAD_V, DECK_T, centered=False)
    wall = cq.Workplane("XY").box(WALL_T, PAD_V, WALL_H, centered=False)
    rim = (cq.Workplane("XY").box(PAD_L, PAD_V, RIM_H, centered=False)
           .cut(cq.Workplane("XY").box(PAD_L - RIM_T, PAD_V - 2 * RIM_T, RIM_H, centered=False).translate((0, RIM_T, 0))))
    p = p.union(wall).union(rim)
    for v in (29.5, 56.5):                                            # gussets behind the wall, between the front pegs
        g = (cq.Workplane("XZ").polyline([(WALL_T, DECK_T), (WALL_T + 10, DECK_T), (WALL_T, DECK_T + 17)]).close()
             .extrude(2.0).translate((0, v + 1.0, 0)))
        p = p.union(g)
    # round the four outer vertical corners (the bay has R2 corners): keep only what is inside a rounded outline
    env = (cq.Workplane("XY").sketch().rect(PAD_L, PAD_V).vertices().fillet(2.5).finalize().extrude(WALL_H + 1)
           .translate((PAD_L / 2, PAD_V / 2, 0)))
    p = p.intersect(env)
    for u, v in PEGS:
        peg = cq.Workplane("XY").circle(PEG_D / 2).extrude(PEG_H).faces(">Z").chamfer(0.6).translate((u, v, DECK_T))
        ring = (cq.Workplane("XY").circle(8.2).circle(7.4).extrude(0.5).translate((u, v, DECK_T - 0.5)))   # landing circle, debossed
        p = p.cut(ring).union(peg)
    try:                                                              # label on the back of the blast wall, read from above
        t = (cq.Workplane("YZ").text("LAUNCH PAD 9", 5.0, 0.6, font=FONT, kind="bold", halign="center", valign="center")
             .translate((WALL_T - 0.6, PAD_V / 2, DECK_T + 20.5)))
        p = p.cut(t)
    except Exception as ex:
        print("pad text skipped:", ex)
    return p


def base_hole(s):
    lead = cq.Workplane("XY").circle(HOLE_D / 2 + 0.5).workplane(offset=0.5).circle(HOLE_D / 2).loft()     # wider mouth
    return s.cut(cq.Workplane("XY").circle(HOLE_D / 2).extrude(HOLE_H).union(lead))


def rocket():
    prof = (cq.Workplane("XZ").moveTo(0, 0).lineTo(6.0, 0).lineTo(6.0, 14.5)
            .spline([(5.6, 18.0), (4.3, 22.5), (2.4, 26.5), (0.9, 28.6)], includeCurrent=True)
            .lineTo(0.6, ITEM_H).lineTo(0, ITEM_H).close())                 # small flat tip: prints clean, closed mesh
    r = prof.revolve(360, (0, 0, 0), (0, 1, 0))
    fin = (cq.Workplane("XZ").polyline([(5.4, 0), (9.0, 0), (9.0, 2.5), (5.4, 11.0)]).close().extrude(0.8, both=True))
    for k in range(3):
        r = r.union(fin.rotate((0, 0, 0), (0, 0, 1), 90 + 120 * k))
    r = r.cut(cq.Workplane("XY").circle(6.6).circle(5.55).extrude(0.8).translate((0, 0, 14.0)))      # colour band groove
    port = cq.Workplane("YZ").circle(2.1).extrude(1.0).translate((5.45, 0, 19.0))                       # porthole
    r = r.cut(port.rotate((0, 0, 0), (0, 0, 1), 30))
    return base_hole(r)


def bottle():
    prof = (cq.Workplane("XZ").moveTo(0, 0).lineTo(6.2, 0).lineTo(6.5, 0.6).lineTo(6.5, 14.0)
            .spline([(6.0, 16.5), (3.6, 19.5), (2.6, 21.5)], includeCurrent=True)
            .lineTo(2.6, 26.6).lineTo(3.2, 26.6).lineTo(3.2, 28.4).lineTo(2.6, ITEM_H).lineTo(0, ITEM_H).close())
    b = prof.revolve(360, (0, 0, 0), (0, 1, 0))
    b = b.cut(cq.Workplane("XY").circle(7.0).circle(6.05).extrude(7.0).translate((0, 0, 4.0)))          # label recess
    return base_hole(b)


def shaker():
    prof = (cq.Workplane("XZ").moveTo(0, 0).lineTo(6.3, 0).lineTo(7.1, 18.5).lineTo(7.7, 18.5).lineTo(7.7, 23.0)
            .lineTo(6.6, 24.2).lineTo(3.0, 24.2).lineTo(3.0, 27.6).lineTo(3.5, 27.6).lineTo(3.5, ITEM_H)
            .lineTo(0, ITEM_H).close())
    s = prof.revolve(360, (0, 0, 0), (0, 1, 0))
    for z in (6.0, 10.0, 14.0):                                                                         # measuring marks
        s = s.cut(cq.Workplane("XY").circle(8.0).circle(6.35 + 0.043 * z).extrude(0.6).translate((0, 0, z)))
    return base_hole(s)


def spacer(length, line1, line2, size):
    s = cq.Workplane("XY").box(length, SP_V, SP_H, centered=False)
    s = s.edges("|Z").fillet(2.5).faces(">Z").chamfer(0.8)
    for z in (6.5, 13.0, 19.5):                                        # crate slats
        s = s.cut(cq.Workplane("XY").box(length + 2, SP_V + 2, 0.8, centered=False).translate((-1, -1, z))
                  .cut(cq.Workplane("XY").box(length - 1.2, SP_V - 1.2, 0.8, centered=False).translate((0.6, 0.6, z))))
    grip = (cq.Workplane("XY").box(3.0, 20.0, 5.5, centered=False).edges("|X").edges(">Z").fillet(2.0)
            .translate((length / 2 - 1.5, SP_V / 2 - 10.0, SP_H)))
    s = s.union(grip)
    side = (length - 3.0) / 2
    try:
        for txt, uc in ((line1, side / 2 + 0.2), (line2, length - side / 2 - 0.2)):
            t = (cq.Workplane("XY").text(txt, size, 0.6, font=FONT, kind="bold", halign="center", valign="center")
                 .rotate((0, 0, 0), (0, 0, 1), 90).translate((uc, SP_V / 2, SP_H - 0.6)))
            s = s.cut(t)
    except Exception as ex:
        print("spacer text skipped:", ex)
    return s


def main(out_dir=None):
    out = Path(out_dir or (sys.argv[1] if len(sys.argv) > 1 else "payload_out")); out.mkdir(parents=True, exist_ok=True)
    parts = {"launch_pad": launch_pad(), "rocket": rocket(), "wine_bottle": bottle(), "protein_shaker": shaker(),
             "crate_A_fragile": spacer(A_L, "FRAGILE", "PROTEIN", 5.2), "crate_B_do_not_remove": spacer(B_L, "DO NOT", "REMOVE", 4.6)}
    for name, p in parts.items():
        v = p.val(); bb = v.BoundingBox()
        assert v.isValid(), name
        print(f"{name:24s} {bb.xlen:6.1f} x {bb.ylen:5.1f} x {bb.zlen:5.1f} mm, volume {v.Volume() / 1000:5.1f} cm3, solids {len(p.solids().vals())}")
        cq.exporters.export(p, str(out / f"payload_{name}.stl"), tolerance=0.02, angularTolerance=0.15)
        cq.exporters.export(p, str(out / f"payload_{name}.step"))

    # everything on one plate (X1C bed 256 x 256), 6 mm apart
    plate = cq.Assembly()
    plate.add(parts["launch_pad"], loc=cq.Location((0, 0, 0)), name="pad")
    plate.add(parts["crate_A_fragile"], loc=cq.Location((PAD_L + 6, 0, 0)), name="A")
    plate.add(parts["crate_B_do_not_remove"], loc=cq.Location((PAD_L + 6, SP_V + 6, 0)), name="B")
    x0 = PAD_L + 6 + A_L + 6 + 10
    for k in range(3):
        plate.add(parts["rocket"], loc=cq.Location((x0, 10 + 24 * k, 0)), name=f"rocket{k}")
    plate.add(parts["wine_bottle"], loc=cq.Location((x0 + 24, 10, 0)), name="bottle")
    plate.add(parts["protein_shaker"], loc=cq.Location((x0 + 24, 34, 0)), name="shaker")
    comp = plate.toCompound()
    pb = comp.BoundingBox(); print(f"print plate {pb.xlen:.0f} x {pb.ylen:.0f} x {pb.zlen:.0f} mm")
    cq.exporters.export(cq.Workplane(obj=comp), str(out / "payload_print_plate.stl"), tolerance=0.02, angularTolerance=0.15)
    plate.save(str(out / "payload_print_plate.step"))

    # installed, in bay coordinates (SECURE layout: A, B, then the pad against the far wall)
    inst = cq.Assembly()
    inst.add(parts["crate_A_fragile"], loc=cq.Location((CLR, CLR, 0)), name="A", color=cq.Color(0.80, 0.62, 0.36))
    inst.add(parts["crate_B_do_not_remove"], loc=cq.Location((CLR + A_L + 0.1, CLR, 0)), name="B", color=cq.Color(0.86, 0.25, 0.20))
    u_pad = BAY_U - CLR - PAD_L
    inst.add(parts["launch_pad"], loc=cq.Location((u_pad, CLR, 0)), name="pad", color=cq.Color(0.25, 0.28, 0.33))
    cargo = ["rocket", "rocket", "rocket", "wine_bottle", "protein_shaker"]
    cols = [cq.Color(0.90, 0.30, 0.20), cq.Color(0.95, 0.75, 0.15), cq.Color(0.20, 0.55, 0.85), cq.Color(0.35, 0.10, 0.25), cq.Color(0.90, 0.90, 0.92)]
    for (u, v), name, c, k in zip(PEGS, cargo, cols, range(5)):
        inst.add(parts[name], loc=cq.Location((u_pad + u, CLR + v, DECK_T)), name=f"cargo{k}", color=c)
    inst.save(str(out / "payload_installed.step"))
    ib = inst.toCompound().BoundingBox()
    print(f"installed: u {ib.xmin:.1f}..{ib.xmax:.1f} of {BAY_U}, v {ib.ymin:.1f}..{ib.ymax:.1f} of {BAY_V}, w 0..{ib.zmax:.1f} of {BAY_W}")
    print(f"target wall face at u = {u_pad:.1f} mm (SECURE), {CLR + A_L:.1f} mm when B is out and the pad slides forward (SHIFTED)")
    return parts, inst


if __name__ == "__main__":
    main()
