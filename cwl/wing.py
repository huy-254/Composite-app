"""Wing geometry, airfoils, the fixed sample-wing structure and the section analysis.

Coordinates follow the MATLAB code (main_CW.m / cross_section_analysis_CW.m):
    y      spanwise, 0 at the wing centre
    x      chordwise, pointing forward; the leading edge is at x_LE, the trailing edge at x_LE - c
    z      up
Section quantities x_E, x_C, x_N, z_E, z_C are fractions of the local chord measured from
the leading edge (x) or the chord line (z), as in equivalent_beam_full_wing.txt.
"""
import math
from dataclasses import dataclass, field

from . import solvers
from .expr import eval_expr, EXPR_ERRORS

# ---------------------------------------------------------------- airfoils
# Sample wing airfoil (upper_point.dat / lower_point.dat), mm for a 800 mm chord
SAMPLE_UPPER = [(800, 1.76), (760, 16.88), (720, 30.8), (640, 55.28), (560, 76), (480, 92.8), (400, 105.44),
                (320, 113.28), (240, 114.16), (200, 111.04), (160, 105.36), (120, 96.32), (80, 82.8),
                (60, 73.92), (40, 62.56), (20, 46.72), (10, 35.6), (0, 0)]
SAMPLE_LOWER = [(0, 0), (10, -19.36), (20, -27.84), (40, -38.24), (60, -44.96), (80, -49.2), (120, -54),
                (160, -55.84), (200, -55.36), (240, -54.08), (320, -49.28), (400, -42.72), (480, -35.2),
                (560, -26.8), (640, -18.48), (720, -10.16), (760, -5.92), (800, -1.76)]
SAMPLE_AIRFOIL = "Sample wing airfoil"
NACA_LIST = ["NACA 0009", "NACA 0012", "NACA 0015", "NACA 0018", "NACA 2410", "NACA 2412", "NACA 2415",
             "NACA 2418", "NACA 4412", "NACA 4415", "NACA 4418", "NACA 6412"]
AIRFOILS = [SAMPLE_AIRFOIL] + NACA_LIST


def sample_airfoil():
    """Upper and lower surfaces as (x, z) fractions of chord, x ascending (as in main_CW.m)."""
    up = sorted((x / 800.0, z / 800.0) for x, z in SAMPLE_UPPER)
    lo = sorted((x / 800.0, z / 800.0) for x, z in SAMPLE_LOWER)
    return up, lo


def naca4(code, n=121):
    """NACA 4-digit airfoil (closed trailing edge not enforced), cosine spacing."""
    digits = code.replace("NACA", "").strip()
    m, p, t = int(digits[0]) / 100, int(digits[1]) / 10, int(digits[2:]) / 100
    up, lo = [], []
    for i in range(n):
        x = (1 - math.cos(math.pi * i / (n - 1))) / 2
        yt = 5 * t * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1015 * x**4)
        if m == 0 or p == 0:
            yc, dyc = 0.0, 0.0
        elif x < p:
            yc, dyc = m / p**2 * (2 * p * x - x**2), 2 * m / p**2 * (p - x)
        else:
            yc, dyc = m / (1 - p)**2 * ((1 - 2 * p) + 2 * p * x - x**2), 2 * m / (1 - p)**2 * (p - x)
        th = math.atan(dyc)
        up.append((x - yt * math.sin(th), yc + yt * math.cos(th)))
        lo.append((x + yt * math.sin(th), yc - yt * math.cos(th)))
    clip = lambda pts: sorted((min(max(x, 0.0), 1.0), z) for x, z in pts)
    return _monotonic(clip(up)), _monotonic(clip(lo))


def _monotonic(pts):
    out = []
    for x, z in pts:
        if not out or x > out[-1][0] + 1e-12:
            out.append((x, z))
    return out


def airfoil_points(name):
    if name == SAMPLE_AIRFOIL:
        return sample_airfoil()
    return naca4(name)


