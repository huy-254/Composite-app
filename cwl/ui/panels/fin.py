"""WingStruct, missile fin (plate model): Fin Geometry, Fin Layup and Plate Model pages; the loads and
results come in a later version."""
import math
import tkinter as tk
from tkinter import ttk

from ... import fin, wing
from .. import theme
from .base import Panel
from .geometry import Segmented, draw_error
from .uav import field_row, stats_row

BODY = "#94A3B8"
FIN_FILL, FIN_LINE, DIM = "#DBEAFE", "#1D4ED8", "#475569"
WOVEN, FOAM = "#475569", "#FDBA74"
CORE_COLORS = ["#FFF7ED", "#FFEDD5", "#FED7AA", "#FDBA74", "#FB923C", "#F97316", "#EA580C"]


# ---------------------------------------------------------------- drawings
def fin_frame(c, f, pad):
    """Scale and origin so that the fin (true scale) fits the canvas; body along the bottom."""
    W, H = max(c.winfo_width(), 300), max(c.winfo_height(), 200)
    l, r, t, b = pad
    xs = [x for x, _ in f.corners()]
    x0, x1 = min(xs), max(xs)
    k = min((W - l - r) / (x1 - x0), (H - t - b) / f.span)
    ox = l + ((W - l - r) - (x1 - x0) * k) / 2 - x0 * k
    return (lambda x: ox + x * k), (lambda y: H - b - y * k), k, W, H


def draw_body(c, y0, W):
    c.create_rectangle(10, y0, W - 10, y0 + 24, fill="#E2E8F0", outline="")
    for x in range(14, W - 22, 12):
        c.create_line(x, y0 + 24, x + 12, y0, fill="#CBD5E1")
    c.create_line(10, y0, W - 10, y0, fill=BODY, width=2)
    c.create_text(W - 14, y0 + 12, text="missile body (fin fixed along the root)", anchor="e", fill=theme.MUTED,
                  font=(theme.FAMILY, 8))


def dim_h(c, x0, x1, y, text, above=True):
    c.create_line(x0, y, x1, y, fill=DIM, arrow="both", arrowshape=(7, 8, 3))
    c.create_text((x0 + x1) / 2, y - 9 if above else y + 9, text=text, fill=DIM, font=(theme.FAMILY, 9))


def draw_fin_planform(c, f):
    """The fin seen from the side (true scale), body below, with its dimensions."""
    c.delete("all")
    X, Y, k, W, H = fin_frame(c, f, (90, 110, 40, 60))
    draw_body(c, Y(0), W)
    pts = f.corners()
    c.create_polygon(*[v for x, y in pts for v in (X(x), Y(y))], fill=FIN_FILL, outline=FIN_LINE, width=2)
    corners = wing.polygon_corners(f.airfoil) or []
    for u, _ in corners[1:-1]:                # ridges of the profile (thickest lines) along the span
        c.create_line(X(u * f.root), Y(0), X(f.x_le(f.span) + u * f.tip), Y(f.span), fill="#93C5FD", dash=(4, 3))
    dim_h(c, X(0), X(f.root), Y(0) + 42, f"root chord  c_r = {f.root * 1000:g} mm", above=False)
    xt = f.x_le(f.span)
    if f.tip > 0:
        dim_h(c, X(xt), X(xt + f.tip), Y(f.span) - 14, f"tip chord  c_t = {f.tip * 1000:g} mm")
    xs = max(X(f.root), X(xt + f.tip)) + 34
    c.create_line(xs, Y(0), xs, Y(f.span), fill=DIM, arrow="both", arrowshape=(7, 8, 3))
    c.create_line(X(xt + f.tip) + 4, Y(f.span), xs + 6, Y(f.span), fill="#CBD5E1", dash=(2, 2))
    c.create_text(xs + 8, (Y(0) + Y(f.span)) / 2, text=f"semi-span\nb = {f.span * 1000:g} mm", anchor="w",
                  fill=DIM, font=(theme.FAMILY, 9))
    r = 44
    deg = math.degrees(f.sweep)
    c.create_line(X(0), Y(0), X(0), Y(0) - r - 16, fill="#CBD5E1", dash=(2, 2))
    if deg > 0.5:
        c.create_arc(X(0) - r, Y(0) - r, X(0) + r, Y(0) + r, start=90 - deg, extent=deg, style="arc", outline=DIM)
    c.create_text(X(0) - 6, Y(0) - r - 6, text=f"Λ_LE = {deg:.1f}°", anchor="e", fill=DIM, font=(theme.FAMILY, 9))
    c.create_text(W - 6, 6, text="true scale", anchor="ne", fill=theme.MUTED, font=(theme.FAMILY, 8))


