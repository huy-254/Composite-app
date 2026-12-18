"""Safety Factor (Tsai-Hill, buckling, von Mises) and Ply Detail."""
import math
import tkinter as tk
from tkinter import ttk

from ... import strength
from .. import theme
from ..plots import COLORS, PlotArea
from ..widgets import Banner, fmt, AutoScrollbar
from .base import Panel
from .solution import SolvePanel

SF_CAP = 10.0
GROUP_COLORS = ["#2563EB", "#EA580C", "#059669", "#7C3AED", "#0891B2", "#DB2777"]  # strength.GROUPS   # safety factors above this are drawn at the top of the plot


def _sf(f):
    return strength.safety_factor(f)


class SafetyFactorPanel(SolvePanel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution › Static Analysis › Safety Factor")
        self.add_action("Open Ply Detail", self._open_detail)
        self.add_action("▶ Solve", self.solve, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        self.status_banner(self.project.static_status(), "Static analysis")
        self.summary = ttk.Label(self.body, text="", justify="left")
        self.summary.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 6))
        nb = ttk.Notebook(self.body)
        nb.grid(row=2, column=0, columnspan=2, sticky="nsew")
        self.body.rowconfigure(2, weight=1)
        self.body.columnconfigure(0, weight=1)
        th = ttk.Frame(nb)
        nb.add(th, text="Tsai-Hill safety factor")
        side = ttk.Frame(th, padding=(10, 6, 6, 6))
        side.pack(side="right", fill="y")
        self.plot = PlotArea(th, figsize=(9, 4.6))
        self.plot.pack(side="left", fill="both", expand=True)
        ttk.Label(side, text="Show", style="Section.TLabel").pack(anchor="w", pady=(0, 4))
        self.shown = []
        for i, (name, _) in enumerate(strength.GROUPS):
            v = tk.BooleanVar(value=True)
            row = ttk.Frame(side)
            row.pack(anchor="w", pady=1)
            tk.Label(row, text="━━", fg=GROUP_COLORS[i], bg=theme.BG).pack(side="left")
            ttk.Checkbutton(row, text=name, variable=v, command=self._replot).pack(side="left", padx=(2, 0))
            self.shown.append(v)
        self.sel_info = ttk.Label(side, text="Click a curve to select\na section.", justify="left",
                                  style="Muted.TLabel")
        self.sel_info.pack(anchor="w", pady=(16, 0))
        self.selected = None          # (station index, check index) picked on the plot
        self.plot_b = PlotArea(nb, figsize=(10, 4.6))
        nb.add(self.plot_b, text="Buckling")
        self.plot_v = PlotArea(nb, figsize=(10, 4.6))
        nb.add(self.plot_v, text="von Mises / stresses")
        tframe = ttk.Frame(nb)
        nb.add(tframe, text="Table")
        cols = [("check", "Check", 230), ("sf", "Min SF", 80), ("f", "Max Tsai-Hill f", 110), ("y", "at y (m)", 80),
                ("ply", "Ply", 50)]
        self.table = ttk.Treeview(tframe, columns=[c[0] for c in cols], show="headings", style="Table.Treeview")
        for key, text, width in cols:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="w" if key == "check" else "e")
        self.table.pack(fill="both", expand=True)
        self.table.bind("<Double-1>", self._table_open)
        ttk.Label(self.body, text="Click a curve to select a section, then press Open Ply Detail (or double-click a table "
                                  "row). Without a selection the critical ply is opened.",
                  style="Muted.TLabel").grid(
            row=3, column=0, sticky="w", pady=(4, 0))
        self.after_shown(self._show)

    def solve(self):
        if self._solve(self.project.run_static, "Static analysis"):
            self.app.set_status("Static analysis and safety factors done.")
        self._show()

    def _res(self):
        st = self.project.static
        return st.get("strength") if st else None

    def _show(self):
        self.status_banner(self.project.static_status(), "Static analysis")
        res = self._res()
        self.table.delete(*self.table.get_children())
        if not res:
            self.summary.configure(text="")
            return
        sf, r, k = strength.critical(res)
        self.crit = (r, k)
        bs = min((_sf(x["buckling_skin"]), x["y"]) for x in res)
        br = min((_sf(x["buckling_rib"]), x["y"]) for x in res)
        verdict = "FAILS (SF < 1)" if sf < 1 else "OK (SF ≥ 1)"
        self.summary.configure(text=f"Minimum Tsai-Hill safety factor: {sf:.3f}  —  {strength.CHECKS[k][0]}, "
                                    f"ply {r['ply'][k]}, at y = {r['y']:.2f} m   ·   {verdict}\n"
                                    f"Buckling safety factor: skin panels {fmt(bs[0], 4)} at y = {bs[1]:.2f} m,  "
                                    f"ribs {fmt(br[0], 4)} at y = {br[1]:.2f} m")
        for k2, (label, comp) in enumerate(strength.CHECKS):
            worst = max(res, key=lambda x: x["f"][k2])
            if worst["f"][k2] <= 0:
                continue
            self.table.insert("", "end", iid=str(k2), values=(label, fmt(_sf(worst["f"][k2]), 4),
                                                              fmt(worst["f"][k2], 4), f"{worst['y']:.2f}",
                                                              worst["ply"][k2]))
        self._plots(res)

    def _plots(self, res):
        self._plot_th(res)
        self._plot_others(res)

    def _plot_th(self, res):
        y = [r["y"] for r in res]
        self.curves = {}
        fig = self.plot.figure
        if fig is not None:
            fig.clear()
            ax = fig.add_subplot()
            # vertical range: up to SF 10, or more when even the weakest ply is far above that (light loads)
            cap = max(SF_CAP, 10.0 * math.ceil(3.0 * _sf(self.crit[0]["f"][self.crit[1]]) / 10.0))
            for i, (name, idx) in enumerate(strength.GROUPS):
                if not self.shown[i].get():
                    continue
                vals = [min(cap, min((_sf(r["f"][k]) for k in idx if r["f"][k] > 0), default=cap))
                        for r in res]
                self.curves[i] = vals
                ax.plot(y, vals, color=GROUP_COLORS[i], lw=1.6, label=name)
            ax.axhline(1.0, color="#DC2626", ls="--", lw=1)
            ax.text(y[-1], 1.03, "SF = 1", color="#B91C1C", ha="right", va="bottom", fontsize=9)
            r, k = self.crit
            sf_min = _sf(r["f"][k])
            ax.plot([r["y"]], [sf_min], "o", mfc="none", mec="#111827", ms=12, mew=2)
            ax.annotate(f"min SF {sf_min:.3f}", (r["y"], sf_min), xytext=(12, -16), textcoords="offset points",
                        fontsize=9, fontweight="bold", color="#111827")
            if self.selected is not None:
                si, sk = self.selected
                sf_sel = min(cap, _sf(res[si]["f"][sk]))
                ax.plot([res[si]["y"]], [sf_sel], "D", color="#111827", ms=7)
                ax.annotate("selected", (res[si]["y"], sf_sel), xytext=(10, 8), textcoords="offset points",
                            fontsize=9, color="#111827")
            top = max([max(v) for v in self.curves.values()] + [3.0])
            ax.set_ylim(0, min(cap, 1.1 * top))
            ax.set_xlabel("span y (m)")
            ax.set_ylabel("minimum safety factor 1/f")
            ax.set_title("Tsai-Hill safety factor of each part (lowest ply)", fontsize=10)
            ax.grid(True, color="#E5E7EB")      # no legend: the Show list on the right gives the colours
            if not getattr(self, "_connected", False):
                fig.canvas.mpl_connect("button_press_event", self._click)
                self._connected = True
            self.plot.draw()

    def _plot_others(self, res):
        y = [r["y"] for r in res]
        fig = self.plot_b.figure
        if fig is not None:
            fig.clear()
            ax = fig.add_subplot()
            for i, (key, name) in enumerate((("buckling_skin", "skin panels between ribs"),
                                             ("buckling_rib", "rib webs"))):
                ax.plot(y, [min(SF_CAP, _sf(r[key])) for r in res], color=COLORS[i], lw=1.6, label=name)
            ax.axhline(1.0, color="#DC2626", ls="--", lw=1)
            ax.set_ylim(0, SF_CAP)
            ax.set_xlabel("span y (m)")
            ax.set_ylabel("N_cr / N")
            ax.set_title("Buckling safety factor (simply supported orthotropic plate)", fontsize=10)
            ax.grid(True, color="#E5E7EB")
            ax.legend(fontsize=8, frameon=False)
            self.plot_b.draw()
        fig = self.plot_v.figure
        if fig is not None:
            fig.clear()
            a1, a2 = fig.subplots(1, 2)
            for i, (key, name) in enumerate((("vm_skin_u", "skin upper"), ("vm_skin_l", "skin lower"),
                                             ("vm_cap_1_u", "front cap upper"), ("vm_cap_1_l", "front cap lower"),
                                             ("vm_cap_2_u", "rear cap upper"), ("vm_rib_front", "rib"))):
                a1.plot(y, [r[key] / 1e6 for r in res], color=COLORS[i % len(COLORS)], lw=1.4, label=name)
            a1.set_title("von Mises stress (MPa)", fontsize=10)
            a1.legend(fontsize=7, frameon=False)
            a1.grid(True, color="#E5E7EB")
            a1.set_xlabel("span y (m)")
            a2.plot(y, [r["M_b"] / 1e3 for r in res], color=COLORS[0], label="bending moment (kN·m)")
            a2.plot(y, [r["F_shear"] / 1e3 for r in res], color=COLORS[1], label="shear force incl. taper (kN)")
            a2.plot(y, [r["M_t"] / 1e3 for r in res], color=COLORS[2], label="torque incl. taper (kN·m)")
            a2.set_title("Section loads used for the stresses", fontsize=10)
            a2.legend(fontsize=7, frameon=False)
            a2.grid(True, color="#E5E7EB")
            a2.set_xlabel("span y (m)")
            self.plot_v.draw()

    def _replot(self):
        res = self._res()
        if res and hasattr(self, "crit"):          # the plot is drawn just after the page appears
            self._plot_th(res)

    def _click(self, event):
        """Select the point of the nearest shown curve (does not leave this page)."""
        res = self._res()
        if not res or event.xdata is None or event.inaxes is None or event.button != 1 or self.plot.navigating():
            return
        if not self.curves:
            return
        i = min(range(len(res)), key=lambda j: abs(res[j]["y"] - event.xdata))
        g = min(self.curves, key=lambda gi: abs(self.curves[gi][i] - event.ydata))
        r = res[i]
        idx = strength.GROUPS[g][1]
        k = max(idx, key=lambda j: r["f"][j])
        self.selected = (i, k)
        sf = _sf(r["f"][k])
        self.sel_info.configure(text=f"Selected:\n{strength.CHECKS[k][0]}\ny = {r['y']:.2f} m\n"
                                     f"SF = {fmt(sf, 4)}, ply {r['ply'][k]}", style="TLabel")
        self._plot_th(res)

    def _table_open(self, _event):
        sel = self.table.selection()
        res = self._res()
        if sel and res:
            k = int(sel[0])
            i = max(range(len(res)), key=lambda j: res[j]["f"][k])
            self.app.detail_target = (i, k)
            self.app.select("plydetail")

    def _open_detail(self):
        res = self._res()
        if res:
            if self.selected is not None:
                self.app.detail_target = self.selected
            else:
                r, k = self.crit
                self.app.detail_target = (res.index(r), k)
        self.app.select("plydetail")

    def default_explanation(self):
        return [("h", "Safety factor"),
                ("p", "For every part of the section (skin, spar webs, spar caps, side caps, ribs) the mean stresses "
                      "are found from the bending moment, the shear force and the torque. The laminate strain gives "
                      "the stress in every ply along its fibres (σ1), across them (σ2) and in shear (τ12):"),
                ("f", "f = √[(σ1/X)² − σ1·σ2/X² + (σ2/Y)² + (τ12/S)²]      (Tsai-Hill)"),
                ("f", "SF = 1 / f       SF < 1: the ply fails (first-ply failure)"),
                ("p", "X, Y = tensile or compressive strength along / across the fibres (by the sign of the stress), "
                      "S = shear strength. Buckling: SF = N_cr / N of the skin panel between two ribs and of the rib "
                      "web, as simply supported orthotropic plates.")]


class PlyDetailPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Solution › Safety Factor › Ply Detail")
        st = self.project.static
        self.res = st.get("strength") if st else None
        if not self.res:
            ttk.Label(self.body, text="Solve the static analysis first (Static Analysis or Safety Factor › ▶ Solve).",
                      style="Warn.TLabel").pack(anchor="w")
            return
        if self.project.static_status() != "ok":
            ttk.Label(self.body, text="Inputs changed since the last solve — solve again for current results.",
                      style="Warn.TLabel").pack(anchor="w", pady=(0, 6))
        target = getattr(app, "detail_target", None)
        if target is None:
            _, r, k = strength.critical(self.res)
            target = (self.res.index(r), k)
        self.index, check = target
        top = ttk.Frame(self.body)
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top, text="Section y (m)").pack(side="left")
        self.y_var = tk.StringVar(value=f"{self.res[self.index]['y']:.2f}")
        ys = [f"{r['y']:.2f}" for r in self.res]
        cy = ttk.Combobox(top, textvariable=self.y_var, values=ys, width=8)
        cy.pack(side="left", padx=6)
        cy.bind("<<ComboboxSelected>>", lambda e: self._set_station(cy.current()))
        cy.bind("<Return>", lambda e: self._typed_y())
        ttk.Label(top, text="   Part").pack(side="left")
        self.labels = [c[0] for c in strength.CHECKS]
        self.check_var = tk.StringVar(value=self.labels[check])
        cc = ttk.Combobox(top, textvariable=self.check_var, values=self.labels, state="readonly", width=28)
        cc.pack(side="left", padx=6)
        cc.bind("<<ComboboxSelected>>", lambda e: self._fill())
        self.info = ttk.Label(self.body, text="", justify="left")
        self.info.pack(anchor="w", pady=(0, 6))
        main = ttk.Frame(self.body)
        main.pack(fill="both", expand=True)
        cols = [("n", "Ply", 45), ("mat", "Material", 75), ("ang", "Angle (°)", 70), ("s1", "σ1 (MPa)", 90),
                ("s2", "σ2 (MPa)", 90), ("t12", "τ12 (MPa)", 90), ("f", "Tsai-Hill f", 90), ("sf", "SF = 1/f", 80)]
        tf = ttk.Frame(main)
        tf.pack(side="left", fill="both", expand=True)
        self.table = ttk.Treeview(tf, columns=[c[0] for c in cols], show="headings", style="Table.Treeview")
        for key, text, width in cols:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="w" if key == "mat" else "e")
        sb = AutoScrollbar(tf, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=sb.set)
        self.table.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.table.tag_configure("worst", background="#FEE2E2")
        self.plot = PlotArea(main, figsize=(3.6, 4.2), toolbar=False)
        self.plot.pack(side="left", fill="y", padx=(10, 0))
        self.detail = None
        self.after_shown(lambda: self._set_station(self.index))

    def _typed_y(self):
        try:
            y = float(self.y_var.get())
        except ValueError:
            return
        self._set_station(min(range(len(self.res)), key=lambda j: abs(self.res[j]["y"] - y)))

    def _set_station(self, index):
        if index < 0:
            return
        self.index = index
        self.y_var.set(f"{self.res[index]['y']:.2f}")
        try:
            self.detail = self.project.ply_detail(index)
        except Exception as e:  # noqa: BLE001 - show any solver problem in the panel
            self.info.configure(text=str(e), style="Error.TLabel")
            return
        self._fill()

    def _fill(self):
        if not self.detail:
            return
        k = self.labels.index(self.check_var.get())
        chk = self.detail[k]
        self.table.delete(*self.table.get_children())
        layers = chk["layers"]
        if not layers:
            self.info.configure(text="This part does not exist at this section (no skin reinforcement in this zone).",
                                style="TLabel")
            self._bar([])
            return
        worst = max(range(len(layers)), key=lambda i: layers[i]["f"])
        for i, l in enumerate(layers):
            self.table.insert("", "end", values=(i + 1, "foam core" if l["core"] else "UD AS4", f"{l['angle']:g}",
                                                 f"{l['s1'] / 1e6:.4g}", f"{l['s2'] / 1e6:.4g}", f"{l['t12'] / 1e6:.4g}",
                                                 f"{l['f']:.4f}", fmt(_sf(l["f"]), 4)),
                              tags=("worst",) if i == worst else ())
        sx, sy, txy = chk["stress"]
        ex, ey, gxy = chk["strain"]
        r = self.res[self.index]
        self.info.configure(style="TLabel", text=(
            f"{chk['label']} at y = {r['y']:.2f} m:  laminate stresses σx = {sx / 1e6:.4g} MPa, σy = {sy / 1e6:.4g} MPa, "
            f"τxy = {txy / 1e6:.4g} MPa\nMost loaded ply: {worst + 1} ({layers[worst]['angle']:g}°), "
            f"f = {layers[worst]['f']:.4f}, SF = {fmt(_sf(layers[worst]['f']), 4)}"))
        self._bar(layers, worst)
        self.explain([
            ("h", f"{chk['label']}, y = {r['y']:.2f} m"),
            ("p", "1. Mean stresses of the part (bending σx, shear τxy, rib/spar compression σy):"),
            ("f", f"σx = {sx / 1e6:.4g} MPa,  σy = {sy / 1e6:.4g} MPa,  τxy = {txy / 1e6:.4g} MPa"),
            ("p", "2. Laminate strain  ε = S·σ  with S = (A/t)⁻¹:"),
            ("f", f"εx = {ex:.4e},  εy = {ey:.4e},  γxy = {gxy:.4e}"),
            ("p", "3. Rotate the strain to each ply's fibre axes and multiply by the ply stiffness Q: σ1, σ2, τ12."),
            ("p", "4. Tsai-Hill index f of each ply; the safety factor of the part is 1/f of its worst ply:"),
            ("f", "f = √[(σ1/X)² − σ1·σ2/X² + (σ2/Y)² + (τ12/S)²]"),
        ])

    def _bar(self, layers, worst=None):
        fig = self.plot.figure
        if fig is None:
            return
        fig.clear()
        ax = fig.add_subplot()
        if layers:
            n = len(layers)
            colors = ["#9CA3AF" if l["core"] else ("#DC2626" if i == worst else "#2563EB") for i, l in enumerate(layers)]
            ax.barh(range(1, n + 1), [l["f"] for l in layers], color=colors, height=0.8)
            ax.axvline(1.0, color="#DC2626", ls="--", lw=1)
            ax.set_ylim(n + 0.5, 0.5)
            ax.set_xlabel("Tsai-Hill f")
            ax.set_ylabel("ply")
            ax.set_xlim(0, max(1.1, max(l["f"] for l in layers) * 1.1))
            ax.set_title("f per ply (red = worst)", fontsize=9)
            ax.grid(True, axis="x", color="#E5E7EB")
        self.plot.draw()
