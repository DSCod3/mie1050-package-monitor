import sys, numpy as np, cadquery as cq
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
out = sys.argv[1]
import build_box as P
P.PAY_W = float(sys.argv[2]) if len(sys.argv) > 2 else P.PAY_W
X1 = P.TX1 + P.PAY_W + P.WALL; PXI1 = X1 - P.WALL; H = P.H_WALL; BYI1 = P.TY1 + P.SONAR_PROT; BY1 = BYI1 + P.WALL

def subdiv(tris, lim=7.0):
    for _ in range(6):
        e = np.linalg.norm(tris - np.roll(tris, 1, axis=1), axis=2).max(1)
        big = e > lim
        if not big.any(): break
        t = tris[big]; m01=(t[:,0]+t[:,1])/2; m12=(t[:,1]+t[:,2])/2; m20=(t[:,2]+t[:,0])/2
        new = np.concatenate([np.stack([t[:,0],m01,m20],1), np.stack([m01,t[:,1],m12],1), np.stack([m20,m12,t[:,2]],1), np.stack([m01,m12,m20],1)])
        tris = np.concatenate([tris[~big], new])
    return tris
def mesh(path, dz=0.0):
    s = cq.importers.importStep(path).val(); v, t = s.tessellate(0.15, 0.3)
    V = np.array([[p.x, p.y, p.z + dz] for p in v]); return subdiv(V[np.array(t)])
def draw3d(ax, parts, elev, azim):
    light = np.array([0.35, -0.55, 0.75]); light /= np.linalg.norm(light)
    allp = np.concatenate([p for p,_ in parts]).reshape(-1,3)
    for tris, col in parts:
        n = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0]); ln = np.linalg.norm(n, axis=1); ln[ln==0]=1
        sh = 0.45 + 0.55*np.clip((n/ln[:,None]) @ light, 0, 1)
        ax.add_collection3d(Poly3DCollection(tris, facecolors=np.clip(np.outer(sh, col),0,1), edgecolors="none", antialiased=False))
    mn, mx = allp.min(0), allp.max(0); c=(mn+mx)/2; r=(mx-mn).max()/2*0.78
    ax.set_xlim(c[0]-r,c[0]+r); ax.set_ylim(c[1]-r,c[1]+r); ax.set_zlim(c[2]-r,c[2]+r)
    ax.set_box_aspect((1,1,1)); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()

def dim(ax, p0, p1, txt, off=(0,0), ha="center", va="center", fs=8):
    ax.annotate("", xy=p0, xytext=p1, arrowprops=dict(arrowstyle="<->", lw=0.7, color="#1f5fa8"))
    ax.text((p0[0]+p1[0])/2+off[0], (p0[1]+p1[1])/2+off[1], txt, fontsize=fs, color="#1f5fa8", ha=ha, va=va,
            bbox=dict(fc="white", ec="none", pad=0.6))

