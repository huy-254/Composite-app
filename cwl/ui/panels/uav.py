"""WingStruct, small UAV wing: geometry, structure (layup with spin boxes, true-scale root section) and
flight loads. One layup for the whole wing; the section and beam analyses are those of the sample wing."""
import tkinter as tk
from tkinter import ttk

from ... import beam, solvers, wing
from .. import theme
from ..widgets import fmt
from .base import Panel
from .geometry import Segmented, draw_error, draw_planform, draw_profile
from .structure import SectionView

SKIN_FACE, UD_COLOR, FOAM = "#475569", "#93C5FD", "#FDBA74"
LIFT = "#2563EB"


def stats_row(parent, items):
    """Row of (label, StringVar) pairs; returns the dict of vars by key."""
    row = ttk.Frame(parent)
    row.pack(fill="x", pady=(8, 0))
    out = {}
    for key, label in items:
        f = ttk.Frame(row)
        f.pack(side="left", padx=(0, 26))
        ttk.Label(f, text=label, style="Muted.TLabel").pack(anchor="w")
        v = tk.StringVar(value="—")
        ttk.Label(f, textvariable=v, style="Value.TLabel").pack(anchor="w")
        out[key] = v
    return out


def field_row(grid, r, label, var, unit="", spin=None, width=7):
    """Label, entry (or spin box (lo, hi, step)) and unit on row r of a grid frame."""
    ttk.Label(grid, text=label).grid(row=r, column=0, sticky="w", pady=3, padx=(0, 10))
    if spin:
        lo, hi, step = spin
        e = ttk.Spinbox(grid, from_=lo, to=hi, increment=step, textvariable=var, width=width - 1,
                        justify="right", format="%.1f" if step < 1 else "%.0f")
    else:
        e = ttk.Entry(grid, textvariable=var, width=width, justify="right")
    e.grid(row=r, column=1, sticky="w", pady=3)
    ttk.Label(grid, text=unit, style="Muted.TLabel").grid(row=r, column=2, sticky="w", padx=(6, 0))
    return e


class TickBox(tk.Canvas):
    """Check box with a white tick on a green square (empty grey square when off)."""

    def __init__(self, parent, text, value, command):
        self.frame = ttk.Frame(parent)
        bg = ttk.Style().lookup("TLabelframe", "background") or theme.CARD
        super().__init__(self.frame, width=18, height=18, highlightthickness=0, background=bg, cursor="hand2")
        self.pack(side="left")
        lab = ttk.Label(self.frame, text=text, cursor="hand2")
        lab.pack(side="left", padx=(6, 0))
        self.value, self.command = bool(value), command
        for w in (self, lab):
            w.bind("<Button-1>", lambda e: self.toggle())
        self.draw()

    def draw(self):
        self.delete("all")
        if self.value:
            self.create_rectangle(1, 1, 17, 17, fill=theme.OK, outline=theme.OK)
            self.create_line(4, 9, 8, 13, 14, 5, fill="#FFFFFF", width=2.5, capstyle="round", joinstyle="round")
        else:
            self.create_rectangle(1, 1, 17, 17, fill="#FFFFFF", outline=theme.FIELD_BORDER, width=1.5)

    def toggle(self):
        self.value = not self.value
        self.draw()
        self.command(self.value)


