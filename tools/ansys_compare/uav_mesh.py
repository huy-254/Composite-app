"""Shell model of the WingStruct UAV wing for ANSYS MAPDL (SHELL181 layered sections).

The model follows the section model of section.f90 as closely as a shell model can:
  - skin on the outer mould line (reference surface = outer surface, SECOFFSET,TOP), its layup everywhere;
  - spar caps: strips of width d_cap = web thickness centred on the spar line, layup = skin + cap plies
    below it; side caps (the web face plies turned onto the skin): strips of width d_side next to the cap,
    aft of the front spar and ahead of the rear spar, layup = skin + side-cap plies;
  - spar webs: flat shells in the plane x = spar line between the inner surfaces of the caps (as h_foam of
    section.f90), joined to the skin node above / below by rigid links (constraint equations);
  - ribs: between the spars, at the rib stations of the wing;
  - clamped at the root (y = 0), all nodes.
Coordinates as WingStruct: X = chordwise, the root trailing edge at X = 0, the leading edge at X = x_LE
(X grows forward), Y along the span, Z up. Units: m, N, kg, Pa.
"""
import math

from cwl import wing as W

# chordwise elements of the segments (per surface) between the breakpoints
SEG_N = [16, 1, 1, 2, 16, 2, 1, 1, 14]
SEG_TAG = ["skin", "cap1", "cap1", "side1", "skin", "side2", "cap2", "cap2", "skin"]
WEB_N = 6          # elements over the web height (and the rib height)
SEC = {"skin_u": 1, "skin_l": 2, "cap1_u": 3, "cap1_l": 4, "cap2_u": 5, "cap2_l": 6, "side1_u": 7,
       "side1_l": 8, "side2_u": 9, "side2_l": 10, "web1": 11, "web2": 12, "rib": 13}


def layers(stack, ply_t, cat):
    """Layers of a WingStruct stack as (mat, t, angle, category); listed from the outer surface inwards."""
    out = []
    for code, ang in stack["layers"]:
        if code == 2:
            out.append((2, stack["core"], 0.0, cat))
        else:
            out.append((1, ply_t, ang, cat))
    return out


def section_layers(z, ply_t):
    """Layers (bottom = inner surface first, as SECDATA) of every section and its offset."""
    sk = lambda s: layers(z["skin"], ply_t, "skin_" + s)
    secs = {}
    for s in ("u", "l"):
        secs[f"skin_{s}"] = sk(s)
        for i in (1, 2):
            secs[f"cap{i}_{s}"] = sk(s) + layers(z[f"cap_{i}_{s}"], ply_t, f"cap{i}_{s}")
            secs[f"side{i}_{s}"] = sk(s) + layers(z[f"side_cap_{i}"], ply_t, "side")
    secs["web1"] = layers(z["spar_1"], ply_t, "web1")
    secs["web2"] = layers(z["spar_2"], ply_t, "web2")
    secs["rib"] = layers(z["rib"], ply_t, "rib")
    out = {}
    for name, lay in secs.items():
        out[name] = {"id": SEC[name], "layers": list(reversed(lay)),
                     "offset": "TOP" if name not in ("web1", "web2", "rib") else "MID"}
    return out


def thick(stack, ply_t):
    return W.stack_thickness(stack, ply_t)


def _slope(af, x, upper):
    """Slope of the airfoil at the spar as section.f90 (grid 0:0.01:1, backward difference)."""
    i = round(x / 0.01)
    zf = (lambda u: W.surface_z(af, u)[0 if upper else 1])
    return math.atan((zf(0.01 * i) - zf(0.01 * (i - 1))) / 0.01)


class Mesh:
    def __init__(self):
        self.nodes = {}          # id -> (x, y, z)
        self.elems = []          # (id, sec_name, (n1..n4), row j)
        self.links = []          # (dependent web node, skin node, dz)
        self.fixed = []

    def node(self, x, y, z):
        nid = len(self.nodes) + 1
        self.nodes[nid] = (x, y, z)
        return nid

    def elem(self, sec, nn, j):
        self.elems.append((len(self.elems) + 1, sec, tuple(nn), j))


