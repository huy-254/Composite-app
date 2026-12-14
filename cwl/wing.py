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
             "NACA 2418", "NACA 4412", "NACA 4415", "NACA 4418", "NACA 4421", "NACA 6412"]
NACA5_LIST = ["NACA 23012", "NACA 23015", "NACA 23018", "NACA 23021", "NACA 24012"]
NACA5_REFLEX_LIST = ["NACA 22112", "NACA 23112", "NACA 24112"]
# Joukowski airfoils: name -> (thickness, camber) as fractions of chord
JOUKOWSKI = {"Joukowski 12 % thick": (0.12, 0.0), "Joukowski 12 % thick, 2 % camber": (0.12, 0.02),
             "Joukowski 15 % thick, 4 % camber": (0.15, 0.04)}
# Sharp-edged symmetric profiles of missile control fins (thickness and wedge lengths in % chord)
DIAMOND_LIST = ["Diamond 4 %", "Diamond 6 %", "Diamond 8 %", "Diamond 10 %"]
HEXAGON_LIST = ["Hexagon 4 %, a = 20 %, b = 20 %", "Hexagon 6 %, a = 25 %, b = 25 %",
                "Hexagon 8 %, a = 30 %, b = 30 %", "Hexagon 6 %, a = 30 %, b = 20 %"]
# families shown in the airfoil list
AIRFOIL_FAMILIES = [("Sample wing", ["Sample wing airfoil"]),
                    ("NACA 4-digit", NACA_LIST),
                    ("NACA 5-digit", NACA5_LIST),
                    ("NACA 5-digit, reflexed", NACA5_REFLEX_LIST),
                    ("Joukowski", list(JOUKOWSKI)),
                    ("Diamond (double wedge)", DIAMOND_LIST),
                    ("Hexagon (flat middle part)", HEXAGON_LIST)]
AIRFOILS = [name for _, names in AIRFOIL_FAMILIES for name in names]
# families whose airfoil can also be typed in: family -> kind of custom airfoil
CUSTOM_FAMILIES = {"NACA 4-digit": "naca4", "Diamond (double wedge)": "diamond",
                   "Hexagon (flat middle part)": "hexagon"}
_NUM = r"(\d+(?:\.\d+)?)"


def _fmt_pct(v):
    return f"{v:g}"


def diamond_name(t):
    return f"Diamond {_fmt_pct(t)} %"


def hexagon_name(t, a, b):
    return f"Hexagon {_fmt_pct(t)} %, a = {_fmt_pct(a)} %, b = {_fmt_pct(b)} %"


def parse_airfoil(name):
    """(kind, params) of an airfoil name, or None. Parameters in % chord; raises ValueError for a
    recognised name with impossible values."""
    import re
    name = (name or "").strip()
    if name == SAMPLE_AIRFOIL:
        return "sample", {}
    if name in JOUKOWSKI:
        return "joukowski", {}
    if name in NACA5_LIST or name in NACA5_REFLEX_LIST:
        return "naca5", {}
    m = re.fullmatch(r"NACA (\d)(\d)(\d\d)", name)
    if m:
        cam, pos, t = (int(g) for g in m.groups())
        if not 1 <= t <= 40:
            raise ValueError("NACA 4-digit: the thickness (last two digits) must be 01 to 40 % chord")
        if cam > 0 and pos == 0:
            raise ValueError("NACA 4-digit: a cambered airfoil needs the camber position (second digit) 1 to 9")
        if cam == 0 and pos != 0:
            raise ValueError("NACA 4-digit: without camber the second digit must be 0")
        return "naca4", {"m": cam, "p": pos, "t": t}
    m = re.fullmatch(r"Diamond " + _NUM + r" %", name)
    if m:
        t = float(m.group(1))
        if not 0.5 <= t <= 30:
            raise ValueError("Diamond: t must be between 0.5 and 30 % chord")
        return "diamond", {"t": t}
    m = re.fullmatch(r"Hexagon " + _NUM + r" %, a = " + _NUM + r" %, b = " + _NUM + r" %", name)
    if m:
        t, a, b = (float(g) for g in m.groups())
        if not 0.5 <= t <= 30:
            raise ValueError("Hexagon: t must be between 0.5 and 30 % chord")
        if a <= 0 or b <= 0:
            raise ValueError("Hexagon: a and b must be greater than 0")
        if a + b >= 100:
            raise ValueError("Hexagon: a + b must be less than 100 % chord (flat middle part)")
        return "hexagon", {"t": t, "a": a, "b": b}
    return None


