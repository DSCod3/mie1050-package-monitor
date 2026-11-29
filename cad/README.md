# cad

Draft C of the package box, built around the existing board tray (`Case_V2.step`). The files here are the large variant (110 mm payload bay), which is the one being printed.

| File | What it is |
|---|---|
| `package_box_body.step` | Body: board tray fused into a box with a payload bay beside it |
| `package_box_lid.step` | Flush rectangular lid with a 6 mm lip and a tongue that closes the USB slot |
| `package_box_assembly.step` | Both parts in the closed position (open this one in SolidWorks or Fusion to edit) |
| `print_body.stl`, `print_lid_flipped.stl` | Ready for Bambu Studio in the print orientation, no supports |
| `package_box_drawing.pdf` | Dimensioned views |
| `build_box.py`, `drawing.py` | CadQuery scripts that generate everything from the tray STEP |

Size: body 219.6 x 92.6 x 41 mm, 44 mm tall with the lid. Payload bay 110 x 86.6 x 38 mm inside.

Regenerate (third argument is the payload bay length, 70 for the standard box):

    pip install cadquery
    python cad/build_box.py path/to/Case_V2.step cad/ 110
    python cad/drawing.py cad/ 110

## What changed

- Draft B: box widened 6 mm on the +Y side so the end of the ultrasonic board fits in a closed pocket that continues the tray's slit.
- Draft C: the USB slot is one clean U through the full wall (the tray's 1 mm flares at its old top edge are filled). The divider is the full 3 mm tray-wall thickness and runs to the start of the ultrasonic scallop, with a relief arc that keeps the tray's 0.95 mm transducer clearance. The lid is a flush rectangle (thumb tab removed). The tongue fills exactly the wall thickness and joins the lip. Finger scoops on both end walls replace the tab without letting light in. The tray is snapped to its nominal coordinates on import, which removes the zero-area sliver faces.

## Edges and clearances

- Bed-side edges are chamfered rather than filleted, because a fillet there prints as an overhang: 1.0 mm on the lid's outer top edge, 0.8 mm on the body's bottom edge.
- Fillets: R3 outer vertical corners, R2 inside corners in the cavity (the lip corners match), R1 on the divider.
- Lead-in chamfers: 0.5 mm on the tongue tip, 0.4 mm on the lip tip.
- Lid lip clearance 0.30 mm per side. Tongue clearance 0.30 mm per side.

## Assumptions to measure before printing

- `H_WALL = 32` mm of height above the board plane. The tallest part on the board needs 8 mm clear.
- `SONAR_PROT = 3` mm of room for the ultrasonic board beyond the tray's outer +Y face. Keep 0.5 mm spare.
- The ultrasonic board stands under 26 mm above the board plane, so it clears the lid lip.
- The USB-C overmold is at most about 12.3 x 6.4 mm. The slot has about 0.3 mm per side.