# ---------------------------------------------------------------- geometry
class UavGeometryPanel(Panel):
    """Shape (rectangular / tapered), span and chords, spars and number of ribs (evenly spaced)."""
    SHOW_EXPLANATION = False

    def __init__(self, parent, app):
        super().__init__(parent, app, "Wing Geometry", scroll=True)
        g = self.project.geometry
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="new")
        self.body.columnconfigure(1, weight=1)
        info = {key: (label, unit) for key, label, unit, _ in wing.UAV_GEOMETRY_FIELDS}
        self.vars = {}

        box = ttk.LabelFrame(left, text="SHAPE", padding=10)
        box.pack(fill="x", pady=(0, 10))
        self.shape = Segmented(box, [("rectangular", "Rectangular"), ("tapered", "Tapered")],
                               g.get("shape", "tapered"), self._shape)
        self.shape.pack(anchor="w")
        self.entries = {}
        for title, keys in (("PLANFORM", ["span", "root", "tip"]), ("SPARS AND RIBS", ["fs", "rs", "nribs"])):
            box = ttk.LabelFrame(left, text=title, padding=10)
            box.pack(fill="x", pady=(0, 10))
            for r, key in enumerate(keys):
                var = tk.StringVar(value=g.get(key, ""))
                label, unit = info[key]
                spin = (2, 40, 1) if key == "nribs" else None
                self.entries[key] = field_row(box, r, label, var, unit, spin=spin)
                var.trace_add("write", lambda *_, k=key, v=var: self._changed(k, v.get()))
                self.vars[key] = var
        lo, hi = wing.UAV_SPAN_RANGE
        ttk.Label(left, text=f"Small UAV: span {lo:g}–{hi:g} m. The wing is clamped at the root;\n"
                             "the ribs are evenly spaced from the root to the tip.",
                  style="Muted.TLabel", justify="left").pack(anchor="w")

        box = ttk.LabelFrame(right, text="PLANFORM (TOP VIEW, HALF WING)", padding=8)
        box.pack(fill="x")
        self.canvas = tk.Canvas(box, height=190, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda e: self._redraw())
        self.stat_vars = stats_row(right, [("area", "Wing area S (full)"), ("ar", "Aspect ratio"),
                                           ("taper", "Taper ratio"), ("mac", "Mean chord")])
        head = ttk.Frame(right)
        head.pack(fill="x", pady=(14, 0))
        self.profile_title = ttk.Label(head, text="", style="Section.TLabel")
        self.profile_title.pack(side="left")
        ttk.Button(head, text="Change airfoil…", style="Link.TButton",
                   command=lambda: app.select("airfoil")).pack(side="right")
        box = ttk.Frame(right, style="Card.TFrame", padding=4)
        box.pack(fill="x")
        self.profile = tk.Canvas(box, height=150, background=theme.PANEL_BG, highlightthickness=0)
        self.profile.pack(fill="x")
        self.profile.bind("<Configure>", lambda e: self._redraw())
        self.err = ttk.Label(right, text="", style="Error.TLabel", wraplength=600)
        self.err.pack(anchor="w", pady=(6, 0))
        self._tip_state()

    def _shape(self, key):
        self.project.geometry["shape"] = key
        self._tip_state()
        self._touch()
        return True

    def _tip_state(self):
        rect = self.project.geometry.get("shape", "tapered") == "rectangular"
        self.entries["tip"].configure(state="disabled" if rect else "normal")

    def _changed(self, key, value):
        self.project.geometry[key] = value
        self._touch()

    def _touch(self):
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._redraw()

    def _redraw(self):
        try:
            w = self.project.wing()
        except wing.GeometryError as e:
            draw_error(self.canvas, str(e))
            for v in self.stat_vars.values():
                v.set("—")
            self.err.configure(text=str(e))
            return
        self.err.configure(text="")
        draw_planform(self.canvas, w)
        self.profile_title.configure(text=f"AIRFOIL — {w.airfoil}")
        draw_profile(self.profile, w.airfoil, w.fs, w.rs)
        S = w.area()
        self.stat_vars["area"].set(f"{S:.4g} m²")
        self.stat_vars["ar"].set(f"{w.aspect_ratio():.3g}")
        self.stat_vars["taper"].set(f"{w.tip / w.root:.3g}")
        self.stat_vars["mac"].set(f"{S / (2 * w.span) * 1000:.0f} mm")


