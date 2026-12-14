"""Step 4 - Structure Details: layup table, section analysis along the span, section viewer."""
import math
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ... import solvers, wing
from ...explanations import section_explanation
from .. import theme
from ..plots import COLORS, PlotArea
from ..widgets import Banner, fmt, AutoScrollbar
from .base import Panel

SECTION_TABLE = [("y", "y (m)", 60), ("c", "c (m)", 60), ("EI", "EI (N·m²)", 95), ("GJ", "GJ (N·m²)", 95),
                 ("EA", "EA (N)", 95), ("m", "m (kg/m)", 75), ("Im", "Im (kg·m)", 85), ("x_E", "x_E (/c)", 70),
                 ("x_C", "x_C (/c)", 70), ("EI_z", "EI_z (N·m²)", 95), ("EI_xz", "EI_xz (N·m²)", 95),
                 ("x_N", "x_N (/c)", 70), ("z_E", "z_E (/c)", 70), ("z_C", "z_C (/c)", 70), ("kGA", "κGA (N)", 95)]


class StructurePanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Structure Details", scroll=True)
        ttk.Label(self.actions, text="Read-only · sample wing layup", style="Muted.TLabel").pack(side="left")
        try:
            w = self.project.wing()
        except wing.GeometryError:
            w = None
        names = w.zone_names() if w else wing.ZONE_NAMES
        zones = w.zones() if w else wing.SAMPLE_ZONES
        cols = ["comp"] + [f"z{i}" for i in range(len(names))]
        table = ttk.Treeview(self.body, columns=cols, show="headings", style="Table.Treeview",
                             height=len(wing.COMPONENTS) + 2)
        table.heading("comp", text="Component")
        table.column("comp", width=150, anchor="w")
        for i, name in enumerate(names):
            table.heading(f"z{i}", text=name)
            table.column(f"z{i}", width=230, anchor="w")
        base = wing.LAYOUTS[w.layout][2] if w else zones
        for comp in wing.COMPONENTS:
            cells = []
            for z, z0 in zip(zones, base):
                if comp == "skin_reinf" and not z["reinf"]:
                    cells.append("—")
                    continue
                text = wing.describe_stack(z[comp])
                if comp == "skin_reinf":
                    text += f"  ({z['d_reinf'][0] * 1000:g}/{z['d_reinf'][1] * 1000:g} mm strips)"
                if comp.startswith("side_cap"):
                    text += f"   ({z['d_side'][0 if comp.endswith('1') else 1] * 1000:g} mm wide)"
                if wing.describe_stack(z[comp]) != wing.describe_stack(z0[comp]):
                    text += f"   (sample: {wing.describe_stack(z0[comp])})"
                cells.append(text)
            table.insert("", "end", values=[wing.COMPONENT_LABELS[comp]] + cells)
        table.pack(fill="x")
        ttk.Label(self.body, text="W = woven ply, modelled as two UD plies at +45°/−45°   ·   UD = unidirectional "
                                  "ply at 0° (along the span)   ·   Fn = PVC foam core n mm thick   ·   spar cap "
                                  "width = spar web thickness", style="Muted.TLabel", wraplength=900).pack(
            anchor="w", pady=(6, 0))
        if any(z.get("fitted") for z in zones):
            ttk.Label(self.body, text=f"The airfoil {w.airfoil} is too thin for the sample layup: the number of "
                                      f"(woven + 4 UD) groups of the spar caps and the foam core of the skin are "
                                      f"reduced so that the caps and skins fill at most {wing.FILL * 100:g} % of the "
                                      f"section depth at each spar (layup type kept).",
                      style="Warn.TLabel", wraplength=900).pack(anchor="w", pady=(6, 0))
        ttk.Frame(self.body, height=12).pack()

        mats = ttk.LabelFrame(self.body, text="MATERIALS OF THE SAMPLE WING", padding=10)
        mats.pack(fill="x")
        try:
            p, ud = wing.ud_ply()
            text = (f"UD ply AS4/3501-6 (fiber & matrix, vf = {wing.UD_INPUTS['vf']}):  E1 = {fmt(p['E1c'])} GPa,  "
                    f"E2 = {fmt(p['E2c'])} GPa,  G12 = {fmt(p['G12c'])} GPa,  ν12 = {fmt(p['nju12_c'], 3)},  "
                    f"ρ = {fmt(p['rho_c'])} kg/m³,  t = {ud[5] * 1000:.4g} mm "
                    f"({wing.UD_AREAL_WEIGHT * 1000:g} g/m² of fiber)")
        except solvers.SolverError as e:
            text = f"UD ply: {e}"
        ttk.Label(mats, text=text, wraplength=900).pack(anchor="w")
        cr = wing.CORE
        ttk.Label(mats, text=f"PVC foam core:  E = {cr['E'] / 1e6:g} MPa,  G = {cr['G'] / 1e6:g} MPa,  "
                             f"ν = {cr['nu']},  ρ = {cr['rho']:g} kg/m³").pack(anchor="w", pady=(4, 0))

    def default_explanation(self):
        return [("h", "Structure of the sample wing"),
                ("p", "The wing box has two spars (foam-sandwich webs with UD/woven caps), a foam-sandwich skin, "
                      "side caps beside the spar caps and foam-sandwich ribs. The layups change in three spanwise "
                      "zones. They follow cross_section_analysis_CW.m and cannot be edited in this version."),
                ("p", "Change the wing geometry (3 Wing Geometry) and run Section Analysis to see how the section "
                      "properties change.")]


