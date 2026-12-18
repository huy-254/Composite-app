"""Hình 2.1-2.3: xếp lớp, toạ độ z, phân bố biến dạng/ứng suất theo chiều dày."""
import sys, numpy as np
sys.argv = [sys.argv[0], sys.argv[1]]
exec(open(__file__.replace('clt_figures2.py', 'clt_figures.py')).read().split('# ---------------- bộ vẽ')[0])  # CLT + màu
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyArrowPatch, Rectangle
from PIL import Image, ImageChops
def crop(fname):
    im = Image.open(fname).convert('RGB')
    bb = ImageChops.difference(im, Image.new('RGB', im.size, 'white')).getbbox()
    im.crop((max(bb[0]-25, 0), max(bb[1]-25, 0), min(bb[2]+25, im.size[0]), min(bb[3]+25, im.size[1]))).save(fname)
AZ, EL = np.radians(-50), np.radians(24)
VIEW = np.array([np.cos(EL)*np.cos(AZ), np.cos(EL)*np.sin(AZ), np.sin(EL)])
RIGHT = np.array([-np.sin(AZ), np.cos(AZ), 0.0]); UP = np.cross(VIEW, RIGHT)
def P(p): p = np.asarray(p, float); return np.stack([p @ RIGHT, p @ UP], -1)

# ---------- Hình 2.1: các lớp tách rời, hướng sợi ----------
fig, ax = plt.subplots(figsize=(6.6, 4.6))
LX, LY, GAP, TH = 2.2, 1.5, 0.72, 0.07
layers = [(0, '1'), (90, '2'), (45, '3'), (-45, '4')]
for i, (a, name) in enumerate(layers):
    z0 = i*GAP; z1 = z0 + TH
    c = np.array([[-LX/2, -LY/2], [LX/2, -LY/2], [LX/2, LY/2], [-LX/2, LY/2]])
    col = to_rgb(COL[a]) if False else COL[a]
    for e in range(4):   # mặt bên
        p, q = c[e], c[(e+1) % 4]
        quad = np.array([[*p, z0], [*q, z0], [*q, z1], [*p, z1]])
        if (np.cross(quad[1]-quad[0], quad[3]-quad[0]) @ VIEW) > 0:
            ax.add_patch(Polygon(P(quad), fc=COL[a], ec='#6b7b8b', lw=0.6, zorder=2*i+1))
    top = np.array([[*p, z1] for p in c]); ax.add_patch(Polygon(P(top), fc=COL[a], ec='#4d5d6c', lw=0.8, zorder=2*i+1))
    th = np.radians(a); dv = np.array([np.cos(th), np.sin(th)]); nv = np.array([-dv[1], dv[0]])
    for off in np.linspace(-1.4, 1.4, 17):
        pts = np.array([off*nv + t*dv for t in np.linspace(-2.5, 2.5, 500)])
        ok = (abs(pts[:, 0]) <= LX/2) & (abs(pts[:, 1]) <= LY/2)
        if ok.sum() > 2:
            q = np.c_[pts[ok], np.full(ok.sum(), z1)]; ax.plot(*P(q).T, color='#7d8e9e', lw=0.6, zorder=2*i+1.5)
    lab = P([LX/2 + 0.15, LY/2, z1/2 + z0/2])
    xr = max(P([sx*LX/2, sy*LY/2, 0])[0] for sx in (-1, 1) for sy in (-1, 1))
    yc = P([0, 0, (z0+z1)/2])[1]
    ax.plot([P([LX/2, LY/2, z1])[0] + 0.05, xr + 0.12], [P([LX/2, LY/2, z1])[1], yc], color='#9aa5b1', lw=0.6)
    ax.text(xr + 0.17, yc, f'Lớp {name}:  θ = {a}°'.replace('-', '−'), fontsize=15, va='center', zorder=50)