def draw_fin_profile(c, f, y, title):
    """Section of the fin at the span position y (true scale): woven skins and foam core."""
    c.delete("all")
    W, H = max(c.winfo_width(), 300), max(c.winfo_height(), 80)
    chord = f.chord(y)
    up, _ = wing.smooth_airfoil(f.airfoil, 200)
    scale = (W - 80) / f.root                       # same scale for every section (root chord fills)
    X = lambda x: 40 + x * scale
    Z = lambda z: H / 2 + 4 - z * scale
    c.create_text(8, 4, text=title, anchor="nw", fill=theme.MUTED, font=(theme.FAMILY, 9))
    if chord <= 1e-9:
        c.create_text(W / 2, H / 2, text="pointed tip", fill=theme.MUTED)
        return
    half = [(x * chord, z * chord) for x, z in up]
    outer = [v for x, z in half for v in (X(x), Z(z))] + [v for x, z in reversed(half) for v in (X(x), Z(-z))]
    c.create_polygon(*outer, fill=WOVEN, outline="")
    s = f.skin()
    core = [(x, z - s) for x, z in half if z - s > 0]
    if len(core) > 1:
        pts = [v for x, z in core for v in (X(x), Z(z))] + [v for x, z in reversed(core) for v in (X(x), Z(-z))]
        c.create_polygon(*pts, fill=FOAM, outline="")
    c.create_polygon(*outer, fill="", outline="#111827")
    t = max(2 * z for _, z in half)
    c.create_text(W - 8, 4, anchor="ne", fill=theme.MUTED, font=(theme.FAMILY, 8),
                  text=f"chord {chord * 1000:.0f} mm · thickness {t * 1000:.1f} mm")


def draw_core_map(c, f):
    """Planform coloured by the foam core thickness (grey: woven plies only)."""
    c.delete("all")
    X, Y, k, W, H = fin_frame(c, f, (40, 30, 44, 34))
    draw_body(c, Y(0), W)
    tmax = max(f.max_depth(0.0) - 2 * f.skin(), 1e-9)
    nx, ny = 80, 40
    for j in range(ny):
        y0, y1 = f.span * j / ny, f.span * (j + 1) / ny
        ym = (y0 + y1) / 2
        ch, xl = f.chord(ym), f.x_le(ym)
        P = lambda u, y: (X(f.x_le(y) + u * f.chord(y)), Y(y))
        for i in range(nx):
            u0, u1 = i / nx, (i + 1) / nx
            core = f.core(xl + (u0 + u1) / 2 * ch, ym)
            col = WOVEN if core <= 0 else CORE_COLORS[min(6, int(core / tmax * 7))]
            # cell between two chordwise fractions: follows the swept edges (no steps)
            c.create_polygon(*P(u0, y0), *P(u1, y0), *P(u1, y1), *P(u0, y1), fill=col, outline=col)
    c.create_polygon(*[v for x, y in f.corners() for v in (X(x), Y(y))], fill="", outline=FIN_LINE, width=2)
    x = 14
    c.create_text(x, 14, text="foam core (mm):", anchor="w", fill=theme.TEXT, font=(theme.FAMILY, 9))
    x += 100
    c.create_rectangle(x, 7, x + 22, 21, fill=WOVEN, outline="#CBD5E1")
    c.create_text(x + 11, 30, text="none", fill=theme.MUTED, font=(theme.FAMILY, 7))
    x += 30
    for i, col in enumerate(CORE_COLORS):
        c.create_rectangle(x, 7, x + 22, 21, fill=col, outline="#CBD5E1")
        c.create_text(x + 11, 30, text=f"{tmax * 1000 * i / 7:.1f}", fill=theme.MUTED, font=(theme.FAMILY, 7))
        x += 24
    c.create_text(x + 4, 14, text=f"to {tmax * 1000:.1f}", anchor="w", fill=theme.MUTED, font=(theme.FAMILY, 8))


