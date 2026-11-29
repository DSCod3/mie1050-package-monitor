#!/usr/bin/env python3
"""
MIE1050 Group 9 - package monitor enclosure, built around the existing Case V2 tray.  Draft C.

Usage:  python build_box.py path/to/Case_V2.step  out_dir  [payload_width_mm]
Needs:  pip install cadquery

The Case V2 tray is imported and fused into a taller box. All new geometry is driven by the
parameters below, so change a number and run again.
Frame after import: Z is up, board seating plane is Z = 0, tray bottom is Z = -9.

Draft C changes from draft B
  - USB slot: the tray's 1 mm flares at its old top edge (Z 4 to 5) are filled, and one clean
    U-shaped slot is cut through the full wall height (same width and bottom radius as Case V2).
  - Divider: full tray-wall thickness (3.0 mm, flush both sides), runs to the end of the flat
    wall top at Y = -0.42, with a relief arc that keeps the tray's 0.95 mm clearance to the
    ultrasonic transducer.
  - Lid: flush rectangle (thumb tab removed). The tongue fills exactly the wall thickness and
    joins the lip with a short bridge, so there is no 0.2 mm sliver and no step.
  - Lift: a shallow finger scoop on the outside of each end wall, 1.8 mm deep. The wall stays
    1.2 mm thick there, so no light gets in.
  - Edges: 1.0 mm chamfer on the lid's outer top edge and 0.8 mm on the body's bottom edge
    (both print against the bed), R1 fillets on the divider, R2 inside corners in the cavity
    with matching lip corners, 0.4 to 0.5 mm lead-in chamfers on the lip and tongue tips.
  - Lid clearance 0.30 mm per side (was 0.25) for repeated opening.
"""
import sys
import cadquery as cq
from cadquery import exporters

# ---------------- parameters (mm) ----------------
H_WALL    = 32.0  # top of the box walls above the board seating plane. MEASURE the tallest part on the board and keep >= 8 mm clear
PAY_W     = 70.0  # payload bay inside length (X). 110 for the large variant
WALL      = 3.0   # new wall thickness, same as the tray walls
PAY_FLOOR = 3.0   # payload bay floor thickness
LID_T     = 3.0   # lid plate thickness
LIP_T     = 1.6   # lid lip thickness
LIP_D     = 6.0   # lid lip depth into the box
CLR       = 0.30  # clearance per side between lid lip and walls (X1C, PLA)
TONGUE_CLR = 0.30 # clearance per side between the lid tongue and the USB slot
USB_TOP   = 8.5   # bottom of the lid tongue above the board plane (top of the USB opening with the lid on)
DIV_GAP   = 7.0   # divider stops this far below the wall top (clears the lid lip by 1 mm)
R_IN      = 2.0   # inside vertical corner radius of the cavity above the tray
SONAR_PROT = 3.0  # room for the end of the ultrasonic board beyond the tray's outer +Y face. MEASURE and keep 0.5 mm spare
SLIT_CLR  = 0.4   # clearance per side around the ultrasonic board pocket
SCOOP_R, SCOOP_D = 9.0, 1.8   # finger scoop radius and depth on each end wall
CH_LID, CH_BASE = 1.0, 0.8    # chamfers on the edges that print against the bed
FIL_DIV   = 1.0   # divider edge fillet
LEAD      = 0.5   # lead-in chamfer on the tongue tip (lip tip uses 0.4)

# ---------------- measured from Case V2 (do not change unless the tray changes) ----------------
TX0, TX1 = -53.49, 53.11          # tray outer X
TY0, TY1 = -44.04, 42.56          # tray outer Y
TZ0, TZ_WALL = -9.0, 5.0          # tray bottom, tray wall top
TXI0, TXI1 = -50.49, 50.11        # tray inner wall faces X
TYI0, TYI1 = -41.04, 39.56        # tray inner wall faces Y
USB_X0, USB_X1 = -47.66, -34.72   # USB slot in the -Y wall (12.94 wide, tangent to the bottom arcs)
USB_BOT, USB_R = -0.06, 3.30      # USB slot bottom and bottom-corner radius
SLIT_X0, SLIT_X1 = 35.42, 40.02   # slit in the +Y tray wall that the end of the ultrasonic board sits in
SONAR_Y0 = -0.42                  # flat top of the +X tray wall ends here, the ultrasonic scallop starts
SONAR_C, SONAR_RR = (7.82, 10.65), 8.95   # (Y, Z) centre and radius of the -Y ultrasonic scallop
R_CORNER = 3.0


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").workplane(offset=z0)
            .center((x0 + x1) / 2, (y0 + y1) / 2).rect(x1 - x0, y1 - y0).extrude(z1 - z0))


