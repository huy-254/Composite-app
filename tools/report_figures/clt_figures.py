"""Hình minh hoạ mục 2.5 (lý thuyết tấm cổ điển). Chạy: python figs.py OUTDIR"""
import sys, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch, Rectangle
from matplotlib.colors import to_rgb
from PIL import Image, ImageChops
OUT = sys.argv[1]
plt.rcParams.update({'font.family': 'Liberation Serif', 'mathtext.fontset': 'stix', 'font.size': 12})
COL = {0: '#cfe3f7', 90: '#fde0c2', 45: '#d3eecf', -45: '#f5d0de', 30: '#e2d8f3'}
RED, INK = '#c0392b', '#2c3e50'

# ---------------- CLT, carbon/epoxy ----------------
E1, E2, G12, n12, TP = 140e9, 10e9, 5e9, 0.3, 0.25e-3
def Qmat():
    n21 = n12 * E2 / E1; d = 1 - n12 * n21
    return np.array([[E1/d, n12*E2/d, 0], [n12*E2/d, E2/d, 0], [0, 0, G12]])
def Tm(th):
    m, n = np.cos(th), np.sin(th)
    return np.array([[m*m, n*n, 2*m*n], [n*n, m*m, -2*m*n], [-m*n, m*n, m*m-n*n]])
def Qbar(deg):
    Ti = np.linalg.inv(Tm(np.radians(deg))); return Ti @ Qmat() @ Ti.T
R = np.diag([1, 1, 2]); T = Tm(np.radians(30))
assert np.allclose(np.linalg.inv(T) @ Qmat() @ R @ T @ np.linalg.inv(R), Qbar(30))  # T^-1 Q T^-T = T^-1 Q R T R^-1
def ABD(angles):
    z = -TP*len(angles)/2 + TP*np.arange(len(angles)+1)
    A = sum(Qbar(a)*(z[k+1]-z[k]) for k, a in enumerate(angles))
    B = sum(Qbar(a)*(z[k+1]**2-z[k]**2) for k, a in enumerate(angles))/2
    D = sum(Qbar(a)*(z[k+1]**3-z[k]**3) for k, a in enumerate(angles))/3
    return np.block([[A, B], [B, D]])

# ---------------- bộ vẽ chiếu vuông góc, sắp xếp theo chiều sâu ----------------
AZ, EL = np.radians(-45), np.radians(26)
VIEW = np.array([np.cos(EL)*np.cos(AZ), np.cos(EL)*np.sin(AZ), np.sin(EL)])   # hướng từ vật tới mắt
RIGHT = np.array([-np.sin(AZ), np.cos(AZ), 0.0]); UP = np.cross(VIEW, RIGHT)
LIGHT = np.array([-0.3, -0.5, 1.0]); LIGHT /= np.linalg.norm(LIGHT)
def P(p): p = np.asarray(p, float); return np.stack([p @ RIGHT, p @ UP], -1)
def shade(c, nrm):
    k = 0.80 + 0.20*abs(nrm @ LIGHT)/np.linalg.norm(nrm)
    return tuple(min(1, x*k + (1-k)*0.25) for x in to_rgb(c))

