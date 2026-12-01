"""Step 5 Beam Model and step 6 Solution: loads, modal analysis, static analysis."""
import math
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ... import beam, solvers, wing
from ...explanations import beam_explanation, modal_explanation, static_explanation
from .. import theme
from ..plots import COLORS, HAVE_MPL, PlotArea, wing_surface
from ..widgets import Banner, FormGrid, fmt
from .base import Panel

ERRORS = (beam.BeamError, wing.GeometryError, solvers.SolverError)
THEORY_LABEL = {"eb": "Euler-Bernoulli", "timo": "Timoshenko"}


# ---------------------------------------------------------------- helpers
def full_geometry(rows):
    """y, x_LE, x_TE, x_EA (m) of the full wing from half-wing section rows."""
    right = [(r["y"], r["x_LE"], r["x_LE"] - r["c"], r["x_LE"] - r["x_E"] * r["c"]) for r in rows]
    left = [(-y, a, b, c) for y, a, b, c in reversed(right[1:])]
    full = left + right
    return [list(t) for t in zip(*full)]


def deformed(rows, dofs, scale=1.0):
    """Deformed LE/TE coordinates of the full wing; dofs = full-wing list of (w, phi, u)."""
    full_rows = list(reversed(rows[1:])) + rows
    y, xle0, xte0, xea = full_geometry(rows)
    xle, xte, zle, zte, uxle, uxte, uzle, uzte = [], [], [], [], [], [], [], []
    for r, (w, ph, u), x0 in zip(full_rows, dofs, xea):
        w, ph, u = w * scale, ph * scale, u * scale
        d_le, d_te = r["x_E"] * r["c"], -(1 - r["x_E"]) * r["c"]
        xle.append(x0 + u + d_le * math.cos(ph))
        xte.append(x0 + u + d_te * math.cos(ph))
        zle.append(w + d_le * math.sin(ph))
        zte.append(w + d_te * math.sin(ph))
    return y, xle0, xte0, xle, xte, zle, zte


def edge_components(rows, dofs):
    """True-scale displacement components (ux, uz) of LE and TE for the full wing."""
    full_rows = list(reversed(rows[1:])) + rows
    out = []
    for r, (w, ph, u) in zip(full_rows, dofs):
        d_le, d_te = r["x_E"] * r["c"], -(1 - r["x_E"]) * r["c"]
        out.append((u + d_le * (math.cos(ph) - 1), w + d_le * math.sin(ph),
                    u + d_te * (math.cos(ph) - 1), w + d_te * math.sin(ph)))
    return out


def static_dofs(nodes):
    right = [(n["w"], n["phi"], n["u"]) for n in nodes]
    return list(reversed(right[1:])) + right


class SolvePanel(Panel):
    """Panel with a Solve button that refreshes the tree marks."""

    def _solve(self, func, what):
        self.app.root.config(cursor="watch")
        self.app.root.update_idletasks()
        try:
            func()
        except ERRORS as e:
            self.banner.show(str(e), "error")
            self.app.set_status(f"{what}: {e}")
            return False
        finally:
            self.app.root.config(cursor="")
        self.app.mark_dirty()
        self.app.refresh_marks()
        return True

    def status_banner(self, status, what):
        if status == "not calculated":
            self.banner.show(f"{what} not solved yet — press ▶ Solve.")
        elif status == "inputs changed":
            self.banner.show(f"Inputs changed since the last solve — press ▶ Solve to update {what.lower()}.")
        else:
            self.banner.hide()


