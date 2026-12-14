"""Plate model of a missile fin (WingStruct): finite element mesh, stiffness of the local layup and the
Mindlin plate solver plate_calc (MITC4 elements, Fortran).

Layup at a point of the fin: a symmetric sandwich - n woven plies on each face (each woven ply modelled as
two UD plies at +45° and -45°, as in the wing) and the PVC foam core between them; where the airfoil is
thinner than the two faces the fin is woven plies only, homogenised over the local thickness.
"""
import math
from functools import lru_cache

from . import fin as fin_model
from . import solvers, wing

MESHES = {"coarse": ("Coarse", 12, 8), "medium": ("Medium", 20, 12), "fine": ("Fine", 32, 20)}   # chord x span
FOAM_E, FOAM_G, FOAM_NU = 70e6, 26.923e6, 0.3          # PVC foam 60 kg/m³ (sample wing data)
NU23 = 0.4                                             # UD ply, for its transverse shear modulus G23
MIN_DEPTH = 1e-4                                       # thinnest modelled thickness at a sharp edge (m)


class PlateError(ValueError):
    pass


@lru_cache(maxsize=1)
def ud():
    """(E1, E2, G12, nu12) of the UD ply (Pa) the woven plies are made of."""
    _, (E1, E2, G12, nu12, _, _) = wing.ud_ply()
    return E1, E2, G12, nu12


def qbar(E1, E2, G12, nu12, theta_deg):
    """Reduced stiffness of a ply rotated by theta, as [[Q11 Q12 Q16], [Q12 Q22 Q26], [Q16 Q26 Q66]]."""
    nu21 = nu12 * E2 / E1
    d = 1 - nu12 * nu21
    Q11, Q22, Q12, Q66 = E1 / d, E2 / d, nu12 * E2 / d, G12
    c, s = math.cos(math.radians(theta_deg)), math.sin(math.radians(theta_deg))
    c2, s2 = c * c, s * s
    q11 = Q11 * c2 * c2 + 2 * (Q12 + 2 * Q66) * s2 * c2 + Q22 * s2 * s2
    q22 = Q11 * s2 * s2 + 2 * (Q12 + 2 * Q66) * s2 * c2 + Q22 * c2 * c2
    q12 = (Q11 + Q22 - 4 * Q66) * s2 * c2 + Q12 * (s2 * s2 + c2 * c2)
    q66 = (Q11 + Q22 - 2 * Q12 - 2 * Q66) * s2 * c2 + Q66 * (s2 * s2 + c2 * c2)
    q16 = (Q11 - Q12 - 2 * Q66) * s * c * c2 + (Q12 - Q22 + 2 * Q66) * s * s2 * c
    q26 = (Q11 - Q12 - 2 * Q66) * s * s2 * c + (Q12 - Q22 + 2 * Q66) * s * c * c2
    return [[q11, q12, q16], [q12, q22, q26], [q16, q26, q66]]


def isotropic_q(E, nu):
    d = E / (1 - nu * nu)
    return [[d, nu * d, 0.0], [nu * d, d, 0.0], [0.0, 0.0, E / (2 * (1 + nu))]]


def woven_shear_modulus():
    """Transverse shear modulus of a ±45° woven ply: mean of G13 (= G12) and G23 of the UD ply."""
    _, E2, G12, _ = ud()
    return (G12 + E2 / (2 * (1 + NU23))) / 2