def is_airfoil(name):
    try:
        return parse_airfoil(name) is not None
    except ValueError:
        return False


def airfoil_family(name):
    for fam, names in AIRFOIL_FAMILIES:
        if name in names:
            return fam
    kind = parse_airfoil(name) if is_airfoil(name) else None
    kind = kind[0] if kind else ""
    for fam, k in CUSTOM_FAMILIES.items():
        if k == kind:
            return fam
    return ""


def polygon_corners(name):
    """Corners (x, z_upper) of a sharp-edged symmetric profile (diamond, hexagon), else None."""
    parsed = parse_airfoil(name) if is_airfoil(name) else None
    if not parsed or parsed[0] not in ("diamond", "hexagon"):
        return None
    p = parsed[1]
    h = p["t"] / 200
    if parsed[0] == "diamond":
        return [(0.0, 0.0), (0.5, h), (1.0, 0.0)]
    return [(0.0, 0.0), (p["a"] / 100, h), (1 - p["b"] / 100, h), (1.0, 0.0)]


def _polygon_points(corners, n=121):
    """Upper and lower surfaces of a symmetric polygon profile, cosine spacing with the corners kept."""
    xs = [(1 - math.cos(math.pi * i / (n - 1))) / 2 for i in range(n)]
    for xc, _ in corners[1:-1]:
        i = min(range(1, n - 1), key=lambda k: abs(xs[k] - xc))
        xs[i] = xc
    xs = sorted(set(xs))
    up = [(x, _interp(corners, x)) for x in xs]
    return up, [(x, -z) for x, z in up]


def sample_airfoil():
    """Upper and lower surfaces as (x, z) fractions of chord, x ascending (as in main_CW.m)."""
    up = sorted((x / 800.0, z / 800.0) for x, z in SAMPLE_UPPER)
    lo = sorted((x / 800.0, z / 800.0) for x, z in SAMPLE_LOWER)
    return up, lo


def _naca_thickness(x, t):
    """Half thickness of the NACA 4- and 5-digit series."""
    return 5 * t * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1015 * x**4)


def _naca_surfaces(camber, t, n=121):
    """Upper and lower surfaces from a camber line function camber(x) -> (yc, dyc/dx)."""
    up, lo = [], []
    for i in range(n):
        x = (1 - math.cos(math.pi * i / (n - 1))) / 2
        yt = _naca_thickness(x, t)
        yc, dyc = camber(x)
        th = math.atan(dyc)
        up.append((x - yt * math.sin(th), yc + yt * math.cos(th)))
        lo.append((x + yt * math.sin(th), yc - yt * math.cos(th)))
    clip = lambda pts: sorted((min(max(x, 0.0), 1.0), z) for x, z in pts)
    return _monotonic(clip(up)), _monotonic(clip(lo))


def naca4(code, n=121):
    """NACA 4-digit airfoil (closed trailing edge not enforced), cosine spacing."""
    digits = code.replace("NACA", "").strip()
    m, p, t = int(digits[0]) / 100, int(digits[1]) / 10, int(digits[2:]) / 100

    def camber(x):
        if m == 0 or p == 0:
            return 0.0, 0.0
        if x < p:
            return m / p**2 * (2 * p * x - x**2), 2 * m / p**2 * (p - x)
        return m / (1 - p)**2 * ((1 - 2 * p) + 2 * p * x - x**2), 2 * m / (1 - p)**2 * (p - x)
    return _naca_surfaces(camber, t, n)


# NACA 5-digit mean lines for a design lift coefficient of 0.3 (first digit 2):
# position of max camber p -> (m, k1) standard, (m, k1, k2/k1) reflexed
NACA5_STANDARD = {0.05: (0.0580, 361.400), 0.10: (0.1260, 51.640), 0.15: (0.2025, 15.957),
                  0.20: (0.2900, 6.643), 0.25: (0.3910, 3.230)}
NACA5_REFLEXED = {0.10: (0.1300, 51.990, 0.000764), 0.15: (0.2170, 15.793, 0.00677),
                  0.20: (0.3180, 6.520, 0.0303), 0.25: (0.4410, 3.191, 0.1355)}