# ---------------------------------------------------------------- 5 Beam Model
class BeamPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "5  Beam Model", scroll=True)
        s = self.project.beam
        box = ttk.LabelFrame(self.body, text="BEAM THEORY", padding=10)
        box.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        self.theory = tk.StringVar(value=s.get("theory", "both"))
        for value, text, sub in (("eb", "Euler-Bernoulli", "bending (2 planes) + torsion, 5 dof per node"),
                                 ("timo", "Timoshenko", "adds shear deformation κGA and rotary inertia ρI"),
                                 ("both", "Both — compare", "results show both theories side by side")):
            f = ttk.Frame(box)
            f.pack(anchor="w", pady=3)
            ttk.Radiobutton(f, text=text, value=value, variable=self.theory, command=self._changed).pack(anchor="w")
            ttk.Label(f, text=sub, style="Muted.TLabel").pack(anchor="w", padx=(22, 0))
        grid = FormGrid(box, entry_width=6)
        grid.pack(anchor="w", pady=(8, 0))
        self.nmodes = tk.StringVar(value=s.get("nmodes", "20"))
        grid.add("nmodes", "Number of modes", "", self.nmodes)
        self.nmodes.trace_add("write", lambda *_: self._changed())
        self.err = ttk.Label(box, text="", style="Error.TLabel")
        self.err.pack(anchor="w")
        right = ttk.LabelFrame(self.body, text="MODEL", padding=10)
        right.grid(row=0, column=1, sticky="nsew")
        self.body.columnconfigure(1, weight=1)
        self.canvas = tk.Canvas(right, height=170, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda e: self._draw())
        self.info = ttk.Label(right, text="", justify="left")
        self.info.pack(anchor="w", pady=(8, 0))

    def _changed(self):
        self.project.beam["theory"] = self.theory.get()
        self.project.beam["nmodes"] = self.nmodes.get()
        try:
            beam.evaluate_settings(self.project.beam)
            self.err.configure(text="")
        except beam.BeamError as e:
            self.err.configure(text=str(e))
        self.app.mark_dirty()
        self.app.refresh_marks()
        self.explain(beam_explanation(self.theory.get()))

    def _draw(self):
        c = self.canvas
        c.delete("all")
        try:
            w = self.project.wing()
        except wing.GeometryError as e:
            c.create_text(10, 10, anchor="nw", text=str(e), fill=theme.ERROR)
            return
        W, H = max(c.winfo_width(), 300), int(c["height"])
        X = lambda y: 30 + (y + w.span) / (2 * w.span) * (W - 60)
        yc = H / 2
        c.create_line(X(-w.span), yc, X(w.span), yc, width=3, fill=theme.TEXT)
        n = len(w.stations())
        step = max(1, (n - 1) // 20)
        for i in range(-(n - 1), n, step):
            y = i * w.dy
            c.create_oval(X(y) - 2, yc - 2, X(y) + 2, yc + 2, fill=theme.TEXT)
        for y in (-w.clamp, w.clamp):
            c.create_rectangle(X(y) - 4, yc - 22, X(y) + 4, yc + 22, fill="#7C3AED", outline="")
        c.create_text(X(0), yc + 40, text=f"clamped at y = ±{w.clamp:g} m (all 5 dof)", fill="#6D28D9",
                      font=("TkDefaultFont", 9))
        c.create_text(X(-w.span), yc - 30, text=f"y = −{w.span:g} m", anchor="w", fill=theme.TEXT)
        c.create_text(X(w.span), yc - 30, text=f"y = +{w.span:g} m", anchor="e", fill=theme.TEXT)
        self.info.configure(text=f"Elements: {2 * (n - 1)} (dy = {w.dy:g} m), nodes: {2 * n - 1}\n"
                                 f"Degrees of freedom per node: w, θ, φ, u, ψ   ·   total {5 * (2 * n - 1)}")

    def default_explanation(self):
        return beam_explanation(self.project.beam.get("theory", "both"))


# ---------------------------------------------------------------- 6 Solution (overview)
class SolutionPanel(SolvePanel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "6  Solution")
        self.add_action("▶ Solve all", self.solve_all, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, sticky="ew", pady=(0, 8))
        box = ttk.Frame(self.body)
        box.grid(row=1, column=0, sticky="nw")
        self.labels = {}
        for r, (key, text, node) in enumerate((("section", "Section analysis", "section"), ("modal", "Modal analysis",
                                                "freq"), ("static", "Static analysis", "static"))):
            ttk.Label(box, text=text, style="Value.TLabel").grid(row=r, column=0, sticky="w", pady=4)
            lab = ttk.Label(box, text="")
            lab.grid(row=r, column=1, sticky="w", padx=16)
            ttk.Button(box, text="Open", style="Small.TButton", command=lambda n=node: app.select(n)).grid(
                row=r, column=2)
            self.labels[key] = lab
        self._refresh()

    def _refresh(self):
        p = self.project
        for key, status in (("section", p.section_status()), ("modal", p.modal_status()),
                            ("static", p.static_status())):
            self.labels[key].configure(text={"ok": "✓ up to date", "inputs changed": "⟳ inputs changed",
                                             "not calculated": "not solved"}[status])

    def solve_all(self):
        if self._solve(lambda: (self.project.run_modal(), self.project.run_static()), "Solve"):
            self.banner.hide()
            self.app.set_status("Modal and static analysis done.")
        self._refresh()

    def default_explanation(self):
        return [("h", "Solution"),
                ("p", "Loads → static analysis (deformation, safety factor); modal analysis (frequencies and "
                      "mode shapes). Solving runs the section analysis first if the geometry changed.")]


# ---------------------------------------------------------------- Loads
class LoadsPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "6  Solution › Loads", scroll=True)
        self.add_action("Import…", self._import)
        self.add_action("+ Add load", self._add)
        d = self.project.loads
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        box = ttk.LabelFrame(left, text="POINT LOADS (half wing, mirrored)", padding=10)
        box.pack(fill="x")
        self.rows = ttk.Frame(box)
        self.rows.pack()
        sbox = ttk.LabelFrame(left, text="LOAD SETTINGS", padding=10)
        sbox.pack(fill="x", pady=(10, 0))
        grid = FormGrid(sbox, entry_width=12)
        grid.pack(fill="x")
        self.svars = {}
        for key, label, unit in (("multiplier", "Load multiplier", ""), ("front_share", "Front spar share", "%"),
                                 ("load_factor", "Load factor n (weight)", "")):
            v = tk.StringVar(value=d.get(key, ""))
            grid.add(key, label, unit, v)
            v.trace_add("write", lambda *_, k=key, v=v: self._set(k, v.get()))
            self.svars[key] = v
        self.err = ttk.Label(left, text="", style="Error.TLabel", wraplength=320)
        self.err.pack(anchor="w", pady=(6, 0))
        self.plot = PlotArea(self.body, figsize=(6.4, 4.6), toolbar=False)
        self.plot.grid(row=0, column=1, sticky="nsew")
        self.body.columnconfigure(1, weight=1)
        self._job = None
        self._build()

    @property
    def points(self):
        return self.project.loads.setdefault("points", [])

    def _build(self):
        for wdg in self.rows.winfo_children():
            wdg.destroy()
        for c, text in enumerate(("#", "y (m)", "F (N)", "")):
            ttk.Label(self.rows, text=text, style="Section.TLabel").grid(row=0, column=c, padx=3, sticky="w")
        self._vars = []
        for i, (y, f) in enumerate(self.points):
            ttk.Label(self.rows, text=str(i + 1)).grid(row=i + 1, column=0, padx=3)
            for c, val in ((1, y), (2, f)):
                v = tk.StringVar(value=val)
                ttk.Entry(self.rows, textvariable=v, width=9, justify="right").grid(row=i + 1, column=c, padx=3, pady=1)
                v.trace_add("write", lambda *_, i=i, c=c, v=v: self._set_point(i, c - 1, v.get()))
                self._vars.append(v)
            ttk.Button(self.rows, text="✕", style="Info.TButton", command=lambda i=i: self._delete(i)).grid(
                row=i + 1, column=3, padx=3)
        self._schedule()

    def _changed(self):
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._schedule()

    def _set(self, key, value):
        self.project.loads[key] = value
        self._changed()

    def _set_point(self, i, j, value):
        self.points[i][j] = value
        self._changed()

    def _add(self):
        self.points.append(["0", "0"])
        self._build()
        self._changed()

    def _delete(self, i):
        del self.points[i]
        self._build()
        self._changed()

    def _import(self):
        path = filedialog.askopenfilename(parent=self, title="Load table (two columns: y, F)",
                                          filetypes=[("Text file", "*.txt *.dat *.csv"), ("All files", "*.*")])
        if not path:
            return
        pts = []
        try:
            for line in Path(path).read_text(encoding="utf-8").splitlines():
                parts = line.replace(",", " ").split()
                if len(parts) >= 2:
                    try:
                        float(parts[0]), float(parts[1])
                    except ValueError:
                        continue
                    pts.append([parts[0], parts[1]])
        except OSError as e:
            messagebox.showerror("Import", str(e), parent=self)
            return
        if not pts:
            messagebox.showerror("Import", "No (y, F) pairs found in the file.", parent=self)
            return
        self.project.loads["points"] = pts
        self._build()
        self._changed()
        self.app.set_status(f"Imported {len(pts)} loads from {path}")

    def _schedule(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(250, self._preview)

    def _preview(self):
        self._job = None
        fig = self.plot.figure
        try:
            w = self.project.wing()
            loads = beam.evaluate_loads(self.project.loads, w.span)
            rows = self.project._current_section()
            F_shear, M_t = beam.section_loads(rows, w, loads)
        except ERRORS as e:
            self.err.configure(text=str(e))
            return
        self.err.configure(text="")
        self.app.refresh_marks()
        if fig is None:
            return
        fig.clear()
        a1, a2 = fig.subplots(2, 1, sharex=True)
        ys = [r["y"] for r in rows]
        a1.vlines(loads.y, 0, loads.F, color=COLORS[0], lw=2)
        a1.plot(loads.y, loads.F, "^", color=COLORS[0])
        a1.plot(ys, [-loads.n * beam.G * r["m"] for r in rows], color=COLORS[1], lw=1.2, label="weight n·g·m (N/m)")
        a1.set_title(f"Point loads (after multiplier), total {sum(loads.F):.4g} N per half wing", fontsize=10)
        a1.legend(fontsize=8, frameon=False)
        a1.grid(True, color="#E5E7EB")
        a2.plot(ys, [f / 1000 for f in F_shear], color=COLORS[0], label="shear force (kN)")
        a2.plot(ys, [m / 1000 for m in M_t], color=COLORS[2], label="torque about the shear centre (kN·m)")
        a2.axvline(w.clamp, color="#7C3AED", lw=1)
        a2.set_xlabel("span y (m)")
        a2.legend(fontsize=8, frameon=False)
        a2.grid(True, color="#E5E7EB")
        self.plot.draw()

    def default_explanation(self):
        return [("h", "Loads"),
                ("p", "Point loads F at spanwise positions y, multiplied by the load multiplier (sample wing: "
                      "½ · 1.3 · 3.8, from main_CW.m). Each load is split between the front spar (share in %) and "
                      "the rear spar, which makes a torque about the shear centre. The weight n·g·m acts at the "
                      "centre of mass of each section."),
                ("p", "Import reads a two-column text file (y in m, F in N), e.g. aerodynamic_load.txt.")]


# ---------------------------------------------------------------- Modal: frequencies
class FrequenciesPanel(SolvePanel):
    def __init__(self, parent, app, title="6  Solution › Modal Analysis › Frequencies"):
        super().__init__(parent, app, title)
        self.add_action("Export table…", self._export)
        self.add_action("▶ Solve", self.solve, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, sticky="ew", pady=(0, 8))
        cols = [("mode", "Mode", 50), ("eb", "f EB (Hz)", 90), ("timo", "f Timo (Hz)", 90),
                ("sym", "Symmetry", 110), ("kind", "Dominant type", 140), ("e1", "Vert. bending", 95),
                ("e2", "Torsion", 80), ("e3", "In-plane", 80)]
        frame = ttk.Frame(self.body)
        frame.grid(row=1, column=0, sticky="nsew")
        self.body.rowconfigure(1, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.table = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings", style="Table.Treeview")
        for key, text, width in cols:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="w" if key in ("sym", "kind") else "e")
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=sb.set)
        self.table.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.table.bind("<Double-1>", self._open_mode)
        self.note = ttk.Label(self.body, text="", style="Muted.TLabel")
        self.note.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self._show()

    def solve(self):
        if self._solve(self.project.run_modal, "Modal analysis"):
            self.app.set_status("Modal analysis done.")
        self._show()

    def _show(self):
        self.status_banner(self.project.modal_status(), "Modal analysis")
        self.table.delete(*self.table.get_children())
        res = self.project.modal
        if not res:
            return
        ths = [t for t in ("eb", "timo") if t in res]
        base = res[ths[0]]
        for i, m in enumerate(base):
            fe = res["eb"][i]["f"] if "eb" in res else None
            ft = res["timo"][i]["f"] if "timo" in res and i < len(res["timo"]) else None
            e = m["energy"]
            self.table.insert("", "end", iid=str(i), values=(
                i + 1, fmt(fe, 6) if fe is not None else "—", fmt(ft, 6) if ft is not None else "—",
                "symmetric" if m["symmetry"] == "sym" else "antisymmetric", m["kind"],
                f"{e[0] * 100:.0f} %", f"{e[1] * 100:.0f} %", f"{e[2] * 100:.0f} %"))
        rows = self.project.section["rows"]
        dy = rows[1]["y"] - rows[0]["y"]
        mass = 2 * sum((a["m"] + b["m"]) / 2 * dy for a, b in zip(rows, rows[1:]))
        info = res["info"][ths[0]]
        missing = info["sym"]["missing"] + info["anti"]["missing"]
        self.note.configure(text=f"Total wing mass: {mass:.3f} kg   ·   double-click a mode to see its shape" +
                                 ("" if missing == 0 else f"   ·   WARNING: {missing} mode(s) may be missing"))

    def _open_mode(self, _event):
        sel = self.table.selection()
        if sel:
            self.app.selected_mode = int(sel[0])
            self.app.select("modes")

    def _export(self):
        res = self.project.modal
        if not res:
            messagebox.showinfo("Export", "Solve first.", parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt", initialfile="frequencies.txt",
                                            filetypes=[("Text file", "*.txt")])
        if not path:
            return
        ths = [t for t in ("eb", "timo") if t in res]
        lines = ["Mode " + " ".join(f"f_{t}(Hz)" for t in ths) + " Symmetry Type"]
        for i, m in enumerate(res[ths[0]]):
            lines.append(f"{i + 1:4d} " + " ".join(f"{res[t][i]['f']:11.4f}" for t in ths) +
                         f" {m['symmetry']} {m['kind'].replace(' ', '_')}")
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.app.set_status(f"Exported {path}")

    def default_explanation(self):
        return modal_explanation()