def local_section(depth, n_woven):
    """Stiffness of the fin at a point where the airfoil is depth (m) thick.
    Returns dict D (3x3, N.m), S (2x2, N/m), rhoh (kg/m²), rhoI (kg), core (m), h (m)."""
    h = max(depth, MIN_DEPTH)
    s = n_woven * fin_model.WOVEN_T
    E1, E2, G12, nu12 = ud()
    Gw = woven_shear_modulus()
    D = [[0.0] * 3 for _ in range(3)]

    def add(Q, z0, z1):
        f = (z1 ** 3 - z0 ** 3) / 3
        for i in range(3):
            for j in range(3):
                D[i][j] += Q[i][j] * f

    rho_w, rho_f = fin_model.WOVEN_RHO, fin_model.FOAM_RHO
    core = h - 2 * s
    if core > 1e-9:
        # faces: woven plies = (+45, -45) sub-plies from the outer surface inwards; symmetric
        t = fin_model.WOVEN_T / 2
        z = h / 2
        angles = [45.0, -45.0] * n_woven
        for a in angles:
            Q = qbar(E1, E2, G12, nu12, a)
            add(Q, z - t, z)
            add(Q, -z, -z + t)
            z -= t
        add(isotropic_q(FOAM_E, FOAM_NU), -core / 2, core / 2)
        d = core + s                                           # distance between the face centres
        Sxx = d * d / (core / FOAM_G + 2 * s / Gw)
        rhoh = 2 * s * rho_w + core * rho_f
        rhoI = rho_w * 2 / 3 * ((h / 2) ** 3 - (core / 2) ** 3) + rho_f * core ** 3 / 12
    else:
        # woven plies only, homogenised over the thickness (the ±45 coupling terms cancel)
        Qp, Qm = qbar(E1, E2, G12, nu12, 45.0), qbar(E1, E2, G12, nu12, -45.0)
        Q = [[(Qp[i][j] + Qm[i][j]) / 2 for j in range(3)] for i in range(3)]
        add(Q, -h / 2, h / 2)
        Sxx = 5 / 6 * Gw * h
        core = 0.0
        rhoh = h * rho_w
        rhoI = rho_w * h ** 3 / 12
    return {"D": D, "S": [[Sxx, 0.0], [0.0, Sxx]], "rhoh": rhoh, "rhoI": rhoI, "core": core, "h": h}


def element_section(f, corners, n=3):
    """Mean stiffness and mass of an element: local_section averaged over n x n points of the element, as
    the bending stiffness varies with the cube of the thickness (thin edges, wedge ends of the airfoil)."""
    acc = None
    for a in range(n):
        for b in range(n):
            r, s = (2 * a + 1) / n - 1, (2 * b + 1) / n - 1
            w = [(1 - r) * (1 - s) / 4, (1 + r) * (1 - s) / 4, (1 + r) * (1 + s) / 4, (1 - r) * (1 + s) / 4]
            x = sum(wi * c[0] for wi, c in zip(w, corners))
            y = sum(wi * c[1] for wi, c in zip(w, corners))
            p = local_section(f.depth(x, y), f.n_woven)
            if acc is None:
                acc = {k: ([[v / n / n for v in row] for row in p[k]] if k in ("D", "S") else p[k] / n / n)
                       for k in p}
            else:
                for k in p:
                    if k in ("D", "S"):
                        for i, row in enumerate(p[k]):
                            for j, v in enumerate(row):
                                acc[k][i][j] += v / n / n
                    else:
                        acc[k] += p[k] / n / n
    return acc


# ---------------------------------------------------------------- mesh
def mesh(f, level="medium"):
    """Structured mesh of the fin: rows of nodes along the chord from the root (clamped) to the tip; a
    pointed tip (delta) is one node, the top row of elements are then triangles (n3 = n4).
    Returns dict nodes [(x, y)], fixed [bool], elements [(n1, n2, n3, n4)], props [local_section]."""
    if level not in MESHES:
        raise PlateError(f"Mesh: choose one of {', '.join(MESHES)}")
    _, nu, nv = MESHES[level]
    nodes, fixed, index = [], [], {}
    for j in range(nv + 1):
        y = f.span * j / nv
        c = f.chord(y)
        if c <= 1e-9:                                      # pointed tip
            index[(None, j)] = len(nodes)
            nodes.append((f.x_le(y), y))
            fixed.append(False)
            continue
        for i in range(nu + 1):
            index[(i, j)] = len(nodes)
            nodes.append((f.x_le(y) + c * i / nu, y))
            fixed.append(j == 0)
    node = lambda i, j: index.get((i, j), index.get((None, j)))
    elements, props = [], []
    for j in range(nv):
        for i in range(nu):
            e = (node(i, j), node(i + 1, j), node(i + 1, j + 1), node(i, j + 1))
            elements.append(e)
            props.append(element_section(f, [nodes[k] for k in e]))
    return {"nodes": nodes, "fixed": fixed, "elements": elements, "props": props, "level": level}