def naca5(code, n=121):
    """NACA 5-digit airfoil LPQTT: design lift coefficient 0.15*L, max camber at P/20 of the chord,
    Q = 1 reflexed mean line (no pitching moment), TT = thickness in % chord."""
    d = code.replace("NACA", "").strip()
    L, P, Q, t = int(d[0]), int(d[1]), int(d[2]), int(d[3:]) / 100
    scale = L / 2                       # the tables are for a design lift coefficient of 0.3 (L = 2)
    p = P / 20
    if Q == 0:
        m, k1 = NACA5_STANDARD[p]

        def camber(x):
            if x < m:
                return (scale * k1 / 6 * (x**3 - 3 * m * x**2 + m**2 * (3 - m) * x),
                        scale * k1 / 6 * (3 * x**2 - 6 * m * x + m**2 * (3 - m)))
            return scale * k1 * m**3 / 6 * (1 - x), -scale * k1 * m**3 / 6
    else:
        m, k1, r = NACA5_REFLEXED[p]

        def camber(x):
            if x < m:
                yc = k1 / 6 * ((x - m)**3 - r * (1 - m)**3 * x - m**3 * x + m**3)
                dy = k1 / 6 * (3 * (x - m)**2 - r * (1 - m)**3 - m**3)
            else:
                yc = k1 / 6 * (r * (x - m)**3 - r * (1 - m)**3 * x - m**3 * x + m**3)
                dy = k1 / 6 * (3 * r * (x - m)**2 - r * (1 - m)**3 - m**3)
            return scale * yc, scale * dy
    return _naca_surfaces(camber, t, n)


def _joukowski_raw(eps, delta, n=801):
    """Joukowski transform zeta = z + 1/z of a circle through z = 1 with centre (-eps, delta).
    Returns the contour normalised to chord 1, leading edge at x = 0, as (upper, lower)."""
    import cmath
    c0 = complex(-eps, delta)
    R = abs(1 - c0)
    beta = math.asin(delta / R)
    pts = []
    for i in range(n):
        th = -beta + 2 * math.pi * i / (n - 1)          # starts at the trailing edge z = 1
        z = c0 + R * cmath.exp(1j * th)
        w = z + 1 / z
        pts.append((w.real, w.imag))
    i_le = min(range(n), key=lambda i: pts[i][0])
    x_le, z_le = pts[i_le]
    x_te, z_te = pts[0]
    ang = math.atan2(z_te - z_le, x_te - x_le)
    ch = math.hypot(x_te - x_le, z_te - z_le)
    ca, sa = math.cos(-ang), math.sin(-ang)
    norm = [(((x - x_le) * ca - (z - z_le) * sa) / ch, ((x - x_le) * sa + (z - z_le) * ca) / ch) for x, z in pts]
    upper = sorted(norm[:i_le + 1])
    lower = sorted(norm[i_le:])
    return _monotonic(upper), _monotonic(lower)


def joukowski(name):
    """Joukowski airfoil with the thickness and camber listed in JOUKOWSKI (circle centre found by
    a few secant steps on the thickness and the camber)."""
    t_goal, f_goal = JOUKOWSKI[name]
    eps, delta = t_goal / 1.3, 2 * f_goal
    for _ in range(30):
        up, lo = _joukowski_raw(eps, delta)
        xs = [i / 200 for i in range(1, 200)]
        th = max(_interp(up, x) - _interp(lo, x) for x in xs)
        cam = max((_interp(up, x) + _interp(lo, x)) / 2 for x in xs)
        if abs(th - t_goal) < 1e-5 and abs(cam - f_goal) < 1e-5:
            break
        eps *= (t_goal / th) ** 0.7                                   # damped: the two goals interact
        delta = delta * (f_goal / cam) ** 0.7 if cam > 1e-9 and f_goal > 0 else 0.0
    xs = [(1 - math.cos(math.pi * i / 120)) / 2 for i in range(121)]     # 121 points, as the NACA airfoils
    return [(x, _interp(up, x)) for x in xs], [(x, _interp(lo, x)) for x in xs]


def _monotonic(pts):
    out = []
    for x, z in pts:
        if not out or x > out[-1][0] + 1e-12:
            out.append((x, z))
    return out


_AIRFOIL_CACHE = {}