# ---------------------------------------------------------------- Modal: mode shapes
class ModeShapesPanel(Panel):
    FRAMES = 20

    def __init__(self, parent, app):
        super().__init__(parent, app, "6  Solution › Modal Analysis › Mode Shapes")
        res = self.project.modal
        top = ttk.Frame(self.body)
        top.pack(fill="x", pady=(0, 6))
        self.msg = ttk.Label(self.body, text="", style="Warn.TLabel")
        if not res or self.project.modal_status() == "not calculated":
            self.msg.configure(text="Solve the modal analysis first (Modal Analysis › Frequencies › ▶ Solve).")
            self.msg.pack(anchor="w")
            self.res = None
            return
        if self.project.modal_status() != "ok":
            self.msg.configure(text="Inputs changed since the last solve — these are the old results.")
            self.msg.pack(anchor="w", pady=(0, 6))
        self.res = res
        self.ths = [t for t in ("eb", "timo") if t in res]
        ttk.Label(top, text="Mode").pack(side="left")
        n = len(res[self.ths[0]])
        self.mode = tk.IntVar(value=min(getattr(app, "selected_mode", 0), n - 1) + 1)
        sp = ttk.Spinbox(top, from_=1, to=n, textvariable=self.mode, width=4, command=self._new_mode)
        sp.pack(side="left", padx=6)
        sp.bind("<Return>", lambda e: self._new_mode())
        self.theory = tk.StringVar(value=self.ths[-1])
        if len(self.ths) > 1:
            for t in self.ths:
                ttk.Radiobutton(top, text=THEORY_LABEL[t], value=t, variable=self.theory,
                                command=self._new_mode).pack(side="left", padx=4)
        self.title = ttk.Label(top, text="", style="Value.TLabel")
        self.title.pack(side="left", padx=12)
        self.play_btn = ttk.Button(top, text="❚❚ Pause", command=self._toggle)
        self.play_btn.pack(side="right")
        for text, view in (("Iso", (30, -55)), ("Front", (0, -90)), ("Top", (90, -90)), ("Side", (0, 0))):
            ttk.Button(top, text=text, style="Small.TButton", command=lambda v=view: self._view(v)).pack(
                side="right", padx=2)
        self.plot = PlotArea(self.body, figsize=(10, 5))
        self.plot.pack(fill="both", expand=True)
        self.playing = True
        self.frame = 0
        self.view = (30, -55)
        self._job = None
        self._new_mode()

    def _view(self, v):
        self.view = v
        self._render()

    def _toggle(self):
        self.playing = not self.playing
        self.play_btn.configure(text="❚❚ Pause" if self.playing else "▶ Play")
        if self.playing:
            self._tick()

    def _new_mode(self):
        if self.res is None or self.plot.figure is None:
            return
        n = len(self.res[self.ths[0]])
        k = min(max(int(self.mode.get()) - 1, 0), n - 1)
        m = self.res[self.theory.get()][k]
        self.dofs = beam.mirror_mode(m)
        rows = self.project.section["rows"]
        span = rows[-1]["y"]
        wmax = max(max(abs(w), abs(u)) for w, _, u in self.dofs) or 1.0
        pmax = max(abs(p) for _, p, _ in self.dofs) or 1.0
        self.scale = min(0.1 * span / wmax, math.radians(30) / pmax)
        self.title.configure(text=f"{m['f']:.3f} Hz  ·  {'symmetric' if m['symmetry'] == 'sym' else 'antisymmetric'}"
                                  f"  ·  {m['kind']}")
        self.explain([("h", f"Mode {k + 1}: {m['f']:.3f} Hz ({THEORY_LABEL[self.theory.get()]})"),
                      ("p", f"{'Symmetric' if m['symmetry'] == 'sym' else 'Antisymmetric'} mode. Kinetic energy: "
                            f"vertical bending {m['energy'][0] * 100:.0f} %, torsion {m['energy'][1] * 100:.0f} %, "
                            f"in-plane bending {m['energy'][2] * 100:.0f} %."),
                      ("p", "The amplitude of a mode shape is arbitrary: it is scaled so that the largest "
                            "displacement is 10 % of the half span (or the largest twist 30°). Colour = total "
                            "displacement of the leading and trailing edges.")])
        self.frame = 5  # start near the maximum
        self._render()
        if self.playing and self._job is None:
            self._tick()

    def _render(self):
        if self.res is None or self.plot.figure is None:
            return
        rows = self.project.section["rows"]
        s = self.scale * math.sin(2 * math.pi * self.frame / self.FRAMES)
        y, xl0, xt0, xle, xte, zle, zte = deformed(rows, self.dofs, s)
        step = max(1, len(y) // 160)
        sl = slice(None, None, step)
        vals = [[math.hypot(a - b, z) for a, b, z in zip(xle[sl], xl0[sl], zle[sl])],
                [math.hypot(a - b, z) for a, b, z in zip(xte[sl], xt0[sl], zte[sl])]]
        fig = self.plot.figure
        fig.clear()
        ax = fig.add_subplot(projection="3d")
        vmax = self.scale * max(max(abs(w), abs(u)) for w, _, u in self.dofs) * 1.4 + 1e-12
        zmax = 0.13 * y[-1]
        zle = [max(min(z, zmax), -zmax) for z in zle]
        zte = [max(min(z, zmax), -zmax) for z in zte]
        wing_surface(ax, y[sl], xle[sl], xte[sl], zle[sl], zte[sl], vals, vmin=0.0, vmax=vmax,
                     ref=(y[sl], xl0[sl], xt0[sl]), label="|u| (scaled)", cbar_host=fig)
        ax.view_init(*self.view)
        ax.set_axis_off()
        self.plot.draw()

    def _tick(self):
        self._job = None
        if not self.playing or not self.winfo_exists():
            return
        self.frame = (self.frame + 1) % self.FRAMES
        self._render()
        self._job = self.after(90, self._tick)

    def destroy(self):
        if getattr(self, "_job", None):
            self.after_cancel(self._job)
        super().destroy()


# ---------------------------------------------------------------- Static
class StaticPanel(SolvePanel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "6  Solution › Static Analysis")
        self.add_action("Export CSV…", self._export)
        self.add_action("▶ Solve", self.solve, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, sticky="ew", pady=(0, 6))
        self.summary = ttk.Label(self.body, text="", justify="left")
        self.summary.grid(row=1, column=0, sticky="w", pady=(0, 6))
        self.plot = PlotArea(self.body, figsize=(10, 5))
        self.plot.grid(row=2, column=0, sticky="nsew")
        self.body.rowconfigure(2, weight=1)
        self.body.columnconfigure(0, weight=1)
        self._show()

    def solve(self):
        if self._solve(self.project.run_static, "Static analysis"):
            self.app.set_status("Static analysis done.")
        self._show()

    def _show(self):
        self.status_banner(self.project.static_status(), "Static analysis")
        res = self.project.static
        fig = self.plot.figure
        if not res:
            self.summary.configure(text="")
            return
        ths = [t for t in ("eb", "timo") if t in res]
        lines = []
        for t in ths:
            tip = res[t][-1]
            lines.append(f"{THEORY_LABEL[t]}:  tip deflection w = {tip['w']:.4f} m,  tip twist φ = "
                         f"{math.degrees(tip['phi']):.3f}°,  tip in-plane u = {tip['u'] * 1000:.2f} mm")
        root = res[ths[0]][0]
        lines.append(f"Shear force at the root: {root['F_shear']:.5g} N,  torque at the root: {root['M_t']:.5g} N·m")
        self.summary.configure(text="\n".join(lines))
        if fig is None:
            return
        fig.clear()
        axes = fig.subplots(2, 3, sharex=True)
        y = [n["y"] for n in res[ths[0]]]
        series = [("Deflection w (m)", "w", 1), ("Twist φ (°)", "phi", 180 / math.pi),
                  ("In-plane deflection u (mm)", "u", 1000), ("Shear force (kN)", "F_shear", 1e-3),
                  ("Torque about the shear centre (kN·m)", "M_t", 1e-3), ("Bending slope θ (°)", "theta", 180 / math.pi)]
        for ax, (title, key, k) in zip(axes.flat, series):
            for i, t in enumerate(ths):
                ax.plot(y, [n[key] * k for n in res[t]], color=COLORS[i], lw=1.6, ls="-" if i == 0 else "--",
                        label=THEORY_LABEL[t])
            ax.set_title(title, fontsize=10)
            ax.grid(True, color="#E5E7EB")
        if len(ths) > 1:
            axes[0][0].legend(fontsize=8, frameon=False)
        for ax in axes[1]:
            ax.set_xlabel("span y (m)")
        self.plot.draw()

    def _export(self):
        res = self.project.static
        if not res:
            messagebox.showinfo("Export", "Solve first.", parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".csv", initialfile="static.csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        ths = [t for t in ("eb", "timo") if t in res]
        keys = ["w", "theta", "phi", "u", "psi", "F_shear", "M_t"]
        head = ["y"] + [f"{k}_{t}" for t in ths for k in keys]
        lines = [",".join(head)]
        for i, n in enumerate(res[ths[0]]):
            lines.append(",".join([f"{n['y']:.4f}"] + [f"{res[t][i][k]:.8e}" for t in ths for k in keys]))
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.app.set_status(f"Exported {path}")

    def default_explanation(self):
        return static_explanation()


class DeformationPanel(SolvePanel):
    """Total or directional deformation of the full wing (3D contour + curve along the span)."""

    def __init__(self, parent, app, directional=False):
        title = "Directional Deformation" if directional else "Total Deformation"
        super().__init__(parent, app, f"6  Solution › Static Analysis › {title}")
        self.directional = directional
        self.add_action("▶ Solve", self.solve, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, sticky="ew", pady=(0, 6))
        top = ttk.Frame(self.body)
        top.grid(row=1, column=0, sticky="ew", pady=(0, 4))
        self.theory = tk.StringVar(value="timo")
        self.direction = tk.StringVar(value="Z")
        self.scale = tk.StringVar(value="1")
        ths = [t for t in ("eb", "timo") if self.project.static and t in self.project.static]
        if ths:
            self.theory.set(ths[-1])
        for t in ths:
            ttk.Radiobutton(top, text=THEORY_LABEL[t], value=t, variable=self.theory, command=self._show).pack(
                side="left", padx=4)
        if directional:
            ttk.Label(top, text="   Direction").pack(side="left")
            for d, text in (("X", "X (chordwise)"), ("Y", "Y (spanwise)"), ("Z", "Z (vertical)")):
                ttk.Radiobutton(top, text=text, value=d, variable=self.direction, command=self._show).pack(
                    side="left", padx=4)
        ttk.Label(top, text="   Display scale ×").pack(side="left")
        cb = ttk.Combobox(top, textvariable=self.scale, values=["1", "2", "5", "10"], width=5, state="readonly")
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._show())
        self.summary = ttk.Label(self.body, text="", style="Value.TLabel")
        self.summary.grid(row=2, column=0, sticky="w")
        self.plot = PlotArea(self.body, figsize=(10, 5.2))
        self.plot.grid(row=3, column=0, sticky="nsew")
        self.body.rowconfigure(3, weight=1)
        self.body.columnconfigure(0, weight=1)
        self._show()

    def solve(self):
        if self._solve(self.project.run_static, "Static analysis"):
            self.app.set_status("Static analysis done.")
            self.destroy_and_reopen()

    def destroy_and_reopen(self):
        self.app._show(self.app.current_node)

    def _show(self):
        self.status_banner(self.project.static_status(), "Static analysis")
        res = self.project.static
        fig = self.plot.figure
        if not res or fig is None:
            return
        t = self.theory.get() if self.theory.get() in res else [k for k in ("eb", "timo") if k in res][0]
        rows = self.project.section["rows"]
        dofs = static_dofs(res[t])
        comps = edge_components(rows, dofs)
        y = full_geometry(rows)[0]
        if self.directional:
            d = self.direction.get()
            if d == "X":
                le, te = [c[0] for c in comps], [c[2] for c in comps]
            elif d == "Z":
                le, te = [c[1] for c in comps], [c[3] for c in comps]
            else:
                le, te = [0.0] * len(comps), [0.0] * len(comps)
            label = f"u_{d.lower()} (m)"
        else:
            le = [math.hypot(c[0], c[1]) for c in comps]
            te = [math.hypot(c[2], c[3]) for c in comps]
            label = "|u| (m)"
        allv = le + te
        imax = max(range(len(allv)), key=lambda i: abs(allv[i]))
        where = "leading edge" if imax < len(le) else "trailing edge"
        self.summary.configure(text=f"{THEORY_LABEL[t]}:  max {label.split()[0]} = {allv[imax]:.5g} m at "
                                    f"y = ±{abs(y[imax % len(le)]):.3g} m ({where});  min = {min(allv):.5g} m" +
                                    ("   ·   the beam model has no axial (spanwise) displacement"
                                     if self.directional and self.direction.get() == "Y" else ""))
        k = float(self.scale.get())
        _, xl0, xt0, xle, xte, zle, zte = deformed(rows, dofs, k)
        step = max(1, len(y) // 200)
        sl = slice(None, None, step)
        fig.clear()
        gs = fig.add_gridspec(1, 2, width_ratios=[2.2, 1])
        ax = fig.add_subplot(gs[0, 0], projection="3d")
        wing_surface(ax, y[sl], xle[sl], xte[sl], zle[sl], zte[sl], [le[sl], te[sl]], ref=(y[sl], xl0[sl], xt0[sl]),
                     label=label, cbar_host=fig)
        ax.view_init(25, -55)
        ax.set_title(("Directional deformation " + self.direction.get()) if self.directional else
                     "Total deformation", fontsize=10)
        ax2 = fig.add_subplot(gs[0, 1])
        ax2.plot(y, le, color=COLORS[0], label="leading edge")
        ax2.plot(y, te, color=COLORS[1], ls="--", label="trailing edge")
        ax2.set_xlabel("span y (m)")
        ax2.set_title(label, fontsize=10)
        ax2.grid(True, color="#E5E7EB")
        ax2.legend(fontsize=8, frameon=False)
        self.plot.draw()

    def default_explanation(self):
        return static_explanation()
