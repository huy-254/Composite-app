"""Strength of the wing under the static loads: ply stresses, Tsai-Hill safety factor, buckling.

Port of the stress part of cross_section_analysis_CW.m (bending moment, shear force and torque
at every station, the additional load due to taper, shear flows, ply strains and stresses,
Tsai-Hill index of every ply, skin and rib buckling, von Mises stress). The section_calc
solver does the per-section work; this module prepares the loads exactly as the MATLAB code.
Safety factor SF = 1 / f, where f is the largest Tsai-Hill index of the plies.
"""
import math

from . import beam, solvers, wing

# Tsai-Hill checks in the order of section.f90: (label, component of wing.COMPONENTS)
CHECKS = [("Skin, upper", "skin"), ("Skin, lower", "skin"),
          ("Skin reinforcement, upper", "skin_reinf"), ("Skin reinforcement, lower", "skin_reinf"),
          ("Front spar web, upper end", "spar_1"), ("Front spar web, lower end", "spar_1"),
          ("Rear spar web, upper end", "spar_2"), ("Rear spar web, lower end", "spar_2"),
          ("Front cap, upper", "cap_1_u"), ("Front cap, lower", "cap_1_l"),
          ("Rear cap, upper", "cap_2_u"), ("Rear cap, lower", "cap_2_l"),
          ("Rib, front edge", "rib"), ("Rib, rear edge", "rib"),
          ("Front side cap, upper", "side_cap_1"), ("Front side cap, lower", "side_cap_1"),
          ("Rear side cap, upper", "side_cap_2"), ("Rear side cap, lower", "side_cap_2")]
# groups shown as curves along the span (max over the checks of the group)
GROUPS = [("Skin", [0, 1, 2, 3]), ("Front spar cap", [8, 9]), ("Rear spar cap", [10, 11]),
          ("Spar webs", [4, 5, 6, 7]), ("Side caps", [14, 15, 16, 17]), ("Ribs", [12, 13])]
STRESS_KEYS = ["buckling_skin", "buckling_rib", "vm_skin_u", "vm_skin_l", "vm_reinf_u", "vm_reinf_l",
               "vm_cap_1_u", "vm_cap_2_u", "vm_cap_1_l", "vm_cap_2_l", "vm_rib_front", "vm_rib_rear",
               "sigma_skin_u", "sigma_skin_l", "tau_skin", "compr_strain", "M_b", "F_shear", "M_t"]
NCHECK = len(CHECKS)


def _round(x):
    """MATLAB round (half away from zero) for x >= 0."""
    return int(math.floor(x + 0.5))


def station_loads(rows, w, loads):
    """M_b, F_shear, M_t (including the support reactions inboard of the clamp) and F_dist
    at every half-wing station, as cross_section_analysis_CW.m / main_CW.m."""
    n = len(rows)
    ys = [r["y"] for r in rows]
    dy = ys[1] - ys[0]
    ng = loads.n * beam.G
    m = [r["m"] for r in rows]
    F_ext, M_ext = beam.section_loads(rows, w, loads)   # shear and torque without the reactions
    idx_fix = _round(w.clamp / dy + 1) - 1             # 0-based index of round(fix_loc/dy + 1)
    M_b = [0.0] * n
    F_shear = list(F_ext)
    M_t = list(M_ext)
    for i in range(n - 1):
        seg = [ng * 0.5 * (m[j + 1] + m[j]) for j in range(i, n - 1)]
        M_b[i] = sum(F * max(0.0, yp - ys[i]) for yp, F in zip(loads.y, loads.F)) - \
            sum(s * (ys[j + 1] - ys[i] - dy / 2) for s, j in zip(seg, range(i, n - 1))) * dy
        if i <= idx_fix:
            F_react = -sum(loads.F) + sum(seg) * dy
            M_b[i] += F_react * (w.clamp - ys[i])
            F_shear[i] += F_react
    if idx_fix < n:
        M_react = -M_ext[idx_fix]
        for i in range(idx_fix + 1):
            M_t[i] += M_react
    # distributed load F_dist (used for the rib compression and rib shear)
    F_dist = [0.0] * n
    pts = sorted(zip(loads.y, loads.F))
    for k, (yk, Fk) in enumerate(pts):
        if k == 0:
            if yk > 0:
                F_dist[0:min(_round(yk / dy), n)] = [Fk / yk] * min(_round(yk / dy), n)
        else:
            a, b = _round(abs(pts[k - 1][0]) / dy), _round(abs(yk) / dy)
            if yk != pts[k - 1][0]:
                for j in range(max(a - 1, 0), min(b, n)):
                    F_dist[j] = Fk / abs(yk - pts[k - 1][0])
    F_net = [F_dist[i] - ng * m[i] for i in range(n)]
    return M_b, F_shear, M_t, F_net


