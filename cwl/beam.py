"""Equivalent beam model of the full wing: loads, modal and static analysis (beam_calc).

The wing is symmetric about y = 0, so the full wing (clamped at y = +-clamp) is solved as two
half-wing problems with the same matrices as coupled_beam.m:
    symmetric modes      w, phi, u even  ->  theta = psi = 0 at y = 0
    antisymmetric modes  w, phi, u odd   ->  w = phi = u = 0 at y = 0
Together they give exactly the modes of the full model, already split into symmetric and
antisymmetric ones. The static load case is symmetric.
Dofs per node: [w theta phi u psi].
"""
import math
from dataclasses import dataclass, field

from . import solvers
from .expr import eval_expr, EXPR_ERRORS

G = 9.81
THEORIES = {"eb": "Euler-Bernoulli", "timo": "Timoshenko"}

# aerodynamic_load.txt of the sample wing: y (m), F (N) before the load multiplier
SAMPLE_LOADS = [("0.863", "1200"), ("1.52", "1200"), ("2.63", "1200"), ("3.632", "1200"), ("4.2075", "2400"),
                ("5.8325", "1200"), ("7.3", "1200")]


def default_beam_settings():
    return {"theory": "both", "nmodes": "20"}


def default_loads():
    return {"points": [list(p) for p in SAMPLE_LOADS], "multiplier": "1/2*1.3*3.8", "front_share": "80",
            "load_factor": "1"}


class BeamError(ValueError):
    pass


def _num(text, label):
    try:
        return eval_expr(text)
    except EXPR_ERRORS:
        raise BeamError(f"{label}: enter a number") from None


@dataclass
class Loads:
    y: list = field(default_factory=list)       # m
    F: list = field(default_factory=list)       # N, after the multiplier
    front_share: float = 0.8
    n: float = 1.0


def evaluate_loads(d, span):
    mult = _num(d.get("multiplier", "1"), "Load multiplier")
    share = _num(d.get("front_share", "80"), "Front spar share") / 100
    if not 0 <= share <= 1:
        raise BeamError("Front spar share: must be between 0 and 100 %")
    n = _num(d.get("load_factor", "1"), "Load factor n")
    ys, Fs = [], []
    for i, (ty, tf) in enumerate(d.get("points", []), start=1):
        y = _num(ty, f"Load {i}: y")
        if not 0 <= y <= span:
            raise BeamError(f"Load {i}: y must lie between 0 and the half span")
        ys.append(y)
        Fs.append(_num(tf, f"Load {i}: F") * mult)
    return Loads(ys, Fs, share, n)


def evaluate_settings(s):
    try:
        nm = int(eval_expr(s.get("nmodes", "20")))
    except EXPR_ERRORS:
        raise BeamError("Number of modes: enter a whole number") from None
    if not 1 <= nm <= 50:
        raise BeamError("Number of modes: 1 to 50")
    theory = s.get("theory", "both")
    if theory not in ("eb", "timo", "both"):
        raise BeamError("Beam theory: choose one")
    return theory, nm


# ---------------------------------------------------------------- element data and loads
def element_props(rows):
    """Element values (averages of the two end stations), as coupled_beam.m."""
    out = []
    for a, b in zip(rows, rows[1:]):
        avg = lambda k: (a[k] + b[k]) / 2
        c = avg("c")
        out.append([avg("EI"), avg("GJ"), avg("m"), avg("Im"), (avg("x_C") - avg("x_E")) * c, avg("EI_z"),
                    avg("EI_xz"), (avg("z_C") - avg("z_E")) * c, avg("kGA"), avg("rhoI")])
    return out


def section_loads(rows, wing, loads):
    """External shear force and torque at every station (half wing), as cross_section_analysis_CW.m
    without the support reactions: loads outboard of the station, about its shear centre."""
    ys = [r["y"] for r in rows]
    dy = ys[1] - ys[0]
    n = len(rows)
    ng = loads.n * G
    c_pt = [wing.chord(y) for y in loads.y]
    xle_pt = [wing.x_le(y) for y in loads.y]
    x_mass = [r["x_LE"] - r["x_C"] * r["c"] for r in rows]
    F_shear, M_t = [0.0] * n, [0.0] * n
    for i in range(n - 1):
        r = rows[i]
        F0 = [F if yp >= ys[i] else 0.0 for yp, F in zip(loads.y, loads.F)]
        seg_w = [ng * 0.5 * (rows[j + 1]["m"] + rows[j]["m"]) * dy for j in range(i, n - 1)]
        F_shear[i] = sum(F0) - sum(seg_w)
        x_E_abs = r["x_LE"] - r["x_E"] * r["c"]
        torque_air = sum(f * (loads.front_share * (x_E_abs - (xl - wing.fs * cp))
                              + (1 - loads.front_share) * (x_E_abs - (xl - wing.rs * cp)))
                         for f, cp, xl in zip(F0, c_pt, xle_pt))
        torque_mass = sum(w * (x_E_abs - 0.5 * (x_mass[j + 1] + x_mass[j]))
                          for w, j in zip(seg_w, range(i, n - 1)))
        M_t[i] = -(torque_air - torque_mass)
    return F_shear, M_t