# ---------------------------------------------------------------- pages
class FinGeometryPanel(Panel):
    """Shape, planform dimensions (mm) and the airfoil of the fin."""
    SHOW_EXPLANATION = False

    def __init__(self, parent, app):
        super().__init__(parent, app, "Fin Geometry", scroll=True)
        g = self.project.geometry
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="new")
        self.body.columnconfigure(1, weight=1)
        box = ttk.LabelFrame(left, text="SHAPE", padding=10)
        box.pack(fill="x", pady=(0, 10))
        Segmented(box, list(fin.SHAPES.items()), g.get("shape", "clipped"), self._shape).pack(anchor="w")
        self.shape_note = ttk.Label(box, text="", style="Muted.TLabel", justify="left")
        self.shape_note.pack(anchor="w", pady=(6, 0))
        box = ttk.LabelFrame(left, text="PLANFORM", padding=10)
        box.pack(fill="x", pady=(0, 10))
        self.entries = {}
        for r, (key, label, unit, _) in enumerate(fin.FIN_FIELDS):
            var = tk.StringVar(value=g.get(key, ""))
            self.entries[key] = field_row(box, r, label, var, unit)
            var.trace_add("write", lambda *_, k=key, v=var: self._changed(k, v.get()))
        box = ttk.LabelFrame(left, text="ATTACHMENT", padding=10)
        box.pack(fill="x")
        ttk.Label(box, text="Fixed along the whole root chord\n(bonded or bolted to the body).",
                  justify="left").pack(anchor="w")

        box = ttk.LabelFrame(right, text="PLANFORM — FIN SEEN FROM THE SIDE, BODY BELOW", padding=8)
        box.pack(fill="x")
        self.canvas = tk.Canvas(box, height=300, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda e: self._redraw())
        self.stat_vars = stats_row(right, [("area", "Fin area S (one fin)"), ("ar", "Aspect ratio 2b²/S (pair)"),
                                           ("taper", "Taper ratio"), ("te", "TE sweep"), ("mac", "MAC")])
        head = ttk.Frame(right)
        head.pack(fill="x", pady=(14, 0))
        self.profile_title = ttk.Label(head, text="", style="Section.TLabel")
        self.profile_title.pack(side="left")
        ttk.Button(head, text="Change airfoil…", style="Link.TButton",
                   command=lambda: app.select("airfoil")).pack(side="right")
        box = ttk.Frame(right, style="Card.TFrame", padding=4)
        box.pack(fill="x")
        self.profile = tk.Canvas(box, height=90, background=theme.PANEL_BG, highlightthickness=0)
        self.profile.pack(fill="x")
        self.profile.bind("<Configure>", lambda e: self._redraw())
        self.err = ttk.Label(right, text="", style="Error.TLabel", wraplength=600)
        self.err.pack(anchor="w", pady=(6, 0))
        self._states()

    def _shape(self, key):
        self.project.geometry["shape"] = key
        self._states()
        self._touch()
        return True

    def _states(self):
        shape = self.project.geometry.get("shape", "clipped")
        self.entries["tip"].configure(state="disabled" if shape == "delta" else "normal")
        self.entries["sweep"].configure(state="normal" if shape == "trapezoid" else "disabled")
        self.shape_note.configure(text={
            "delta": "Pointed tip (c_t = 0), unswept trailing edge.\nThe sweep follows from c_r and b.",
            "clipped": "Cut tip, unswept trailing edge.\nThe sweep follows from c_r, c_t and b.",
            "trapezoid": "Cut tip; the leading-edge sweep is\nentered, the trailing edge may be swept."}[shape])

    def _changed(self, key, value):
        self.project.geometry[key] = value
        self._touch()

    def _touch(self):
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._redraw()

    def _redraw(self):
        try:
            f = self.project.fin()
        except fin.FinError as e:
            draw_error(self.canvas, str(e))
            self.profile.delete("all")
            for v in self.stat_vars.values():
                v.set("—")
            self.err.configure(text=str(e))
            return
        self.err.configure(text="")
        draw_fin_planform(self.canvas, f)
        self.profile_title.configure(text=f"AIRFOIL — {f.airfoil}   (root: max thickness {f.max_depth() * 1000:.1f} mm)")
        draw_fin_profile(self.profile, f, 0.0, "root section, true scale")
        self.stat_vars["area"].set(f"{f.area() * 1e4:.1f} cm²")
        self.stat_vars["ar"].set(f"{f.aspect_ratio():.2f}")
        self.stat_vars["taper"].set(f"{f.tip / f.root:.2f}")
        self.stat_vars["te"].set(f"{math.degrees(f.te_sweep()):.1f}°")
        self.stat_vars["mac"].set(f"{f.mac() * 1000:.0f} mm")


