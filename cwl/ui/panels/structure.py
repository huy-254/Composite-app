"""Step 4 - Structure Details: layup table, section analysis along the span, section viewer."""
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ... import solvers, wing
from ...explanations import section_explanation
from .. import theme
from ..plots import COLORS, HAVE_MPL, PlotArea
from ..widgets import Banner, fmt
from .base import Panel

SECTION_TABLE = [("y", "y (m)", 60), ("c", "c (m)", 60), ("EI", "EI (N·m²)", 95), ("GJ", "GJ (N·m²)", 95),
                 ("EA", "EA (N)", 95), ("m", "m (kg/m)", 75), ("Im", "Im (kg·m)", 85), ("x_E", "x_E (/c)", 70),
                 ("x_C", "x_C (/c)", 70), ("EI_z", "EI_z (N·m²)", 95), ("EI_xz", "EI_xz (N·m²)", 95),
                 ("x_N", "x_N (/c)", 70), ("z_E", "z_E (/c)", 70), ("z_C", "z_C (/c)", 70), ("kGA", "κGA (N)", 95)]


class StructurePanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "4  Structure Details", scroll=True)
        ttk.Label(self.actions, text="Read-only · sample wing layup", style="Muted.TLabel").pack(side="left")
        cols = ["comp"] + [f"z{i}" for i in range(3)]
        table = ttk.Treeview(self.body, columns=cols, show="headings", style="Table.Treeview",
                             height=len(wing.COMPONENTS) + 2)
        table.heading("comp", text="Component")
        table.column("comp", width=150, anchor="w")
        for i, name in enumerate(wing.ZONE_NAMES):
            table.heading(f"z{i}", text=name)
            table.column(f"z{i}", width=230, anchor="w")
        for comp in wing.COMPONENTS:
            cells = []
            for z in wing.SAMPLE_ZONES:
                if comp == "skin_reinf" and not z["reinf"]:
                    cells.append("—")
                    continue
                text = wing.describe_stack(z[comp])
                if comp == "skin_reinf":
                    text += f"  ({z['d_reinf'][0] * 1000:g}/{z['d_reinf'][1] * 1000:g} mm strips)"
                if comp.startswith("side_cap"):
                    text += f"   ({z['d_side'][0 if comp.endswith('1') else 1] * 1000:g} mm wide)"
                cells.append(text)
            table.insert("", "end", values=[wing.COMPONENT_LABELS[comp]] + cells)
        table.pack(fill="x")
        ttk.Label(self.body, text="W = woven ply, modelled as two UD plies at +45°/−45°   ·   UD = unidirectional "
                                  "ply at 0° (along the span)   ·   Fn = PVC foam core n mm thick   ·   spar cap "
                                  "width = spar web thickness", style="Muted.TLabel", wraplength=900).pack(
            anchor="w", pady=(6, 12))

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
    def __init__(self, parent, app):
        super().__init__(parent, app, "4  Structure Details › Section Analysis")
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
            ttk.Button(info, text=f"ⓘ {label}", style="Small.TButton",
                       command=lambda k=key: self._explain(k)).pack(side="left", padx=2)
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
        ys = ttk.Scrollbar(tframe, orient="vertical", command=self.table.yview)
        xs = ttk.Scrollbar(tframe, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        tframe.rowconfigure(0, weight=1)
        tframe.columnconfigure(0, weight=1)
        self._show()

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
            for lim in wing.ZONE_LIMITS:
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


class ViewerPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "4  Structure Details › Section Viewer")
        top = ttk.Frame(self.body)
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Spanwise position y (m)").pack(side="left")
        try:
            span = self.project.wing().span
        except wing.GeometryError:
            span = 8.0
        self.y_var = tk.DoubleVar(value=1.2 if span > 1.2 else 0.0)
        self.scale = ttk.Scale(top, from_=0.0, to=span, variable=self.y_var, length=360,
                               command=lambda v: self._schedule())
        self.scale.pack(side="left", padx=10)
        self.y_text = tk.StringVar()
        e = ttk.Entry(top, textvariable=self.y_text, width=8, justify="right")
        e.pack(side="left")
        e.bind("<Return>", lambda ev: self._typed())
        self.show_q = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="Shear flow for a unit torque", variable=self.show_q,
                        command=self._draw).pack(side="left", padx=16)
        main = ttk.Frame(self.body)
        main.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(main, background=theme.PANEL_BG, highlightthickness=0, height=330)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._draw())
        self.info = ttk.LabelFrame(main, text="AT THIS SECTION", padding=10)
        self.info.pack(side="left", fill="y", padx=(12, 0))
        self.info_vars = {}
        for key, label in (("c", "Chord c"), ("zone", "Zone"), ("x_E", "Shear centre x_E"),
                           ("x_C", "Centre of mass x_C"), ("x_N", "Neutral axis x_N"), ("z_E", "Neutral axis z_E"),
                           ("EI", "EI"), ("EI_z", "EI_z"), ("GJ", "GJ"), ("EA", "EA"), ("m", "m"),
                           ("cells", "Cell areas A1/A2/A3")):
            ttk.Label(self.info, text=label, style="Muted.TLabel").pack(anchor="w")
            v = tk.StringVar(value="—")
            ttk.Label(self.info, textvariable=v, style="Value.TLabel").pack(anchor="w", pady=(0, 4))
            self.info_vars[key] = v
        self.row = None
        self._job = None
        self._compute()

    def _schedule(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(120, self._compute)

    def _typed(self):
        try:
            self.y_var.set(float(self.y_text.get()))
        except ValueError:
            return
        self._compute()

    def _compute(self):
        self._job = None
        try:
            w = self.project.wing()
            y = min(max(self.y_var.get(), 0.0), w.span)
            self.row = wing.section_analysis(w, [y])[0]
            self.wing = w
        except (wing.GeometryError, solvers.SolverError) as e:
            self.row = None
            self.canvas.delete("all")
            self.canvas.create_text(20, 20, anchor="nw", text=str(e), fill=theme.ERROR)
            return
        self.y_text.set(f"{y:.3f}")
        r = self.row
        z = wing.zone_of(y)
        self.info_vars["c"].set(f"{r['c']:.4f} m")
        self.info_vars["zone"].set(wing.ZONE_NAMES[z])
        for key in ("x_E", "x_C", "x_N", "z_E"):
            self.info_vars[key].set(f"{r[key] * 100:.2f} % c")
        self.info_vars["EI"].set(f"{fmt(r['EI'])} N·m²")
        self.info_vars["EI_z"].set(f"{fmt(r['EI_z'])} N·m²")
        self.info_vars["GJ"].set(f"{fmt(r['GJ'])} N·m²")
        self.info_vars["EA"].set(f"{fmt(r['EA'])} N")
        self.info_vars["m"].set(f"{fmt(r['m'])} kg/m")
        cc = r["c"] ** 2
        self.info_vars["cells"].set(" / ".join(f"{r[f'A{i}'] * cc * 1e4:.1f}" for i in (1, 2, 3)) + " cm²")
        self._draw()
        self.explain(section_explanation("GJ" if self.show_q.get() else "x_E", r))

    def _draw(self):
        c = self.canvas
        c.delete("all")
        r = self.row
        if r is None:
            return
        w = self.wing
        zone = wing.SAMPLE_ZONES[wing.zone_of(r["y"])]
        up, lo = wing.airfoil_points(w.airfoil)
        W, H = max(c.winfo_width(), 400), max(c.winfo_height(), 200)
        k = (W - 60) / 1.0
        zmid = (max(z for _, z in up) + min(z for _, z in lo)) / 2
        X = lambda x: 30 + x * k
        Z = lambda z: H / 2 - 10 - (z - zmid) * k
        rect = lambda x0, x1, z0, z1, **kw: c.create_rectangle(X(x0), Z(z1), X(x1), Z(z0), **kw)
        # skin
        pts = [v for x, z in up for v in (X(x), Z(z))] + [v for x, z in reversed(lo) for v in (X(x), Z(z))]
        c.create_polygon(*pts, fill="#FFFFFF", outline="#374151", width=max(2, r["t_skin"] * k))
        cells_x = [(0.0, w.fs), (w.fs, w.rs), (w.rs, 1.0)]
        # reinforcement strips
        if zone["reinf"]:
            d1, d2 = zone["d_reinf"][0] / r["c"], zone["d_reinf"][1] / r["c"]
            ds1, ds2 = zone["d_side"][0] / r["c"], zone["d_side"][1] / r["c"]
            for xc, d in ((w.fs + ds1 / 2, d1), (w.rs - ds2 / 2, d2)):
                for surf in (up, lo):
                    seg = [(x, z) for x, z in surf if xc - d / 2 <= x <= xc + d / 2]
                    zs = [wing._interp(surf, xc - d / 2)] + [z for _, z in seg] + [wing._interp(surf, xc + d / 2)]
                    xs = [xc - d / 2] + [x for x, _ in seg] + [xc + d / 2]
                    c.create_line(*[v for x, z in zip(xs, zs) for v in (X(x), Z(z))], fill="#1E3A8A",
                                  width=max(3, r["t_skin_reinf"] * k))
        # spars: web between the caps, caps, side caps
        for i, (xs, t, cu, cl, side, sign) in enumerate(((w.fs, r["t_spar_1"], r["t_cap_1_u"], r["t_cap_1_l"],
                                                          r["t_side_cap_1"], 1),
                                                         (w.rs, r["t_spar_2"], r["t_cap_2_u"], r["t_cap_2_l"],
                                                          r["t_side_cap_2"], -1)), start=1):
            up_, low_ = r[f"spar_{i}_up"], r[f"spar_{i}_low"]
            fu, fl = r[f"foam_{i}_up"], r[f"foam_{i}_low"]
            rect(xs - t / 2, xs + t / 2, fl, fu, fill="#FDBA74", outline="#C2410C")
            rect(xs - t / 2, xs + t / 2, fu, up_, fill="#2563EB", outline="#1E3A8A")
            rect(xs - t / 2, xs + t / 2, low_, fl, fill="#2563EB", outline="#1E3A8A")
            d_side = zone["d_side"][i - 1] / r["c"]
            x0, x1 = (xs + t / 2, xs + t / 2 + d_side) if sign > 0 else (xs - t / 2 - d_side, xs - t / 2)
            rect(x0, x1, up_ - side, up_, fill="#93C5FD", outline="#1E3A8A")
            rect(x0, x1, low_, low_ + side, fill="#93C5FD", outline="#1E3A8A")
        # axes and centres
        c.create_line(X(0) - 10, Z(r["z_E"]), X(1) + 10, Z(r["z_E"]), fill="#6B7280", dash=(5, 4))
        c.create_text(X(1) + 8, Z(r["z_E"]) - 8, text="neutral axis", anchor="e", fill=theme.MUTED,
                      font=("TkDefaultFont", 8))
        xe, ze = X(r["x_E"]), Z(r["z_E"])
        c.create_oval(xe - 6, ze - 6, xe + 6, ze + 6, fill="#DC2626", outline="")
        c.create_text(xe + 10, ze - 12, text="E  shear centre", anchor="w", fill="#B91C1C",
                      font=("TkDefaultFont", 9, "bold"))
        xc, zc = X(r["x_C"]), Z(r["z_C"])
        c.create_line(xc - 6, zc - 6, xc + 6, zc + 6, fill="#047857", width=3)
        c.create_line(xc - 6, zc + 6, xc + 6, zc - 6, fill="#047857", width=3)
        c.create_text(xc + 10, zc + 14, text="C  centre of mass", anchor="w", fill="#047857",
                      font=("TkDefaultFont", 9, "bold"))
        for i, (a, b) in enumerate(cells_x, start=1):
            label = f"cell {i}"
            if self.show_q.get():
                label += f"\nq{i} = {r[f'q{i}']:.4g} N/m"
            c.create_text(X((a + b) / 2), H - 34, text=label, fill=theme.TEXT, font=("TkDefaultFont", 9),
                          justify="center")
        legend = [("skin", "#374151"), ("spar web (foam sandwich)", "#C2410C"), ("spar caps", "#2563EB"),
                  ("side caps", "#60A5FA")] + ([("reinforcement strips", "#1E3A8A")] if zone["reinf"] else [])
        x = 30
        for text, color in legend:
            c.create_rectangle(x, 10, x + 12, 22, fill=color, outline="")
            item = c.create_text(x + 16, 16, text=text, anchor="w", fill=theme.TEXT, font=("TkDefaultFont", 9))
            x = c.bbox(item)[2] + 16
        if self.show_q.get():
            c.create_text(W - 10, H - 8, text="shear flows for a torque T = 1 N·m", anchor="e",
                          fill=theme.MUTED, font=("TkDefaultFont", 8))

    def default_explanation(self):
        return None