LX, LY = 2.0, 1.2
def plate(ax, angles, load, bend, title, kind, thick=0.10, colors=None, triad=True, tsize=16, memb=0.12):
    if isinstance(load, dict):
        r = np.r_[load.get('e0', [0, 0, 0]), load.get('k', [0, 0, 0])].astype(float); load = load['load']
    else:
        r = np.linalg.solve(ABD(angles), np.array(load, float))
    e0, k = r[:3].copy(), r[3:].copy()
    em = max(abs(e0[0])*LX/2 + abs(e0[2])*LY/2, abs(e0[1])*LY/2 + abs(e0[2])*LX/2)
    wm = 0.5*(abs(k[0])*LX**2/4 + abs(k[1])*LY**2/4 + abs(k[2])*LX*LY/4)
    e0 *= memb/em if em > 1e-12 else 0; k *= bend/wm if wm > 1e-12 else 0
    nl = len(angles); zl = np.linspace(-thick/2, thick/2, nl+1)
    def disp(x, y, z):
        u = e0[0]*x + e0[2]/2*y; v = e0[1]*y + e0[2]/2*x
        w = -0.5*(k[0]*x**2 + k[1]*y**2 + k[2]*x*y)
        wx = -(k[0]*x + k[2]/2*y); wy = -(k[1]*y + k[2]/2*x)
        return np.stack([x + u - z*wx, y + v - z*wy, w + z + 0*x], -1)
    polys = []   # (depth, pts3d, color, edgecolor, lw)
    nx, ny = 16, 10
    xs = np.linspace(-LX/2, LX/2, nx+1); ys = np.linspace(-LY/2, LY/2, ny+1)
    C = colors or {a: COL[a] for a in angles}
    for zz, col in ((zl[-1], C[angles[-1]]), (zl[0], C[angles[0]])):
        for i in range(nx):
            for j in range(ny):
                q = disp(np.array([xs[i], xs[i+1], xs[i+1], xs[i]]), np.array([ys[j], ys[j], ys[j+1], ys[j+1]]), zz)
                polys.append((q, col, 'surf'))
    for kk, a in enumerate(angles):          # 4 mặt bên của từng lớp
        for t, fx in ((xs, lambda t, s: (t, s*LY/2)), (ys, lambda t, s: (s*LX/2, t))):
            for sgn in (-1, 1):
                for i in range(len(t)-1):
                    pts = []
                    for tt, z in ((t[i], zl[kk]), (t[i+1], zl[kk]), (t[i+1], zl[kk+1]), (t[i], zl[kk+1])):
                        x, y = fx(tt, sgn); pts.append(disp(np.array(x, float), np.array(y, float), z))
                    polys.append((np.array(pts), C[a], 'side'))
    polys.sort(key=lambda p: p[0].mean(0) @ VIEW)
    # khung chưa biến dạng (vẽ trước, nét đứt)
    c = np.array([[-LX/2, -LY/2, 0], [LX/2, -LY/2, 0], [LX/2, LY/2, 0], [-LX/2, LY/2, 0], [-LX/2, -LY/2, 0]])
    ax.plot(*P(c).T, color=('#5d6d7e' if wm < 1e-12 else '#9aa5b1'), lw=(1.0 if wm < 1e-12 else 0.8), ls=(0, (4, 3)), zorder=(6 if wm < 1e-12 else 1))
    for q, col, kind_ in polys:
        nrm = np.cross(q[1]-q[0], q[3]-q[0])
        fc = shade(col, nrm)
        ax.add_patch(Polygon(P(q), closed=True, fc=fc, ec=('#9fb0bf' if kind_ == 'surf' else fc), lw=0.35, zorder=2))
    # đường sợi trên mặt trên
    th = np.radians(angles[-1]); d = np.array([np.cos(th), np.sin(th)]); nr = np.array([-d[1], d[0]])
    # viền
    tt = np.linspace(0, 1, 50)
    for zz in (zl[-1],):
        pts = np.vstack([c[i, :2] + np.outer(tt, c[i+1, :2]-c[i, :2]) for i in range(4)])
        ax.plot(*P(disp(pts[:, 0], pts[:, 1], zz)).T, color='#4d5d6c', lw=0.8, zorder=3)
    # tải
    if kind == 'N':
        for yy in np.linspace(-LY/2+0.15, LY/2-0.15, 4):
            for sgn in (-1, 1):
                p0 = disp(np.array(sgn*LX/2), np.array(yy), 0)
                ax.add_patch(FancyArrowPatch(P(p0 + [sgn*0.06, 0, 0]), P(p0 + [sgn*0.5, 0, 0]), arrowstyle='-|>',
                             mutation_scale=9, color=RED, lw=1.2, zorder=4))
        ax.text(*P(disp(np.array(LX/2), np.array(LY/2), 0) + [0.55, 0, 0.05]), r'$N_x$', color=RED, fontsize=16)
    else:
        rr = 0.17
        for sgn in (-1, 1):
            p0 = disp(np.array(sgn*LX/2), np.array(0.0), 0) + [sgn*0.08, 0, 0]
            phi = np.linspace(np.radians(150), np.radians(-120), 60)
            if sgn < 0: phi = np.pi - phi
            arc = np.stack([p0[0] + rr*np.cos(phi), np.full_like(phi, p0[1]), p0[2] + rr*np.sin(phi)], -1)
            a2 = P(arc); ax.plot(*a2[:-3].T, color=RED, lw=1.4, zorder=4)
            ax.add_patch(FancyArrowPatch(a2[-6], a2[-1], arrowstyle='-|>', mutation_scale=10, color=RED, lw=1.4, zorder=4))
        ax.text(*P(disp(np.array(LX/2), np.array(0.0), 0) + [0.3, 0, 0.2]), r'$M_x$', color=RED, fontsize=16)
    # hệ trục
    o = np.array([-LX/2-0.75, -LY/2-0.45, -0.35])
    for v, lab in ((([0.4, 0, 0], 'x'), ([0, 0.4, 0], 'y'), ([0, 0, 0.32], 'z')) if triad else ()):
        v = np.array(v); ax.add_patch(FancyArrowPatch(P(o), P(o+v), arrowstyle='-|>', mutation_scale=8, color=INK, lw=0.9))
        ax.text(*P(o+v*1.3), f'${lab}$', color=INK, fontsize=14, ha='center', va='center')
    ax.set_aspect('equal'); ax.axis('off')
    allp = np.vstack([P(q) for q, _, _ in polys] + ([P(o), P(o + [0, 0, 0.4])] if triad else []))
    x0, x1 = allp[:, 0].min() - 0.15, allp[:, 0].max() + 0.75
    y0, y1 = allp[:, 1].min(), allp[:, 1].max() + 0.15
    ax.text((x0 + x1)/2, y0 - 0.12, title, ha='center', va='top', fontsize=tsize)
    ax.set_xlim(x0, x1); ax.set_ylim(y0 - 0.45, y1)
    return r