def nodal_loads(F_shear, M_t):
    """Nodal force (w) and moment (phi) of the half wing, as coupled_beam.m (F_mat, Mt_mat)."""
    def lump(S):
        d = [0.0] + [S[i] - S[i + 1] for i in range(len(S) - 1)] + [0.0]
        return [(d[i] + d[i + 1]) / 2 for i in range(len(S))]
    return lump(F_shear), lump(M_t)


# ---------------------------------------------------------------- solver calls
def run_beam_raw(props, L, theory, nmodes, constraints, loads=None):
    """Call beam_calc. props: element rows [EI GJ m Im e EIz EIxz ez kGA rhoI].
    Returns (lam, energies, modes, deflection, info)."""
    ne = len(props)
    ndof = 5 * (ne + 1)
    big = 1e300
    lines = [f"{ne} {L!r} {1 if theory == 'eb' else 2} {nmodes} {1 if loads else 0}"]
    for p in props:
        lines.append(" ".join(repr(v if v < big else 1e300) for v in p))
    lines.append(str(len(constraints)))
    if constraints:
        lines.append(" ".join(str(c) for c in constraints))
    if loads:
        Fw, Mp = loads
        lines += [f"{a!r} {b!r}" for a, b in zip(Fw, Mp)]
    v = solvers.run_raw("beam_calc", "\n".join(lines) + "\n")
    nm, iters, missing = int(v[0]), int(v[1]), int(v[2])
    pos = 3
    lam, energy = [], []
    for _ in range(nm):
        lam.append(v[pos])
        energy.append(v[pos + 1:pos + 4])
        pos += 4
    modes = []
    for _ in range(nm):
        modes.append(v[pos:pos + ndof])
        pos += ndof
    defl = v[pos:pos + ndof] if loads else None
    return lam, energy, modes, defl, {"iterations": iters, "missing": missing}


def half_constraints(n_nodes, clamp_node, kind):
    """Constrained dofs (1-based) of the half model: symmetry at node 1 and clamp."""
    base = {"sym": [2, 5], "anti": [1, 3, 4]}[kind]
    cons = set(base)
    cons.update(5 * (clamp_node - 1) + k for k in range(1, 6))
    return sorted(c for c in cons if c <= 5 * n_nodes)


MODE_GROUPS = ["vertical bending", "torsion", "in-plane bending"]


def modal_analysis(rows, wing, theory, nmodes):
    """Lowest nmodes modes of the full wing. Returns a list of dicts sorted by frequency."""
    props = element_props(rows)
    L = rows[1]["y"] - rows[0]["y"]
    clamp_node = 1 + round(wing.clamp / L)
    modes = []
    info = {}
    for kind in ("sym", "anti"):
        lam, energy, vecs, _, inf = run_beam_raw(props, L, theory, nmodes,
                                                 half_constraints(len(rows), clamp_node, kind))
        info[kind] = inf
        for l, e, v in zip(lam, energy, vecs):
            modes.append({"f": math.sqrt(max(l, 0.0)) / (2 * math.pi), "symmetry": kind, "energy": e,
                          "kind": MODE_GROUPS[max(range(3), key=lambda g: e[g])], "half": v})
    modes.sort(key=lambda m: (round(m["f"], 9), m["symmetry"] != "sym"))
    return modes[:nmodes], info


def static_analysis(rows, wing, theory, loads):
    """Static deflection of the half wing under the (symmetric) loads.
    Returns per-node dicts with w, theta, phi, u, psi and the loads used."""
    props = element_props(rows)
    L = rows[1]["y"] - rows[0]["y"]
    clamp_node = 1 + round(wing.clamp / L)
    F_shear, M_t = section_loads(rows, wing, loads)
    Fw, Mp = nodal_loads(F_shear, M_t)
    _, _, _, d, _ = run_beam_raw(props, L, theory, 0, half_constraints(len(rows), clamp_node, "sym"), (Fw, Mp))
    nodes = []
    for i, r in enumerate(rows):
        w, th, ph, u, ps = d[5 * i:5 * i + 5]
        nodes.append({"y": r["y"], "w": w, "theta": th, "phi": ph, "u": u, "psi": ps,
                      "F_shear": F_shear[i], "M_t": M_t[i]})
    return nodes


def edge_displacements(rows, dofs):
    """Displacements of the leading and trailing edges (as the mode-shape plot of main_CW.m).
    dofs: per node (w, phi, u). Returns per node (ux_LE, uz_LE, ux_TE, uz_TE)."""
    out = []
    for r, (w, ph, u) in zip(rows, dofs):
        d_le = r["x_E"] * r["c"]
        d_te = -(1 - r["x_E"]) * r["c"]
        out.append((u + d_le * (math.cos(ph) - 1), w + d_le * math.sin(ph),
                    u + d_te * (math.cos(ph) - 1), w + d_te * math.sin(ph)))
    return out


def mirror_mode(mode):
    """Full-wing vectors (w, phi, u per node, y from -span to span) of a half-wing mode."""
    v = mode["half"]
    n = len(v) // 5
    sign = 1 if mode["symmetry"] == "sym" else -1
    right = [(v[5 * i], v[5 * i + 2], v[5 * i + 3]) for i in range(n)]
    left = [(sign * w, sign * p, sign * u) for w, p, u in reversed(right[1:])]
    return left + right