def airfoil_points(name):
    if name == SAMPLE_AIRFOIL:
        return sample_airfoil()
    if name not in _AIRFOIL_CACHE:
        corners = polygon_corners(name)
        if corners:
            _AIRFOIL_CACHE[name] = _polygon_points(corners)
        elif name in JOUKOWSKI:
            _AIRFOIL_CACHE[name] = joukowski(name)
        elif len(name.replace("NACA", "").strip()) == 5:
            _AIRFOIL_CACHE[name] = naca5(name)
        else:
            _AIRFOIL_CACHE[name] = naca4(name)
    return _AIRFOIL_CACHE[name]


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
    corners = polygon_corners(name)
    if corners:                                   # sharp edges: straight lines, no spline
        _SMOOTH_CACHE[key] = _polygon_points(corners, n)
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


def default_geometry(layout=None):
    """Sample geometry. layout "uav" (default in WingStruct): small UAV wing, one layup for the whole wing.
    "tapered" (older WingStruct files): the tapered part of the sample wing only (y > 1.75 m)."""
    from . import edition
    layout = layout or ("uav" if edition().key == "wing" else "full")
    if layout == "fin":
        from . import fin
        return fin.default_geometry()
    if layout == "uav":
        g = {key: value for key, _, _, value in UAV_GEOMETRY_FIELDS}
        g.update({key: value for key, _, _, value, *_ in UAV_STRUCTURE_FIELDS})
        g.update(layout="uav", shape="tapered", skin_foam=True, airfoil="NACA 2412")
        return g
    g = {key: value for key, _, _, value in GEOMETRY_FIELDS}
    g["airfoil"] = SAMPLE_AIRFOIL
    g["layout"] = layout
    if layout == "tapered":
        cut = 1750
        g.update(span=f"{8.0 - cut / 1000:g}", inner="0", clamp="0", rib_units="m",
                 ribs=["0"] + [f"{(r - cut) / 1000:g}" for r in SAMPLE_RIBS_MM if r > cut])
    else:
        g["rib_units"] = "mm"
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
    layout: str = "full"                          # "full" (3 zones), "tapered" (2 zones), "uav" (one layup)
    ply_t: float = 0.0                            # thickness of one ply of the layups (m); 0: sample ply
    structure: dict = None                        # layup inputs of a "uav" wing (numbers)

    def __post_init__(self):
        if not self.ply_t:
            self.ply_t = PLY_T

    def zone_names(self):
        return LAYOUTS[self.layout][0]

    def zone_limits(self):
        return LAYOUTS[self.layout][1]

    def zone_index(self, y):
        return zone_of(abs(y), self.zone_limits())

    def zones(self):
        """Layups of the zones, with fewer plies where the airfoil is too thin for the sample layup."""
        if getattr(self, "_zones", None) is None:
            self._zones = [uav_zone(self)] if self.layout == "uav" else fit_zones(self)
        return self._zones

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
    if g.get("layout") == "uav":
        return evaluate_uav(g)
    if g.get("layout") == "fin":
        raise GeometryError("This project is a missile fin (plate model), not a beam wing")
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
    try:
        if parse_airfoil(g.get("airfoil")) is None:
            raise GeometryError("Airfoil: choose an airfoil")
    except ValueError as e:
        raise GeometryError(f"Airfoil: {e}") from None
    ribs = []
    units = g.get("rib_units", "mm")
    scale = {"mm": 0.001, "m": 1.0, "%": v["span"] / 100}.get(units, 0.001)
    for i, text in enumerate(g.get("ribs", []), start=1):
        try:
            ribs.append(eval_expr(text) * scale)
        except EXPR_ERRORS:
            raise GeometryError(f"Rib {i}: enter a position in {'% of the half span' if units == '%' else units}") \
                from None
    ribs = sorted(ribs)
    if ribs and ribs[0] < 0:
        raise GeometryError("Ribs: positions must not be negative")
    outside = [r for r in ribs if r > v["span"] + 1e-9]
    ribs = [r for r in ribs if r <= v["span"] + 1e-9]
    if len(ribs) < 2:
        raise GeometryError("Ribs: at least two ribs inside the half span are needed")
    if any(b - a <= 0 for a, b in zip(ribs, ribs[1:])):
        raise GeometryError("Ribs: two ribs have the same position")
    layout = g.get("layout", "full")
    if layout not in LAYOUTS:
        layout = "full"
    if layout == "tapered":
        v["inner"] = 0.0
    w = Wing(v["span"], v["inner"], v["root"], v["tip"], v["le"], v["fs"] / 100, v["rs"] / 100, v["clamp"],
             v["dy"], g["airfoil"], ribs, layout=layout)
    w.ignored_ribs = len(outside)
    w.zones()                       # raises GeometryError when the airfoil is too thin for the layup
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