def crop(fname):
    im = Image.open(fname).convert('RGB')
    bb = ImageChops.difference(im, Image.new('RGB', im.size, 'white')).getbbox()
    im.crop((max(bb[0]-25, 0), max(bb[1]-25, 0), min(bb[2]+25, im.size[0]), min(bb[3]+25, im.size[1]))).save(fname)

def figrow(specs, fname):
    if len(specs) == 3:
        fig = plt.figure(figsize=(6.8, 4.1)); gs = fig.add_gridspec(2, 4)
        axs = [fig.add_subplot(gs[0, 0:2]), fig.add_subplot(gs[0, 2:4]), fig.add_subplot(gs[1, 1:3])]
    else:
        fig, axs = plt.subplots(1, len(specs), figsize=(3.4*len(specs), 2.6))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02, wspace=0.08, hspace=0.05)
    for ax, sp in zip(np.atleast_1d(axs), specs):
        r = plate(ax, *sp)
        print(fname, sp[3], 'eps0(µ) =', np.round(r[:3]*1e6, 1), 'kappa(1/m) =', np.round(r[3:], 3))
        fig.savefig(f'{OUT}/{fname}', dpi=220); plt.close(fig); crop(f'{OUT}/{fname}')

NX = [1e5, 0, 0, 0, 0, 0]; MX = [0, 0, 0, 10, 0, 0]
figrow([([0, 90, 90, 0], NX, 0, 'a) [0/90]$_s$: $B = 0$, chỉ giãn', 'N'),
        ([0, 0, 90, 90], NX, 0.30, 'b) [0$_2$/90$_2$]: giãn kèm uốn ($B_{11}$)', 'N'),
        ([-45, -45, 45, 45], NX, 0.25, 'c) [$-$45$_2$/45$_2$]: giãn kèm xoắn ($B_{16}$)', 'N')], 'fig_B.png')

