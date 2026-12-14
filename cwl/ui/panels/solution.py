"""Step 5 Beam Model and step 6 Solution: loads, modal analysis, static analysis."""
import math
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ... import edition
from ... import beam, fin, plate, solvers, wing
from ...explanations import beam_explanation, modal_explanation, static_explanation
from .. import theme
from ..plots import COLORS, HAVE_MPL, ISO_VIEW, PlotArea, Triad, Wing3D, play_icon
from ..widgets import Banner, FormGrid, AutoScrollbar
from .base import Panel

ERRORS = (beam.BeamError, wing.GeometryError, solvers.SolverError, fin.FinError, plate.PlateError)
THEORY_LABEL = beam.THEORIES


# ---------------------------------------------------------------- helpers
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
        self.mark_up_to_date(status == "ok")


# ---------------------------------------------------------------- 5 Beam Model
class BeamPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Beam Model", scroll=True)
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
                      font=(theme.FAMILY, 9))
        c.create_text(X(-w.span), yc - 30, text=f"y = −{w.span:g} m", anchor="w", fill=theme.TEXT)
        c.create_text(X(w.span), yc - 30, text=f"y = +{w.span:g} m", anchor="e", fill=theme.TEXT)
        self.info.configure(text=f"Elements: {2 * (n - 1)} (dy = {w.dy:g} m), nodes: {2 * n - 1}\n"
                                 f"Degrees of freedom per node: w, θ, φ, u, ψ   ·   total {5 * (2 * n - 1)}")

    def default_explanation(self):
        return beam_explanation(self.project.beam.get("theory", "both"))