def _zone(skin, reinf, spar1_core, cap1u, cap1l, cap2u, cap2l, side1_w, side2, side2_w, rib_core):
    z = {
        "skin": skin,
        "spar_1": _sandwich(_woven(5), spar1_core),
        "spar_2": _sandwich(_woven(3), 0.0138),
        "cap_1_u": _stack(_cap(cap1u)), "cap_1_l": _stack(_cap(cap1l)),
        "cap_2_u": _stack(_cap(cap2u)), "cap_2_l": _stack(_cap(cap2l)),
        "side_cap_1": _stack(_woven(5)), "side_cap_2": _stack(_woven(side2)),
        "rib": _sandwich(_woven(2), rib_core),
        "reinf": reinf, "d_side": (side1_w, side2_w), "d_reinf": (0.050, 0.047) if reinf else (0.0, 0.0),
        "k": {"cap_1_u": cap1u, "cap_1_l": cap1l, "cap_2_u": cap2u, "cap_2_l": cap2l},
    }
    z["skin_reinf"] = _stack(W + [0.0] * 3 + W) if reinf else skin
    return z


SAMPLE_ZONES = [
    # zone 1: skin 1woven/1UD/F10/1UD/1woven, front caps 28W/108UD
    _zone(_stack(W + [0.0, 0.0] + W, core_at=3, core_t=0.010), False, 0.029, 27, 27, 4, 3,
          0.015, 5, 0.012, 0.010),
    # zone 2: skin 1woven/F10/1woven, upper front cap 17W/64UD = 16(W/4UD)+W, lower 14W/52UD = 13(W/4UD)+W
    _zone(_sandwich(W, 0.010), False, 0.029, 16, 13, 4, 3, 0.015, 5, 0.012, 0.010),
    # outer wing: skin 1woven/F5/1woven with reinforcement strips, front caps 12W/44UD
    _zone(_sandwich(W, 0.005), True, 0.015, 11, 11, 2, 2, 0.012, 3, 0.012, 0.005),
]

# Materials of the sample wing (material_2D.m, PVC_Foam.m)
UD_INPUTS = {"E1f": 235, "E2f": 15, "G12f": 27, "nju12_f": 0.2, "sLf_tens": 3700, "rho_f": 1810, "vf": 0.63,
             "phi": 2 * math.pi / 180, "Em": 4.3, "G12m": 1.6, "nju12_m": 0.35, "sLm_tens": 69,
             "sLm_compr": 200, "sLTm": 100, "rho_m": 1270}
UD_AREAL_WEIGHT = 0.3       # kg/m2 of fiber per UD ply
CORE = {"E": 70e6, "G": 26.923e6, "nu": 0.3, "rho": 60.0}


def zone_of(y, limits=ZONE_LIMITS):
    """Zone index of a station: y < first limit -> 0, then up to (and including) each next limit."""
    if not limits or y < limits[0]:
        return 0
    for i, lim in enumerate(limits[1:], start=1):
        if y <= lim:
            return i
    return len(limits)


# Zone layouts: names, limits (m) and the sample zones used.  "tapered" = the tapered part of the
# sample wing only (y > 1.75 m of the full wing), with its layups: zone 2 then the outer wing.
TAPERED_LIMIT = 2.0
LAYOUTS = {"full": (ZONE_NAMES, ZONE_LIMITS, SAMPLE_ZONES),
           "tapered": ([f"Inner zone (y < {TAPERED_LIMIT:g} m)", f"Outer zone (y > {TAPERED_LIMIT:g} m)"],
                       (TAPERED_LIMIT,), SAMPLE_ZONES[1:]),
           "uav": (["Whole wing"], (), None)}

PLY_T = UD_AREAL_WEIGHT / UD_INPUTS["rho_f"] / UD_INPUTS["vf"]     # thickness of one UD ply (m)
FILL = 0.8          # caps and skins may fill at most this fraction of the section depth at a spar
MIN_CORE = 0.001    # thinnest foam core of a sandwich skin (m)