# ---------------------------------------------------------------- solver
def run_plate(nodes, fixed, elements, props, job, n_modes=6, pressure=None):
    """Call plate_calc. job: "modal", "static" or "both". pressure: per element (Pa) for the static case.
    Returns dict: lam, modes (list of [w bx by] per node), disp ([w bx by] per node), strains per element."""
    code = {"modal": 1, "static": 2, "both": 3}[job]
    lines = [f"{code} {len(nodes)} {len(elements)} {n_modes}"]
    lines += [f"{x!r} {y!r} {1 if fx else 0}" for (x, y), fx in zip(nodes, fixed)]
    for k, (e, p) in enumerate(zip(elements, props)):
        D, S = p["D"], p["S"]
        q = pressure[k] if pressure is not None else 0.0
        vals = [D[0][0], D[0][1], D[0][2], D[1][1], D[1][2], D[2][2], S[0][0], S[0][1], S[1][1], p["rhoh"],
                p["rhoI"], q]
        lines.append(" ".join(str(n + 1) for n in e) + " " + " ".join(repr(float(v)) for v in vals))
    v = solvers.run_raw("plate_calc", "\n".join(lines) + "\n")
    out, pos, nn = {}, 0, len(nodes)
    if code in (1, 3):
        p, iters, missing = int(v[0]), int(v[1]), int(v[2])
        pos = 3
        out["lam"] = v[pos:pos + p]
        pos += p
        out["modes"] = []
        for _ in range(p):
            vec = v[pos:pos + 3 * nn]
            out["modes"].append([vec[3 * i:3 * i + 3] for i in range(nn)])
            pos += 3 * nn
        out["iters"], out["missing"] = iters, missing
    if code in (2, 3):
        vec = v[pos:pos + 3 * nn]
        out["disp"] = [vec[3 * i:3 * i + 3] for i in range(nn)]
        pos += 3 * nn
        out["strains"] = [v[pos + 5 * k:pos + 5 * k + 5] for k in range(len(elements))]
    return out


def modal(f, level="medium", n_modes=6):
    """Natural frequencies (Hz) and mode shapes of the fin clamped along its root."""
    m = mesh(f, level)
    r = run_plate(m["nodes"], m["fixed"], m["elements"], m["props"], "modal", n_modes)
    r["f"] = [math.sqrt(max(lam, 0.0)) / (2 * math.pi) for lam in r["lam"]]
    r["mesh"] = m
    return r


def mesh_mass(m):
    """Mass of the meshed fin (kg) from the element areas and rhoh."""
    total = 0.0
    for e, p in zip(m["elements"], m["props"]):
        (x1, y1), (x2, y2), (x3, y3), (x4, y4) = (m["nodes"][k] for k in e)
        area = abs((x1 * y2 - x2 * y1) + (x2 * y3 - x3 * y2) + (x3 * y4 - x4 * y3) + (x4 * y1 - x1 * y4)) / 2
        total += area * p["rhoh"]
    return total


# ---------------------------------------------------------------- loads (user input)
LOAD_FIELDS = [  # key, label, unit, sample value
    ("N", "Normal force N", "N", "1500"),
    ("x_cp", "x_cp", "mm", "191.7"),
    ("y_cp", "y_cp", "mm", "83.3"),
    ("sf", "Safety factor", "", "1.5"),
]
N_MODES = 6


def default_loads():
    d = {key: value for key, _, _, value in LOAD_FIELDS}
    d.update(mode="fin", centroid="1")
    return d


def centroid(f):
    """Area centroid (x, y) of the fin planform (m), x from the root leading edge."""
    pts = f.corners()
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    return cx / (3 * a), cy / (3 * a)


def inside(f, x, y):
    if not 0.0 <= y <= f.span:
        return False
    return f.x_le(y) <= x <= f.x_le(y) + f.chord(y)


class FinLoads:
    """Evaluated fin loads: N (N), centre of pressure x_cp, y_cp (m), safety factor sf."""

    def __init__(self, N, x_cp, y_cp, sf, at_centroid):
        self.N, self.x_cp, self.y_cp, self.sf, self.at_centroid = N, x_cp, y_cp, sf, at_centroid

    @property
    def design(self):
        return self.N * self.sf


