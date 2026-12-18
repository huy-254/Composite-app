"""Hình 2.4-2.6 báo cáo LamiCalc (ý nghĩa A, B, D). Chạy: python tools/report_figures/clt_figures.py THU_MUC_RA"""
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
def plate(ax, angles, load, bend, title, kind, thick=0.10):
    r = np.linalg.solve(ABD(angles), np.array(load, float)); e0, k = r[:3].copy(), r[3:].copy()
    em = max(abs(e0[0])*LX/2 + abs(e0[2])*LY/2, abs(e0[1])*LY/2 + abs(e0[2])*LX/2)
    wm = 0.5*(abs(k[0])*LX**2/4 + abs(k[1])*LY**2/4 + abs(k[2])*LX*LY/4)
    e0 *= 0.12/em if em > 1e-12 else 0; k *= bend/wm if wm > 1e-12 else 0
    nl = len(angles); zl = np.linspace(-thick/2, thick/2, nl+1)
    def disp(x, y, z):
        u = e0[0]*x + e0[2]/2*y; v = e0[1]*y + e0[2]/2*x
        w = -0.5*(k[0]*x**2 + k[1]*y**2 + k[2]*x*y)
        wx = -(k[0]*x + k[2]/2*y); wy = -(k[1]*y + k[2]/2*x)
        return np.stack([x + u - z*wx, y + v - z*wy, w + z + 0*x], -1)
    polys = []   # (depth, pts3d, color, edgecolor, lw)
    nx, ny = 16, 10
    xs = np.linspace(-LX/2, LX/2, nx+1); ys = np.linspace(-LY/2, LY/2, ny+1)
    for zz, col in ((zl[-1], COL[angles[-1]]), (zl[0], COL[angles[0]])):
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
                    polys.append((np.array(pts), COL[a], 'side'))
    polys.sort(key=lambda p: p[0].mean(0) @ VIEW)
    # khung chưa biến dạng (vẽ trước, nét đứt)
    c = np.array([[-LX/2, -LY/2, 0], [LX/2, -LY/2, 0], [LX/2, LY/2, 0], [-LX/2, LY/2, 0], [-LX/2, -LY/2, 0]])
    ax.plot(*P(c).T, color='#9aa5b1', lw=0.8, ls=(0, (4, 3)), zorder=1)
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
    for v, lab in (([0.4, 0, 0], 'x'), ([0, 0.4, 0], 'y'), ([0, 0, 0.32], 'z')):
        v = np.array(v); ax.add_patch(FancyArrowPatch(P(o), P(o+v), arrowstyle='-|>', mutation_scale=8, color=INK, lw=0.9))
        ax.text(*P(o+v*1.3), f'${lab}$', color=INK, fontsize=14, ha='center', va='center')
    ax.set_aspect('equal'); ax.axis('off')
    allp = np.vstack([P(q) for q, _, _ in polys] + [P(o), P(o + [0, 0, 0.4])])
    x0, x1 = allp[:, 0].min() - 0.15, allp[:, 0].max() + 0.75
    y0, y1 = allp[:, 1].min(), allp[:, 1].max() + 0.15
    ax.text((x0 + x1)/2, y0 - 0.12, title, ha='center', va='top', fontsize=16)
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
def topview(ax, angles, title):
    r = np.linalg.solve(ABD(angles), np.array(NX, float)); e0 = r[:3]
    em = max(abs(e0[0])*LX/2 + abs(e0[2])*LY/2, abs(e0[1])*LY/2 + abs(e0[2])*LX/2); e0 = e0*0.22/em
    c = np.array([[-LX/2, -LY/2], [LX/2, -LY/2], [LX/2, LY/2], [-LX/2, LY/2]])
    d = np.stack([c[:, 0] + e0[0]*c[:, 0] + e0[2]/2*c[:, 1], c[:, 1] + e0[1]*c[:, 1] + e0[2]/2*c[:, 0]], -1)
    ax.add_patch(Polygon(d, fc=COL[angles[-1]], ec='#4d5d6c', lw=0.9, zorder=2))
    th = np.radians(angles[-1]); dv = np.array([np.cos(th), np.sin(th)]); nv = np.array([-dv[1], dv[0]])
    F = np.array([[1 + e0[0], e0[2]/2], [e0[2]/2, 1 + e0[1]]])
    for off in np.linspace(-1.3, 1.3, 14):
        p = np.array([off*nv + t*dv for t in np.linspace(-2, 2, 400)])
        ok = (abs(p[:, 0]) <= LX/2) & (abs(p[:, 1]) <= LY/2)
        if ok.sum() > 2: ax.plot(*(p[ok] @ F.T).T, color='#8a9bab', lw=0.6, zorder=3)
    ax.add_patch(Polygon(c, fill=False, ec='#8d99a6', lw=0.9, ls=(0, (4, 3)), zorder=4))
    for yy in np.linspace(-LY/2+0.15, LY/2-0.15, 4):
        for sgn in (-1, 1):
            p0 = F @ np.array([sgn*LX/2, yy])
            ax.add_patch(FancyArrowPatch(p0 + [sgn*0.05, 0], p0 + [sgn*0.45, 0], arrowstyle='-|>', mutation_scale=9, color=RED, lw=1.2))
    ax.text(LX/2 + 0.55, LY/2 - 0.05, r'$N_x$', color=RED, fontsize=16)
    o = np.array([-LX/2 - 0.75, -LY/2 - 0.1])
    for v, lab in (([0.4, 0], 'x'), ([0, 0.4], 'y')):
        ax.add_patch(FancyArrowPatch(o, o + v, arrowstyle='-|>', mutation_scale=8, color=INK, lw=0.9))
        ax.text(*(o + np.array(v)*1.35), f'${lab}$', color=INK, fontsize=14, ha='center', va='center')
    ax.text(0, -LY/2 - 0.4, title, ha='center', va='top', fontsize=16)
    ax.set_xlim(-LX/2 - 0.9, LX/2 + 0.9); ax.set_ylim(-LY/2 - 0.75, LY/2 + 0.2); ax.set_aspect('equal'); ax.axis('off')
    print('A', angles, np.round(r[:3]*1e6, 1))
fig, axs = plt.subplots(1, 2, figsize=(6.8, 2.2)); fig.subplots_adjust(0.01, 0.01, 0.99, 0.99, 0.08)
topview(axs[0], [0, 90, 90, 0], 'a) [0/90]$_s$: giãn dọc, co ngang')
topview(axs[1], [30, 30, 30, 30], 'b) [30]$_4$: giãn kèm trượt ($A_{16}\\neq 0$)')
fig.savefig(f'{OUT}/fig_A.png', dpi=220); plt.close(fig); crop(f'{OUT}/fig_A.png')
figrow([([0, 90, 90, 0], NX, 0, 'a) [0/90]$_s$: $B = 0$, chỉ giãn', 'N'),
        ([0, 0, 90, 90], NX, 0.30, 'b) [0$_2$/90$_2$]: giãn kèm uốn ($B_{11}$)', 'N'),
        ([-45, -45, 45, 45], NX, 0.25, 'c) [$-$45$_2$/45$_2$]: giãn kèm xoắn ($B_{16}$)', 'N')], 'fig_B.png')
figrow([([0, 90, 90, 0], MX, 0.30, 'a) [0/90]$_s$: uốn ($D_{11}$)', 'M'),
        ([30, 30, 30, 30], MX, 0.30, 'b) [30]$_4$: uốn kèm xoắn ($D_{16}$)', 'M')], 'fig_D.png')