def stack_thickness(comp, ply_t=None):
    return sum(1 for code, _ in comp["layers"] if code == 1) * (ply_t or PLY_T) + comp["core"]


def fit_zones(w):
    """Sample layups of the wing's zones, thinned to fit the airfoil: in each zone, at the smallest chord,
    the skins and the caps of each spar may fill at most FILL of the section depth at that spar.
    The layup type is kept; only the number of (woven + 4 UD) groups of the caps and the foam core of
    the skin are reduced (core first in proportion, then cap groups one by one)."""
    import copy
    names, limits, base = LAYOUTS[w.layout]
    ends = [min(lim, w.span) for lim in limits] + [w.span]
    depth = {}
    for f, key in ((w.fs, 1), (w.rs, 2)):
        zu, zl = surface_z(w.airfoil, f)
        depth[key] = zu - zl
    out = []
    for z, y_end in zip(base, ends):
        c = min(w.chord(y_end), w.chord(0.0))
        z = copy.deepcopy(z)
        skin_t = lambda: max(stack_thickness(z["skin"]), stack_thickness(z["skin_reinf"]))
        need = lambda s: 2 * skin_t() + stack_thickness(z[f"cap_{s}_u"]) + stack_thickness(z[f"cap_{s}_l"])
        room = {s: FILL * depth[s] * c for s in (1, 2)}
        ratio = max(need(s) / room[s] for s in (1, 2))
        if ratio <= 1.0:
            out.append(z)
            continue
        z["fitted"] = True
        if z["skin"]["core"] > 0:                    # foam core in proportion
            z["skin"]["core"] = max(MIN_CORE, round(z["skin"]["core"] / ratio / 0.0005) * 0.0005)
            if not z["reinf"]:
                z["skin_reinf"] = z["skin"]
        for _ in range(200):
            bad = [s for s in (1, 2) if need(s) > room[s]]
            if not bad:
                break
            s = bad[0]
            keys = [f"cap_{s}_u", f"cap_{s}_l"]
            k = max(keys, key=lambda key: z["k"][key])
            if z["k"][k] > 0:
                z["k"][k] -= 1
                z[k] = _stack(_cap(z["k"][k]))
            elif z["skin"]["core"] > MIN_CORE:
                z["skin"]["core"] = MIN_CORE
            else:
                raise GeometryError(f"Airfoil {w.airfoil}: too thin for the skin and spar caps "
                                    f"({names[len(out)]})")
        out.append(z)
    return out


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


# ---------------------------------------------------------------- small UAV wing (WingStruct)
# Thin plies of a small UAV: the layups are built of base plies of UAV_PLY_T (the solver takes one ply
# thickness): a UD layer = 2 base plies at 0 deg, a woven layer = base plies at +45 / -45 (as the woven ply of
# cross_section_analysis_CW.m). Both layers are 0.125 mm thick.
UAV_PLY_T = 0.0625e-3
UAV_LAYER_T = 2 * UAV_PLY_T
UD_LAYER = [0.0, 0.0]
GROUP = W + UD_LAYER * 4                 # 1 woven + 4 UD layers
UAV_WEB_CORE = 0.004                     # foam core of the spar webs (m), fixed
UAV_SIDE_WIDTH = 0.010                   # flanges of the web faces bonded to the skin (m)
UAV_RIB_CORE = 0.003                     # ribs: 1 woven / foam / 1 woven
UAV_GEOMETRY_FIELDS = [  # key, label, unit, sample value
    ("span", "Wing span (tip to tip)", "m", "3.0"),
    ("root", "Root chord", "m", "0.32"),
    ("tip", "Tip chord", "m", "0.20"),
    ("fs", "Front spar", "% chord", "15"),
    ("rs", "Rear spar", "% chord", "65"),
    ("nribs", "Number of ribs (half wing)", "", "9"),
]
UAV_STRUCTURE_FIELDS = [  # key, label, unit, sample value, min, max, step of the spin box
    ("skin_foam_t", "Foam thickness", "mm", "3", 1, 6, 0.5),
    ("skin_groups", "Face: groups (1 woven + 4 UD)", "", "1", 1, 4, 1),
    ("cap_1", "Cap: groups (1 woven + 4 UD)", "", "4", 1, 10, 1),
    ("web_1", "Web: woven plies per face (±45°)", "", "2", 1, 4, 1),
    ("cap_2", "Cap: groups (1 woven + 4 UD)", "", "2", 1, 10, 1),
    ("web_2", "Web: woven plies per face (±45°)", "", "1", 1, 4, 1),
]
UAV_SPAN_RANGE = (2.0, 4.0)
UAV_STATIONS = 100                       # analysis stations along the half span


