#!/usr/bin/env python3
"""
MIE1050 project - pictures of the demo payload (Group 9), drawn with a real depth buffer (VTK, off screen).

  python render_payload.py parts_dir out_dir

Writes payload_preview.png, payload_in_box.png and payload_secure_vs_shifted.png.
"""
import io
import sys
import contextlib
from pathlib import Path
import numpy as np
import cadquery as cq
import vtk
from vtk.util import numpy_support as ns
import build_payload as B

HERE = Path(__file__).resolve().parent
T = cq.Location((53.11, -41.04, -6.0))
COL = {"A": (0.85, 0.66, 0.38), "B": (0.86, 0.24, 0.19), "pad": (0.27, 0.30, 0.36), "cargo0": (0.93, 0.36, 0.16),
       "cargo1": (0.97, 0.78, 0.16), "cargo2": (0.20, 0.56, 0.88), "cargo3": (0.45, 0.10, 0.30), "cargo4": (0.94, 0.94, 0.96),
       "body": (0.13, 0.40, 0.80)}


def actor(shape, color, opacity=1.0, tol=0.03):
    v, t = shape.tessellate(tol, 0.15)
    pts = vtk.vtkPoints(); pts.SetData(ns.numpy_to_vtk(np.array([[p.x, p.y, p.z] for p in v]), deep=True))
    cells = vtk.vtkCellArray()
    for a, b, c in t:
        cells.InsertNextCell(3, (a, b, c))
    pd = vtk.vtkPolyData(); pd.SetPoints(pts); pd.SetPolys(cells)
    clean = vtk.vtkCleanPolyData(); clean.SetInputData(pd)
    nrm = vtk.vtkPolyDataNormals(); nrm.SetInputConnection(clean.GetOutputPort()); nrm.SetFeatureAngle(35); nrm.SplittingOn()
    m = vtk.vtkPolyDataMapper(); m.SetInputConnection(nrm.GetOutputPort())
    a = vtk.vtkActor(); a.SetMapper(m)
    pr = a.GetProperty(); pr.SetColor(*color); pr.SetOpacity(opacity)
    pr.SetAmbient(0.28); pr.SetDiffuse(0.75); pr.SetSpecular(0.12); pr.SetSpecularPower(25)
    fe = vtk.vtkFeatureEdges(); fe.SetInputConnection(clean.GetOutputPort()); fe.SetFeatureAngle(35)
    fe.BoundaryEdgesOff(); fe.ManifoldEdgesOff(); fe.NonManifoldEdgesOff(); fe.FeatureEdgesOn(); fe.ColoringOff()
    em = vtk.vtkPolyDataMapper(); em.SetInputConnection(fe.GetOutputPort()); em.SetResolveCoincidentTopologyToPolygonOffset()
    e = vtk.vtkActor(); e.SetMapper(em)
    ep = e.GetProperty(); ep.SetColor(*(0.45 * np.array(color))); ep.SetLineWidth(1.6); ep.LightingOff(); ep.SetOpacity(opacity)
    return [a, e]


def scene(inst, shift_pad=0.0, with_B=True, body=None, offset=(0, 0, 0)):
    out = []
    for name, ch in inst.objects.items():
        if name not in COL or (name == "B" and not with_B):
            continue
        sh = ch.obj.val().located(ch.loc).moved(T)
        if name == "pad" or name.startswith("cargo"):
            sh = sh.moved(cq.Location((-shift_pad, 0, 0)))
        out += actor(sh.moved(cq.Location(offset)), COL[name])
    if body is not None:
        out += actor(body.moved(cq.Location(offset)), COL["body"], tol=0.05)
    return out


def shoot(actors, path, size, pos, focal, up=(0, 0, 1), par=None, labels=(), bg=(1, 1, 1)):
    ren = vtk.vtkRenderer(); ren.SetBackground(*bg)
    for a in actors:
        ren.AddActor(a)
    for text, xy in labels:
        ta = vtk.vtkTextActor(); ta.SetInput(text)
        tp = ta.GetTextProperty(); tp.SetFontSize(34); tp.SetColor(0.1, 0.12, 0.2); tp.SetJustificationToCentered(); tp.SetFontFamilyToArial()
        ta.SetPosition(*xy); ren.AddActor2D(ta)
    rw = vtk.vtkRenderWindow(); rw.SetOffScreenRendering(1); rw.SetSize(*size); rw.SetMultiSamples(8); rw.AddRenderer(ren)
    cam = ren.GetActiveCamera(); cam.SetPosition(*pos); cam.SetFocalPoint(*focal); cam.SetViewUp(*up)
    if par:
        cam.ParallelProjectionOn(); ren.ResetCameraClippingRange(); cam.SetParallelScale(par)
    else:
        cam.SetViewAngle(24)
    ren.ResetCameraClippingRange()
    kit = vtk.vtkLightKit(); kit.SetKeyLightIntensity(0.95); kit.SetKeyToFillRatio(2.2); kit.AddLightsToRenderer(ren)
    rw.Render()
    w = vtk.vtkWindowToImageFilter(); w.SetInput(rw); w.Update()
    p = vtk.vtkPNGWriter(); p.SetFileName(str(path)); p.SetInputConnection(w.GetOutputPort()); p.Write()


def main():
    parts_dir, out = Path(sys.argv[1]), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        parts, inst = B.main(parts_dir)
    body = cq.importers.importStep(str(HERE / "package_box_body.step")).val()
    c = np.array([108.0, 2.0, 6.0])                                   # middle of the bay
    shoot(scene(inst), out / "payload_preview.png", (2000, 1300), c + np.array([-150, -260, 210]), c + np.array([0, 0, 2]))
    cb = np.array([56.0, 2.0, 8.0])
    shoot(scene(inst, body=body), out / "payload_in_box.png", (2200, 1300), cb + np.array([180, -330, 330]), cb)
    left = scene(inst, 0.0, True, offset=(0, 0, 0))
    right = scene(inst, (B.BAY_U - B.CLR - B.PAD_L) - (B.CLR + B.A_L + 0.1), False, offset=(150, 0, 0))
    mid = np.array([108.0 + 75, 2.0, 0.0])
    shoot(left + right, out / "payload_secure_vs_shifted.png", (2600, 1150), mid + np.array([0, -120, 420]), mid, up=(0, 1, 0), par=78,
          labels=((f"SECURE: both crates in, target at {B.BAY_U - B.CLR - B.PAD_L:.0f} mm", (650, 1070)),
                  (f"SHIFTED: crate B out, pad slid to {B.CLR + B.A_L + 0.1:.0f} mm", (1950, 1070))))
    print("rendered to", out)


if __name__ == "__main__":
    main()