fig = plt.figure(figsize=(16, 10), dpi=120)
fig.suptitle("MIE1050 Group 9 - package monitor box (draft C: clean USB slot, flush divider, flush lid, finger scoops).  All dimensions in mm.", fontsize=13, x=0.02, ha="left")
# ---------- top view ----------
ax = fig.add_axes([0.03, 0.42, 0.56, 0.50]); ax.set_aspect("equal"); ax.axis("off"); ax.set_title("Top view, lid off", fontsize=10, loc="left")
g = "#bfc3c9"
ax.add_patch(FancyBboxPatch((P.TX0+3, P.TY0+3), X1-P.TX0-6, BY1-P.TY0-6, boxstyle="round,pad=3,rounding_size=3", fc=g, ec="k", lw=1))
ax.add_patch(Rectangle((P.TXI0, P.TYI0), P.TX1-P.TXI0, P.TYI1-P.TYI0, fc="#eef3ea", ec="k", lw=0.8))
ax.add_patch(Rectangle((P.TXI0, P.TYI1), P.TXI1-P.TXI0, BYI1-P.TYI1, fc="#d9dce0", ec="k", lw=0.6, hatch="..."))   # ledge: tray +Y wall and fused strip (low)            # board bay
ax.add_patch(Rectangle((P.TX1, P.TYI0), P.PAY_W, BYI1-P.TYI0, fc="#fdf3e0", ec="k", lw=0.8))                 # payload bay
ax.add_patch(Rectangle((P.TXI1, P.TYI0), 3, BYI1-P.TYI0, fc="#d9dce0", ec="k", lw=0.6, hatch="..."))         # tray +X wall (low)
ax.add_patch(Rectangle((P.TXI1, P.TYI0), P.TX1-P.TXI1, -0.42-P.TYI0, fc="#7d838c", ec="k", lw=0.6))      # divider (tall), full wall thickness
ax.add_patch(Rectangle((P.USB_X0, P.TY0), P.USB_X1-P.USB_X0, 3, fc="white", ec="#c0392b", lw=1.2))             # USB slot
ax.add_patch(Rectangle((P.SLIT_X0-P.SLIT_CLR, P.TYI1-0.5), P.SLIT_X1-P.SLIT_X0+2*P.SLIT_CLR, BYI1-P.TYI1+0.5, fc="white", ec="#c0392b", lw=1.2))                    # wire gap (low)
ax.add_patch(Rectangle((-48.19, -38.74), 96, 69, fc="none", ec="#6a8f5a", lw=0.6, ls=":"))
ymid = (P.TY0 + BY1) / 2
for xs in (X1 - P.SCOOP_D, P.TX0):
    ax.add_patch(Rectangle((xs, ymid - P.SCOOP_R), P.SCOOP_D, 2 * P.SCOOP_R, fc="white", ec="#1f5fa8", lw=0.9))