def uav_structure(g):
    """Numbers of the layup inputs of a UAV wing; raises GeometryError naming the field."""
    out = {"skin_foam": bool(g.get("skin_foam", True))}
    spar = {"cap_1": "Spar 1", "web_1": "Spar 1", "cap_2": "Spar 2", "web_2": "Spar 2"}
    for key, label, unit, _, lo, hi, step in UAV_STRUCTURE_FIELDS:
        name = f"{spar[key]} {label[0].lower()}{label[1:]}" if key in spar else f"Skin {label[0].lower()}{label[1:]}"
        try:
            v = eval_expr(g.get(key, ""))
        except EXPR_ERRORS:
            raise GeometryError(f"{name}: enter a number") from None
        if step == 1 and abs(v - round(v)) > 1e-9:
            raise GeometryError(f"{name}: enter a whole number")
        if not lo <= v <= hi:
            raise GeometryError(f"{name}: {lo:g} to {hi:g}{' ' + unit if unit else ''}")
        out[key] = int(round(v)) if step == 1 else v
    return out


def uav_zone(w):
    """The one zone (layups) of a UAV wing from its structure inputs; checks that the skin and the caps fit
    in the airfoil at the tip (thinnest section): at each spar they may fill FILL of the section depth."""
    s = w.structure
    face = GROUP * s["skin_groups"]
    if s["skin_foam"]:
        skin = _stack(face + face[::-1], core_at=len(face), core_t=s["skin_foam_t"] / 1000)
    else:
        skin = _stack(face + face[::-1])
    z = {"skin": skin, "skin_reinf": skin, "reinf": False, "d_reinf": (0.0, 0.0),
         "d_side": (UAV_SIDE_WIDTH, UAV_SIDE_WIDTH),
         "rib": _stack(W + W, core_at=2, core_t=UAV_RIB_CORE), "k": {}}
    for i in (1, 2):
        cap = _stack(GROUP * s[f"cap_{i}"])
        z[f"cap_{i}_u"] = z[f"cap_{i}_l"] = cap
        z["k"][f"cap_{i}_u"] = z["k"][f"cap_{i}_l"] = s[f"cap_{i}"]
        web = W * s[f"web_{i}"]
        z[f"spar_{i}"] = _stack(web + web, core_at=len(web), core_t=UAV_WEB_CORE)
        z[f"side_cap_{i}"] = _stack(web)
    t_skin = stack_thickness(skin, w.ply_t)
    group_t = stack_thickness(_stack(GROUP), w.ply_t)
    c = min(w.chord(w.span), w.chord(0.0))
    for i, f in ((1, w.fs), (2, w.rs)):
        zu, zl = surface_z(w.airfoil, f)
        room = FILL * (zu - zl) * c
        need = 2 * t_skin + 2 * s[f"cap_{i}"] * group_t
        if need > room + 1e-12:
            k_max = int((room - 2 * t_skin) / (2 * group_t) + 1e-9)
            if k_max < 1:
                raise GeometryError(f"Skin too thick for the airfoil at the tip: skin + spar {i} caps would fill "
                                    f"{need / ((zu - zl) * c) * 100:.0f} % of the section depth (at most "
                                    f"{FILL * 100:.0f} %). Use a thinner foam or fewer groups.")
            raise GeometryError(f"Spar {i} cap: with this skin at most {k_max} groups fit in the airfoil at the "
                                f"tip (skin and caps may fill {FILL * 100:.0f} % of the section depth there).")
    return z