def rounded(x0, x1, y0, y1, z0, z1, r):
    b = box(x0, x1, y0, y1, z0, z1)
    return b.edges("|Z").fillet(r) if r > 0.01 else b


def xcyl(yc, zc, r, x0, x1):
    """Cylinder with its axis along X."""
    return cq.Workplane("YZ").workplane(offset=x0).center(yc, zc).circle(r).extrude(x1 - x0)


def sonar_geometry(tray):
    """Centre (Y, Z) and radius of the -Y ultrasonic scallop, and the Y where the flat +X wall top ends."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    big, small = [], []
    for f in tray.faces().vals():
        s = BRepAdaptor_Surface(f.wrapped)
        if s.GetType() != GeomAbs_Cylinder:
            continue
        c = s.Cylinder(); p = c.Axis().Location(); d = c.Axis().Direction()
        if abs(abs(d.X()) - 1) > 1e-9 or p.X() < TXI1:
            continue
        if abs(c.Radius() - SONAR_RR) < 0.01:
            big.append((p.Y(), p.Z(), c.Radius()))
        elif abs(c.Radius() - 3.0) < 0.01:
            small.append(p.Y())
    yc, zc, r = min(big)                 # the scallop nearer the divider
    y0 = min(small)                      # fillet where the flat wall top turns down into it
    return (yc, zc), r, y0


def build(tray_step, pay_w=PAY_W):
    tray = cq.importers.importStep(tray_step).rotate((0, 0, 0), (1, 0, 0), 90)   # Fusion Y-up -> Z-up
    # snap the tray onto its nominal grid: the export sits 1.2 um off in Y, and near-coincident faces leave slivers
    tb = tray.val().BoundingBox()
    tray = tray.translate((TX0 - tb.xmin, TY0 - tb.ymin, 0))
    tb = tray.val().BoundingBox()
    assert abs(tb.xmax - TX1) < 1e-6 and abs(tb.ymax - TY1) < 1e-6, "tray outline changed, re-measure the constants"
    sonar_c, sonar_r, sonar_y0 = sonar_geometry(tray)

    X1 = TX1 + pay_w + WALL                  # box outer +X
    PXI1 = X1 - WALL                         # payload bay inner +X face
    BYI1 = TY1 + SONAR_PROT                  # inner face of the widened +Y wall
    BY1 = BYI1 + WALL                        # box outer +Y
    ymid = (TY0 + BY1) / 2

    # ---------------- body ----------------
    shell = rounded(TX0, X1, TY0, BY1, TZ0, H_WALL, R_CORNER)
    # the tray supplies the material below its wall top inside its footprint (on +Y the new wall is fused to the tray wall)
    shell = shell.cut(box(TX0 - 1, TXI1, TY0 - 1, TYI1, TZ0 - 1, TZ_WALL))
    shell = shell.cut(box(TXI1, TX1, TYI0, TYI1, TZ0 - 1, TZ_WALL))
    # one cavity above the tray, over both bays, with R_IN inside corners
    shell = shell.cut(rounded(TXI0, PXI1, TYI0, BYI1, TZ_WALL, H_WALL + 1, R_IN))
    # payload bay below the tray wall top
    shell = shell.cut(rounded(TX1, PXI1, TYI0, BYI1, TZ0 + PAY_FLOOR, TZ_WALL + 0.5, R_IN))
    body = tray.union(shell)

    # USB slot: fill the tray's slot and its 1 mm flares, then cut one clean U through the full wall height
    body = body.union(box(USB_X0 - 2.5, USB_X1 + 2.5, TY0, TYI0, USB_BOT - 0.5, H_WALL))
    u = box(USB_X0, USB_X1, TY0 - 1, TYI0, USB_BOT, H_WALL + 1).edges("|Y").edges("<Z").fillet(USB_R)
    body = body.cut(u)

    # pocket for the end of the ultrasonic board: the tray's slit continued outward, closed by the new wall
    body = body.cut(box(SLIT_X0 - SLIT_CLR, SLIT_X1 + SLIT_CLR, TYI1 - 0.5, BYI1, 0.0, H_WALL + 1))

    # divider on the tray's +X wall: full wall thickness, from the -Y wall to the start of the ultrasonic scallop
    div = box(TXI1, TX1, TYI0, sonar_y0, TZ_WALL, H_WALL - DIV_GAP)
    div = div.edges("|Z").edges(">Y").fillet(FIL_DIV)
    div = div.faces(">Z").edges().fillet(FIL_DIV)
    div = div.cut(xcyl(sonar_c[0], sonar_c[1], sonar_r, TXI1 - 1, TX1 + 1))   # same clearance arc as the tray scallop
    body = body.union(div)

    # finger scoops on the outside of both end walls (wall stays WALL - SCOOP_D thick, no light path)
    body = body.cut(xcyl(ymid, H_WALL, SCOOP_R, X1 - SCOOP_D, X1 + 1))
    body = body.cut(xcyl(ymid, H_WALL, SCOOP_R, TX0 - 1, TX0 + SCOOP_D))

    # bottom edge chamfer (prints against the bed): trim the body with a chamfered outer envelope
    env = rounded(TX0, X1, TY0, BY1, TZ0, H_WALL + 1, R_CORNER).faces("<Z").chamfer(CH_BASE)
    body = body.intersect(env).clean()

    # ---------------- lid, modelled in place (plate sits on the wall top) ----------------
    plate = rounded(TX0, X1, TY0, BY1, H_WALL, H_WALL + LID_T, R_CORNER)
    plate = plate.faces(">Z").chamfer(CH_LID)
    lx0, lx1, ly0, ly1 = TXI0 + CLR, PXI1 - CLR, TYI0 + CLR, BYI1 - CLR
    lip = rounded(lx0, lx1, ly0, ly1, H_WALL - LIP_D, H_WALL, R_IN - CLR).cut(
        box(lx0 + LIP_T, lx1 - LIP_T, ly0 + LIP_T, ly1 - LIP_T, H_WALL - LIP_D - 1, H_WALL + 1))
    lip = lip.faces("<Z").chamfer(0.4)
    tx0, tx1 = USB_X0 + TONGUE_CLR, USB_X1 - TONGUE_CLR
    tongue = box(tx0, tx1, TY0, TYI0, USB_TOP, H_WALL).faces("<Z").chamfer(LEAD)
    bridge = box(tx0, tx1, TYI0 - 0.01, ly0 + 0.5, H_WALL - LIP_D, H_WALL)   # tongue to lip, inside the slot width
    lid = plate.union(lip).union(tongue).union(bridge).clean()
    return body, lid, X1, BY1


def report(body, lid):
    b, l = body.val(), lid.val()
    inter = body.intersect(lid)
    iv = sum(s.Volume() for s in inter.solids().vals()) if inter.solids().vals() else 0.0
    bb, lb = b.BoundingBox(), l.BoundingBox()
    print(f"body: solids {len(body.solids().vals())} valid {b.isValid()} volume {b.Volume()/1000:.1f} cm3 "
          f"size {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm")
    print(f"lid:  solids {len(lid.solids().vals())} valid {l.isValid()} volume {l.Volume()/1000:.1f} cm3 "
          f"size {lb.xlen:.1f} x {lb.ylen:.1f} x {lb.zlen:.1f} mm")
    print(f"lid/body interference volume {iv:.3f} mm3")


def export(body, lid, out):
    exporters.export(body, f"{out}/package_box_body.step")
    exporters.export(lid, f"{out}/package_box_lid.step")
    assy = cq.Assembly()
    assy.add(body, name="body", color=cq.Color(0.2, 0.2, 0.2))
    assy.add(lid, name="lid", color=cq.Color(0.9, 0.5, 0.1))
    assy.save(f"{out}/package_box_assembly.step")
    # print files: body as modelled (bottom on the bed), lid flipped so the plate is on the bed
    exporters.export(body.translate((0, 0, -TZ0)), f"{out}/print_body.stl", tolerance=0.02, angularTolerance=0.1)
    lid_print = lid.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, H_WALL + LID_T))
    exporters.export(lid_print, f"{out}/print_lid_flipped.stl", tolerance=0.02, angularTolerance=0.1)


if __name__ == "__main__":
    tray_step, out = sys.argv[1], sys.argv[2].rstrip("/")
    pay_w = float(sys.argv[3]) if len(sys.argv) > 3 else PAY_W
    body, lid, X1, BY1 = build(tray_step, pay_w)
    report(body, lid)
    print(f"payload bay inside: {pay_w:.1f} x {TY1 + SONAR_PROT - TYI0:.1f} x {H_WALL - (TZ0 + PAY_FLOOR):.1f} mm")
    export(body, lid, out)