# ---------------------------------------------------------------- structure
def draw_skin_stack(c, s, ply_t):
    """Through-thickness stack of the skin (outer surface on top), thicknesses to scale."""
    c.delete("all")
    W, H = max(c.winfo_width(), 260), max(c.winfo_height(), 120)
    layer = 2 * ply_t                               # one UD layer (two base plies) or one woven ply
    face = []
    for _ in range(s["skin_groups"]):
        face += [("woven ±45°", layer, SKIN_FACE), ("UD 0° × 4", 4 * layer, UD_COLOR)]
    layers = list(face)
    if s["skin_foam"]:
        layers.append(("PVC foam", s["skin_foam_t"] / 1000, FOAM))
    layers += list(reversed(face))
    total = sum(t for _, t, _ in layers)
    top, bottom = 22, 8
    k = (H - top - bottom) / total
    y = top
    x0, x1 = 20, min(W * 0.42, 220)
    mids = []
    for name, t, col in layers:
        h = t * k
        c.create_rectangle(x0, y, x1, y + h, fill=col, outline="#FFFFFF")
        mids.append((y + h / 2, name, t))
        y += h
    ys = [m[0] for m in mids]                       # labels at least 13 px apart, with short leaders
    for i in range(1, len(ys)):
        ys[i] = max(ys[i], ys[i - 1] + 13)
    shift = max(0.0, ys[-1] - (H - 6))
    ys = [v - shift for v in ys]
    for i in range(len(ys) - 2, -1, -1):
        ys[i] = min(ys[i], ys[i + 1] - 13)
    for (ym, name, t), yl in zip(mids, ys):
        c.create_line(x1 + 2, ym, x1 + 22, yl, fill="#CBD5E1")
        c.create_text(x1 + 26, yl, text=f"{name}   {t * 1000:.3g} mm", anchor="w", fill=theme.TEXT,
                      font=(theme.FAMILY, 8))
    c.create_text(x0, 4, text=f"outer surface   ·   skin {total * 1000:.2f} mm", anchor="nw", fill=theme.MUTED,
                  font=(theme.FAMILY, 8))


