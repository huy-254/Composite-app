"""Missile fin (WingStruct, plate model): planform, airfoil and layup.

The fin is fixed along its whole root chord on the missile body. Structure: a PVC foam core machined
to the airfoil and a skin of woven carbon plies laid at ±45° on both faces; the only layup input is the
number of woven plies per face. Where the airfoil is thinner than the two skins (near the sharp edges)
the section is woven plies only.

Coordinates: x along the root chord from the root leading edge (m), y along the semi-span from the
root (m), z through the thickness.
"""
import math
from dataclasses import dataclass

from . import wing
from .expr import EXPR_ERRORS, eval_expr

SHAPES = {"delta": "Delta", "clipped": "Clipped delta", "trapezoid": "Trapezoid"}
# key, label, unit, sample value (lengths in mm)
FIN_FIELDS = [
    ("root", "Root chord c_r", "mm", "300"),
    ("tip", "Tip chord c_t", "mm", "100"),
    ("span", "Semi-span b", "mm", "200"),
    ("sweep", "Leading-edge sweep Λ_LE", "°", "45"),
]
SAMPLE_AIRFOIL = "Hexagon 6 %, a = 25 %, b = 25 %"
WOVEN_T = 0.25e-3            # one woven carbon ply (m)
WOVEN_RHO = 1610.0           # woven carbon/epoxy, kg/m³ (Vf = 0.63)
FOAM_RHO = 60.0              # PVC foam, kg/m³
N_WOVEN = (1, 10)            # limits of the number of woven plies per face
FILL = 0.8                   # the two skins may fill at most this part of the root thickness


class FinError(ValueError):
    """Wrong fin input; the message names the field."""


def default_geometry():
    g = {key: value for key, _, _, value in FIN_FIELDS}
    g.update(layout="fin", shape="clipped", airfoil=SAMPLE_AIRFOIL, n_woven="3")
    return g


@dataclass
class Fin:
    shape: str
    root: float          # m
    tip: float           # m
    span: float          # m
    sweep: float         # leading-edge sweep (rad)
    airfoil: str
    n_woven: int

    # ---------- planform
    def x_le(self, y):
        return y * math.tan(self.sweep)

    def chord(self, y):
        return self.root + (self.tip - self.root) * y / self.span

    def corners(self):
        """Root LE, tip LE, tip TE, root TE as (x, y)."""
        xt = self.x_le(self.span)
        return [(0.0, 0.0), (xt, self.span), (xt + self.tip, self.span), (self.root, 0.0)]

    def area(self):
        return (self.root + self.tip) / 2 * self.span

    def aspect_ratio(self):
        """Of the fin pair (two fins seen as one wing): (2b)² / (2S)."""
        return 2 * self.span ** 2 / self.area()

    def te_sweep(self):
        return math.atan((self.x_le(self.span) + self.tip - self.root) / self.span)

    def mac(self):
        """Mean aerodynamic chord."""
        lam = self.tip / self.root
        return 2 / 3 * self.root * (1 + lam + lam ** 2) / (1 + lam)

    # ---------- thickness and layup
    def thickness_ratio(self, u):
        """Profile thickness / chord at the chordwise fraction u (0 = leading edge)."""
        zu, zl = wing.surface_z(self.airfoil, min(max(u, 0.0), 1.0))
        return zu - zl

    def skin(self):
        """Thickness of the woven skin on one face (m)."""
        return self.n_woven * WOVEN_T

    def depth(self, x, y):
        """Profile thickness at the point (x, y) of the planform (0 outside)."""
        c = self.chord(y)
        u = (x - self.x_le(y)) / c if c > 0 else -1
        if not 0 <= u <= 1:
            return 0.0
        return self.thickness_ratio(u) * c

    def core(self, x, y):
        """Foam core thickness at (x, y); 0 where the section is woven plies only."""
        return max(0.0, self.depth(x, y) - 2 * self.skin())

    def max_depth(self, y=0.0):
        return max(self.thickness_ratio(i / 200) for i in range(201)) * self.chord(y)

    def mass(self, n=60):
        """Mass of one fin (kg): woven skins (both faces, solid where the airfoil is thinner) + foam."""
        m = 0.0
        for j in range(n):
            y = self.span * (j + 0.5) / n
            c = self.chord(y)
            if c <= 0:
                continue
            dy = self.span / n
            for i in range(n):
                u = (i + 0.5) / n
                d = self.thickness_ratio(u) * c
                woven = min(d, 2 * self.skin())
                m += (woven * WOVEN_RHO + (d - woven) * FOAM_RHO) * c / n * dy
        return m


def evaluate_fin(g):
    """Fin from the texts of the Fin Geometry / Fin Layup forms; raises FinError naming the field."""
    shape = g.get("shape", "clipped")
    if shape not in SHAPES:
        raise FinError("Shape: choose delta, clipped delta or trapezoid")
    v = {}
    for key, label, _, _ in FIN_FIELDS:
        if key == "tip" and shape == "delta" or key == "sweep" and shape != "trapezoid":
            continue
        try:
            v[key] = eval_expr(g.get(key, ""))
        except EXPR_ERRORS:
            raise FinError(f"{label}: enter a number") from None
    for key, label in (("root", "Root chord"), ("span", "Semi-span")):
        if not 20 <= v[key] <= 2000:
            raise FinError(f"{label}: 20 to 2000 mm")
    root, span = v["root"] / 1000, v["span"] / 1000
    tip = 0.0 if shape == "delta" else v["tip"] / 1000
    if shape != "delta" and not 0 < tip < root:
        raise FinError("Tip chord: greater than 0 and smaller than the root chord")
    if shape == "trapezoid":
        if not 0 <= v["sweep"] < 80:
            raise FinError("Leading-edge sweep: 0 to 80°")
        sweep = math.radians(v["sweep"])
        if span * math.tan(sweep) + tip < root * 0.05:
            raise FinError("Leading-edge sweep: the tip lies ahead of the root; use a larger sweep")
    else:                       # delta and clipped delta: unswept trailing edge
        sweep = math.atan((root - tip) / span)
    try:
        parsed = wing.parse_airfoil(g.get("airfoil"))
    except ValueError as e:
        raise FinError(f"Airfoil: {e}") from None
    if parsed is None or parsed[0] not in ("diamond", "hexagon"):
        raise FinError("Airfoil: a missile fin uses a diamond or hexagon airfoil")
    try:
        n = eval_expr(g.get("n_woven", ""))
    except EXPR_ERRORS:
        raise FinError("Woven plies per face: enter a number") from None
    lo, hi = N_WOVEN
    if abs(n - round(n)) > 1e-9 or not lo <= n <= hi:
        raise FinError(f"Woven plies per face: a whole number from {lo} to {hi}")
    fin = Fin(shape, root, tip, span, sweep, g["airfoil"], int(round(n)))
    room = FILL * fin.max_depth(0.0)
    if 2 * fin.skin() > room + 1e-12:
        n_max = int(room / (2 * WOVEN_T) + 1e-9)
        raise FinError(f"Woven plies per face: at most {n_max} fit in the root section (the two skins may fill "
                       f"{FILL * 100:.0f} % of its {fin.max_depth(0.0) * 1000:.1f} mm thickness)")
    return fin