# ---------------- Hình bản đồ ma trận ABD (vẽ lại theo ý tưởng Hình 5 của Tafaghodi Helali & Grafinger) ----------------
from matplotlib.patches import Ellipse, ConnectionPatch
BLK = {'A': '#d6e6f7', 'B': '#fbe0c8', 'D': '#d5eed2'}
EDGEC = {'A': '#2e75b6', 'B': '#d46a1f', 'D': '#3a8f3a'}
def mode(e0=None, k=None, load='N'):
    return {'e0': e0 or [0, 0, 0], 'k': k or [0, 0, 0], 'load': load}
NXL, MXL = [1, 0, 0, 0, 0, 0], [0, 0, 0, 1, 0, 0]
top = [('A_{11}', 'A', mode(e0=[1, 0, 0]), 'N', r'$N_x \rightarrow \varepsilon_x$', (0, 0)),
       ('A_{16}', 'A', mode(e0=[0.15, 0, 1]), 'N', r'$N_x \rightarrow \gamma_{xy}$', (0, 2)),
       ('B_{11}', 'B', mode(e0=[0.3, 0, 0], k=[1, 0, 0]), 'N', r'$N_x \rightarrow \kappa_x$', (0, 3)),
       ('B_{12}', 'B', mode(e0=[0.3, 0, 0], k=[0, 1, 0]), 'N', r'$N_x \rightarrow \kappa_y$', (0, 4)),
       ('B_{16}', 'B', mode(e0=[0.3, 0, 0], k=[0, 0, 1]), 'N', r'$N_x \rightarrow \kappa_{xy}$', (0, 5))]
bot = [('B_{11}', 'B', mode(e0=[1, 0, 0]), 'M', r'$M_x \rightarrow \varepsilon_x$', (3, 0)),
       ('B_{16}', 'B', mode(e0=[0.15, 0, 1]), 'M', r'$M_x \rightarrow \gamma_{xy}$', (3, 2)),
       ('D_{11}', 'D', mode(k=[1, 0, 0]), 'M', r'$M_x \rightarrow \kappa_x$', (3, 3)),
       ('D_{12}', 'D', mode(k=[0, 1, 0]), 'M', r'$M_x \rightarrow \kappa_y$', (3, 4)),
       ('D_{16}', 'D', mode(k=[0.25, 0, 1]), 'M', r'$M_x \rightarrow \kappa_{xy}$', (3, 5))]
names = [['A_{11}', 'A_{12}', 'A_{16}', 'B_{11}', 'B_{12}', 'B_{16}'],
         ['A_{12}', 'A_{22}', 'A_{26}', 'B_{12}', 'B_{22}', 'B_{26}'],
         ['A_{16}', 'A_{26}', 'A_{66}', 'B_{16}', 'B_{26}', 'B_{66}'],
         ['B_{11}', 'B_{12}', 'B_{16}', 'D_{11}', 'D_{12}', 'D_{16}'],
         ['B_{12}', 'B_{22}', 'B_{26}', 'D_{12}', 'D_{22}', 'D_{26}'],
         ['B_{16}', 'B_{26}', 'B_{66}', 'D_{16}', 'D_{26}', 'D_{66}']]
