"""Independent multi-cell Bredt-Batho GJ of the mid section (y = 0.75 m) on the ANSYS shell geometry:
walls on the shell mid-surfaces, wall Gt = A66 of each layered section. Gives 2722 N.m2 (WingStruct
2683, ANSYS segment model 2325): the software follows thin-walled theory; the gap to ANSYS is the theory."""
import math, sys, numpy as np
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1])); sys.path.insert(0, str(HERE))
from cwl import model, wing as W
import uav_mesh as U

p = model.new_project('uav', 's'); w = p.wing()
c, xle = 0.26, w.x_le(0.75)
m = U.build(w, ny=4, prismatic=(c, xle, 1.5))
_, ud = W.ud_ply(w.ply_t)
E1, E2, G12, nu12 = ud[:4]
Gf = 70e6 / 2.6
def Gt(sec, foam=True):
    A66 = 0.0; t = 0.0
    for mat, th, ang, *_ in m.sections[sec]['layers']:
        t += th
        if mat == 2:
            A66 += (Gf if foam else 0) * th; continue
        nu21 = nu12 * E2 / E1; d = 1 - nu12 * nu21
        Q11, Q22, Q12, Q66 = E1 / d, E2 / d, nu12 * E2 / d, G12
        a = math.radians(ang); s, co = math.sin(a), math.cos(a)
        Qb66 = (Q11 + Q22 - 2 * Q12 - 2 * Q66) * s * s * co * co + Q66 * (s ** 4 + co ** 4)
        A66 += Qb66 * th
    return A66, t
tags = []
for s, n in enumerate(U.SEG_N): tags += [U.SEG_TAG[s]] * n
up, lo = m.info['up'][0], m.info['lo'][0]
ks1, ks2 = m.info['kspar'][1], m.info['kspar'][2]
def path(nodes, side, foam):
    """Mid-surface points of one surface (offset inward by t/2) and wall flexibilities per element."""
    P = [np.array([m.nodes[n][0], m.nodes[n][2]]) for n in nodes]
    segs = []
    for k, tag in enumerate(tags):
        sec = ('skin' if tag == 'skin' else tag) + '_' + side
        g, t = Gt(sec, foam)
        a, b = P[k], P[k + 1]
        tv = (b - a) / np.linalg.norm(b - a)
        nrm = np.array([-tv[1], tv[0]])            # normal; choose inward
        mid = (a + b) / 2
        if (side == 'u' and nrm[1] > 0) or (side == 'l' and nrm[1] < 0): nrm = -nrm
        segs.append((a + nrm * t / 2, b + nrm * t / 2, g))
    return segs
def solve(foam=True, offset=True):
    U_ = path(up, 'u', foam); L_ = path(lo, 'l', foam)
    if not offset:
        U_ = [(np.array([m.nodes[up[k]][0], m.nodes[up[k]][2]]), np.array([m.nodes[up[k+1]][0], m.nodes[up[k+1]][2]]), g) for k, (_, _, g) in enumerate(U_)]
        L_ = [(np.array([m.nodes[lo[k]][0], m.nodes[lo[k]][2]]), np.array([m.nodes[lo[k+1]][0], m.nodes[lo[k+1]][2]]), g) for k, (_, _, g) in enumerate(L_)]
    cells = [(0, ks1), (ks1, ks2), (ks2, len(tags))]
    A, D = [], []
    for a, b in cells:
        # area by shoelace of upper path a..b then lower back
        pts = [U_[k][0] for k in range(a, b)] + [U_[b - 1][1]] + [L_[k][1] for k in range(b - 1, a - 1, -1)] + [L_[a][0]]
        x = np.array([q[0] for q in pts]); z = np.array([q[1] for q in pts])
        A.append(0.5 * abs(np.dot(x, np.roll(z, -1)) - np.dot(z, np.roll(x, -1))))
        D.append(sum(np.linalg.norm(s[1] - s[0]) / s[2] for s in U_[a:b] + L_[a:b]))
    webs = []
    for i, k in ((1, ks1), (2, ks2)):
        g, _ = Gt(f'web{i}', foam)
        h = U_[k][0][1] - L_[k][0][1]
        webs.append(h / g)
    d12, d23 = webs
    M = np.zeros((4, 4))
    M[0, :3] = [(D[0] + d12) / (2 * A[0]), -d12 / (2 * A[0]), 0]
    M[1, :3] = [-d12 / (2 * A[1]), (D[1] + d12 + d23) / (2 * A[1]), -d23 / (2 * A[1])]
    M[2, :3] = [0, -d23 / (2 * A[2]), (D[2] + d23) / (2 * A[2])]
    M[:3, 3] = -1; M[3, :3] = [2 * a for a in A]
    q = np.linalg.solve(M, [0, 0, 0, 1])
    return 1 / q[3], A, D, webs
for foam in (True, False):
    for off in (True, False):
        GJ, A, D, wb = solve(foam, off)
        print(f"foam={foam} offset={off}: GJ={GJ:.1f}  A={[round(a*1e4,2) for a in A]} cm2  sumA={sum(A)*1e4:.2f}")
print('skin Gt', Gt('skin_u'), Gt('skin_u', False))