def evaluate_loads(d, f):
    """Check the load inputs; raises PlateError. With 'centroid' ticked the centre of pressure is the area
    centroid of the fin (supersonic flow: the lift is spread almost evenly over the fin)."""
    d = {**default_loads(), **(d or {})}             # a fin saved before the loads existed: sample values

    def num(key, label):
        try:
            return float(str(d.get(key, "")).replace(",", "."))
        except ValueError:
            raise PlateError(f"{label}: enter a number") from None

    N = num("N", "Normal force N")
    if not 0 < N <= 1e6:
        raise PlateError("Normal force N: enter a value above 0 (N)")
    sf = num("sf", "Safety factor")
    if not 1.0 <= sf <= 5.0:
        raise PlateError("Safety factor: enter a value from 1 to 5")
    at_c = str(d.get("centroid", "1")) == "1"
    if at_c:
        x, y = centroid(f)
    else:
        x, y = num("x_cp", "x_cp") / 1000, num("y_cp", "y_cp") / 1000
        if not inside(f, x, y):
            raise PlateError("The centre of pressure must lie on the fin (x_cp from the root leading edge, "
                             "y_cp from the root, in mm)")
    return FinLoads(N, x, y, sf, at_c)


def pressure_field(m, loads):
    """Linear pressure p = a + b·x + c·y on the elements (Pa), whose resultant is the design force N·SF
    acting at the centre of pressure. Returns the pressure of every element."""
    M = [[0.0] * 3 for _ in range(3)]
    for e in m["elements"]:
        (x, y), area = element_centre(m, e)
        v = (1.0, x, y)
        for i in range(3):
            for j in range(3):
                M[i][j] += area * v[i] * v[j]
    F = loads.design
    rhs = [F, F * loads.x_cp, F * loads.y_cp]
    a, b, c = _solve3(M, rhs)
    return [a + b * x + c * y for (x, y), _ in (element_centre(m, e) for e in m["elements"])]


def element_centre(m, e):
    """Centroid and area of an element (quadrilateral or triangle)."""
    pts = [m["nodes"][k] for k in e]
    if e[2] == e[3]:
        pts = pts[:3]
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    return (cx / (3 * a), cy / (3 * a)), abs(a) / 2


def _solve3(A, b):
    A = [row[:] + [v] for row, v in zip(A, b)]
    for i in range(3):
        p = max(range(i, 3), key=lambda r: abs(A[r][i]))
        A[i], A[p] = A[p], A[i]
        for r in range(3):
            if r != i:
                k = A[r][i] / A[i][i]
                A[r] = [x - k * y for x, y in zip(A[r], A[i])]
    return [A[i][3] / A[i][i] for i in range(3)]


# ---------------------------------------------------------------- strength
def ply_strengths():
    """(X tension, X compression, Y tension, Y compression, S) of the UD ply (Pa) the woven plies are
    made of, and the shear strength of the foam (Pa)."""
    p, _ = wing.ud_ply()
    ud_str = tuple(p[k] * 1e6 for k in ("sLc_tens", "sLc_compr", "sTc_tens", "sTc_compr", "sLTc"))
    return ud_str, wing.CORE_STRENGTHS[4]


def tsai_hill(sig, st):
    s1, s2, t12 = sig
    X = st[0] if s1 > 0 else st[1]
    Y = st[2] if s2 > 0 else st[3]
    return math.sqrt((s1 / X) ** 2 - s1 * s2 / X ** 2 + (s2 / Y) ** 2 + (t12 / st[4]) ** 2)


def ply_stresses(kappa, z, angle):
    """Stresses (sigma1, sigma2, tau12) in the ply axes of a ±45 sub-ply at height z, for the curvatures
    kappa = (kx, ky, kxy): strain = z·kappa."""
    E1, E2, G12, nu12 = ud()
    ex, ey, gxy = (z * k for k in kappa)
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    e1 = c * c * ex + s * s * ey + c * s * gxy
    e2 = s * s * ex + c * c * ey - c * s * gxy
    g12 = -2 * c * s * ex + 2 * c * s * ey + (c * c - s * s) * gxy
    nu21 = nu12 * E2 / E1
    d = 1 - nu12 * nu21
    return (E1 / d * (e1 + nu21 * e2), E2 / d * (e2 + nu12 * e1), G12 * g12)


def element_plies(depth, n_woven):
    """Sub-plies of the skin on both faces: list of (label, angle, z at the outer side of the ply), the
    outer side being the most strained. Where the fin is woven plies only, the two outer surfaces."""
    h = max(depth, MIN_DEPTH)
    t = fin_model.WOVEN_T / 2
    s = n_woven * fin_model.WOVEN_T
    out = []
    if h - 2 * s > 1e-9:
        for k, a in enumerate([45.0, -45.0] * n_woven):
            w = k // 2 + 1
            out.append((f"upper woven ply {w} ({a:+.0f}°)", a, h / 2 - k * t))
            out.append((f"lower woven ply {w} ({a:+.0f}°)", a, -(h / 2 - k * t)))
    else:
        for a in (45.0, -45.0):
            out.append((f"upper surface ({a:+.0f}°)", a, h / 2))
            out.append((f"lower surface ({a:+.0f}°)", a, -h / 2))
    return out


