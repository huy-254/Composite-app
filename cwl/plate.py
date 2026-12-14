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