class UavStructurePanel(Panel):
    """Layup inputs (spin boxes with their limits) and the true-scale section at the root."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "Structure Details", scroll=True)
        g = self.project.geometry
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="nsew")
        self.body.columnconfigure(1, weight=1)
        fields = {key: (label, unit, lo, hi, step) for key, label, unit, _, lo, hi, step in wing.UAV_STRUCTURE_FIELDS}
        self.vars, self.entries = {}, {}

        def add(box, r, key, label):
            _, unit, lo, hi, step = fields[key]
            var = tk.StringVar(value=g.get(key, ""))
            self.entries[key] = field_row(box, r, label, var, f"{unit + '  ' if unit else ''}({lo:g}–{hi:g})",
                                          spin=(lo, hi, step), width=6)
            var.trace_add("write", lambda *_, k=key, v=var: self._changed(k, v.get()))
            self.vars[key] = var

        box = ttk.LabelFrame(left, text="SKIN", padding=10)
        box.pack(fill="x", pady=(0, 10))
        self.foam = TickBox(box, "Foam core (sandwich skin)", g.get("skin_foam", True), self._foam)
        self.foam.frame.pack(anchor="w", pady=(0, 6))
        grid = ttk.Frame(box)
        grid.pack(fill="x")
        add(grid, 0, "skin_foam_t", "Foam thickness")
        add(grid, 1, "skin_groups", "Groups per face (1 woven + 4 UD)")
        for i, name in ((1, "SPAR 1 (FRONT)"), (2, "SPAR 2 (REAR)")):
            box = ttk.LabelFrame(left, text=name, padding=10)
            box.pack(fill="x", pady=(0, 10))
            grid = ttk.Frame(box)
            grid.pack(fill="x")
            add(grid, 0, f"cap_{i}", "Cap: groups (1 woven + 4 UD)")
            add(grid, 1, f"web_{i}", "Web: woven plies per face (±45°)")
            ttk.Label(box, text=f"Web foam core {wing.UAV_WEB_CORE * 1000:g} mm (fixed)", style="Muted.TLabel").pack(
                anchor="w", pady=(4, 0))
        layer = wing.UAV_LAYER_T * 1000
        ttk.Label(left, text=f"Materials (fixed): carbon UD and woven layers {layer:.3g} mm each,\n"
                             "PVC foam 60 kg/m³. W = woven ply laid at ±45°.",
                  style="Muted.TLabel", justify="left").pack(anchor="w")

        box = ttk.LabelFrame(right, text="SKIN LAYUP (THROUGH THE THICKNESS)", padding=8)
        box.pack(fill="x")
        self.stack = tk.Canvas(box, height=150, background=theme.PANEL_BG, highlightthickness=0)
        self.stack.pack(fill="x")
        self.stack.bind("<Configure>", lambda e: self._draw_stack())
        box = ttk.LabelFrame(right, text="SECTION AT THE ROOT (TRUE SCALE)", padding=8)
        box.pack(fill="both", expand=True, pady=(10, 0))
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(0, 4))
        ttk.Label(bar, text="Zoom on:", style="Muted.TLabel").pack(side="left")
        for text, cmd in (("Whole section", lambda: self.section._fit()),
                          ("Spar 1", lambda: self._focus(1)), ("Spar 2", lambda: self._focus(2))):
            ttk.Button(bar, text=text, style="Link.TButton", command=cmd).pack(side="left", padx=(4, 0))
        self.section = SectionView(box, height=300, centres=False,
                                   caption=lambda r, w: f"root  ·  chord {r['c'] * 1000:.0f} mm  ·  true scale")
        self.section.pack(fill="both", expand=True)
        self.stat_vars = stats_row(right, [("skin", "Skin"), ("s1", "Spar 1 cap / web"), ("s2", "Spar 2 cap / web"),
                                           ("mass", "Wing mass (both halves)")])
        self.err = ttk.Label(right, text="", style="Error.TLabel", wraplength=560)
        self.err.pack(anchor="w", pady=(6, 0))
        self._job = None
        self._foam_state()
        self.after_shown(self._update)

    def _foam(self, value):
        self.project.geometry["skin_foam"] = value
        self._foam_state()
        self._changed(None, None)

    def _foam_state(self):
        self.entries["skin_foam_t"].configure(state="normal" if self.foam.value else "disabled")

    def _changed(self, key, value):
        if key:
            self.project.geometry[key] = value
        self.app.mark_dirty()
        self.app.refresh_marks()
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(250, self._update)

    def _focus(self, i):
        w = self.section.wing
        if w is not None:
            self.section.focus_on(w.fs if i == 1 else w.rs, 0.12)

    def _draw_stack(self):
        try:
            s = wing.uav_structure(self.project.geometry)
        except wing.GeometryError:
            self.stack.delete("all")
            return
        draw_skin_stack(self.stack, s, wing.UAV_PLY_T)

    def _update(self):
        self._job = None
        self._draw_stack()
        try:
            w = self.project.wing()
            r = wing.section_analysis(w, [0.0])[0]
        except (wing.GeometryError, solvers.SolverError) as e:
            self.err.configure(text=str(e))
            self.section.error(str(e))
            for v in self.stat_vars.values():
                v.set("—")
            return
        self.err.configure(text="")
        self.section.set(w, r)
        c = r["c"] * 1000
        self.stat_vars["skin"].set(f"{r['t_skin'] * c:.2f} mm")
        for i in (1, 2):
            self.stat_vars[f"s{i}"].set(f"{r[f't_cap_{i}_u'] * c:.2f} / {r[f't_spar_{i}'] * c:.2f} mm")
        try:
            rows = wing.section_analysis(w, [w.span * k / 20 for k in range(21)])
            m = sum((a["m"] + b["m"]) / 2 * (b["y"] - a["y"]) for a, b in zip(rows, rows[1:]))
            self.stat_vars["mass"].set(f"{2 * m:.2f} kg")
        except solvers.SolverError:
            self.stat_vars["mass"].set("—")

    def default_explanation(self):
        return [("h", "Structure of a small UAV wing"),
                ("p", "One layup for the whole wing. The skin is a laminate or, with the foam core ticked, a "
                      "sandwich: two faces with a PVC foam core between them. Each face is built from groups of "
                      "1 woven ply (laid at ±45°: carries shear and torsion) and 4 UD plies (0°, along the span: "
                      "carry bending)."),
                ("p", "Spar caps (groups of 1 woven + 4 UD) carry most of the bending moment as tension and "
                      "compression. The spar webs (woven ±45° faces on a foam core) carry the shear force; the "
                      "woven plies wrap onto the skin as side caps."),
                ("p", "The limits keep the layup inside the airfoil: at the tip (thinnest section) the skin and "
                      "the two caps of a spar may fill at most 80 % of the section depth at that spar."),
                ("p", "The section is drawn to true scale. Zoom on a spar to see the woven faces and the foam "
                      "core of the web separately.")]


# ---------------------------------------------------------------- loads
class UavLoadsPanel(Panel):
    """Loads of a small UAV wing: flight case (take-off mass, load factor, safety factor, lift distribution)
    or one point force (distance from the root or at the tip, magnitude)."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "Loads", scroll=True)
        d = self.project.loads
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="new")
        self.body.columnconfigure(1, weight=1)
        box = ttk.LabelFrame(left, text="LOAD CASE", padding=10)
        box.pack(fill="x", pady=(0, 10))
        Segmented(box, list(beam.CASES.items()), d.get("case", "flight"), self._case).pack(anchor="w")
        # flight case
        self.flight = ttk.Frame(left)
        box = ttk.LabelFrame(self.flight, text="FLIGHT CASE", padding=10)
        box.pack(fill="x", pady=(0, 10))
        for r, (key, label, unit, _) in enumerate(beam.FLIGHT_FIELDS):
            var = tk.StringVar(value=d.get(key, ""))
            field_row(box, r, label, var, unit)
            var.trace_add("write", lambda *_, k=key, v=var: self._set(k, v.get()))
        box = ttk.LabelFrame(self.flight, text="LIFT DISTRIBUTION", padding=10)
        box.pack(fill="x")
        Segmented(box, list(beam.DISTRIBUTIONS.items()), d.get("dist", "elliptic"),
                  lambda k: self._set("dist", k) or True).pack(anchor="w")
        ttk.Label(self.flight, text="The lift acts at the quarter chord.\nThe wing's own weight (× n × safety factor)\n"
                                    "relieves the bending.", style="Muted.TLabel", justify="left").pack(
            anchor="w", pady=(10, 0))
        # point load
        self.point = ttk.Frame(left)
        box = ttk.LabelFrame(self.point, text="POINT LOAD", padding=10)
        box.pack(fill="x")
        self.point_vars = {}
        hints = {"point_y": "", "point_F": "typical %d – %d N" % beam.POINT_TYPICAL}
        for r, (key, label, unit, _) in enumerate(beam.POINT_FIELDS):
            var = tk.StringVar(value=d.get(key, ""))
            e = field_row(box, r, label, var, unit)
            hint = ttk.Label(box, text=hints[key], style="Muted.TLabel")
            hint.grid(row=r, column=3, sticky="w", padx=(10, 0))
            var.trace_add("write", lambda *_, k=key, v=var: self._set(k, v.get()))
            self.point_vars[key] = (var, e, hint)
        self.tip = TickBox(box, "At the wing tip", d.get("point_tip", "1") == "1", self._tip)
        self.tip.frame.grid(row=len(beam.POINT_FIELDS), column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Label(self.point, text="The force acts at the quarter chord, as entered\n(design value: no safety "
                                   "factor is added).\nThe wing's own weight is left out.", style="Muted.TLabel",
                  justify="left").pack(anchor="w", pady=(10, 0))
        self.chart = ttk.LabelFrame(right, text="", padding=8)
        self.chart.pack(fill="x")
        self.canvas = tk.Canvas(self.chart, height=250, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda e: self._draw())
        self.stats_box = ttk.Frame(right)
        self.stats_box.pack(fill="x")
        self.err = ttk.Label(right, text="", style="Error.TLabel", wraplength=560)
        self.err.pack(anchor="w", pady=(6, 0))
        self._layout()

    def _case(self, key):
        self.project.loads["case"] = key
        self._layout()
        self.app.mark_dirty()
        self.app.refresh_marks()
        return True

    def _tip(self, on):
        self._set("point_tip", "1" if on else "0")
        self._layout_point()

    def _layout(self):
        point = self.project.loads.get("case", "flight") == "point"
        (self.point if point else self.flight).pack(fill="x", anchor="nw")
        (self.flight if point else self.point).pack_forget()
        for w in self.stats_box.winfo_children():
            w.destroy()
        if point:
            self.chart.configure(text="POINT LOAD ON THE HALF WING")
            self.stat_vars = stats_row(self.stats_box, [("F", "Force F"), ("y", "Applied at"),
                                                        ("M", "Root bending moment"), ("V", "Root shear force")])
        else:
            self.chart.configure(text="LIFT ALONG THE SPAN (HALF WING, DESIGN LOAD)")
            self.stat_vars = stats_row(self.stats_box, [("L", "Lift L = n·m·g"), ("half", "Half wing × SF"),
                                                        ("M", "Root bending moment × SF"), ("y", "Resultant at")])
        self._layout_point()

    def _layout_point(self):
        """The distance entry is off when the force is at the tip; its hint gives the allowed range."""
        var, e, hint = self.point_vars["point_y"]
        tip = self.tip.value
        e.configure(state="disabled" if tip else "normal")
        try:
            b = self.project.wing().span
            hint.configure(text=f"at the tip: {b:g} m" if tip else f"0 – {b:g} m")
        except wing.GeometryError:
            hint.configure(text="")
        self._draw()

    def _set(self, key, value):
        self.project.loads[key] = value
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._draw()

    def _draw(self):
        c = self.canvas
        c.delete("all")
        try:
            w = self.project.wing()
            loads = beam.evaluate_loads(self.project.loads, w.span, w)
            point = self.project.loads.get("case", "flight") == "point"
            if not point:
                mass, n, sf, dist = beam.flight_case(self.project.loads)
        except (wing.GeometryError, beam.BeamError) as e:
            draw_error(c, str(e))
            self.err.configure(text=str(e))
            for v in self.stat_vars.values():
                v.set("—")
            return
        self.err.configure(text="")
        W, H = max(c.winfo_width(), 300), max(c.winfo_height(), 150)
        b = w.span
        l, r_, base = 56, 30, H - 40
        X = lambda y: l + y * (W - l - r_) / b
        total = sum(loads.F)
        M = sum(F * y for F, y in zip(loads.F, loads.y))
        if point:
            y, F = loads.y[0], loads.F[0]
            c.create_line(X(0), base, X(b), base, fill=theme.TEXT, width=4)
            c.create_line(X(0), base - 6 - (H - 90), X(0), base + 6, fill="#7C3AED", width=2)
            for k in range(6):                     # hatching of the clamp
                yy = base - (H - 90) + k * (H - 84) / 6
                c.create_line(X(0) - 10, yy + 10, X(0), yy, fill="#7C3AED")
            c.create_line(X(y), 34, X(y), base - 4, fill=LIFT, width=4, arrow="last", arrowshape=(16, 18, 7))
            c.create_text(X(y) + (-8 if y > 0.6 * b else 8), 40, text=f"F = {fmt(F, 4)} N",
                          anchor="e" if y > 0.6 * b else "w", fill=LIFT, font=(theme.FAMILY, 11, "bold"))
            c.create_line(X(0), base + 24, X(y), base + 24, fill=theme.MUTED, arrow="both", arrowshape=(6, 7, 3))
            c.create_text((X(0) + X(y)) / 2, base + 16, text=f"{y:.3g} m", fill=theme.TEXT, font=(theme.FAMILY, 9))
            c.create_text(X(0) + 4, 20, text="root (clamp)", anchor="w", fill=theme.TEXT, font=(theme.FAMILY, 9))
            if y < 0.9 * b:
                c.create_text(X(b), base + 16, text=f"tip  {b:g} m", anchor="e", fill=theme.TEXT,
                              font=(theme.FAMILY, 9))
            self.stat_vars["F"].set(f"{F:.0f} N")
            self.stat_vars["y"].set("wing tip" if self.tip.value else f"y = {y:.3f} m")
            self.stat_vars["M"].set(f"{M:.0f} N·m")
            self.stat_vars["V"].set(f"{total:.0f} N")
            return
        dy = b / len(loads.y)
        q = [F / dy for F in loads.F]
        qmax = max(q) or 1.0
        Q = lambda v: base - v / qmax * (H - 90)
        pts = [X(0), Q(q[0])] + [v for y, qq in zip(loads.y, q) for v in (X(y), Q(qq))] + \
              ([X(b), Q(0)] if dist == "elliptic" else [X(b), Q(q[-1])])
        c.create_polygon(X(0), base, *pts, X(b), base, fill="#DBEAFE", outline="")
        c.create_line(*pts, fill=LIFT, width=2)
        for k in range(1, 12):
            y = b * k / 12
            i = min(int(y / dy), len(q) - 1)
            if q[i] > 0.08 * qmax:
                c.create_line(X(y), Q(q[i]), X(y), base - 2, fill=LIFT, arrow="last", arrowshape=(6, 7, 3))
        c.create_line(X(0), base, X(b), base, fill=theme.TEXT, width=2)
        c.create_line(X(0), base - 6 - (H - 90), X(0), base + 6, fill="#7C3AED", width=2)
        yc = M / total
        c.create_line(X(yc), 26, X(yc), base, fill="#111827", dash=(3, 2))
        c.create_text(X(yc) + 6, 30, text=f"resultant {fmt(total, 4)} N at y = {yc:.3f} m", anchor="w",
                      fill="#111827", font=(theme.FAMILY, 9, "bold"))
        c.create_text(l - 6, Q(qmax), text=f"{qmax:.0f} N/m", anchor="e", fill=theme.MUTED, font=(theme.FAMILY, 8))
        c.create_text(X(0), base + 16, text="root (clamp)", anchor="w", fill=theme.TEXT, font=(theme.FAMILY, 9))
        c.create_text(X(b), base + 16, text=f"tip  {b:g} m", anchor="e", fill=theme.TEXT, font=(theme.FAMILY, 9))
        L = n * mass * beam.G
        self.stat_vars["L"].set(f"{L:.0f} N")
        self.stat_vars["half"].set(f"{total:.0f} N")
        self.stat_vars["M"].set(f"{M:.0f} N·m")
        self.stat_vars["y"].set(f"y = {yc:.3f} m")

    def default_explanation(self):
        return [("h", "Loads on a small UAV wing"),
                ("p", "In a pull-up or a turn the lift carries the aircraft weight times the load factor: "
                      "L = n · m · g. Each half wing carries L/2. A typical small UAV is designed for n = 3.5 to 4."),
                ("p", "Elliptic distribution: q(y) = q0 · √(1 − (y/b)²) with q0 = 4·(L/2)/(π·b); the resultant acts "
                      "at y = 4b/(3π) ≈ 0.42 b. Uniform distribution: the resultant acts at b/2 (more severe)."),
                ("p", "The loads are multiplied by the safety factor (usually 1.5) before the static analysis; the "
                      "safety factor of the plies (Tsai-Hill) is then checked against 1."),
                ("p", "The lift acts at the quarter chord. It is shared between the spars so that their resultant is "
                      "at 25 % of the chord.")]