def _spline(ts, vs, tq):
    """Natural cubic spline through (ts, vs), evaluated at the sorted parameters tq."""
    n = len(ts)
    h = [ts[i + 1] - ts[i] for i in range(n - 1)]
    # tridiagonal system for the second derivatives m (m0 = mn = 0)
    a, b, c, d = [0.0] * n, [1.0] * n, [0.0] * n, [0.0] * n
    for i in range(1, n - 1):
        a[i], b[i], c[i] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        d[i] = 6 * ((vs[i + 1] - vs[i]) / h[i] - (vs[i] - vs[i - 1]) / h[i - 1])
    for i in range(1, n):
        f = a[i] / b[i - 1]
        b[i] -= f * c[i - 1]
        d[i] -= f * d[i - 1]
    m = [0.0] * n
    m[-1] = d[-1] / b[-1]
    for i in range(n - 2, -1, -1):
        m[i] = (d[i] - c[i] * m[i + 1]) / b[i]
    out, j = [], 0
    for t in tq:
        while j < n - 2 and t > ts[j + 1]:
            j += 1
        u0, u1 = ts[j + 1] - t, t - ts[j]
        out.append(m[j] * u0 ** 3 / (6 * h[j]) + m[j + 1] * u1 ** 3 / (6 * h[j])
                   + (vs[j] / h[j] - m[j] * h[j] / 6) * u0 + (vs[j + 1] / h[j] - m[j + 1] * h[j] / 6) * u1)
    return out


_SMOOTH_CACHE = {}


def smooth_airfoil(name, n=120):
    """Smooth contour of an airfoil for drawing: (upper, lower) with n points each, x ascending,
    both starting at the leading edge. A cubic spline through the airfoil points (parameter =
    centripetal arc length) rounds the leading edge; the analysis itself keeps the linear
    interpolation of the MATLAB code."""
    key = (name, n)
    if key in _SMOOTH_CACHE:
        return _SMOOTH_CACHE[key]
    up, lo = airfoil_points(name)
    pts = list(reversed(up)) + lo[1:] if abs(up[0][0] - lo[0][0]) < 1e-12 and abs(up[0][1] - lo[0][1]) < 1e-12 \
        else list(reversed(up)) + lo
    ts = [0.0]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        ts.append(ts[-1] + max(math.hypot(x1 - x0, z1 - z0), 1e-9) ** 0.5)
    i_le = min(range(len(pts)), key=lambda i: pts[i][0])
    t_le = ts[i_le]

    def side(t0, t1):
        # cosine spacing: dense at the leading edge (t_le) and at the trailing edge
        tq = [t0 + (t1 - t0) * (1 - math.cos(math.pi * i / (n - 1))) / 2 for i in range(n)]
        order = sorted(range(n), key=lambda i: tq[i])
        ta = [tq[i] for i in order]
        xs, zs = _spline(ts, [p[0] for p in pts], ta), _spline(ts, [p[1] for p in pts], ta)
        res = [None] * n
        for k, i in enumerate(order):
            res[i] = (xs[k], zs[k])
        return res

    upper = side(t_le, ts[0])            # from the leading edge to the trailing edge
    lower = side(t_le, ts[-1])
    upper[0] = lower[0] = pts[i_le]
    res = (upper, lower)
    _SMOOTH_CACHE[key] = res
    return res


def section_outline(name, n=60):
    """Closed outline for 3D drawing: trailing edge -> upper -> leading edge -> lower -> trailing edge."""
    up, lo = smooth_airfoil(name, n)
    return list(reversed(up)) + lo[1:]


def airfoil_info(name):
    """Max thickness and max camber (fractions of chord) with their positions."""
    up, lo = airfoil_points(name)
    xs = [i / 200 for i in range(201)]
    zu = [_interp(up, x) for x in xs]
    zl = [_interp(lo, x) for x in xs]
    th = [a - b for a, b in zip(zu, zl)]
    cam = [(a + b) / 2 for a, b in zip(zu, zl)]
    it = max(range(201), key=lambda i: th[i])
    ic = max(range(201), key=lambda i: abs(cam[i]))
    return {"t_max": th[it], "x_t": xs[it], "camber": cam[ic], "x_camber": xs[ic]}