def build(w, ny=96, prismatic=None, rib_every=12, rib_root=True):
    """Mesh of the half wing w (WingStruct Wing, layout uav). prismatic = (c, x_le, L): a straight segment
    with a constant section instead (section-property model). Ribs every rib_every stations."""
    z = w.zones()[0]
    pt = w.ply_t
    t_s = thick(z["skin"], pt)
    t_cap = {i: thick(z[f"cap_{i}_u"], pt) for i in (1, 2)}
    d_cap = {i: thick(z[f"spar_{i}"], pt) for i in (1, 2)}
    d_side = z["d_side"]
    af = w.airfoil
    fs, rs = w.fs, w.rs
    L = prismatic[2] if prismatic else w.span
    chord = (lambda y: prismatic[0]) if prismatic else w.chord
    x_le = (lambda y: prismatic[1]) if prismatic else w.x_le
    slope = {(i, up): _slope(af, x, up) for i, x in ((1, fs), (2, rs)) for up in (True, False)}
    m = Mesh()
    up, lo, web = [], [], {1: [], 2: []}
    kspar = {}
    for j in range(ny + 1):
        y = L * j / ny
        c, xl = chord(y), x_le(y)
        b = [0.0, fs - d_cap[1] / 2 / c, fs, fs + d_cap[1] / 2 / c, fs + (d_cap[1] / 2 + d_side[0]) / c,
             rs - (d_cap[2] / 2 + d_side[1]) / c, rs - d_cap[2] / 2 / c, rs, rs + d_cap[2] / 2 / c, 1.0]
        xi = [0.0]
        for s, n in enumerate(SEG_N):
            for k in range(1, n + 1):
                t = k / n
                if s == 0:
                    xi.append(b[1] * (1 - math.cos(math.pi / 2 * t)))
                else:
                    xi.append(b[s] + (b[s + 1] - b[s]) * t)
        K = len(xi) - 1
        kspar[1], kspar[2] = SEG_N[0] + 1, sum(SEG_N[:7])
        ru, rl = [], []
        for k, u in enumerate(xi):
            zu, zl = W.surface_z(af, u)
            if k == K:
                zu = zl = (zu + zl) / 2              # closed trailing edge
            X = xl - u * c
            nu_ = m.node(X, y, zu * c)
            ru.append(nu_)
            if k == 0 or k == K:
                rl.append(nu_)
            else:
                rl.append(m.node(X, y, zl * c))
        up.append(ru)
        lo.append(rl)
        for i, x in ((1, fs), (2, rs)):
            zu, zl = W.surface_z(af, x)
            ztop = zu * c - (t_cap[i] + t_s) / math.cos(slope[(i, True)])
            zbot = zl * c + (t_cap[i] + t_s) / math.cos(slope[(i, False)])
            col = [m.node(xl - x * c, y, zbot + (ztop - zbot) * k / WEB_N) for k in range(WEB_N + 1)]
            web[i].append(col)
            if j > 0:     # rigid links web end -> skin (not at the clamped root)
                k = kspar[i]
                m.links.append((col[-1], ru[k], ztop - zu * c))
                m.links.append((col[0], rl[k], zbot - zl * c))
    tags = []
    for s, n in enumerate(SEG_N):
        tags += [SEG_TAG[s]] * n
    for j in range(ny):
        for k, tag in enumerate(tags):
            su = "skin_u" if tag == "skin" else ({"side1": "side1", "side2": "side2"}.get(tag, tag) + "_u")
            sl = su[:-1] + "l"
            m.elem(su, (up[j][k], up[j + 1][k], up[j + 1][k + 1], up[j][k + 1]), j)
            m.elem(sl, (lo[j][k + 1], lo[j + 1][k + 1], lo[j + 1][k], lo[j][k]), j)
        for i in (1, 2):
            col0, col1 = web[i][j], web[i][j + 1]
            for k in range(WEB_N):
                m.elem(f"web{i}", (col0[k], col1[k], col1[k + 1], col0[k + 1]), j)
    rib_js = [j for j in range(0 if rib_root else rib_every, ny + 1, rib_every)]
    rib_nodes = {}
    for j in rib_js:
        grid = []
        for k in range(kspar[1], kspar[2] + 1):
            a, bn = m.nodes[lo[j][k]], m.nodes[up[j][k]]
            col = [lo[j][k]]
            for r in range(1, WEB_N):
                t = r / WEB_N
                col.append(m.node(a[0], a[1], a[2] + (bn[2] - a[2]) * t))
            col.append(up[j][k])
            grid.append(col)
        rib_nodes[j] = [n for col in grid for n in col[1:-1]]
        for a in range(len(grid) - 1):
            for r in range(WEB_N):
                m.elem("rib", (grid[a][r], grid[a + 1][r], grid[a + 1][r + 1], grid[a][r + 1]), j)
    m.fixed = [n for n, p in m.nodes.items() if abs(p[1]) < 1e-12]
    m.info = {"up": up, "lo": lo, "web": web, "kspar": kspar, "ribs": rib_js, "rib_nodes": rib_nodes,
              "ny": ny, "L": L, "t_skin": t_s, "t_cap": t_cap, "d_cap": d_cap, "d_side": d_side}
    m.sections = section_layers(z, pt)
    return m


def element_area(m, e):
    p = [m.nodes[n] for n in e[2]]
    def cross(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    def sub(a, b):
        return tuple(x - y for x, y in zip(a, b))
    def norm(v):
        return math.sqrt(sum(x * x for x in v))
    return norm(cross(sub(p[2], p[0]), sub(p[3], p[1]))) / 2


def mass(m, rho):
    """Mass of the mesh by section name (kg); rho = {mat: density}."""
    out = {}
    areal = {name: sum(rho[l[0]] * l[1] for l in s["layers"]) for name, s in m.sections.items()}
    for e in m.elems:
        out[e[1]] = out.get(e[1], 0.0) + element_area(m, e) * areal[e[1]]
    return out