# ---------------------------------------------------------------- 6 Solution (overview)
class SolutionPanel(SolvePanel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution")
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
            self.labels[key].configure(text={"ok": "✓ up to date", "inputs changed": "⚡ inputs changed",
                                             "not calculated": "⚡ not solved"}[status],
                                       style="Ok.TLabel" if status == "ok" else "TLabel")
        self.mark_up_to_date(p.modal_status() == "ok" and p.static_status() == "ok")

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
        super().__init__(parent, app, "Loads" if edition().key == "wing" else "Solution › Loads", scroll=True)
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
            loads = beam.evaluate_loads(self.project.loads, w.span, w)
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
    def __init__(self, parent, app, title="Solution › Modal Analysis › Frequencies"):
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
                i + 1, f"{fe:.3f}" if fe is not None else "—", f"{ft:.3f}" if ft is not None else "—",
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
    """Animated mode shape of the full wing (real airfoil, true proportions).

    Every frame is rendered once into an image and then replayed, so the animation is smooth
    even though one 3D rendering takes a few tenths of a second."""
    FRAMES = 24          # frames per period; sin() repeats, so only 13 different images are rendered
    DELAY = 45           # ms between frames
    SOLVE_HINT = "Solve the modal analysis first (Modal Analysis › Frequencies › ▶ Solve)."

    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution › Modal Analysis › Mode Shapes")
        res = self.project.modal
        top = ttk.Frame(self.body)
        top.pack(fill="x", pady=(0, 6))
        self.msg = ttk.Label(self.body, text="", style="Warn.TLabel")
        self._job = self._resize_job = None
        if not res or self.project.modal_status() == "not calculated":
            self.msg.configure(text=self.SOLVE_HINT)
            self.msg.pack(anchor="w")
            self.res = None
            return
        if self.project.modal_status() != "ok":
            self.msg.configure(text="Inputs changed since the last solve — these are the old results.")
            self.msg.pack(anchor="w", pady=(0, 6))
        self.res = res
        self.ths = self._theories(res)
        ttk.Label(top, text="Mode").pack(side="left")
        n = self._mode_count()
        self.mode = tk.IntVar(value=min(getattr(app, "selected_mode", 0), n - 1) + 1)
        sp = ttk.Spinbox(top, from_=1, to=n, textvariable=self.mode, width=4, command=self._new_mode)
        sp.pack(side="left", padx=6)
        sp.bind("<Return>", lambda e: self._new_mode())
        self.theory = tk.StringVar(value=self.ths[-1] if self.ths else "")
        if len(self.ths) > 1:
            for t in self.ths:
                ttk.Radiobutton(top, text=THEORY_LABEL[t], value=t, variable=self.theory,
                                command=self._new_mode).pack(side="left", padx=4)
        self.title = ttk.Label(top, text="", style="Value.TLabel")
        self.title.pack(side="left", padx=12)
        self._icons = {"pause": play_icon("pause"), "play": play_icon("play")}
        self.play_btn = ttk.Button(top, text="Pause", image=self._icons["pause"], compound="left",
                                   command=self._toggle)
        self.play_btn.pack(side="right")

        if not HAVE_MPL:
            ttk.Label(self.body, text="Plots need matplotlib.", style="Error.TLabel").pack(anchor="w")
            self.res = None
            return
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
        self.fig = Figure(dpi=90)
        self.agg = FigureCanvasAgg(self.fig)
        self.screen = tk.Label(self.body, background="#FFFFFF", text="Preparing the animation…")
        ttk.Label(self.body, text="Drag the wing to turn it. Click an axis of the triad to look along it, the ball "
                                  "for the isometric view.", style="Muted.TLabel").pack(side="bottom", anchor="w",
                                                                                         pady=(4, 0))
        self.screen.pack(fill="both", expand=True)
        self.screen.bind("<Configure>", self._resized)
        self.prep_label = tk.Label(self.screen, text="", background="#FFFFFF", foreground=theme.MUTED,
                                   font=(theme.FAMILY, 9), padx=8, pady=3)
        self._prep_job = None
        self.triad = Triad(self.screen, lambda el, az: self._view((el, az)))
        self.triad.place(relx=1.0, rely=1.0, x=-12, y=-6, anchor="se")
        # drag on the picture to turn the wing (the animation is rendered again when the mouse is released)
        self.screen.bind("<ButtonPress-1>", self._drag_start)
        self.screen.bind("<B1-Motion>", self._drag)
        self.screen.bind("<ButtonRelease-1>", self._drag_end)
        self.screen.configure(cursor="fleur")
        self.geom = self._make_geom()
        self.playing = True
        self.frame = self.FRAMES // 4          # start at the largest deflection
        self.view = ISO_VIEW
        self.cache = {}
        self.size = None
        self._new_mode()

    # ------------------------------------------------------------ controls
    def _view(self, v):
        self.view = v
        self.triad.set_view(*v)
        self._restart_frames()

    def _drag_start(self, event):
        self._drag_from = (event.x, event.y, self.view)

    def _drag(self, event):
        if not hasattr(self, "_drag_from"):
            return
        x0, y0, (el, az) = self._drag_from
        el = max(-90.0, min(90.0, el + (event.y - y0) * 0.4))
        az = az - (event.x - x0) * 0.4
        self._drag_view = (el, az)
        self.triad.set_view(el, az)               # the triad follows at once

    def _drag_end(self, _event):
        v = getattr(self, "_drag_view", None)
        self._drag_view = None
        if v is not None:
            self._view(v)

    def _toggle(self):
        self.playing = not self.playing
        self.play_btn.configure(text="Pause" if self.playing else "Play",
                                image=self._icons["pause" if self.playing else "play"])
        if self.playing and self._job is None:
            self._tick()

    def _resized(self, event):
        size = (event.width, event.height)
        if size == self.size or event.width < 50 or event.height < 50:
            return
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(150, lambda: self._set_size(size))

    def _set_size(self, size):
        self._resize_job = None
        self.size = size
        self._restart_frames()

    def _phases(self):
        """The different phase values sin(2 pi k / FRAMES) of one period (13 of the 24 frames)."""
        seen = []
        for k in range(self.FRAMES):
            v = round(math.sin(2 * math.pi * k / self.FRAMES), 6)
            if v not in seen:
                seen.append(v)
        return seen

    def _restart_frames(self):
        """New mode, view or size: show the current frame at once, then render the other frames one by one
        while the program is idle; the animation starts when all of them are ready (smooth from the start)."""
        self.cache.clear()
        if getattr(self, "_prep_job", None):
            self.after_cancel(self._prep_job)
        self._prep_job = None
        self._show_frame()
        if self.size is not None:
            self._prep_job = self.after(20, self._prepare_step)

    def _prepare_step(self):
        self._prep_job = None
        if not self.winfo_exists() or self.size is None:
            return
        todo = [v for v in self._phases() if v not in self.cache]
        if not todo:
            self.prep_label.place_forget()
            return
        n = len(self._phases())
        self.prep_label.configure(text=f"Preparing the animation… {n - len(todo) + 1}/{n}")
        self.prep_label.place(x=10, y=8)
        self._image(todo[0])
        self._prep_job = self.after(1, self._prepare_step)

    def _ready(self):
        return all(v in self.cache for v in self._phases())

    # ------------------------------------------------------------ the results shown (beam model of the wing)
    def _theories(self, res):
        return [t for t in ("eb", "timo") if t in res]

    def _mode_count(self):
        return len(self.res[self.ths[0]])

    def _make_geom(self):
        return Wing3D(self.project.section["rows"], self.project.wing().airfoil)

    def _new_mode(self):
        if self.res is None:
            return
        n = self._mode_count()
        k = min(max(int(self.mode.get()) - 1, 0), n - 1)
        self._mode_setup(k)
        import numpy as np
        Xp, Zp, ux, uz = self.geom.shape(self.dofs, self.scale)
        Xm, Zm, _, _ = self.geom.shape(self.dofs, -self.scale)
        self.vmax = float(np.hypot(ux, uz).max()) or 1e-12
        self.lims = self.geom.limits(np.concatenate([Xp, Xm]), np.concatenate([Zp, Zm]))
        self.extremes = [(Xp, Zp), (Xm, Zm)]
        self.explain(self._mode_text)
        self._restart_frames()
        if self.playing and self._job is None:
            self._job = self.after(self.DELAY, self._tick)

    def _mode_setup(self, k):
        """Sets dofs, legend, scale, the title and the explanation of mode k."""
        m = self.res[self.theory.get()][k]
        self.dofs = beam.mirror_mode(m)
        self.legend = (f"Mode {k + 1}", ["Type: Total Deformation", f"Frequency: {m['f']:.3f} Hz"], "scaled")
        rows = self.project.section["rows"]
        span = rows[-1]["y"]
        wmax = max(max(abs(w), abs(u)) for w, _, u in self.dofs) or 1.0
        pmax = max(abs(p) for _, p, _ in self.dofs) or 1.0
        self.scale = min(0.1 * span / wmax, math.radians(30) / pmax)
        self.title.configure(text=f"{m['f']:.3f} Hz  ·  {'symmetric' if m['symmetry'] == 'sym' else 'antisymmetric'}"
                                  f"  ·  {m['kind']}")
        self._mode_text = ([("h", f"Mode {k + 1}: {m['f']:.3f} Hz ({THEORY_LABEL[self.theory.get()]})"),
                      ("p", f"{'Symmetric' if m['symmetry'] == 'sym' else 'Antisymmetric'} mode. Kinetic energy: "
                            f"vertical bending {m['energy'][0] * 100:.0f} %, torsion {m['energy'][1] * 100:.0f} %, "
                            f"in-plane bending {m['energy'][2] * 100:.0f} %."),
                      ("p", "The wing is drawn at its true proportions with the real airfoil. The amplitude of "
                            "a mode shape is arbitrary: it is scaled so that the largest displacement is 10 % of "
                            "the half span (or the largest twist 30°). Colour = total displacement.")])

    # ------------------------------------------------------------ rendering
    def _image(self, s):
        """Image of the wing at the phase value s = sin(2 pi t / T), rendered once and cached."""
        key = round(s, 6)
        if key in self.cache:
            return self.cache[key]
        import numpy as np
        from PIL import Image, ImageTk
        w, h = self.size
        self.fig.set_size_inches(w / self.fig.dpi, h / self.fig.dpi)
        X, Z, ux, uz = self.geom.shape(self.dofs, self.scale * s)
        self.geom.draw(self.fig, X, Z, np.hypot(ux, uz), 0.0, self.vmax, self.legend, view=self.view,
                       lims=self.lims, fit_to=self.extremes)
        self.triad.place_configure(x=-int(max(6, (self.geom.legend_px - Triad.SIZE) / 2)))
        tk.Misc.lift(self.triad)
        self.agg.draw()
        img = Image.frombuffer("RGBA", self.agg.get_width_height(), self.agg.buffer_rgba(), "raw", "RGBA", 0, 1)
        photo = ImageTk.PhotoImage(img)
        self.cache[key] = photo
        return photo

    def _show_frame(self):
        if self.res is None or self.size is None or not self.winfo_exists():
            return
        photo = self._image(math.sin(2 * math.pi * self.frame / self.FRAMES))
        self.screen.configure(image=photo, text="")

    def _tick(self):
        self._job = None
        if not self.playing or not self.winfo_exists():
            return
        if self._ready():                       # wait until every frame is rendered
            self.frame = (self.frame + 1) % self.FRAMES
            self._show_frame()
        self._job = self.after(self.DELAY, self._tick)

    def on_hidden(self):
        for name in ("_job", "_prep_job"):  # no animation and no rendering while the page is not on screen
            job = getattr(self, name, None)
            if job:
                self.after_cancel(job)
            setattr(self, name, None)

    def on_shown(self):
        super().on_shown()
        if getattr(self, "res", None) is None:
            return
        if getattr(self, "_mode_text", None):
            self.explain(self._mode_text)
        if self.playing and self._job is None:
            self._job = self.after(self.DELAY, self._tick)
        if self.size is not None and not self._ready() and self._prep_job is None:
            self._prep_job = self.after(20, self._prepare_step)

    def destroy(self):
        for job in (self._job, self._resize_job, getattr(self, "_prep_job", None)):
            if job:
                self.after_cancel(job)
        self._job = self._resize_job = None
        super().destroy()


# ---------------------------------------------------------------- Static
class StaticPanel(SolvePanel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution › Static Analysis")
        self.add_action("Export CSV…", self._export)
        self.add_action("▶ Solve", self.solve, accent=True)
        self.summary = ttk.Label(self.body, text="", justify="left")
        self.summary.grid(row=0, column=0, sticky="nw", pady=(0, 6))
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=1, sticky="ne", padx=(12, 0))
        self.status_banner(self.project.static_status(), "Static analysis")
        self.plot = PlotArea(self.body, figsize=(10, 5))
        self.plot.grid(row=1, column=0, columnspan=2, sticky="nsew")
        self.body.rowconfigure(1, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.after_shown(self._show)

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
    """Total or directional (X, Y, Z) deformation of the full wing: 3D wing with the real airfoil
    at true proportions, coloured by the displacement."""
    TITLES = {"total": "Total Deformation", "X": "X Deformation (chordwise)", "Y": "Y Deformation (spanwise)",
              "Z": "Z Deformation (vertical)"}

    def __init__(self, parent, app, direction="total"):
        super().__init__(parent, app, f"Solution › Static Analysis › {self.TITLES[direction]}")
        self.direction = direction
        self.add_action("▶ Solve", self.solve, accent=True)
        top = ttk.Frame(self.body)
        top.grid(row=1, column=0, sticky="ew", pady=(0, 4))
        self.banner = Banner(top)           # message strip on the right of the controls: the plot keeps the height
        self.banner.pack(side="right")
        self.status_banner(self.project.static_status(), "Static analysis")
        self.theory = tk.StringVar(value="timo")
        self.scale = tk.StringVar(value="1")
        ths = [t for t in ("eb", "timo") if self.project.static and t in self.project.static]
        if ths:
            self.theory.set(ths[-1])
        for t in ths:
            ttk.Radiobutton(top, text=THEORY_LABEL[t], value=t, variable=self.theory, command=self._show).pack(
                side="left", padx=4)
        ttk.Label(top, text="   Display scale ×").pack(side="left")
        cb = ttk.Combobox(top, textvariable=self.scale, values=["1", "2", "5", "10", "20", "50", "100"], width=5, state="readonly")
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._show())
        self.summary = ttk.Label(self.body, text="", style="Value.TLabel")
        self.summary.grid(row=2, column=0, sticky="w")
        self.plot = PlotArea(self.body, figsize=(10, 5.2), toolbar=False)
        self.plot.grid(row=3, column=0, sticky="nsew")
        self.view = ISO_VIEW
        if self.plot.figure is not None:
            self.triad = Triad(self.plot, self._set_view)
            self.triad.place(relx=1.0, rely=1.0, x=-12, y=-6, anchor="se")
            self.plot.figure.canvas.mpl_connect("motion_notify_event", self._mouse_rotated)
            self.plot.figure.canvas.mpl_connect("button_release_event", self._mouse_released)
            ttk.Label(self.body, text="Drag to rotate. Click an axis of the triad to look "
                                      "along it, the ball for the isometric view.", style="Muted.TLabel").grid(
                row=4, column=0, sticky="w", pady=(4, 0))
        self.body.rowconfigure(3, weight=1)
        self.body.columnconfigure(0, weight=1)
        self.geom = None
        self.after_shown(self._show)

    def solve(self):
        if self._solve(self.project.run_static, "Static analysis"):
            self.app.set_status("Static analysis done.")
            self.destroy_and_reopen()

    def destroy_and_reopen(self):
        self.app._show(self.app.current_node)

    def _show(self):
        import numpy as np
        self.status_banner(self.project.static_status(), "Static analysis")
        res = self.project.static
        fig = self.plot.figure
        if not res or fig is None:
            return
        t = self.theory.get() if self.theory.get() in res else [k for k in ("eb", "timo") if k in res][0]
        rows = self.project.section["rows"]
        if self.geom is None:
            self.geom = Wing3D(rows, self.project.wing().airfoil)
        dofs = static_dofs(res[t])
        _, _, ux, uz = self.geom.shape(dofs, 1.0)                 # true displacements
        d = self.direction
        if d == "X":
            V, label = ux, "u_x (m)"
        elif d == "Z":
            V, label = uz, "u_z (m)"
        elif d == "Y":
            V, label = np.zeros_like(ux), "u_y (m)"
        else:
            V, label = np.hypot(ux, uz), "|u| (m)"
        i, j = np.unravel_index(np.argmax(np.abs(V)), V.shape)
        self.summary.configure(text=f"{THEORY_LABEL[t]}:  largest {label.split()[0]} = {V[i, j]:.5g} m at "
                                    f"y = ±{abs(self.geom.y[j]):.3g} m;  range {V.min():.4g} … {V.max():.4g} m" +
                                    ("   ·   the beam model has no axial (spanwise) displacement" if d == "Y" else "") +
                                    (f"   ·   shape drawn × {self.scale.get()}" if self.scale.get() != "1" else ""))
        # deformed shape of this result only: X moves the wing chordwise, Z vertically, total both
        k = float(self.scale.get())
        _, _, ux_k, uz_k = self.geom.shape(dofs, k)
        X = self.geom.X0 + (ux_k if d in ("total", "X") else 0.0)
        Z = self.geom.Z0 + (uz_k if d in ("total", "Z") else 0.0)
        vmin, vmax = float(V.min()), float(V.max())
        name = {"total": "Total Deformation", "X": "X Deformation", "Y": "Y Deformation", "Z": "Z Deformation"}[d]
        typ = "Total Deformation" if d == "total" else f"Directional Deformation ({d} Axis)"
        self.ax = self.geom.draw(fig, X, Z, V, vmin, vmax, (name, [f"Type: {typ}"], "m"), view=self.view)
        self.triad.place_configure(x=-int(max(6, (self.geom.legend_px - Triad.SIZE) / 2)))
        tk.Misc.lift(self.triad)
        self.plot.draw()

    def _set_view(self, elev, azim):
        self.view = (elev, azim)
        if getattr(self, "ax", None) is not None:
            self.geom.fit(self.ax, self.view)
            self.plot.draw()

    def _mouse_rotated(self, event):
        ax = getattr(self, "ax", None)
        if ax is not None and event.button is not None:
            self.view = (ax.elev, ax.azim)
            self.triad.set_view(ax.elev, ax.azim)

    def _mouse_released(self, _event):
        ax = getattr(self, "ax", None)
        if ax is not None and (ax.elev, ax.azim) != getattr(self, "_fitted_view", None):
            self.view = (ax.elev, ax.azim)
            self.geom.fit(ax, self.view)          # the whole wing in view again after a rotation
            self._fitted_view = self.view
            self.plot.draw()

    def default_explanation(self):
        return static_explanation()