def _interp(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        if x <= x1:
            return z0 + (z1 - z0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def surface_z(name, x):
    """(z_upper, z_lower) of an airfoil at chord fraction x."""
    up, lo = airfoil_points(name)
    return _interp(up, x), _interp(lo, x)


# ---------------------------------------------------------------- geometry
SAMPLE_RIBS_MM = [0, 375, 880, 1560, 2645, 3650, 3830, 4220, 4670, 5405, 5845, 6260, 6745, 7700, 7950]

GEOMETRY_FIELDS = [  # key, label, unit, sample value
    ("span", "Half span", "m", "8.0"),
    ("inner", "Inner section length (constant chord)", "m", "1.75"),
    ("root", "Root chord", "m", "0.8"),
    ("tip", "Tip chord", "m", "0.4"),
    ("le", "Leading-edge offset at tip", "m", "0.08"),
    ("fs", "Front spar", "% chord", "22.125"),
    ("rs", "Rear spar", "% chord", "71.0625"),
    ("clamp", "Fuselage clamp position y", "m", "0.265"),
    ("dy", "Spanwise step dy", "m", "0.02"),
]


class GeometryError(ValueError):
    pass


def default_geometry():
    g = {key: value for key, _, _, value in GEOMETRY_FIELDS}
    g["airfoil"] = SAMPLE_AIRFOIL
    g["ribs"] = [str(r) for r in SAMPLE_RIBS_MM]
    return g


@dataclass
class Wing:
    """Evaluated wing geometry (SI units)."""
    span: float
    inner: float
    root: float
    tip: float
    le: float
    fs: float          # fraction of chord
    rs: float
    clamp: float
    dy: float
    airfoil: str
    ribs: list = field(default_factory=list)   # m, ascending
    ignored_ribs: int = 0                         # ribs beyond the tip (ignored)

    def chord(self, y):
        y = abs(y)
        if y < self.inner:
            return self.root
        return self.root * (1 - (y - self.inner) / (self.span - self.inner)) + \
            self.tip * (y - self.inner) / (self.span - self.inner)

    def x_le(self, y):
        """x of the leading edge; the root trailing edge is at x = 0 (as in main_CW.m)."""
        y = abs(y)
        if y < self.inner:
            return self.root
        return self.root - self.le * (y - self.inner) / (self.span - self.inner)

    def stations(self):
        n = int(round(self.span / self.dy))
        return [min(i * self.dy, self.span) for i in range(n + 1)]

    def rib_spacing(self, y):
        """Rib spacing (m) of the bay containing y, as in main_CW.m."""
        r = self.ribs
        if len(r) < 2:
            return self.span
        if y > r[-1]:
            return r[-1] - r[-2]
        for j in range(1, len(r)):
            if y <= r[j]:
                return r[j] - r[j - 1]
        return r[-1] - r[-2]

    def area(self):
        return 2 * (self.root * self.inner + (self.root + self.tip) / 2 * (self.span - self.inner))

    def aspect_ratio(self):
        return (2 * self.span) ** 2 / self.area()


def evaluate_geometry(g):
    """Wing from the texts of the geometry form. Raises GeometryError naming the field."""
    v = {}
    labels = {k: lab for k, lab, _, _ in GEOMETRY_FIELDS}
    for key, label, _, _ in GEOMETRY_FIELDS:
        try:
            v[key] = eval_expr(g.get(key, ""))
        except EXPR_ERRORS:
            raise GeometryError(f"{label}: enter a number") from None
    for key in ("span", "root", "tip", "dy"):
        if v[key] <= 0:
            raise GeometryError(f"{labels[key]}: must be greater than 0")
    if not 0 <= v["inner"] < v["span"]:
        raise GeometryError("Inner section length: must be between 0 and the half span")
    if not 0 < v["fs"] < v["rs"] < 100:
        raise GeometryError("Spars: 0 < front spar < rear spar < 100 % chord")
    if not 0 <= v["clamp"] < v["span"]:
        raise GeometryError("Fuselage clamp position: must lie inside the half span")
    if v["span"] / v["dy"] > 5000:
        raise GeometryError("Spanwise step dy: too small (more than 5000 stations)")
    if g.get("airfoil") not in AIRFOILS:
        raise GeometryError("Airfoil: choose an airfoil")
    ribs = []
    for i, text in enumerate(g.get("ribs", []), start=1):
        try:
            ribs.append(eval_expr(text) / 1000.0)
        except EXPR_ERRORS:
            raise GeometryError(f"Rib {i}: enter a position in mm") from None
    ribs = sorted(ribs)
    if ribs and ribs[0] < 0:
        raise GeometryError("Ribs: positions must not be negative")
    outside = [r for r in ribs if r > v["span"] + 1e-9]
    ribs = [r for r in ribs if r <= v["span"] + 1e-9]
    if len(ribs) < 2:
        raise GeometryError("Ribs: at least two ribs inside the half span are needed")
    if any(b - a <= 0 for a, b in zip(ribs, ribs[1:])):
        raise GeometryError("Ribs: two ribs have the same position")
    w = Wing(v["span"], v["inner"], v["root"], v["tip"], v["le"], v["fs"] / 100, v["rs"] / 100, v["clamp"],
             v["dy"], g["airfoil"], ribs)
    w.ignored_ribs = len(outside)
    return w


# ---------------------------------------------------------------- structure of the sample wing
W = [45.0, -45.0]           # woven ply = two UD plies at +/-45 (as in cross_section_analysis_CW.m)


def _woven(n):
    return W * n


def _cap(k):
    """k x (woven + 4 UD) + woven."""
    return (W + [0.0] * 4) * k + W


def _stack(angles, core_at=None, core_t=0.0):
    """Layers as (code, angle); code 1 = UD ply, 2 = core inserted at index core_at."""
    layers = [(1, a) for a in angles]
    if core_at is not None:
        layers.insert(core_at, (2, 0.0))
    return {"layers": layers, "core": core_t}


def _sandwich(face, core_t):
    return _stack(face + face, core_at=len(face), core_t=core_t)


ZONE_NAMES = ["Zone 1 (y < 1.75 m)", "Zone 2 (1.75–3.75 m)", "Outer wing (y > 3.75 m)"]
ZONE_LIMITS = (1.75, 3.75)
COMPONENTS = ["skin", "skin_reinf", "spar_1", "spar_2", "cap_1_u", "cap_1_l", "cap_2_u", "cap_2_l",
              "side_cap_1", "side_cap_2", "rib"]
COMPONENT_LABELS = {"skin": "Skin", "skin_reinf": "Skin reinforcement", "spar_1": "Front spar web",
                    "spar_2": "Rear spar web", "cap_1_u": "Front cap, upper", "cap_1_l": "Front cap, lower",
                    "cap_2_u": "Rear cap, upper", "cap_2_l": "Rear cap, lower", "side_cap_1": "Front side cap",
                    "side_cap_2": "Rear side cap", "rib": "Ribs"}


def _zone(skin, skin_core, reinf, spar1_core, cap1u, cap1l, cap2u, cap2l, side1_w, side2, side2_w, rib_core):
    z = {
        "skin": skin,
        "spar_1": _sandwich(_woven(5), spar1_core),
        "spar_2": _sandwich(_woven(3), 0.0138),
        "cap_1_u": _stack(_cap(cap1u)), "cap_1_l": _stack(_cap(cap1l)),
        "cap_2_u": _stack(_cap(cap2u)), "cap_2_l": _stack(_cap(cap2l)),
        "side_cap_1": _stack(_woven(5)), "side_cap_2": _stack(_woven(side2)),
        "rib": _sandwich(_woven(2), rib_core),
        "reinf": reinf, "d_side": (side1_w, side2_w), "d_reinf": (0.050, 0.047) if reinf else (0.0, 0.0),
    }
    z["skin_reinf"] = _stack(W + [0.0] * 3 + W) if reinf else skin
    return z


SAMPLE_ZONES = [
    # zone 1: skin 1woven/1UD/F10/1UD/1woven, front caps 28W/108UD
    _zone(_stack(W + [0.0, 0.0] + W, core_at=3, core_t=0.010), 0.010, False, 0.029, 27, 27, 4, 3,
          0.015, 5, 0.012, 0.010),
    # zone 2: skin 1woven/F10/1woven, upper front cap 17W/64UD = 16(W/4UD)+W, lower 14W/52UD = 13(W/4UD)+W
    _zone(_sandwich(W, 0.010), 0.010, False, 0.029, 16, 13, 4, 3, 0.015, 5, 0.012, 0.010),
    # outer wing: skin 1woven/F5/1woven with reinforcement strips, front caps 12W/44UD
    _zone(_sandwich(W, 0.005), 0.005, True, 0.015, 11, 11, 2, 2, 0.012, 3, 0.012, 0.005),
]

# Materials of the sample wing (material_2D.m, PVC_Foam.m)
UD_INPUTS = {"E1f": 235, "E2f": 15, "G12f": 27, "nju12_f": 0.2, "sLf_tens": 3700, "rho_f": 1810, "vf": 0.63,
             "phi": 2 * math.pi / 180, "Em": 4.3, "G12m": 1.6, "nju12_m": 0.35, "sLm_tens": 69,
             "sLm_compr": 200, "sLTm": 100, "rho_m": 1270}
UD_AREAL_WEIGHT = 0.3       # kg/m2 of fiber per UD ply
CORE = {"E": 70e6, "G": 26.923e6, "nu": 0.3, "rho": 60.0}


def zone_of(y):
    if y < ZONE_LIMITS[0]:
        return 0
    if y <= ZONE_LIMITS[1]:
        return 1
    return 2


def describe_stack(comp):
    """Short text of a stack, e.g. '5W / F29 / 5W' (W = woven pair +/-45, UD = 0 deg ply)."""
    parts = []
    layers = comp["layers"]
    i = 0
    while i < len(layers):
        code, ang = layers[i]
        if code == 2:
            parts.append(f"F{comp['core'] * 1000:g}")
            i += 1
        elif ang == 45.0 and i + 1 < len(layers) and layers[i + 1] == (1, -45.0):
            parts.append("W")
            i += 2
        else:
            parts.append("UD")
            i += 1
    # compress runs:  W W W -> 3W ; W UD UD UD UD W ... -> counts of W and UD
    out, j = [], 0
    while j < len(parts):
        k = j
        while k < len(parts) and parts[k] == parts[j]:
            k += 1
        n = k - j
        out.append(parts[j] if n == 1 else f"{n}{parts[j]}")
        j = k
    if not any(p.startswith("F") for p in parts) and len(out) > 3:
        nw = parts.count("W")
        nu = parts.count("UD")
        return f"{nw}W / {nu}UD"
    return " / ".join(out)


# ---------------------------------------------------------------- section analysis
SECTION_COLUMNS = ["y", "c", "x_LE", "EI", "GJ", "EA", "m", "Im", "x_E", "x_C", "EI_z", "EI_xz", "x_N", "z_E", "z_C",
                   "kGA", "rhoI", "spar_1_up", "spar_1_low", "foam_1_up", "foam_1_low", "spar_2_up",
                   "spar_2_low", "foam_2_up", "foam_2_low", "t_skin", "t_skin_reinf", "t_spar_1", "t_spar_2",
                   "t_cap_1_u", "t_cap_1_l", "t_cap_2_u", "t_cap_2_l", "t_side_cap_1", "t_side_cap_2",
                   "A1", "A2", "A3", "q1", "q2", "q3", "h_spar_1", "h_spar_2"]
EXPORT_COLUMNS = [("y", "(m)"), ("c", "(m)"), ("x_LE", "(m)"), ("EI", "(N.m^2)"), ("GJ", "(N.m^2)"),
                  ("EA", "(N)"), ("m", "(kg/m)"), ("Im", "(kg.m)"), ("x_E", "(-/c)"), ("x_C", "(-/c)"),
                  ("EI_z", "(N.m^2)"), ("EI_xz", "(N.m^2)"), ("x_N", "(-/c)"), ("z_E", "(-/c)"), ("z_C", "(-/c)")]


def ud_ply():
    """(E1, E2, G12, nu12, rho, t) of the sample-wing UD ply in SI units."""
    p = solvers.ply_properties(UD_INPUTS)
    t = UD_AREAL_WEIGHT / UD_INPUTS["rho_f"] / UD_INPUTS["vf"]
    return p, (p["E1c"] * 1e9, p["E2c"] * 1e9, p["G12c"] * 1e9, p["nju12_c"], p["rho_c"], t)


CORE_STRENGTHS = (1.5e6, 1.5e6, 1.5e6, 1.5e6, 0.93e6)   # XT XC YT YC S of the PVC foam (Pa), PVC_Foam.m


def section_input(wing, ys=None, zones=SAMPLE_ZONES, mode=0, extra=None):
    """Text input for section_calc. extra: per-station load data for mode >= 1."""
    p, ud = ud_ply()
    up, lo = airfoil_points(wing.airfoil)
    ys = wing.stations() if ys is None else ys
    ud_str = [p[k] * 1e6 for k in ("sLc_tens", "sLc_compr", "sTc_tens", "sTc_compr", "sLTc")]
    lines = [f"{len(ys)} {len(zones)} {mode}", " ".join(repr(v) for v in ud),
             f"{CORE['E']!r} {CORE['G']!r} {CORE['nu']!r} {CORE['rho']!r}",
             " ".join(repr(v) for v in ud_str), " ".join(repr(v) for v in CORE_STRENGTHS),
             f"{wing.fs!r} {wing.rs!r}",
             str(len(up))] + [f"{x!r} {z!r}" for x, z in up] + [str(len(lo))] + [f"{x!r} {z!r}" for x, z in lo]
    for z in zones:
        lines.append(f"{1 if z['reinf'] else 0} {z['d_reinf'][0]!r} {z['d_reinf'][1]!r} "
                     f"{z['d_side'][0]!r} {z['d_side'][1]!r}")
        for comp in COMPONENTS:
            layers = z[comp]["layers"]
            lines.append(f"{len(layers)} {z[comp]['core']!r}")
            lines.append(" ".join(str(code) for code, _ in layers))
            lines.append(" ".join(repr(a) for _, a in layers))
    for i, y in enumerate(ys):
        c = wing.chord(y)
        line = f"{y!r} {c!r} {wing.x_le(y)!r} {wing.rib_spacing(abs(y)) / c!r} {zone_of(abs(y)) + 1}"
        if extra is not None:
            line += " " + " ".join(repr(float(v)) for v in extra[i])
        lines.append(line)
    return "\n".join(lines) + "\n"


def section_analysis(wing, ys=None):
    """Section properties at the stations (half wing, y >= 0). Returns a list of dicts."""
    values = solvers.run_raw("section_calc", section_input(wing, ys))
    n = len(SECTION_COLUMNS)
    if len(values) % n:
        raise solvers.SolverError("section_calc returned an unexpected number of values")
    return [dict(zip(SECTION_COLUMNS, values[i:i + n])) for i in range(0, len(values), n)]


def full_wing(rows):
    """Mirror half-wing rows (y >= 0) to the full wing (y from -span to +span), as coupled_beam.m."""
    left = [dict(r, y=-r["y"]) for r in reversed(rows[1:])]
    return left + rows


def export_text(rows):
    """equivalent_beam_full_wing.txt in the same format as main_CW.m."""
    fmt_h = "%12s %12s %12s %14s %14s %14s %12s %12s %12s %12s %14s %14s %12s %12s %12s"
    out = [fmt_h % tuple(c for c, _ in EXPORT_COLUMNS), fmt_h % tuple(u for _, u in EXPORT_COLUMNS)]
    for r in full_wing(rows):
        out.append("%12.4f %12.4f %12.4f %14.6e %14.6e %14.6e %12.6f %12.6e %12.6f %12.6f %14.6e %14.6e "
                   "%12.6f %12.6f %12.6f" % tuple(r[c] for c, _ in EXPORT_COLUMNS))
    return "\n".join(out) + "\n"