def element_strength(f, m, k, strain, st=None):
    """Failure indices at element k: list of (label, index, stresses) of every sub-ply (Tsai-Hill) and of the
    foam core (transverse shear stress / shear strength). SF = 1 / largest index."""
    st = st or ply_strengths()
    ud_str, core_s = st
    (x, y), _ = element_centre(m, m["elements"][k])
    depth = f.depth(x, y)
    kappa, gam = strain[:3], strain[3:5]
    out = []
    for label, a, z in element_plies(depth, f.n_woven):
        sig = ply_stresses(kappa, z, a)
        out.append((label, tsai_hill(sig, ud_str), sig))
    p = local_section(depth, f.n_woven)                     # the section at the element centre
    if p["core"] >= 2 * f.skin():       # sandwich (core at least as thick as the two skins): core shear
        # stress Q / d; where the core is a thin sliver near an edge the faces carry the shear
        Sxx = p["S"][0][0]
        q = math.hypot(Sxx * gam[0], Sxx * gam[1])           # transverse shear force per width (N/m)
        tau = q / (p["core"] + f.n_woven * fin_model.WOVEN_T)
        out.append(("foam core (shear)", tau / core_s, (0.0, 0.0, tau)))
    return out


# ---------------------------------------------------------------- analyses
def modal_analysis(f, level, n_modes=N_MODES):
    """Frequencies (Hz), mode shapes and the share of bending / torsion of each mode."""
    m = mesh(f, level)
    r = run_plate(m["nodes"], m["fixed"], m["elements"], m["props"], "modal", n_modes)
    modes = []
    for k, lam in enumerate(r["lam"]):
        shape = r["modes"][k]
        wmax = max((abs(v[0]) for v in shape), default=0.0) or 1.0
        modes.append({"f": math.sqrt(max(lam, 0.0)) / (2 * math.pi), "shape": [[v / wmax for v in n] for n in shape],
                      "kind": mode_kind(f, m, shape)})
    return {"modes": modes, "mesh": m, "missing": r["missing"], "iters": r["iters"]}


def mode_kind(f, m, shape):
    """Name of a mode from the deflection along the mid-chord line (node lines across the span) and along
    the tip edge (leading and trailing edges moving in opposite directions: torsion)."""
    w = [n[0] for n in shape]
    big = max(abs(v) for v in w) or 1.0
    nu = MESHES[m["level"]][1]
    rows = {}
    for (x, y), v in zip(m["nodes"], w):
        rows.setdefault(round(y, 12), []).append((x, v))
    line = []
    for y in sorted(rows):
        pts = sorted(rows[y])
        line.append(pts[len(pts) // 2][1])
    span_nodes = sum(1 for a, b in zip(line, line[1:]) if a * b < 0 and max(abs(a), abs(b)) > 0.05 * big)
    tip = sorted(rows[max(rows)])
    twist = len(tip) > 1 and tip[0][1] * tip[-1][1] < 0 and min(abs(tip[0][1]), abs(tip[-1][1])) > 0.2 * big
    if span_nodes == 0:
        return "1st torsion" if twist else "1st bending"
    if span_nodes == 1 and nu:
        return "2nd torsion" if twist else "2nd bending"
    return "higher mode"


def static_analysis(f, level, loads):
    """Deflection under the design load and the safety factor of every element."""
    m = mesh(f, level)
    p = pressure_field(m, loads)
    r = run_plate(m["nodes"], m["fixed"], m["elements"], m["props"], "static", pressure=p)
    st = ply_strengths()
    sf, crit = [], []
    for k, strain in enumerate(r["strains"]):
        items = element_strength(f, m, k, strain, st)
        label, idx, _ = max(items, key=lambda t: t[1])
        sf.append(1.0 / idx if idx > 0 else math.inf)
        crit.append(label)
    k = min(range(len(sf)), key=lambda i: sf[i])
    return {"mesh": m, "pressure": p, "disp": r["disp"], "strains": r["strains"], "sf": sf, "crit": crit,
            "min": (sf[k], k, crit[k]), "w_max": max(abs(d[0]) for d in r["disp"]),
            "root_moment": loads.design * loads.y_cp}