class SectionPanel(Panel):
    def _zone_limits(self):
        try:
            return self.project.wing().zone_limits()
        except wing.GeometryError:
            return wing.ZONE_LIMITS

    def __init__(self, parent, app):
        super().__init__(parent, app, "Structure Details › Section Analysis")
        self.add_action("Compare with file…", self._compare)
        self.add_action("Export equivalent beam…", self._export)
        self.add_action("▶ Run", self.run, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, sticky="ew", pady=(0, 8))
        info = ttk.Frame(self.body)
        info.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(info, text="How is it computed?", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        for key, label in (("EA", "EA"), ("EI", "EI"), ("EI_z", "EI_z, EI_xz"), ("GJ", "GJ"), ("x_E", "shear centre"),
                           ("kGA", "κGA"), ("m", "mass")):
            ttk.Button(info, text=f"ⓘ {label}", style="Chip.TButton", width=0,
                       command=lambda k=key: self._explain(k)).pack(side="left", padx=3)
        nb = ttk.Notebook(self.body)
        nb.grid(row=2, column=0, sticky="nsew")
        self.body.rowconfigure(2, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.plot = PlotArea(nb, figsize=(10, 5))
        nb.add(self.plot, text="Plots")
        tframe = ttk.Frame(nb)
        nb.add(tframe, text="Table")
        self.table = ttk.Treeview(tframe, columns=[c[0] for c in SECTION_TABLE], show="headings",
                                  style="Table.Treeview")
        for key, text, width in SECTION_TABLE:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="e", stretch=False)
        ys = AutoScrollbar(tframe, orient="vertical", command=self.table.yview)
        xs = AutoScrollbar(tframe, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        tframe.rowconfigure(0, weight=1)
        tframe.columnconfigure(0, weight=1)
        self.after_shown(self._show)

    def _rows(self):
        return self.project.section["rows"] if self.project.section else None

    def run(self):
        try:
            self.project.run_section_analysis()
        except (wing.GeometryError, solvers.SolverError) as e:
            self.banner.show(str(e), "error")
            self.app.set_status(f"Section analysis: {e}")
            return
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._show()
        n = len(self._rows())
        self.app.set_status(f"Section analysis done: {n} stations.")
        self._explain("EI")

    def _show(self):
        status = self.project.section_status()
        if status == "not calculated":
            self.banner.show("Not calculated yet — press ▶ Run.")
        elif status == "inputs changed":
            self.banner.show("The wing geometry changed since the last run — press ▶ Run to update.")
        else:
            self.banner.hide()
        self.mark_up_to_date(status == "ok")
        rows = self._rows()
        self.table.delete(*self.table.get_children())
        if rows:
            for r in rows:
                self.table.insert("", "end", values=[fmt(r[k], 6) for k, _, _ in SECTION_TABLE])
        self._plot(rows)

    def _plot(self, rows):
        fig = self.plot.figure
        if fig is None:
            return
        fig.clear()
        axes = fig.subplots(2, 3, sharex=True)
        if not rows:
            for ax in axes.flat:
                ax.text(0.5, 0.5, "press ▶ Run", ha="center", va="center", transform=ax.transAxes, color="#6B7280")
                ax.set_xticks([])
                ax.set_yticks([])
            self.plot.draw()
            return
        y = [r["y"] for r in rows]
        series = [
            ("Bending stiffness (N·m²)", [("EI", "EI vertical"), ("EI_z", "EI_z chordwise")]),
            ("Torsional stiffness GJ (N·m²)", [("GJ", "GJ")]),
            ("Axial / shear stiffness (N)", [("EA", "EA"), ("kGA", "κGA")]),
            ("Mass per length (kg/m)", [("m", "m")]),
            ("Position (% chord from LE)", [("x_E", "shear centre x_E"), ("x_C", "centre of mass x_C"),
                                            ("x_N", "neutral axis x_N")]),
            ("Mass inertia (kg·m)", [("Im", "I_m (torsion)"), ("rhoI", "ρI (rotary)")]),
        ]
        for ax, (title, keys) in zip(axes.flat, series):
            for i, (key, label) in enumerate(keys):
                scale = 100 if key.startswith("x_") else 1
                ax.plot(y, [r[key] * scale for r in rows], color=COLORS[i], lw=1.6, label=label)
            for lim in self._zone_limits():
                if lim < y[-1]:
                    ax.axvline(lim, color="#9CA3AF", lw=0.8, ls=":")
            ax.set_title(title, fontsize=10)
            ax.grid(True, color="#E5E7EB")
            if len(keys) > 1:
                ax.legend(fontsize=8, frameon=False)
        for ax in axes[1]:
            ax.set_xlabel("span y (m)")
        self.plot.draw()

    def _explain(self, key):
        rows = self._rows()
        if not rows:
            self.explain([("p", "Press ▶ Run first.")])
            return
        self.explain(section_explanation(key, rows[0]))

    def default_explanation(self):
        rows = self._rows()
        if rows:
            return section_explanation("EI", rows[0])
        return [("h", "Section analysis"),
                ("p", "Computes the properties of the equivalent beam at every station along the span: axial, "
                      "bending, torsional and shear stiffness, mass, mass inertia, shear centre and centre of mass. "
                      "Dotted lines mark the structural zones.")]

    def _export(self):
        rows = self._rows()
        if not rows or self.project.section_status() != "ok":
            messagebox.showinfo("Export", "Run the section analysis first.", parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt",
                                            initialfile="equivalent_beam_full_wing.txt",
                                            filetypes=[("Text file", "*.txt")])
        if not path:
            return
        try:
            Path(path).write_text(wing.export_text(rows), encoding="utf-8")
        except OSError as e:
            messagebox.showerror("Export", str(e), parent=self)
            return
        self.app.set_status(f"Exported {path}")

    def _compare(self):
        rows = self._rows()
        if not rows:
            messagebox.showinfo("Compare", "Run the section analysis first.", parent=self)
            return
        path = filedialog.askopenfilename(parent=self, title="Equivalent beam file from MATLAB",
                                          filetypes=[("Text file", "*.txt"), ("All files", "*.*")])
        if path:
            self.explain(compare_blocks(rows, path))


def compare_blocks(rows, path):
    """Largest differences between our rows and an equivalent_beam_full_wing.txt file."""
    cols = [c for c, _ in wing.EXPORT_COLUMNS]
    ref = {}
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            parts = line.split()
            try:
                vals = [float(v) for v in parts]
            except ValueError:
                continue
            if len(vals) >= len(cols) and vals[0] >= -1e-9:
                ref[round(vals[0], 4)] = vals
    except OSError as e:
        return [("p", f"Cannot read the file: {e}")]
    pairs = [(r, ref[round(r["y"], 4)]) for r in rows if round(r["y"], 4) in ref]
    if not pairs:
        return [("p", "No matching stations (y values) in the file.")]
    out = []
    for i, c in enumerate(cols[3:], start=3):
        worst = max(pairs, key=lambda p: abs(p[0][c] - p[1][i]) / max(abs(p[1][i]), 1e-12))
        err = abs(worst[0][c] - worst[1][i]) / max(abs(worst[1][i]), 1e-12)
        out.append([c, f"{err * 100:.4f} %", fmt(worst[0]["y"], 4), fmt(worst[0][c], 7), fmt(worst[1][i], 7)])
    return [("h", f"Comparison with {Path(path).name}"),
            ("p", f"{len(pairs)} stations compared (half wing). Largest relative difference of each column:"),
            ("table", ["column", "max diff", "at y (m)", "this program", "file"], out)]


class SectionView(tk.Canvas):
    """Cross-section drawn to scale from the section geometry of the analysis: smooth airfoil, skin of
    true thickness (faces and foam core), spar caps and side caps following the inner skin surface,
    sandwich spar webs (woven faces and foam core drawn separately). Mouse wheel: zoom, drag: pan,
    double-click: fit. caption(r, w) gives the text at the bottom; show_q() whether to show shear flows."""

    SKIN, SKIN_CORE, CAP, SIDE = "#4B5563", "#D6D3D1", "#1D4ED8", "#60A5FA"
    FACE, FOAM, REINF = "#14B8A6", "#FDBA74", "#7C3AED"      # web (woven faces), foam core, skin reinforcement

    def __init__(self, parent, height=330, caption=None, show_q=lambda: False, centres=True):
        super().__init__(parent, background=theme.PANEL_BG, highlightthickness=0, height=height)
        self.caption, self.show_q, self.centres = caption, show_q, centres
        self.row = self.wing = None
        self.view = None            # (scale px/chord, x0, z0) of the section drawing
        self.bind("<Configure>", lambda e: self._fit())
        self.bind("<MouseWheel>", lambda e: self._zoom(e.x, e.y, 1.2 if e.delta > 0 else 1 / 1.2))
        self.bind("<Button-4>", lambda e: self._zoom(e.x, e.y, 1.2))
        self.bind("<Button-5>", lambda e: self._zoom(e.x, e.y, 1 / 1.2))
        self.bind("<ButtonPress-1>", self._pan_start)
        self.bind("<B1-Motion>", self._pan_move)
        self.bind("<Double-Button-1>", lambda e: self._fit())

    def set(self, w, r):
        """Show the section row r of wing w (keeps the zoom once fitted)."""
        self.wing, self.row = w, r
        if self.view is None:
            self._fit()
        else:
            self._draw()

    def error(self, text):
        self.row = None
        self.delete("all")
        self.create_text(20, 40, anchor="nw", text=text, fill=theme.ERROR, width=max(self.winfo_width() - 40, 200))

    def redraw(self):
        self._draw()

    def focus_on(self, x, width):
        """Zoom on the chord position x (fraction of the chord), showing a chordwise width."""
        if self.row is None:
            return
        W, H = max(self.winfo_width(), 400), max(self.winfo_height(), 200)
        zu, zl = wing.surface_z(self.wing.airfoil, x)
        s = min(W / width, (H - 70) / max(zu - zl, 1e-6))
        self.view = (s, W / 2 - x * s, H / 2 + (zu + zl) / 2 * s)
        self._draw()

    # ------------------------------------------------------------ zoom and pan of the section
    def _fit(self):
        W, H = max(self.winfo_width(), 400), max(self.winfo_height(), 200)
        s = (W - 60) / 1.0
        self.view = (s, 30.0, H / 2 + 10)
        self._draw()

    def _zoom(self, mx, my, f):
        if self.view is None:
            return
        s, x0, z0 = self.view
        f = min(max(s * f, 100), 200000) / s
        self.view = (s * f, mx - (mx - x0) * f, my - (my - z0) * f)
        self._draw()

    def _pan_start(self, e):
        self._pan = (e.x, e.y)

    def _pan_move(self, e):
        if self.view is None or not hasattr(self, "_pan"):
            return
        s, x0, z0 = self.view
        self.view = (s, x0 + e.x - self._pan[0], z0 + e.y - self._pan[1])
        self._pan = (e.x, e.y)
        self._draw()

    # ------------------------------------------------------------ section drawing
    def _draw(self):
        c = self
        c.delete("all")
        r = self.row
        if r is None or self.view is None:
            return
        w = self.wing
        zone = w.zones()[w.zone_index(r["y"])]
        s, ox, oz = self.view
        X = lambda x: ox + x * s
        Z = lambda z: oz - z * s
        flat = lambda pts: [v for x, z in pts for v in (X(x), Z(z))]
        up, lo = wing.smooth_airfoil(w.airfoil, 160)

        def slope(surf, x):
            h = 1e-4
            return math.atan((wing._interp(surf, x + h) - wing._interp(surf, x - h)) / (2 * h))

        # skin thickness along the chord (thicker over the reinforcement strips)
        strips = []
        if zone["reinf"]:
            d1, d2 = zone["d_reinf"][0] / r["c"], zone["d_reinf"][1] / r["c"]
            ds1, ds2 = zone["d_side"][0] / r["c"], zone["d_side"][1] / r["c"]
            strips = [(w.fs + ds1 / 2 - d1 / 2, w.fs + ds1 / 2 + d1 / 2), (w.rs - ds2 / 2 - d2 / 2, w.rs - ds2 / 2 + d2 / 2)]
        t_skin = lambda x: r["t_skin_reinf"] if any(a <= x <= b for a, b in strips) else r["t_skin"]

        def band(surf, x0, x1, off, thick, n=24):
            """Layer under the skin between x0 and x1: from depth off(x) to off(x) + thick, measured
            normal to the surface (as t/cos(slope) in the analysis)."""
            sign = -1 if surf is up else 1
            xs = [x0 + (x1 - x0) * i / (n - 1) for i in range(n)]
            outer, inner = [], []
            for x in xs:
                cs = math.cos(slope(surf, x))
                z = wing._interp(surf, x)
                outer.append((x, z + sign * off(x) / cs))
                inner.append((x, z + sign * (off(x) + thick) / cs))
            return outer + inner[::-1]

        # skin: nested contours offset normal to the surface (sandwich skin: face / foam core / face)
        contour = list(reversed(up)) + lo[1:]
        n_up = len(up)

        def offset(t):
            pts = []
            for i, (x, z) in enumerate(contour):
                xa, za = contour[max(i - 1, 0)]
                xb, zb = contour[min(i + 1, len(contour) - 1)]
                tx, tz = xb - xa, zb - za
                L = math.hypot(tx, tz) or 1.0
                pts.append((x - tz / L * t, z + tx / L * t))
            # cut the crossed part at the thin trailing edge
            iu, il = pts[:n_up][::-1], pts[n_up - 1:]
            il_sorted = sorted(il)
            x_end = 1.0
            for x, z in iu[::-1]:
                if z > wing._interp(il_sorted, x):
                    x_end = x
                    break
            iu = [p for p in iu if p[0] <= x_end]
            il = [p for p in il if p[0] <= x_end]
            return iu[::-1] + il

        core_skin = zone["skin"]["core"] / r["c"]
        face = (r["t_skin"] - core_skin) / 2
        c.create_polygon(*flat(contour), fill=self.SKIN, outline=self.SKIN)
        if core_skin > 0:
            c.create_polygon(*flat(offset(face)), fill=self.SKIN_CORE, outline="")
            c.create_polygon(*flat(offset(face + core_skin)), fill=self.SKIN, outline="")
        c.create_polygon(*flat(offset(r["t_skin"])), fill="#FFFFFF", outline="")
        for a, b in strips:
            # over the strips the sandwich skin is replaced by the solid reinforcement laminate
            for surf in (up, lo):
                c.create_polygon(*flat(band(surf, a, b, lambda x: 0.0, r["t_skin"] * 1.02)), fill="#FFFFFF",
                                 outline="")
                c.create_polygon(*flat(band(surf, a, b, lambda x: 0.0, r["t_skin_reinf"])), fill=self.REINF,
                                 outline=self.REINF)
        cells_x = [(0.0, w.fs), (w.fs, w.rs), (w.rs, 1.0)]
        # spars: web (sandwich) between the caps, caps and side caps following the skin
        for i, (xs, sign) in enumerate(((w.fs, 1), (w.rs, -1)), start=1):
            t = r[f"t_spar_{i}"]
            cu, cl, side = r[f"t_cap_{i}_u"], r[f"t_cap_{i}_l"], r[f"t_side_cap_{i}"]
            a, b = xs - t / 2, xs + t / 2
            cap_u = band(up, a, b, t_skin, cu, n=6)
            cap_l = band(lo, a, b, t_skin, cl, n=6)
            # web: from the bottom of the upper cap to the top of the lower cap
            web_top = cap_u[len(cap_u) // 2:][::-1]
            web_bot = cap_l[len(cap_l) // 2:][::-1]
            c.create_polygon(*flat(web_top + web_bot[::-1]), fill=self.FACE, outline="#0F766E")
            core = zone[f"spar_{i}"]["core"] / r["c"]
            if core > 0:
                # foam core between the web faces, from the bottom of the upper cap to the top of the lower
                # cap (it follows the inclined caps, so there is no gap under them)
                ca, cb = xs - core / 2, xs + core / 2
                xs_core = [ca + (cb - ca) * k / 8 for k in range(9)]
                top = [(x, wing._interp(web_top, x)) for x in xs_core]
                bot = [(x, wing._interp(web_bot, x)) for x in xs_core]
                c.create_polygon(*flat(top + bot[::-1]), fill=self.FOAM, outline="")
            c.create_polygon(*flat(cap_u), fill=self.CAP, outline=self.CAP)
            c.create_polygon(*flat(cap_l), fill=self.CAP, outline=self.CAP)
            d_side = zone["d_side"][i - 1] / r["c"]
            x0, x1 = (b, b + d_side) if sign > 0 else (a - d_side, a)
            for surf in (up, lo):
                c.create_polygon(*flat(band(surf, x0, x1, t_skin, side)), fill=self.SIDE, outline=self.CAP)
        # outline of the airfoil on top
        c.create_line(*flat(contour), fill="#111827", width=1)
        if not self.centres:
            self._legend(zone, r, w)
            return
        # neutral axis and centres
        c.create_line(X(0) - 10, Z(r["z_E"]), X(1) + 10, Z(r["z_E"]), fill="#6B7280", dash=(5, 4))
        c.create_text(X(1) + 8, Z(r["z_E"]) - 8, text="neutral axis", anchor="e", fill=theme.MUTED,
                      font=(theme.FAMILY, 8))
        xe, ze = X(r["x_E"]), Z(r["z_E"])
        c.create_oval(xe - 6, ze - 6, xe + 6, ze + 6, fill="#DC2626", outline="")
        c.create_text(xe + 10, ze - 12, text="E  shear centre", anchor="w", fill="#B91C1C",
                      font=(theme.FAMILY, 9, "bold"))
        xc, zc = X(r["x_C"]), Z(r["z_C"])
        c.create_line(xc - 6, zc - 6, xc + 6, zc + 6, fill="#047857", width=3)
        c.create_line(xc - 6, zc + 6, xc + 6, zc - 6, fill="#047857", width=3)
        c.create_text(xc + 10, zc + 14, text="C  centre of mass", anchor="w", fill="#047857",
                      font=(theme.FAMILY, 9, "bold"))
        zlow = min(z for _, z in lo)
        for i, (a, b) in enumerate(cells_x, start=1):
            label = f"cell {i}"
            if self.show_q():
                label += f"\nq{i} = {r[f'q{i}']:.4g} N/m"
            c.create_text(X((a + b) / 2), Z(zlow) + 26, text=label, fill=theme.TEXT, font=(theme.FAMILY, 9),
                          justify="center")
        self._legend(zone, r, w)

    def _legend(self, zone, r, w):
        """Legend at the top and caption at the bottom (fixed on the canvas)."""
        c = self
        W, H = max(c.winfo_width(), 400), max(c.winfo_height(), 200)
        legend = [("skin", self.SKIN)] + ([("skin core", self.SKIN_CORE)] if zone["skin"]["core"] > 0 else []) + \
                 [("web (woven)", self.FACE), ("web foam core", self.FOAM), ("spar caps", self.CAP),
                  ("side caps", self.SIDE)] + ([("skin reinforcement", self.REINF)] if zone["reinf"] else [])
        c.create_rectangle(0, 0, W, 28, fill=theme.PANEL_BG, outline="")
        x = 10
        for text, color in legend:
            c.create_rectangle(x, 10, x + 12, 22, fill=color, outline="")
            item = c.create_text(x + 16, 16, text=text, anchor="w", fill=theme.TEXT, font=(theme.FAMILY, 9))
            x = c.bbox(item)[2] + 14
        c.create_rectangle(0, H - 22, W, H, fill=theme.PANEL_BG, outline="")
        text = self.caption(r, w) if self.caption else f"chord {r['c'] * 1000:.0f} mm  ·  true scale"
        c.create_text(10, H - 6, anchor="sw", fill=theme.MUTED, font=(theme.FAMILY, 8),
                      text=text + "  ·  mouse wheel: zoom, drag: pan, double-click: fit")


class ViewerPanel(Panel):
    """Cross-section at one span position, drawn to scale from the section geometry of the
    analysis: smooth airfoil, skin of true thickness, spar caps and side caps following the
    inner skin surface, sandwich spar webs. Drag the red line on the planform to move the section;
    zoom the section with the mouse wheel, pan by dragging, double-click to fit."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "Structure Details › Section Viewer")
        try:
            self.wing = self.project.wing()
            span = self.wing.span
        except wing.GeometryError:
            self.wing, span = None, 8.0
        self.y = 1.2 if span > 1.2 else 0.0
        # planform with the movable section line
        top = ttk.Frame(self.body)
        top.pack(fill="x")
        bar = ttk.Frame(top)
        bar.pack(fill="x", pady=(0, 2))
        ttk.Label(bar, text="Drag the red line to move the section.   Span position y (m)").pack(side="left")
        self.y_text = tk.StringVar()
        e = ttk.Entry(bar, textvariable=self.y_text, width=8, justify="right")
        e.pack(side="left", padx=6)
        e.bind("<Return>", lambda ev: self._typed())
        self.show_q = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Shear flow for a unit torque", variable=self.show_q,
                        command=lambda: self.canvas.redraw()).pack(side="left", padx=16)
        self.plan = tk.Canvas(top, background=theme.PANEL_BG, highlightthickness=0, height=150, cursor="sb_h_double_arrow")
        self.plan.pack(fill="x")
        self.plan.bind("<Configure>", lambda e: self._draw_plan())
        self.plan.bind("<Button-1>", self._drag_plan)
        self.plan.bind("<B1-Motion>", self._drag_plan)
        # section drawing and the centres
        main = ttk.Frame(self.body)
        main.pack(fill="both", expand=True, pady=(8, 0))
        self.canvas = SectionView(main, height=330, caption=self._caption, show_q=self.show_q.get)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.info = ttk.LabelFrame(main, text="AT THIS SECTION", padding=10)
        self.info.pack(side="left", fill="y", padx=(12, 0))
        self.info_vars = {}
        for key, label in (("E", "Shear centre E"), ("C", "Centre of mass C")):
            ttk.Label(self.info, text=label, style="Muted.TLabel").pack(anchor="w")
            v = tk.StringVar(value="—")
            ttk.Label(self.info, textvariable=v, style="Value.TLabel", justify="left").pack(anchor="w", pady=(0, 10))
            self.info_vars[key] = v
        ttk.Label(self.info, text="x from the leading edge,\nz from the chord line", style="Muted.TLabel",
                  justify="left").pack(anchor="w", pady=(6, 0))
        self.row = None
        self._job = None
        self._compute()

    # ------------------------------------------------------------ planform
    def _draw_plan(self):
        if self.wing is None:
            return
        from .geometry import draw_planform
        X, Y, lead = draw_planform(self.plan, self.wing, legend=False)
        self._plan_X = X
        w, y = self.wing, self.y
        x = X(y)
        self.plan.create_line(x, Y(lead(y)) - 6, x, Y(lead(y) + w.chord(y)) + 6, fill="#DC2626", width=3)
        self.plan.create_text(x + 6, Y(lead(y) + w.chord(y)) + 6, text=f"y = {y:.3f} m", fill="#B91C1C",
                              anchor="nw", font=(theme.FAMILY, 9, "bold"))

    def _drag_plan(self, event):
        if self.wing is None or not hasattr(self, "_plan_X"):
            return
        k = self._plan_X(1.0) - self._plan_X(0.0)
        y = min(max((event.x - self._plan_X(0.0)) / k, 0.0), self.wing.span)
        self.y = round(y / 0.005) * 0.005
        self.y_text.set(f"{self.y:.3f}")
        self._draw_plan()
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(40, self._compute)

    def _typed(self):
        try:
            self.y = float(self.y_text.get())
        except ValueError:
            return
        self._compute()

    def _compute(self):
        self._job = None
        try:
            w = self.project.wing()
            self.y = min(max(self.y, 0.0), w.span)
            self.row = wing.section_analysis(w, [self.y])[0]
            self.wing = w
        except (wing.GeometryError, solvers.SolverError) as e:
            self.row = None
            self.canvas.error(str(e))
            return
        self.y_text.set(f"{self.y:.3f}")
        self._draw_plan()
        r = self.row
        c = r["c"] * 1000
        for key in ("E", "C"):
            x, z = r[f"x_{key}"], r[f"z_{key}"]
            self.info_vars[key].set(f"x = {x * 100:.2f} % c  ({x * c:.1f} mm)\nz = {z * 100:.2f} % c  ({z * c:.1f} mm)")
        self.canvas.set(self.wing, r)
        self.explain(section_explanation("GJ" if self.show_q.get() else "x_E", r))

    def _caption(self, r, w):
        return (f"y = {r['y']:.3f} m  ·  chord {r['c'] * 1000:.0f} mm  ·  {w.zone_names()[w.zone_index(r['y'])]}"
                f"  ·  true scale" + ("  ·  q = shear flows for a torque T = 1 N·m" if self.show_q.get() else ""))

    def default_explanation(self):
        return None
