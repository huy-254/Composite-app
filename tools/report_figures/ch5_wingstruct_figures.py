"""Hình 5.1 báo cáo WingStruct: lưới vỏ ANSYS của cánh UAV mẫu (cắt bỏ một phần vỏ trên) và lưới tấm
của cánh tên lửa mẫu (tô theo chiều dày). python ch5_wingstruct_figures.py OUTDIR"""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1])); sys.path.insert(0, str(HERE.parents[1] / "tools" / "ansys_compare"))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from cwl import model, plate
import uav_mesh as U

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans"})
p = model.new_project("uav", "s"); w = p.wing()
m = U.build(w, ny=48, rib_every=6)
COL = {"skin": "#d9dde3", "cap": "#4a78b5", "side": "#8fb3dd", "web": "#e08a3c", "rib": "#6aa86a"}
def colour(sec):
    for k in ("cap", "side", "web", "rib"):
        if sec.startswith(k): return COL[k]
    return COL["skin"]
fig = plt.figure(figsize=(7.4, 3.4))
gs = fig.add_gridspec(1, 2, width_ratios=[1.75, 1], wspace=0.05)
ax = fig.add_subplot(gs[0], projection="3d")
polys, cols = [], []
L = m.info["L"]
for _, sec, nn, j in m.elems:
    pts = [m.nodes[n] for n in nn]
    upper = sec.endswith("_u")
    if upper and np.mean([q[1] for q in pts]) > 0.35 * L:      # cut away the upper skin outboard
        continue
    polys.append([(q[0], q[1], q[2]) for q in pts]); cols.append(colour(sec))
pc = Poly3DCollection(polys, facecolors=cols, edgecolors="#555555", linewidths=0.08)
ax.add_collection3d(pc)
X = [q[0] for q in m.nodes.values()]; Y = [q[1] for q in m.nodes.values()]; Z = [q[2] for q in m.nodes.values()]
ax.set_xlim(min(X), max(X)); ax.set_ylim(0, L); ax.set_zlim(-0.1, 0.1)
ax.set_box_aspect((max(X) - min(X), L, 0.2), zoom=1.35)
ax.view_init(elev=32, azim=-62)
ax.set_axis_off()
for k, lab in (("skin", "vỏ"), ("cap", "mũ dầm"), ("side", "mũ dầm phụ"), ("web", "bụng dầm"), ("rib", "sườn")):
    ax.plot([], [], "s", color=COL[k], label=lab, ms=6)
ax.legend(loc="upper left", frameon=False, fontsize=7, bbox_to_anchor=(0.02, 0.92))
ax.set_title("a) Cánh UAV – nửa cánh, SHELL181", fontsize=9)
# fin
pf = model.new_project("fin", "s"); f = pf.fin()
_, nu0, nv0 = plate.MESHES[pf.fin_level()]
nu, nv = 3 * nu0, 3 * nv0
polys, hs = [], []
for j in range(nv):
    for i in range(nu):
        q = []
        for (a, b) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
            y = f.span * b / nv; c = f.chord(y)
            q.append((f.x_le(y) + c * a / nu, y))
        polys.append([(x * 1e3, y * 1e3) for x, y in q])
        xc = np.mean([t[0] for t in q]); yc = np.mean([t[1] for t in q])
        hs.append(max(f.depth(xc, yc), plate.MIN_DEPTH) * 1e3)
ax2 = fig.add_subplot(gs[1])
pc2 = PolyCollection(polys, array=np.array(hs), cmap="Blues", edgecolors="#555555", linewidths=0.15)
ax2.add_collection(pc2); ax2.autoscale(); ax2.set_aspect("equal")
ax2.set_xlabel("x (mm)"); ax2.set_ylabel("y (mm)")
cb = fig.colorbar(pc2, ax=ax2, shrink=0.6, pad=0.03); cb.set_label("chiều dày (mm)")
ax2.set_title(f"b) Cánh tên lửa – lưới {nu}×{nv}", fontsize=9)
fig.subplots_adjust(left=0.0, right=0.93, top=0.92, bottom=0.14)
fig.savefig(out / "ansys_models.png", dpi=220)
print("ok")