fig = plt.figure(figsize=(10.5, 7.6))
axm = fig.add_axes([0.20, 0.27, 0.60, 0.44]); axm.set_xlim(-1.6, 6.6); axm.set_ylim(-0.4, 6.4); axm.axis('off')
DX, DY = 1.0, 1.0
def cell(i, j): return (j*DX + 0.5, (5 - i)*DY + 0.5)
for bi, (r0, c0, b) in enumerate(((0, 0, 'A'), (0, 3, 'B'), (3, 0, 'B'), (3, 3, 'D'))):
    axm.add_patch(Rectangle((c0*DX + 0.05, (3 - r0)*DY + 0.05), 3*DX - 0.1, 3*DY - 0.1, fc=BLK[b], ec='none', zorder=0))
for i in range(6):
    for j in range(6):
        bc = BLK['A'] if i < 3 and j < 3 else BLK['D'] if i >= 3 and j >= 3 else BLK['B']
        axm.text(*cell(i, j), f'${names[i][j]}$', ha='center', va='center', fontsize=15, zorder=3, bbox=dict(fc=bc, ec='none', pad=2))
axm.plot([3, 3], [0, 6], color='#7f8c8d', lw=1); axm.plot([0, 6], [3, 3], color='#7f8c8d', lw=1)
for x, sgn in ((0, 1), (6, -1)):   # ngoặc vuông
    axm.plot([x + sgn*0.15, x, x, x + sgn*0.15], [-0.05, -0.05, 6.05, 6.05], color=INK, lw=1.6)
for lab, y in (('$N_x$', 5.5), ('$N_y$', 4.5), ('$N_{xy}$', 3.5), ('$M_x$', 2.5), ('$M_y$', 1.5), ('$M_{xy}$', 0.5)):
    axm.text(-0.45, y, lab, ha='right', va='center', fontsize=14, color='#555', zorder=6, bbox=dict(fc='white', ec='none', pad=1.5))
for lab, x in ((r'$\varepsilon^0_x$', 0.5), (r'$\varepsilon^0_y$', 1.5), (r'$\gamma^0_{xy}$', 2.5), (r'$\kappa_x$', 3.5), (r'$\kappa_y$', 4.5), (r'$\kappa_{xy}$', 5.5)):
    axm.text(x, 6.35, lab, ha='center', va='bottom', fontsize=14, color='#555', zorder=6, bbox=dict(fc='white', ec='none', pad=1.5))
def sketch(rect, item):
    name, blk, md, kind, lab, (i, j) = item
    ax = fig.add_axes(rect)
    plate(ax, [0, 0], md, 0.28, lab, kind, thick=0.10, colors={0: BLK[blk]}, triad=False, tsize=15, memb=0.22)
    axm.add_patch(Ellipse(cell(i, j), 0.95, 0.72, fill=False, ec=EDGEC[blk], lw=1.6, zorder=4))
    return ax
W_, H_ = 0.19, 0.19
xs_ = [0.005 + k*0.2 for k in range(5)]
for k, it in enumerate(top):
    ax = sketch([xs_[k], 0.76, W_, H_*1.15], it)
    con = ConnectionPatch(xyA=(0.5, 0.0), coordsA=ax.transAxes, xyB=(cell(*it[5])[0], cell(*it[5])[1] + 0.36), coordsB=axm.transData,
                          color=EDGEC[it[1]], lw=0.9, arrowstyle='-|>', mutation_scale=9, zorder=2); con.set_clip_on(False); axm.add_artist(con)
for k, it in enumerate(bot):
    ax = sketch([xs_[k], 0.0, W_, H_*1.15], it)
    con = ConnectionPatch(xyA=(0.5, 1.0), coordsA=ax.transAxes, xyB=(cell(*it[5])[0], cell(*it[5])[1] - 0.36), coordsB=axm.transData,
                          color=EDGEC[it[1]], lw=0.9, arrowstyle='-|>', mutation_scale=9, zorder=2); con.set_clip_on(False); axm.add_artist(con)
fig.savefig(f'{OUT}/fig_ABDmap.png', dpi=220); plt.close(fig); crop(f'{OUT}/fig_ABDmap.png')
