"""WingStruct, missile fin: Solution pages of the plate model - loads, modal analysis, mode shapes, static
analysis, total deformation and the Tsai-Hill safety factor of the plies."""
import math
import tkinter as tk
from tkinter import ttk

from ... import fin, plate
from .. import theme
from ..plots import Fin3D, PlotArea, Triad
from ..widgets import AutoScrollbar, Banner
from .base import Panel
from .fin import draw_body, fin_frame, FIN_LINE
from .geometry import draw_error
from .solution import DeformationPanel, ModeShapesPanel, SolvePanel
from .uav import TickBox, field_row, stats_row

ERRORS = (fin.FinError, plate.PlateError)
SF_BANDS = [(1.0, "#DC2626", "< 1"), (1.25, "#F97316", "1 – 1.25"), (1.5, "#FACC15", "1.25 – 1.5"),
            (2.0, "#A3E635", "1.5 – 2"), (3.0, "#22C55E", "2 – 3"), (math.inf, "#3B82F6", "> 3")]


def sf_color(sf):
    for limit, col, _ in SF_BANDS:
        if sf < limit:
            return col
    return SF_BANDS[-1][1]


def fin_results(project, kind):
    res = getattr(project, kind)
    return res["fin"] if res and "fin" in res else None


# ---------------------------------------------------------------- Solution
class FinSolutionPanel(SolvePanel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution")
        self.add_action("▶ Solve all", self.solve_all, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, sticky="ew", pady=(0, 8))
        box = ttk.Frame(self.body)
        box.grid(row=1, column=0, sticky="nw")
        self.labels = {}
        for r, (key, text, node) in enumerate((("modal", "Modal analysis", "modal"),
                                                ("static", "Static analysis", "static"))):
            ttk.Label(box, text=text, style="Value.TLabel").grid(row=r, column=0, sticky="w", pady=4)
            lab = ttk.Label(box, text="")
            lab.grid(row=r, column=1, sticky="w", padx=16)
            ttk.Button(box, text="Open", style="Small.TButton", command=lambda n=node: app.select(n)).grid(
                row=r, column=2)
            self.labels[key] = lab
        self.summary = ttk.Label(self.body, text="", justify="left")
        self.summary.grid(row=2, column=0, sticky="w", pady=(14, 0))
        self._refresh()

    def _refresh(self):
        p = self.project
        for key, status in (("modal", p.modal_status()), ("static", p.static_status())):
            self.labels[key].configure(text={"ok": "✓ up to date", "inputs changed": "⚡ inputs changed",
                                             "not calculated": "⚡ not solved"}[status],
                                       style="Ok.TLabel" if status == "ok" else "TLabel")
        self.mark_up_to_date(p.modal_status() == "ok" and p.static_status() == "ok")
        lines = []
        mo, st = fin_results(p, "modal"), fin_results(p, "static")
        if mo:
            lines.append(f"First natural frequency: {mo['modes'][0]['f']:.1f} Hz ({mo['modes'][0]['kind']})")
        if st:
            sf, _, where = st["min"]
            lines.append(f"Largest deflection: {st['w_max'] * 1000:.2f} mm")
            lines.append(f"Smallest safety factor: {sf:.2f} ({where})")
        self.summary.configure(text="\n".join(lines))

    def solve_all(self):
        if self._solve(lambda: (self.project.run_modal(), self.project.run_static()), "Solve"):
            self.banner.hide()
            self.app.set_status("Modal and static analysis of the fin done.")
        self._refresh()

    def default_explanation(self):
        return [("h", "Solution of the plate model"),
                ("p", "Modal analysis: natural frequencies and mode shapes of the fin clamped along its root. "
                      "Static analysis: deflection of the fin under the design load (normal force × safety "
                      "factor at the centre of pressure) and the safety factor of every ply and of the foam core."),
                ("p", "Both use the mesh chosen in Plate Model.")]


# ---------------------------------------------------------------- Loads
def draw_pressure(c, f, m, p, loads):
    """Planform coloured by the pressure of the elements, with the centre of pressure."""
    c.delete("all")
    X, Y, k, W, H = fin_frame(c, f, (40, 30, 44, 40))
    draw_body(c, Y(0), W)
    lo, hi = min(p), max(p)
    cols = ["#EFF6FF", "#DBEAFE", "#BFDBFE", "#93C5FD", "#60A5FA", "#3B82F6", "#2563EB", "#1D4ED8"]
    n = len(cols)
    span = max(hi - lo, 1e-9)
    for e, v in zip(m["elements"], p):
        col = cols[min(n - 1, int((v - lo) / span * n))] if hi - lo > 1e-6 * abs(hi) else cols[n // 2]
        pts = [q for kk in e for q in (X(m["nodes"][kk][0]), Y(m["nodes"][kk][1]))]
        c.create_polygon(*pts, fill=col, outline=col)
    c.create_polygon(*[q for x, y in f.corners() for q in (X(x), Y(y))], fill="", outline=FIN_LINE, width=2)
    cx, cy = X(loads.x_cp), Y(loads.y_cp)
    c.create_oval(cx - 9, cy - 9, cx + 9, cy + 9, outline="#DC2626", width=2)
    c.create_line(cx - 13, cy, cx + 13, cy, fill="#DC2626", width=2)
    c.create_line(cx, cy - 13, cx, cy + 13, fill="#DC2626", width=2)
    c.create_text(cx + 14, cy - 12, text=f"CP ({loads.x_cp * 1000:.0f}, {loads.y_cp * 1000:.0f}) mm",
                  anchor="w", fill="#B91C1C", font=(theme.FAMILY, 9, "bold"))
    x = 14
    c.create_text(x, 14, text="design pressure (kPa):", anchor="w", fill=theme.TEXT, font=(theme.FAMILY, 9))
    x += 140
    for i, col in enumerate(cols):
        c.create_rectangle(x, 7, x + 22, 21, fill=col, outline="#CBD5E1")
        if i in (0, n - 1):
            v = lo if i == 0 else hi
            c.create_text(x + 11, 30, text=f"{v / 1000:.1f}", fill=theme.MUTED, font=(theme.FAMILY, 7))
        x += 24


class FinLoadsPanel(Panel):
    """Normal force, centre of pressure and safety factor of the fin; the linear pressure that results."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "Loads", scroll=True)
        d = self.project.loads
        for key, _, _, value in plate.LOAD_FIELDS:
            d.setdefault(key, value)
        d.setdefault("centroid", "1")
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="new")
        self.body.columnconfigure(1, weight=1)
        box = ttk.LabelFrame(left, text="AERODYNAMIC LOAD", padding=10)
        box.pack(fill="x", pady=(0, 10))
        self.vars = {}
        fields = dict((k, (lab, unit)) for k, lab, unit, _ in plate.LOAD_FIELDS)
        r = 0
        for key in ("N", "sf"):
            lab, unit = fields[key]
            self.vars[key] = tk.StringVar(value=d[key])
            field_row(box, r, lab, self.vars[key], unit, width=9)
            r += 1
        box = ttk.LabelFrame(left, text="CENTRE OF PRESSURE", padding=10)
        box.pack(fill="x", pady=(0, 10))
        self.tick = TickBox(box, "At the area centroid", d.get("centroid", "1") == "1", self._tick)
        self.tick.frame.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        self.entries = []
        for i, key in enumerate(("x_cp", "y_cp")):
            lab, unit = fields[key]
            self.vars[key] = tk.StringVar(value=d[key])
            self.entries.append(field_row(box, i + 1, lab, self.vars[key], unit, width=9))
        ttk.Label(box, text="x from the root leading edge, y from the root.", style="Muted.TLabel").grid(
            row=3, column=0, columnspan=3, sticky="w", pady=(4, 0))
        for key, var in self.vars.items():
            var.trace_add("write", lambda *_, k=key: self._changed(k))
        self.st1 = stats_row(left, [("F", "Design force N·SF"), ("M", "Root bending moment")])
        self.st2 = stats_row(left, [("pmin", "Pressure min"), ("pmax", "Pressure max")])
        box = ttk.LabelFrame(right, text="DESIGN PRESSURE OVER THE FIN", padding=8)
        box.pack(fill="x")
        self.canvas = tk.Canvas(box, height=330, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="x")
        self.err = ttk.Label(right, text="", style="Error.TLabel", wraplength=600)
        self.err.pack(anchor="w", pady=(6, 0))
        self._job = None
        self._states()
        self.after_shown(self._redraw)
        self.canvas.bind("<Configure>", lambda e: self._later())

    def _states(self):
        on = self.project.loads.get("centroid", "1") == "1"
        for e in self.entries:
            if e is not None:
                e.configure(state="disabled" if on else "normal")
        if on:
            try:
                x, y = plate.centroid(self.project.fin())
            except fin.FinError:
                return
            self._quiet = True               # shows the centroid; the inputs x_cp, y_cp are kept
            for key, v in (("x_cp", x), ("y_cp", y)):
                self.vars[key].set(f"{v * 1000:.1f}")
            self._quiet = False

    def _tick(self, on):
        self.project.loads["centroid"] = "1" if on else "0"
        if not on:                          # start from the centroid shown
            for key in ("x_cp", "y_cp"):
                self.project.loads[key] = self.vars[key].get()
        self._states()
        self._touch()

    def _changed(self, key):
        if getattr(self, "_quiet", False) or self.project.loads.get(key) == self.vars[key].get():
            return
        self.project.loads[key] = self.vars[key].get()
        self._touch()

    def _touch(self):
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._later()

    def _later(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(150, self._redraw)

    def _redraw(self):
        self._job = None
        for v in list(self.st1.values()) + list(self.st2.values()):
            v.set("—")
        try:
            f = self.project.fin()
            loads = plate.evaluate_loads(self.project.loads, f)
        except ERRORS as e:
            draw_error(self.canvas, str(e))
            self.err.configure(text=str(e))
            return
        self.err.configure(text="")
        m = plate.mesh(f, self.project.fin_level())
        p = plate.pressure_field(m, loads)
        draw_pressure(self.canvas, f, m, p, loads)
        self.st1["F"].set(f"{loads.design:.0f} N")
        self.st1["M"].set(f"{loads.design * loads.y_cp:.1f} N·m")
        self.st2["pmin"].set(f"{min(p) / 1000:.1f} kPa")
        self.st2["pmax"].set(f"{max(p) / 1000:.1f} kPa")

    def default_explanation(self):
        return [("h", "Loads on a missile fin"),
                ("p", "The air pressure on the fin adds up to a normal force N acting at the centre of pressure "
                      "(CP). In supersonic flight the lift is spread almost evenly over the fin, so the CP lies "
                      "near the area centroid; in subsonic flight it moves forward, towards the leading edge."),
                ("p", "The program spreads the design force N × SF as a pressure that varies linearly over the "
                      "fin, chosen so that its resultant acts exactly at the CP (colours on the drawing)."),
                ("p", "Root bending moment = N × SF × y_cp: the fin is clamped along its root chord, which "
                      "carries this moment and the force into the missile body."),
                ("p", "Typical values: N = q · S · C_N, with the dynamic pressure q = ½ρV², the fin area S and "
                      "the normal force coefficient C_N ≈ 4α/√(M² − 1) in supersonic flow (α in radians).")]


# ---------------------------------------------------------------- Modal
class FinModalPanel(SolvePanel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution › Modal Analysis")
        self.add_action("▶ Solve", self.solve, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, sticky="ew", pady=(0, 8))
        cols = [("mode", "Mode", 60), ("f", "Frequency (Hz)", 130), ("kind", "Type", 160)]
        frame = ttk.Frame(self.body)
        frame.grid(row=1, column=0, sticky="nsew")
        self.body.rowconfigure(1, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.table = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings", style="Table.Treeview",
                                  height=8)
        for key, text, width in cols:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="w" if key == "kind" else "e", stretch=key == "kind")
        sb = AutoScrollbar(frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=sb.set)
        self.table.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.table.bind("<Double-1>", self._open_mode)
        self.note = ttk.Label(self.body, text="", style="Muted.TLabel")
        self.note.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self._show()

    def solve(self):
        if self._solve(self.project.run_modal, "Modal analysis"):
            self.app.set_status("Modal analysis of the fin done.")
        self._show()

    def _show(self):
        self.status_banner(self.project.modal_status(), "Modal analysis")
        self.table.delete(*self.table.get_children())
        res = fin_results(self.project, "modal")
        if not res:
            self.note.configure(text="")
            return
        for i, m in enumerate(res["modes"]):
            self.table.insert("", "end", iid=str(i), values=(i + 1, f"{m['f']:.1f}", m["kind"]))
        mesh = res["mesh"]
        self.note.configure(text=f"Mesh: {plate.MESHES[mesh['level']][0]} ({len(mesh['elements'])} elements), "
                                 f"mass {plate.mesh_mass(mesh) * 1000:.0f} g   ·   double-click a mode to see its "
                                 "shape" + ("" if res["missing"] == 0 else
                                            f"   ·   WARNING: {res['missing']} mode(s) may be missing"))

    def _open_mode(self, _event):
        sel = self.table.selection()
        if sel:
            self.app.selected_mode = int(sel[0])
            self.app.select("modes")

    def default_explanation(self):
        return [("h", "Natural frequencies of the fin"),
                ("p", "A clamped plate vibrates in a sequence of mode shapes, each at its own natural frequency. "
                      "The first is a bending mode (the tip moves up and down), then comes the first torsion "
                      "mode (leading and trailing edges move in opposite directions) and modes with node lines "
                      "across the fin."),
                ("p", "The frequencies must stay clear of the excitations: the rocket motor, the actuator of the "
                      "control surface and its control loop. The gap between the first bending and the first "
                      "torsion frequency also matters for flutter: flutter is more likely when they are close."),
                ("p", "f = (1/2π)√(k/m): more woven plies raise the stiffness faster than the mass, so the "
                      "frequencies go up.")]


class FinModesPanel(ModeShapesPanel):
    SOLVE_HINT = "Solve the modal analysis first (Modal Analysis › ▶ Solve)."

    def _theories(self, res):
        return []

    def _mode_count(self):
        return len(self.res["fin"]["modes"])

    def _make_geom(self):
        res = self.res["fin"]
        return Fin3D(self.project.fin(), res["mesh"])

    def _mode_setup(self, k):
        m = self.res["fin"]["modes"][k]
        self.dofs = m["shape"]                       # normalised: largest deflection 1
        self.legend = (f"Mode {k + 1}", ["Type: Total Deformation", f"Frequency: {m['f']:.1f} Hz"], "scaled")
        self.scale = 0.15 * self.geom.f.span
        self.title.configure(text=f"{m['f']:.1f} Hz  ·  {m['kind']}")
        self._mode_text = [("h", f"Mode {k + 1}: {m['f']:.1f} Hz, {m['kind']}"),
                           ("p", "The fin is drawn at its true proportions with the real airfoil, clamped along "
                                 "its root (y = 0). The amplitude of a mode shape is arbitrary: it is scaled so "
                                 "that the largest deflection is 15 % of the semi-span. Colour = deflection.")]


# ---------------------------------------------------------------- Static
class FinStaticPanel(SolvePanel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution › Static Analysis")
        self.add_action("▶ Solve", self.solve, accent=True)
        # the summary and, on its right, the message strip; the plot takes all the height below
        self.summary = ttk.Label(self.body, text="", justify="left")
        self.summary.grid(row=0, column=0, sticky="nw")
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=1, sticky="ne", padx=(12, 0))
        self.plot = PlotArea(self.body, figsize=(9, 4))
        self.plot.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        self.body.rowconfigure(1, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.after_shown(self._show)

    def solve(self):
        if self._solve(self.project.run_static, "Static analysis"):
            self.app.set_status("Static analysis of the fin done.")
        self._show()

    def _show(self):
        self.status_banner(self.project.static_status(), "Static analysis")
        res = fin_results(self.project, "static")
        fig = self.plot.figure
        if not res:
            self.summary.configure(text="")
            if fig is not None:
                fig.clear()
                self.plot.draw()
            return
        f = self.project.fin()
        m = res["mesh"]
        sf, k, where = res["min"]
        (x, y), _ = plate.element_centre(m, m["elements"][k])
        total = sum(p * plate.element_centre(m, e)[1] for p, e in zip(res["pressure"], m["elements"]))
        self.summary.configure(text=(
            f"Design load:  {total:.0f} N    ·    root bending moment {res['root_moment']:.1f} N·m\n"
            f"Largest deflection:  {res['w_max'] * 1000:.2f} mm\n"
            f"Smallest safety factor:  {sf:.2f}  —  {where},  at x = {x * 1000:.0f} mm, y = {y * 1000:.0f} mm"))
        if fig is None:
            return
        fig.clear()
        ax = fig.add_subplot(111)
        # deflection along the leading edge, the mid chord and the trailing edge
        lines = {"leading edge": [], "mid chord": [], "trailing edge": []}
        rows = {}
        for (nx, ny), d in zip(m["nodes"], res["disp"]):
            rows.setdefault(round(ny, 12), []).append((nx, d[0]))
        for yy in sorted(rows):
            pts = sorted(rows[yy])
            for key, pt in (("leading edge", pts[0]), ("mid chord", pts[len(pts) // 2]), ("trailing edge", pts[-1])):
                lines[key].append((yy * 1000, pt[1] * 1000))
        for (key, pts), col, ls in zip(lines.items(), ("#2563EB", "#0F766E", "#DC2626"), ("-", "--", ":")):
            ax.plot([p[0] for p in pts], [p[1] for p in pts], ls, color=col, lw=1.8, label=key)
        ax.set_xlabel("span y (mm)")
        ax.set_ylabel("deflection w (mm)")
        ax.set_title("Deflection along the span", fontsize=10)
        ax.grid(True, color="#E5E7EB")
        ax.legend(fontsize=8, frameon=False)
        ax.set_xlim(0, f.span * 1000)
        self.plot.draw()

    def default_explanation(self):
        return [("h", "Static analysis of the fin"),
                ("p", "The plate model is loaded by the design pressure (Loads) and clamped along the root. It "
                      "gives the deflection w and the rotations of every node, then the curvatures and the "
                      "transverse shear strains of every element."),
                ("p", "When the leading and trailing edge curves differ, the fin also twists: the centre of "
                      "pressure is not on the elastic axis. A fin that twists under load changes its angle of "
                      "attack - the start of the divergence and flutter problems."),
                ("p", "Ply stresses: the strain at height z of the laminate is ε = z·κ (bending); each woven "
                      "ply is checked with the Tsai-Hill criterion in its fibre axes (±45°). The foam core "
                      "carries the transverse shear force: τ = Q / d, with d the distance between the skin "
                      "centres.")]


class FinDeformationPanel(DeformationPanel):
    """Total deformation of the fin (3D, real airfoil, true proportions)."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "total")

    def _show(self):
        import numpy as np
        self.status_banner(self.project.static_status(), "Static analysis")
        res = fin_results(self.project, "static")
        fig = self.plot.figure
        if not res or fig is None:
            return
        if self.geom is None:
            self.geom = Fin3D(self.project.fin(), res["mesh"])
        W = self.geom.deflection([d[0] for d in res["disp"]])
        V = np.abs(W)
        k = float(self.scale.get())
        self.summary.configure(text=f"Largest deflection: {V.max() * 1000:.3f} mm at the tip" +
                                    (f"   ·   shape drawn × {self.scale.get()}" if self.scale.get() != "1" else ""))
        Z = self.geom.Z0 + W * k
        self.ax = self.geom.draw(fig, self.geom.X0, Z, V, 0.0, float(V.max()),
                                 ("Total Deformation", ["Type: Total Deformation"], "m"), view=self.view)
        self.triad.place_configure(x=-int(max(6, (self.geom.legend_px - Triad.SIZE) / 2)))
        tk.Misc.lift(self.triad)
        self.plot.draw()

    def default_explanation(self):
        return FinStaticPanel.default_explanation(self)


# ---------------------------------------------------------------- Safety factor
class FinSafetyPanel(SolvePanel):
    """Safety factor of every element (smallest over its plies and the core) on the planform; click an element
    to see its plies."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution › Static Analysis › Safety Factor")
        self.add_action("▶ Solve", self.solve, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self.summary = ttk.Label(self.body, text="", style="Value.TLabel")
        self.summary.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 6))
        self.canvas = tk.Canvas(self.body, height=360, background=theme.PANEL_BG, highlightthickness=0,
                                cursor="hand2")
        self.canvas.grid(row=2, column=0, sticky="nsew")
        side = ttk.LabelFrame(self.body, text="PLIES AT THE SELECTED ELEMENT", padding=8)
        side.grid(row=2, column=1, sticky="nsew", padx=(14, 0))
        self.where = ttk.Label(side, text="Click an element of the fin.", style="Muted.TLabel", wraplength=330)
        self.where.pack(anchor="w", pady=(0, 6))
        cols = [("ply", "Ply", 190), ("f", "Tsai-Hill", 70), ("sf", "SF", 60)]
        self.table = ttk.Treeview(side, columns=[c[0] for c in cols], show="headings", style="Table.Treeview",
                                  height=12)
        for key, text, width in cols:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="w" if key == "ply" else "e")
        self.table.pack(fill="both", expand=True)
        self.body.rowconfigure(2, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.selected = None
        self.canvas.bind("<Configure>", lambda e: self._later())
        self.canvas.bind("<Button-1>", self._click)
        self._job = None
        self.after_shown(self._show)

    def solve(self):
        if self._solve(self.project.run_static, "Static analysis"):
            self.app.set_status("Static analysis of the fin done.")
        self.selected = None
        self._show()

    def _later(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(120, self._show)

    def _show(self):
        self._job = None
        self.status_banner(self.project.static_status(), "Static analysis")
        res = fin_results(self.project, "static")
        c = self.canvas
        c.delete("all")
        if not res:
            self.summary.configure(text="")
            return
        f = self.project.fin()
        m = res["mesh"]
        sf, k, where = res["min"]
        if self.selected is None:
            self.selected = k
        self.summary.configure(text=f"Smallest safety factor {sf:.2f}  —  {where}")
        X, Y, _, W, H = fin_frame(c, f, (40, 30, 50, 40))
        self._frame = (X, Y, f, m, res)
        draw_body(c, Y(0), W)
        for i, (e, s) in enumerate(zip(m["elements"], res["sf"])):
            pts = [q for kk in e for q in (X(m["nodes"][kk][0]), Y(m["nodes"][kk][1]))]
            c.create_polygon(*pts, fill=sf_color(s), outline="#FFFFFF", width=1)
        c.create_polygon(*[q for x, y in f.corners() for q in (X(x), Y(y))], fill="", outline=FIN_LINE, width=2)
        for idx, col, width in ((k, "#111827", 3), (self.selected, "#7C3AED", 2)):
            if idx is None:
                continue
            e = m["elements"][idx]
            pts = [q for kk in e for q in (X(m["nodes"][kk][0]), Y(m["nodes"][kk][1]))]
            c.create_polygon(*pts, fill="", outline=col, width=width)
        (x, y), _ = plate.element_centre(m, m["elements"][k])
        c.create_text(X(x) + 12, Y(y) - 14, text=f"min SF {sf:.2f}", anchor="w", fill="#111827",
                      font=(theme.FAMILY, 9, "bold"))
        x0 = 14
        c.create_text(x0, 14, text="safety factor:", anchor="w", fill=theme.TEXT, font=(theme.FAMILY, 9))
        x0 += 90
        for _, col, text in SF_BANDS:
            c.create_rectangle(x0, 7, x0 + 22, 21, fill=col, outline="#CBD5E1")
            c.create_text(x0 + 11, 31, text=text, fill=theme.MUTED, font=(theme.FAMILY, 7))
            x0 += 52
        self._detail()

    def _click(self, event):
        state = getattr(self, "_frame", None)
        if not state:
            return
        X, Y, f, m, res = state
        best, dist = None, math.inf
        for i, e in enumerate(m["elements"]):
            (x, y), _ = plate.element_centre(m, e)
            d = math.hypot(X(x) - event.x, Y(y) - event.y)
            if d < dist:
                best, dist = i, d
        if best is not None and dist < 60:
            self.selected = best
            self._show()

    def _detail(self):
        self.table.delete(*self.table.get_children())
        X, Y, f, m, res = self._frame
        k = self.selected
        (x, y), _ = plate.element_centre(m, m["elements"][k])
        items = plate.element_strength(f, m, k, res["strains"][k])
        self.where.configure(text=f"Element {k + 1}:  x = {x * 1000:.0f} mm, y = {y * 1000:.0f} mm, "
                                  f"thickness {f.depth(x, y) * 1000:.1f} mm.  SF = {res['sf'][k]:.2f}")
        for i, (label, idx, _) in enumerate(items):
            self.table.insert("", "end", iid=str(i), values=(label, f"{idx:.3f}",
                                                             f"{1 / idx:.2f}" if idx > 1e-9 else "∞"))

    def default_explanation(self):
        return [("h", "Safety factor of the fin"),
                ("p", "Every woven ply is two layers of fibres at +45° and −45°. In each layer the stresses are "
                      "turned into the fibre axes (σ1 along the fibres, σ2 across them, τ12 shear) and checked "
                      "with the Tsai-Hill criterion:"),
                ("f", "f = √( (σ1/X)² − σ1σ2/X² + (σ2/Y)² + (τ12/S)² )"),
                ("p", "X, Y: tensile or compressive strength along / across the fibres (by the sign of the "
                      "stress), S: shear strength. The foam core is checked for its shear stress τ = Q/d against "
                      "its shear strength. SF = 1 / f, computed under the design load (N × SF), so SF ≥ 1 "
                      "means the fin carries the design load."),
                ("p", "The colours show the smallest safety factor of every element over its plies and core; "
                      "click an element to see each ply. The smallest values are usually at the root, where the "
                      "bending moment and the shear force are largest.")]