# góc θ trên lớp 3 (45°)
z1 = 2*GAP + TH; o = np.array([-LX/2 + 0.35, -LY/2 + 0.3, z1])
ax.add_patch(FancyArrowPatch(P(o), P(o + [0.75, 0, 0]), arrowstyle='-|>', mutation_scale=9, color='#c0392b', lw=1.2, zorder=20))
ax.add_patch(FancyArrowPatch(P(o), P(o + [0.53, 0.53, 0]), arrowstyle='-|>', mutation_scale=9, color='#c0392b', lw=1.2, zorder=20))
ph = np.linspace(0, np.pi/4, 20); arc = np.c_[o[0] + 0.45*np.cos(ph), o[1] + 0.45*np.sin(ph), np.full(20, z1)]
ax.plot(*P(arc).T, color='#c0392b', lw=1, zorder=20); ax.text(*(P(o + [0.62, 0.22, 0])), 'θ', color='#c0392b', fontsize=16, zorder=20)
ax.text(*(P(o + [0.8, 0, 0]) + [0.02, -0.08]), 'x', color='#c0392b', fontsize=14, style='italic', zorder=20)
ax.text(*(P(o + [0.58, 0.6, 0]) + [0.1, -0.09]), 'sợi', color='#c0392b', fontsize=14, zorder=20)
# hệ trục
o = np.array([-LX/2 - 0.6, -LY/2 - 0.2, 0])
for v, lab in (([0.55, 0, 0], 'x'), ([0, 0.55, 0], 'y'), ([0, 0, 0.5], 'z')):
    v = np.array(v); ax.add_patch(FancyArrowPatch(P(o), P(o+v), arrowstyle='-|>', mutation_scale=9, color=INK, lw=1))
    ax.text(*P(o+v*1.25), f'${lab}$', color=INK, fontsize=16, ha='center', va='center')
ax.set_aspect('equal'); ax.axis('off'); ax.autoscale_view()
x0, x1 = ax.get_xlim(); ax.set_xlim(x0, x1 + 1.3)
fig.savefig(f'{OUT}/fig_stack.png', dpi=220); plt.close(fig); crop(f'{OUT}/fig_stack.png')

# ---------- Hình 2.2: toạ độ z ----------
fig, axs = plt.subplots(1, 2, figsize=(9.0, 3.6), gridspec_kw=dict(width_ratios=[1, 1]))
def section(ax, names, cols, zlabels, title, hlabel, midlabel=True, mid=0.0, zunit='$z$'):
    n = len(names); H = 3.0; t = H/n; W = 2.2
    for i, (nm, cl) in enumerate(zip(names, cols)):
        y0 = -H/2 + i*t
        if cl: ax.add_patch(Rectangle((0, y0), W, t, fc=cl, ec='#5f6f7f', lw=0.8))
        ax.text(W/2, y0 + t/2, nm, ha='center', va='center', fontsize=15)
    for i, zl in enumerate(zlabels):
        y = -H/2 + i*t
        if zl:
            ax.plot([W, W + 0.25], [y, y], color='#5f6f7f', lw=0.7)
            ax.text(W + 0.32, y, zl, va='center', fontsize=15)
    if midlabel:
        ax.plot([-0.35, W + 0.1], [mid, mid], color='#c0392b', lw=1.1, ls=(0, (6, 3)))
        ax.text(-0.4, mid, 'mặt trung bình\n$z = 0$', ha='right', va='center', fontsize=14, color='#c0392b')
    ax.add_patch(FancyArrowPatch((-0.2, -H/2 - 0.1), (-0.2, H/2 + 0.45), arrowstyle='-|>', mutation_scale=10, color=INK, lw=1))
    ax.text(-0.2, H/2 + 0.6, zunit, ha='center', fontsize=16, color=INK)
    ax.annotate('', (W + 2.75, -H/2), (W + 2.75, H/2), arrowprops=dict(arrowstyle='<->', color=INK, lw=0.8))
    ax.text(W + 2.85, 0.35, hlabel, va='center', fontsize=15, rotation=90)
    ax.text(W/2 + 0.5, -H/2 - 0.45, title, ha='center', va='top', fontsize=16)
    ax.set_xlim(-2.9, W + 3.2); ax.set_ylim(-H/2 - 1.0, H/2 + 0.8); ax.set_aspect('equal'); ax.axis('off')