class FinLayupPanel(Panel):
    """Number of woven plies per face; foam core thickness over the fin and sections."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "Fin Layup", scroll=True)
        g = self.project.geometry
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="new")
        self.body.columnconfigure(1, weight=1)
        box = ttk.LabelFrame(left, text="SKIN", padding=10)
        box.pack(fill="x", pady=(0, 10))
        lo, hi = fin.N_WOVEN
        self.var = tk.StringVar(value=g.get("n_woven", "3"))
        field_row(box, 0, "Woven plies per face", self.var, f"({lo}–{hi})", spin=(lo, hi, 1), width=6)
        self.var.trace_add("write", lambda *_: self._changed())
        ttk.Label(box, text="Each woven ply is laid at ±45°.", style="Muted.TLabel").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        box = ttk.LabelFrame(left, text="CORE", padding=10)
        box.pack(fill="x", pady=(0, 10))
        ttk.Label(box, text="PVC foam machined to the airfoil.\nIts thickness = airfoil thickness − 2 skins;\n"
                            "near the sharp edges, where the airfoil\nis thinner than two skins, the fin is\n"
                            "woven plies only.", justify="left").pack(anchor="w")
        ttk.Label(left, text=f"Materials (fixed): woven carbon/epoxy\n{fin.WOVEN_T * 1000:g} mm per ply, "
                             f"{fin.WOVEN_RHO:.0f} kg/m³;\nPVC foam {fin.FOAM_RHO:.0f} kg/m³.",
                  style="Muted.TLabel", justify="left").pack(anchor="w")
        self.stat_vars = stats_row(left, [("skin", "Skin per face"), ("core", "Max core (root)")])
        self.stat2 = stats_row(left, [("mass", "Mass of one fin"), ("woven", "Woven-only area")])

        box = ttk.LabelFrame(right, text="FOAM CORE THICKNESS OVER THE FIN", padding=8)
        box.pack(fill="x")
        self.map = tk.Canvas(box, height=260, background=theme.PANEL_BG, highlightthickness=0)
        self.map.pack(fill="x")
        box = ttk.LabelFrame(right, text="SECTIONS (TRUE SCALE)", padding=8)
        box.pack(fill="x", pady=(10, 0))
        self.root_sec = tk.Canvas(box, height=80, background=theme.PANEL_BG, highlightthickness=0)
        self.root_sec.pack(fill="x")
        self.mid_sec = tk.Canvas(box, height=70, background=theme.PANEL_BG, highlightthickness=0)
        self.mid_sec.pack(fill="x")
        legend = ttk.Frame(box)
        legend.pack(anchor="w", pady=(4, 0))
        for text, col in (("woven skin ±45°", WOVEN), ("PVC foam core", FOAM)):
            tk.Label(legend, text="■", foreground=col, background=ttk.Style().lookup("TLabelframe", "background")
                     or theme.CARD).pack(side="left")
            ttk.Label(legend, text=text).pack(side="left", padx=(2, 14))
        self.err = ttk.Label(right, text="", style="Error.TLabel", wraplength=600)
        self.err.pack(anchor="w", pady=(6, 0))
        self._job = None
        self.after_shown(self._redraw)
        for c in (self.map, self.root_sec, self.mid_sec):
            c.bind("<Configure>", lambda e: self._later())

    def _changed(self):
        self.project.geometry["n_woven"] = self.var.get()
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._later()

    def _later(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(120, self._redraw)

    def _redraw(self):
        self._job = None
        try:
            f = self.project.fin()
        except fin.FinError as e:
            draw_error(self.map, str(e))
            for c in (self.root_sec, self.mid_sec):
                c.delete("all")
            for v in list(self.stat_vars.values()) + list(self.stat2.values()):
                v.set("—")
            self.err.configure(text=str(e))
            return
        self.err.configure(text="")
        draw_core_map(self.map, f)
        draw_fin_profile(self.root_sec, f, 0.0, "root  y = 0")
        draw_fin_profile(self.mid_sec, f, f.span / 2, f"mid-span  y = {f.span / 2 * 1000:.0f} mm")
        self.stat_vars["skin"].set(f"{f.skin() * 1000:.2f} mm")
        self.stat_vars["core"].set(f"{max(0.0, f.max_depth() - 2 * f.skin()) * 1000:.1f} mm")
        self.stat2["mass"].set(f"{f.mass() * 1000:.0f} g")
        n, woven = 40, 0
        for j in range(n):
            y = f.span * (j + 0.5) / n
            for i in range(n):
                if f.core(f.x_le(y) + (i + 0.5) / n * f.chord(y), y) <= 0:
                    woven += f.chord(y)
        total = sum(f.chord(f.span * (j + 0.5) / n) for j in range(n)) * n
        self.stat2["woven"].set(f"{woven / total * 100:.0f} %")

    def default_explanation(self):
        return [("h", "Layup of a missile fin"),
                ("p", "Small fins of missiles and rockets are often a foam core with a composite skin: the "
                      "core is machined to the airfoil, the woven carbon plies are laid on both faces and cured "
                      "together. The ±45° woven plies give the fin its torsional and shear stiffness, which "
                      "controls flutter and the deflection under the hinge moment."),
                ("p", "The core thickness follows the airfoil: largest at the root over the flat middle part of a "
                      "hexagon, zero near the sharp leading and trailing edges, where the fin is woven plies "
                      "only (grey on the map)."),
                ("p", "More woven plies: stiffer and stronger skins, a thinner core, a heavier fin. The two skins "
                      "may fill at most 80 % of the root thickness."),
                ("p", "The fin will be analysed as a plate (Mindlin theory, shear of the foam core included) in "
                      "a later version: frequencies, deflection and the safety factor of the plies.")]


# ---------------------------------------------------------------- plate model
STIFF_COLORS = ["#EFF6FF", "#DBEAFE", "#BFDBFE", "#93C5FD", "#60A5FA", "#3B82F6", "#2563EB", "#1D4ED8"]


def draw_mesh(c, f, m):
    """Planform with the finite element mesh, elements coloured by their bending stiffness D11 (log scale);
    the clamped root along the body."""
    c.delete("all")
    X, Y, k, W, H = fin_frame(c, f, (40, 30, 44, 40))
    draw_body(c, Y(0), W)
    d = [p["D"][0][0] for p in m["props"]]
    lo, hi = math.log10(max(min(d), 1e-6)), math.log10(max(d))
    span = max(hi - lo, 1e-9)
    n = len(STIFF_COLORS)
    for e, dv in zip(m["elements"], d):
        col = STIFF_COLORS[min(n - 1, int((math.log10(max(dv, 1e-6)) - lo) / span * n))]
        pts = [v for kk in e for v in (X(m["nodes"][kk][0]), Y(m["nodes"][kk][1]))]
        c.create_polygon(*pts, fill=col, outline="#64748B", width=1)
    for (x, y), fx in zip(m["nodes"], m["fixed"]):
        if fx:
            c.create_polygon(X(x), Y(y), X(x) - 4, Y(y) + 7, X(x) + 4, Y(y) + 7, fill="#DC2626", outline="")
    c.create_polygon(*[v for x, y in f.corners() for v in (X(x), Y(y))], fill="", outline=FIN_LINE, width=2)
    x = 14
    c.create_text(x, 14, text="bending stiffness D11 (N·m):", anchor="w", fill=theme.TEXT, font=(theme.FAMILY, 9))
    x += 170
    for i, col in enumerate(STIFF_COLORS):
        c.create_rectangle(x, 7, x + 22, 21, fill=col, outline="#CBD5E1")
        if i in (0, n // 2, n - 1):
            v = 10 ** (lo + span * (i + 0.5) / n)
            c.create_text(x + 11, 30, text=f"{v:.3g}", fill=theme.MUTED, font=(theme.FAMILY, 7))
        x += 24
    c.create_polygon(x + 16, 14, x + 12, 21, x + 20, 21, fill="#DC2626", outline="")
    c.create_text(x + 26, 14, text="clamped node", anchor="w", fill=theme.MUTED, font=(theme.FAMILY, 8))


class PlateModelPanel(Panel):
    """Finite element model of the fin: mesh density, the mesh drawn over the fin and the stiffness of the
    layup; a quick check of the first natural frequencies."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "Plate Model", scroll=True)
        from ... import plate
        self.plate = plate
        g = self.project.geometry
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="new")
        self.body.columnconfigure(1, weight=1)
        box = ttk.LabelFrame(left, text="MESH", padding=10)
        box.pack(fill="x", pady=(0, 10))
        level = g.get("mesh", "medium")
        self.seg = Segmented(box, [(k, v[0]) for k, v in plate.MESHES.items()], level, self._mesh)
        self.seg.pack(anchor="w")
        self.mesh_note = ttk.Label(box, text="", style="Muted.TLabel")
        self.mesh_note.pack(anchor="w", pady=(6, 0))
        box = ttk.LabelFrame(left, text="ELEMENT", padding=10)
        box.pack(fill="x", pady=(0, 10))
        ttk.Label(box, justify="left", text="Mindlin plate, 4 nodes (MITC4).\n"
                                            "Per node: deflection w and two rotations.\n"
                                            "Shear of the foam core included.\n"
                                            "Root nodes clamped (fin fixed to the body).").pack(anchor="w")
        self.st1 = stats_row(left, [("nodes", "Nodes"), ("els", "Elements")])
        self.st2 = stats_row(left, [("dof", "Unknowns"), ("mass", "Mesh mass")])
        self.st3 = stats_row(left, [("d11", "D11 at root"), ("s", "Shear stiff. root")])

        box = ttk.LabelFrame(right, text="FINITE ELEMENT MESH", padding=8)
        box.pack(fill="x")
        self.canvas = tk.Canvas(box, height=330, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="x")
        box = ttk.LabelFrame(right, text="QUICK CHECK", padding=10)
        box.pack(fill="x", pady=(10, 0))
        ttk.Button(box, text="Check frequencies", command=self._check).pack(side="left", anchor="n")
        self.freq = ttk.Label(box, text="", style="Muted.TLabel", justify="left")
        self.freq.pack(side="left", padx=(14, 0))
        self.err = ttk.Label(right, text="", style="Error.TLabel", wraplength=600)
        self.err.pack(anchor="w", pady=(6, 0))
        self._job, self.mesh = None, None
        self.after_shown(self._redraw)
        self.canvas.bind("<Configure>", lambda e: self._later())

    def _mesh(self, key):
        self.project.geometry["mesh"] = key
        self.app.mark_dirty()
        self.app.refresh_marks()
        self.seg.set(key)
        self._redraw()

    def _later(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(120, self._redraw)

    def _redraw(self):
        self._job = None
        level = self.project.geometry.get("mesh", "medium")
        _, nu, nv = self.plate.MESHES[level]
        self.mesh_note.configure(text=f"{nu} elements along the chord × {nv} along the span")
        self.freq.configure(text="First natural frequencies of the clamped fin (no load),\n"
                                 "computed with the mesh above.")
        try:
            f = self.project.fin()
        except fin.FinError as e:
            draw_error(self.canvas, str(e))
            for v in list(self.st1.values()) + list(self.st2.values()) + list(self.st3.values()):
                v.set("—")
            self.err.configure(text=str(e))
            self.mesh = None
            return
        self.err.configure(text="")
        self.f, self.mesh = f, self.plate.mesh(f, level)
        m = self.mesh
        draw_mesh(self.canvas, f, m)
        free = sum(1 for fx in m["fixed"] if not fx)
        self.st1["nodes"].set(f"{len(m['nodes'])}")
        self.st1["els"].set(f"{len(m['elements'])}")
        self.st2["dof"].set(f"{3 * free}")
        self.st2["mass"].set(f"{self.plate.mesh_mass(m) * 1000:.0f} g")
        root = self.plate.local_section(f.max_depth(0.0), f.n_woven)
        self.st3["d11"].set(f"{root['D'][0][0]:.0f} N·m")
        self.st3["s"].set(f"{root['S'][0][0] / 1000:.0f} kN/m")

    def _check(self):
        if self.mesh is None:
            return
        from ... import solvers
        try:
            m = self.mesh
            r = self.plate.run_plate(m["nodes"], m["fixed"], m["elements"], m["props"], "modal", 4)
        except (solvers.SolverError, OSError) as e:
            self.freq.configure(text=f"Solver error: {e}")
            return
        fs = [math.sqrt(max(v, 0.0)) / (2 * math.pi) for v in r["lam"]]
        self.freq.configure(text="    ".join(f"f{i + 1} = {v:.0f} Hz" for i, v in enumerate(fs)) +
                                 "\nThe full modal analysis (mode shapes) comes with the Solution.")

    def default_explanation(self):
        return [("h", "Plate model of the fin"),
                ("p", "A missile fin is short and wide (aspect ratio about 1–3), its chord shrinks quickly along "
                      "the span and it is fixed along the whole root chord. A beam model (one line of sections) "
                      "no longer describes it: the fin bends and twists as a plate, the chordwise bending matters "
                      "and the deflection varies across the chord."),
                ("p", "The fin is divided into quadrilateral elements (triangles at a pointed tip). Every node "
                      "has three unknowns: the deflection w and the rotations of the normal. Mindlin theory lets "
                      "the normal rotate on its own, so the shear deformation of the soft foam core is included; "
                      "the MITC4 element avoids the 'shear locking' of simple Mindlin elements where the fin is "
                      "thin."),
                ("p", "Each element takes the layup at its position: the woven skins (±45° plies) and the foam "
                      "core between them, so the bending stiffness D varies with the cube of the local thickness "
                      "- largest at the root, small near the sharp edges (colours of the mesh)."),
                ("p", "A finer mesh gives more accurate results and takes longer. Medium is accurate to about "
                      "1–3 % for the first frequencies; use Fine to check convergence."),
                ("h", "Check of the solver"),
                ("p", "For a square cantilever plate the element gives λ = ωa²√(ρh/D) = 3.47, 8.50, 21.3, 27.2, "
                      "31.0 for the first five modes (Leissa: 3.47, 8.51, 21.3, 27.2, 31.0), and a long strip "
                      "gives the frequency and tip deflection of a cantilever beam.")]