def evaluate_uav(g):
    """Wing of a small UAV: rectangular or tapered, straight (unswept) quarter-chord line, ribs evenly
    spaced, clamped at the root, one layup for the whole wing."""
    v = {}
    labels = {k: lab for k, lab, _, _ in UAV_GEOMETRY_FIELDS}
    for key, label, _, _ in UAV_GEOMETRY_FIELDS:
        try:
            v[key] = eval_expr(g.get(key, ""))
        except EXPR_ERRORS:
            raise GeometryError(f"{label}: enter a number") from None
    lo, hi = UAV_SPAN_RANGE
    if not lo <= v["span"] <= hi:
        raise GeometryError(f"Wing span: {lo:g} to {hi:g} m (small UAV)")
    for key in ("root", "tip"):
        if v[key] <= 0:
            raise GeometryError(f"{labels[key]}: must be greater than 0")
    if g.get("shape", "tapered") == "rectangular":
        v["tip"] = v["root"]
    elif v["tip"] > v["root"]:
        raise GeometryError("Tip chord: must not be larger than the root chord")
    if not 0 < v["fs"] < v["rs"] < 100:
        raise GeometryError("Spars: 0 < front spar < rear spar < 100 % chord")
    if abs(v["nribs"] - round(v["nribs"])) > 1e-9 or not 2 <= v["nribs"] <= 40:
        raise GeometryError("Number of ribs: a whole number from 2 to 40")
    try:
        parsed = parse_airfoil(g.get("airfoil"))
    except ValueError as e:
        raise GeometryError(f"Airfoil: {e}") from None
    if parsed is None:
        raise GeometryError("Airfoil: choose an airfoil")
    if parsed[0] in ("diamond", "hexagon"):
        raise GeometryError("Airfoil: diamond and hexagon profiles are for missile fins; choose a NACA or "
                            "Joukowski airfoil")
    half = v["span"] / 2
    n = int(round(v["nribs"]))
    ribs = [half * i / (n - 1) for i in range(n)]
    w = Wing(half, 0.0, v["root"], v["tip"], 0.25 * (v["root"] - v["tip"]), v["fs"] / 100, v["rs"] / 100, 0.0,
             half / UAV_STATIONS, g["airfoil"], ribs, layout="uav", ply_t=UAV_PLY_T, structure=uav_structure(g))
    w.zones()                       # raises GeometryError when the layup does not fit in the airfoil
    return w


# ---------------------------------------------------------------- section analysis
SECTION_COLUMNS = ["y", "c", "x_LE", "EI", "GJ", "EA", "m", "Im", "x_E", "x_C", "EI_z", "EI_xz", "x_N", "z_E", "z_C",
                   "kGA", "rhoI", "spar_1_up", "spar_1_low", "foam_1_up", "foam_1_low", "spar_2_up",
                   "spar_2_low", "foam_2_up", "foam_2_low", "t_skin", "t_skin_reinf", "t_spar_1", "t_spar_2",
                   "t_cap_1_u", "t_cap_1_l", "t_cap_2_u", "t_cap_2_l", "t_side_cap_1", "t_side_cap_2",
                   "A1", "A2", "A3", "q1", "q2", "q3", "h_spar_1", "h_spar_2"]
EXPORT_COLUMNS = [("y", "(m)"), ("c", "(m)"), ("x_LE", "(m)"), ("EI", "(N.m^2)"), ("GJ", "(N.m^2)"),
                  ("EA", "(N)"), ("m", "(kg/m)"), ("Im", "(kg.m)"), ("x_E", "(-/c)"), ("x_C", "(-/c)"),
                  ("EI_z", "(N.m^2)"), ("EI_xz", "(N.m^2)"), ("x_N", "(-/c)"), ("z_E", "(-/c)"), ("z_C", "(-/c)")]


def ud_ply(t=None):
    """(E1, E2, G12, nu12, rho, t) of the sample-wing UD ply in SI units; t: ply thickness (m), by default
    the sample ply (the elastic properties and density do not depend on it)."""
    p = solvers.ply_properties(UD_INPUTS)
    t = t or UD_AREAL_WEIGHT / UD_INPUTS["rho_f"] / UD_INPUTS["vf"]
    return p, (p["E1c"] * 1e9, p["E2c"] * 1e9, p["G12c"] * 1e9, p["nju12_c"], p["rho_c"], t)


CORE_STRENGTHS = (1.5e6, 1.5e6, 1.5e6, 1.5e6, 0.93e6)   # XT XC YT YC S of the PVC foam (Pa), PVC_Foam.m


def section_input(wing, ys=None, zones=None, mode=0, extra=None):
    """Text input for section_calc. extra: per-station load data for mode >= 1."""
    zones = wing.zones() if zones is None else zones
    p, ud = ud_ply(wing.ply_t)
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
        line = f"{y!r} {c!r} {wing.x_le(y)!r} {wing.rib_spacing(abs(y)) / c!r} {wing.zone_index(y) + 1}"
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