ax.text(X1 - 5, ymid + 13, "finger scoop R9, 1.8 deep,\non both end walls", fontsize=8, color="#1f5fa8", ha="right", va="center")
ax.text(0, 0, "Board bay\n(Case V2 tray, unchanged)\nboard plane Z = 0", ha="center", va="center", fontsize=9)
ax.text(P.TX1+P.PAY_W/2, 0, f"Payload bay\n{P.PAY_W:.0f} x {BYI1-P.TYI0:.1f} x 38 deep\nfloor Z = -6", ha="center", va="center", fontsize=9)
ax.text((P.USB_X0+P.USB_X1)/2, P.TY0-4.5, "USB slot 12.94 wide,\nU bottom R3.3, open to top", ha="center", va="top", fontsize=8, color="#c0392b")
ax.annotate("pocket for the end of the\nultrasonic board: tray slit\ncontinued 6 mm outward,\nclosed by the outer wall", xy=(37.7, BYI1-2), xytext=(-8, BY1+3), fontsize=8, color="#c0392b", va="bottom", arrowprops=dict(arrowstyle="->", lw=0.6, color="#c0392b"))
ax.annotate("divider, 3.0 thick (flush),\ntop at Z = 25, R1 edges", xy=(P.TX1-1.2, -25), xytext=(P.TX1+10, -33), fontsize=8, arrowprops=dict(arrowstyle="->", lw=0.6))
ax.annotate("ultrasonic cut-outs\n(tray wall, low)", xy=(P.TXI1+1.5, 19), xytext=(P.TX1+8, 28), fontsize=8, arrowprops=dict(arrowstyle="->", lw=0.6))
dim(ax, (P.TX0, BY1+22), (X1, BY1+22), f"{X1-P.TX0:.1f}")
dim(ax, (P.TX0-9, P.TY0), (P.TX0-9, BY1), f"{BY1-P.TY0:.1f}", off=(-5,0))
dim(ax, (P.TXI0, P.TY0-17), (P.TX1, P.TY0-17), f"{P.TX1-P.TXI0:.1f}")
dim(ax, (P.TX1, P.TY0-17), (PXI1, P.TY0-17), f"{P.PAY_W:.1f}")
dim(ax, (X1+7, P.TYI0), (X1+7, BYI1), f"{BYI1-P.TYI0:.1f}", off=(6,0))
ax.set_xlim(P.TX0-22, X1+22); ax.set_ylim(P.TY0-26, BY1+28)
# ---------- section ----------
ax = fig.add_axes([0.03, 0.04, 0.56, 0.34]); ax.set_aspect("equal"); ax.axis("off"); ax.set_title("Section along X through the board bay (lid on)", fontsize=10, loc="left")
ax.add_patch(Rectangle((P.TX0, -9), X1-P.TX0, 9+H, fc=g, ec="k", lw=1))
ax.add_patch(Rectangle((P.TXI0, 0), P.TXI1-P.TXI0, H, fc="white", ec="k", lw=0.6))               # board bay cavity
ax.add_patch(Rectangle((-44.19, -5), 92, 5, fc="white", ec="k", lw=0.6))                        # pocket
ax.add_patch(Rectangle((P.TXI1, 5), 3, H-5, fc="white", ec="none"))                             # above low wall
ax.add_patch(Rectangle((P.TX1, -6), P.PAY_W, H+6, fc="white", ec="k", lw=0.6))                  # payload cavity
ax.add_patch(Rectangle((P.TXI1, 5), P.TX1-P.TXI1, H-P.DIV_GAP-5, fc="#7d838c", ec="k", lw=0.5, alpha=0.55))
o = "#f0a040"
ax.add_patch(Rectangle((P.TX0, H), X1-P.TX0, P.LID_T, fc=o, ec="k", lw=0.8))
for xl in (P.TXI0+P.CLR, PXI1-P.CLR-P.LIP_T): ax.add_patch(Rectangle((xl, H-P.LIP_D), P.LIP_T, P.LIP_D, fc=o, ec="k", lw=0.6))
ax.add_patch(Rectangle((P.TXI0+2, 0), P.TXI1-P.TXI0-4, 1.6, fc="#3a7d44", ec="k", lw=0.5)); ax.text(0, 4.5, "PCB (1.6 assumed)", fontsize=8, ha="center")
ax.plot([P.TX0-30, X1+12], [0,0], color="#888", lw=0.5, ls="-.")
dim(ax, (P.TX0-8, -9), (P.TX0-8, H+P.LID_T), f"{9+H+P.LID_T:.0f} overall", off=(-12,0))
dim(ax, (-20, 0), (-20, H), f"{H:.0f} clear above board plane", off=(26,6))
dim(ax, (P.TX1+P.PAY_W/2, -6), (P.TX1+P.PAY_W/2, H), f"{H+6:.0f}", off=(6,0))
dim(ax, (X1+14, H-P.LIP_D), (X1+14, H), f"lip {P.LIP_D:.0f} deep, {P.LIP_T} thick, {P.CLR} gap/side", off=(3,-7), ha="right")
ax.text(P.TX0-30, 1.2, "Z = 0", fontsize=8, color="#666")
ax.set_xlim(P.TX0-34, X1+22); ax.set_ylim(-16, H+10)
# ---------- 3D ----------
grey = np.array([0.66,0.68,0.72]); orange = np.array([0.95,0.62,0.22])
B = mesh(f"{out}/package_box_body.step"); L = mesh(f"{out}/package_box_lid.step", 38.0)
a3 = fig.add_axes([0.56, 0.44, 0.44, 0.50], projection="3d"); draw3d(a3, [(B,grey),(L,orange)], 24, -64); a3.set_title("Body with lid lifted", fontsize=10)
a4 = fig.add_axes([0.56, 0.02, 0.44, 0.46], projection="3d"); draw3d(a4, [(B,grey)], 52, -64); a4.set_title("Body, looking in from the USB side", fontsize=10)
fig.savefig(f"{out}/package_box_drawing.png"); fig.savefig(f"{out}/package_box_drawing.pdf")