gen = ['lớp 1', 'lớp 2', r'$\vdots$', 'lớp $k$', r'$\vdots$', 'lớp $n$']
section(axs[0], gen, ['#e3eef9', '#fdebd8', None, '#d3eecf', None, '#f5d0de'],
        ['$z_0 = -h/2$', '$z_1$', '$z_2$', '$z_{k-1}$', '$z_k$', '$z_{n-1}$', '$z_n = h/2$'], 'a) Tấm $n$ lớp', '$h$', mid=-0.25)
section(axs[1], ['0°', '90°', '90°', '0°'], [COL[0], COL[90], COL[90], COL[0]],
        ['$z_0 = -0{,}50$', '$z_1 = -0{,}25$', '$z_2 = 0$', '$z_3 = 0{,}25$', '$z_4 = 0{,}50$'],
        'b) Tấm [0/90]$_s$, mỗi lớp 0,25 mm', '$h = 1$ mm', midlabel=True, zunit='$z$ (mm)')
fig.subplots_adjust(0, 0, 1, 1, 0.05)
fig.savefig(f'{OUT}/fig_z.png', dpi=220); plt.close(fig); crop(f'{OUT}/fig_z.png')

# ---------- Hình 2.3: biến dạng, ứng suất theo chiều dày ----------
ang = [0, 90, 90, 0]; M = ABD(ang); r = np.linalg.solve(M, [0, 0, 0, 10, 0, 0]); kap = r[3:]
z = -TP*2 + TP*np.arange(5)
fig, axs = plt.subplots(1, 3, figsize=(7.2, 3.2), gridspec_kw=dict(width_ratios=[0.8, 1, 1]))
ax = axs[0]
for i, a in enumerate(ang):
    ax.add_patch(Rectangle((0, z[i]*1e3), 1, TP*1e3, fc=COL[a], ec='#5f6f7f', lw=0.8))
    ax.text(0.5, (z[i] + TP/2)*1e3, f'{a}°', ha='center', va='center', fontsize=15)
ax.axhline(0, color='#c0392b', lw=1, ls=(0, (6, 3)))
ax.set_xlim(0, 1); ax.set_xticks([]); ax.set_ylabel('$z$ (mm)'); ax.set_title('Xếp lớp', fontsize=15)
zz = np.linspace(z[0], z[-1], 200)
axs[1].plot(zz*kap[0]*1e6, zz*1e3, color='#2e86c1', lw=1.6)
axs[1].fill_betweenx(zz*1e3, 0, zz*kap[0]*1e6, color='#d6eaf8')
axs[1].set_title(r'Biến dạng $\varepsilon_x = z\,\kappa_x$ ($\times 10^{-6}$)', fontsize=15)
for i, a in enumerate(ang):
    zl = np.linspace(z[i], z[i+1], 20); s = np.array([Qbar(a) @ (zi*kap) for zi in zl])[:, 0]/1e6
    axs[2].plot(s, zl*1e3, color='#c0392b', lw=1.6); axs[2].fill_betweenx(zl*1e3, 0, s, color='#fadbd8')
axs[2].set_title(r'Ứng suất $\sigma_x$ (MPa)', fontsize=15)
for ax in axs[1:]:
    ax.axvline(0, color='#7f8c8d', lw=0.7); ax.set_yticklabels([])
for ax in axs:
    ax.set_ylim(z[0]*1e3*1.05, z[-1]*1e3*1.05)
    for zi in z: ax.axhline(zi*1e3, color='#b0bec5', lw=0.6, zorder=0)
    for s in ('top', 'right'): ax.spines[s].set_visible(False)
from matplotlib.ticker import FuncFormatter
for ax in axs: ax.yaxis.set_major_formatter(FuncFormatter(lambda v, p: f'{v:g}'.replace('.', ',').replace('-', '−')))
for ax in axs: ax.xaxis.set_major_formatter(FuncFormatter(lambda v, p: f'{v:g}'.replace('.', ',').replace('-', '−')))
fig.tight_layout(w_pad=0.6)
fig.savefig(f'{OUT}/fig_dist.png', dpi=220); plt.close(fig); crop(f'{OUT}/fig_dist.png')
print('kappa', kap, 'sigma max MPa', [float(Qbar(a)[0] @ (z[i+1 if i>1 else i]*kap)/1e6) for i,a in enumerate(ang)])