def _extra(rows, M_b, F_shear, M_t, F_net):
    dy = rows[1]["y"] - rows[0]["y"]
    out = []
    for i, r in enumerate(rows):
        if i + 1 < len(rows):
            q = rows[i + 1]
            nxt = [1, q["c"], q["x_LE"], q["spar_1_up"], q["spar_1_low"], q["spar_2_up"], q["spar_2_low"]]
        else:
            nxt = [0, 0, 0, 0, 0, 0, 0]
        out.append([M_b[i], F_shear[i], M_t[i], F_net[i]] + nxt + [dy])
    return out


def strength_analysis(rows, w, loads):
    """Per-station results: f and SF of every check, buckling, von Mises. rows = section rows."""
    M_b, F_shear, M_t, F_net = station_loads(rows, w, loads)
    ys = [r["y"] for r in rows]
    values = solvers.run_raw("section_calc", wing.section_input(w, ys, mode=1,
                                                                extra=_extra(rows, M_b, F_shear, M_t, F_net)))
    n_line = len(wing.SECTION_COLUMNS) + 2 * NCHECK + len(STRESS_KEYS)
    if len(values) != n_line * len(rows):
        raise solvers.SolverError("section_calc returned an unexpected number of values")
    out = []
    for i in range(len(rows)):
        v = values[i * n_line:(i + 1) * n_line]
        s = v[len(wing.SECTION_COLUMNS):]
        res = {"y": ys[i], "f": [s[2 * k] for k in range(NCHECK)], "ply": [int(s[2 * k + 1]) for k in range(NCHECK)]}
        res.update(dict(zip(STRESS_KEYS, s[2 * NCHECK:])))
        out.append(res)
    return out


def ply_detail(rows, w, loads, index):
    """Ply-by-ply stresses (material axes) and Tsai-Hill index of every check at station `index`."""
    M_b, F_shear, M_t, F_net = station_loads(rows, w, loads)
    extra = _extra(rows, M_b, F_shear, M_t, F_net)
    y = rows[index]["y"]
    text_in = wing.section_input(w, [y], mode=2, extra=[extra[index]])
    exe = solvers.executable("section_calc")
    import subprocess
    result = subprocess.run([str(exe)], input=text_in, capture_output=True, text=True, cwd=str(exe.parent))
    if result.returncode != 0:
        raise solvers.SolverError(result.stderr or "section_calc failed")
    tokens = result.stdout.split()
    pos = 0
    checks = []
    for _ in range(NCHECK):
        k, nl = int(tokens[pos]), int(tokens[pos + 1])
        pos += 2
        layers = []
        for _ in range(nl):
            code = int(tokens[pos])
            ang, s1, s2, t12, f = (float(t) for t in tokens[pos + 1:pos + 6])
            layers.append({"core": code == 2, "angle": ang, "s1": s1, "s2": s2, "t12": t12, "f": f})
            pos += 6
        load = None
        if nl:
            load = [float(t) for t in tokens[pos:pos + 6]]  # sigma_x, sigma_y, tau, eps_x, eps_y, gamma
            pos += 6
        checks.append({"label": CHECKS[k - 1][0], "component": CHECKS[k - 1][1], "layers": layers,
                       "stress": load[:3] if load else None, "strain": load[3:] if load else None})
    return checks


def safety_factor(f):
    return 1.0 / f if f > 0 else math.inf


def critical(results):
    """(SF, station result, check index) of the most loaded ply over the whole span."""
    best = (math.inf, None, None)
    for r in results:
        for k, f in enumerate(r["f"]):
            sf = safety_factor(f)
            if sf < best[0]:
                best = (sf, r, k)
    return best
