"""Step 3 - Wing Geometry: planform, airfoil and ribs."""
import tkinter as tk
from tkinter import ttk

from ... import wing
from .. import theme
from ..widgets import FormGrid, fmt
from .base import Panel

SPAR = "#C2410C"
RIB = "#9CA3AF"
CLAMP = "#7C3AED"
ZONE_FILL = ["#EFF6FF", "#F0FDF4", "#FEFCE8"]


def draw_planform(c, w, highlight_ribs=False, legend=True):
    """Top view of the half wing on a tk Canvas: root on the left, leading edge at the top.
    Returns (X, Y, lead): canvas x of a span position y, canvas y of a chordwise distance from
    the root leading edge, and the leading-edge offset lead(y)."""
    c.delete("all")
    W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 120)
    pad_l, pad_r, pad_t, pad_b = (40, 30, 26, 46) if legend else (40, 30, 22, 26)
    depth = max(w.root, w.le + w.tip)
    k = min((W - pad_l - pad_r) / w.span, (H - pad_t - pad_b) / depth)
    X = lambda y: pad_l + y * k
    lead = lambda y: 0.0 if y <= w.inner else w.le * (y - w.inner) / (w.span - w.inner)
    Y = lambda v: pad_t + v * k

    def outline(y0, y1):
        ys = [y0, y1]
        if y0 < w.inner < y1:
            ys = [y0, w.inner, y1]
        top = [(X(y), Y(lead(y))) for y in ys]
        bot = [(X(y), Y(lead(y) + w.chord(y))) for y in reversed(ys)]
        return [v for p in top + bot for v in p]

    # structural zones (fixed in the sample wing)
    limits = [0.0, min(wing.ZONE_LIMITS[0], w.span), min(wing.ZONE_LIMITS[1], w.span), w.span]
    for i in range(3):
        if limits[i + 1] > limits[i]:
            c.create_polygon(*outline(limits[i], limits[i + 1]), fill=ZONE_FILL[i], outline="")
            c.create_text((X(limits[i]) + X(limits[i + 1])) / 2, pad_t - 12, text=["Zone 1", "Zone 2", "Outer"][i],
                          fill=theme.MUTED, font=("TkDefaultFont", 8))
    for y in w.ribs:
        if y <= w.span:
            c.create_line(X(y), Y(lead(y)), X(y), Y(lead(y) + w.chord(y)),
                          fill="#2563EB" if highlight_ribs else RIB, width=2 if highlight_ribs else 1)
    ys = [0.0, w.inner, w.span]
    for frac in (w.fs, w.rs):
        c.create_line(*[v for y in ys for v in (X(y), Y(lead(y) + frac * w.chord(y)))], fill=SPAR, width=2)
    c.create_polygon(*outline(0.0, w.span), fill="", outline=theme.TEXT, width=2)
    c.create_line(X(w.inner), pad_t - 4, X(w.inner), Y(depth) + 6, fill=theme.MUTED, dash=(4, 3))
    c.create_line(X(w.clamp), pad_t - 4, X(w.clamp), Y(depth) + 6, fill=CLAMP, width=2)
    base = Y(depth) + 20
    c.create_text(X(0), base, text="root", anchor="w", fill=theme.TEXT, font=("TkDefaultFont", 9))
    c.create_text(X(w.inner), base, text=f"{fmt(w.inner, 4)} m", fill=theme.TEXT, font=("TkDefaultFont", 9))
    c.create_text(X(w.span), base, text=f"tip  {fmt(w.span, 4)} m", anchor="e", fill=theme.TEXT,
                  font=("TkDefaultFont", 9))
    if legend:
        items = [("— spars", SPAR), ("— ribs", "#2563EB" if highlight_ribs else RIB), ("| clamp", CLAMP),
                 ("- - end of constant-chord section", theme.MUTED)]
        x = pad_l
        for text, color in items:
            item = c.create_text(x, H - 8, text=text, anchor="w", fill=color, font=("TkDefaultFont", 9))
            x = c.bbox(item)[2] + 18
    c.create_text(W - 6, 6, text="true scale", anchor="ne", fill=theme.MUTED, font=("TkDefaultFont", 8))
    return X, Y, lead


def draw_error(c, text):
    c.delete("all")
    W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 120)
    c.create_rectangle(10, 10, W - 10, H - 10, fill=theme.ERROR_BG, outline=theme.ERROR)
    c.create_text(W / 2, H / 2, text=text, fill=theme.ERROR, width=W - 60, font=("TkDefaultFont", 11))


class GeometryPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "3  Wing Geometry", scroll=True)
        g = self.project.geometry
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="nsew")
        self.body.columnconfigure(1, weight=1)

        groups = [("PLANFORM", ["span", "inner", "root", "tip", "le"]),
                  ("SPARS AND SUPPORT", ["fs", "rs", "clamp"]), ("ANALYSIS", ["dy"])]
        info = {key: (label, unit) for key, label, unit, _ in wing.GEOMETRY_FIELDS}
        self.vars = {}
        for title, keys in groups:
            box = ttk.LabelFrame(left, text=title, padding=10)
            box.pack(fill="x", pady=(0, 10))
            grid = FormGrid(box, entry_width=10)
            grid.pack(fill="x")
            for key in keys:
                var = tk.StringVar(value=g.get(key, ""))
                label, unit = info[key]
                grid.add(key, label, unit, var)
                var.trace_add("write", lambda *_, k=key, v=var: self._changed(k, v.get()))
                self.vars[key] = var
        row = ttk.Frame(left)
        row.pack(fill="x")
        ttk.Label(row, text="Airfoil:").pack(side="left")
        self.airfoil_label = ttk.Label(row, text=g.get("airfoil", ""), style="Value.TLabel")
        self.airfoil_label.pack(side="left", padx=6)
        ttk.Button(row, text="Change…", command=lambda: app.select("airfoil")).pack(side="left")
        row2 = ttk.Frame(left)
        row2.pack(fill="x", pady=(6, 0))
        ttk.Label(row2, text=f"Ribs: {len(g.get('ribs', []))}").pack(side="left")
        ttk.Button(row2, text="Edit ribs…", command=lambda: app.select("ribs")).pack(side="left", padx=6)

        box = ttk.LabelFrame(right, text="PLANFORM (TOP VIEW) — redraws as you type", padding=8)
        box.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(box, height=300, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._redraw())
        stats = ttk.Frame(right)
        stats.pack(fill="x", pady=(10, 0))
        self.stat_vars = {}
        for key, label in (("area", "Wing area S (full)"), ("ar", "Aspect ratio"), ("taper", "Taper ratio"),
                           ("n", "Stations (half wing)")):
            f = ttk.Frame(stats)
            f.pack(side="left", padx=(0, 24))
            ttk.Label(f, text=label, style="Muted.TLabel").pack(anchor="w")
            v = tk.StringVar(value="—")
            ttk.Label(f, textvariable=v, style="Value.TLabel").pack(anchor="w")
            self.stat_vars[key] = v
        self.err = ttk.Label(right, text="", style="Error.TLabel", wraplength=600)
        self.err.pack(anchor="w", pady=(6, 0))

    def _changed(self, key, value):
        self.project.geometry[key] = value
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
        self.err.configure(text=f"{w.ignored_ribs} rib(s) beyond the tip are ignored." if w.ignored_ribs else "")
        draw_planform(self.canvas, w)
        self.stat_vars["area"].set(f"{w.area():.4g} m²")
        self.stat_vars["ar"].set(f"{w.aspect_ratio():.3g}")
        self.stat_vars["taper"].set(f"{w.tip / w.root:.3g}")
        self.stat_vars["n"].set(str(len(w.stations())))

    def default_explanation(self):
        return [("h", "Wing geometry"),
                ("p", "The wing has a constant-chord inner section and a tapered outer section. The chord and the "
                      "leading-edge position vary linearly from the end of the inner section to the tip:"),
                ("f", "c(y) = c_root                                   for y < L_in"),
                ("f", "c(y) = c_root + (c_tip − c_root)·(y − L_in)/(b/2 − L_in)   for y ≥ L_in"),
                ("p", "Spar positions are fractions of the local chord. Wing area and aspect ratio:"),
                ("f", "S = 2·[c_root·L_in + (c_root + c_tip)/2·(b/2 − L_in)],    AR = b²/S"),
                ("p", "The coloured bands are the three structural zones of the sample wing (layups in "
                      "4 Structure Details). The section properties are computed at every station dy.")]


class AirfoilPanel(Panel):
    """Clicking an airfoil in the list only previews it; 'Choose this airfoil' makes it the wing airfoil."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "3  Wing Geometry › Airfoil")
        self.choose_btn = self.add_action("Choose this airfoil", self._choose, accent=True)
        self.current = self.project.geometry.get("airfoil", wing.SAMPLE_AIRFOIL)
        self.preview = self.current
        left = ttk.LabelFrame(self.body, text="AIRFOILS", padding=8)
        left.pack(side="left", fill="y", padx=(0, 16))
        self.list = ttk.Treeview(left, show="tree", selectmode="browse", height=18)
        self.list.column("#0", width=250)
        sb = ttk.Scrollbar(left, orient="vertical", command=self.list.yview)
        self.list.configure(yscrollcommand=sb.set)
        self.list.pack(side="left", fill="y", expand=True)
        sb.pack(side="left", fill="y")
        self.list.tag_configure("family", font=("TkDefaultFont", 10, "bold"))
        self.list.tag_configure("current", foreground="#1D4ED8", font=("TkDefaultFont", 10, "bold"))
        for fam, names in wing.AIRFOIL_FAMILIES:
            fid = "fam:" + fam
            self.list.insert("", "end", iid=fid, text=fam, open=True, tags=("family",))
            for name in names:
                self.list.insert(fid, "end", iid=name, text=name)
        self._mark_current()
        if self.list.exists(self.current):
            self.list.selection_set(self.current)
            self.list.see(self.current)
        self.list.bind("<<TreeviewSelect>>", lambda e: self._select())
        self.list.bind("<Double-1>", lambda e: self._choose())
        right = ttk.Frame(self.body)
        right.pack(side="left", fill="both", expand=True)
        self.state = ttk.Label(right, text="", style="Value.TLabel")
        self.state.pack(anchor="w", pady=(0, 6))
        box = ttk.LabelFrame(right, text="PREVIEW", padding=8)
        box.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(box, height=260, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._draw())
        self.info = ttk.Label(right, text="", justify="left")
        self.info.pack(anchor="w", pady=(10, 0))
        self._update_state()

    def _mark_current(self):
        for _, names in wing.AIRFOIL_FAMILIES:
            for name in names:
                cur = name == self.current
                self.list.item(name, text=("✓ " if cur else "    ") + name, tags=("current",) if cur else ())

    def _update_state(self):
        same = self.preview == self.current
        self.state.configure(text=f"Wing airfoil: {self.current}" +
                             ("" if same else f"     ·     previewing {self.preview}"))
        self.choose_btn.state(["disabled"] if same else ["!disabled"])

    def _select(self):
        sel = self.list.selection()
        if not sel or sel[0].startswith("fam:"):
            return
        self.preview = sel[0]
        self._update_state()
        self._draw()
        self.explain(self.default_explanation())

    def _choose(self):
        if self.preview == self.current:
            return
        self.current = self.preview
        self.project.geometry["airfoil"] = self.current
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._mark_current()
        self._update_state()
        self.app.set_status(f"Wing airfoil: {self.current}. Run the section analysis again to update the results.")

    def _draw(self):
        c = self.canvas
        c.delete("all")
        name = self.preview
        up, lo = wing.smooth_airfoil(name, 160)
        W, H = max(c.winfo_width(), 300), max(c.winfo_height(), 150)
        k = (W - 60) / 1.0
        z0 = H / 2 + 0.02 * k
        X = lambda x: 30 + x * k
        Z = lambda z: z0 - z * k
        pts = [v for x, z in up for v in (X(x), Z(z))] + [v for x, z in reversed(lo) for v in (X(x), Z(z))]
        c.create_line(X(0), z0, X(1), z0, fill=theme.BORDER)
        c.create_polygon(*pts, fill="#DBEAFE", outline="#1D4ED8", width=2)
        xs = [i / 100 for i in range(101)]
        cam = [(wing.surface_z(name, x)[0] + wing.surface_z(name, x)[1]) / 2 for x in xs]
        c.create_line(*[v for x, z in zip(xs, cam) for v in (X(x), Z(z))], fill="#1D4ED8", dash=(3, 3))
        try:
            w = self.project.wing()
            spars = [("front spar", w.fs), ("rear spar", w.rs)]
        except wing.GeometryError:
            spars = []
        heights = []
        for label, f in spars:
            zu, zl = wing.surface_z(name, f)
            c.create_line(X(f), Z(zu) - 14, X(f), Z(zl) + 14, fill=SPAR, width=2, dash=(5, 3))
            c.create_text(X(f), Z(zl) + 24, text=label, fill=SPAR, font=("TkDefaultFont", 9))
            heights.append(zu - zl)
        info = wing.airfoil_info(name)
        lines = [f"{name}", f"Max thickness: {info['t_max'] * 100:.2f} % chord at x = {info['x_t'] * 100:.0f} %",
                 f"Max camber: {info['camber'] * 100:.2f} % chord at x = {info['x_camber'] * 100:.0f} %"]
        if heights:
            lines.append(f"Section depth at the spars: front {heights[0] * 100:.2f} %, rear {heights[1] * 100:.2f} % chord")
        self.info.configure(text="\n".join(lines))

    def default_explanation(self):
        name = getattr(self, "preview", self.project.geometry.get("airfoil", ""))
        fam = wing.airfoil_family(name)
        thick = ("f", "z_t = 5t·(0.2969√x − 0.1260x − 0.3516x² + 0.2843x³ − 0.1015x⁴)")
        if fam == "NACA 4-digit":
            d = name.split()[1]
            return [("h", name),
                    ("p", f"NACA 4-digit series: {d[0]} = max camber {d[0]} % chord, {d[1]} = its position at "
                          f"{int(d[1]) * 10} % chord, {d[2:]} = max thickness {int(d[2:])} % chord."), thick,
                    ("p", "The thickness z_t is laid off perpendicular to the camber line (dashed); the camber "
                          "line is two parabolas joined at the point of max camber.")]
        if fam.startswith("NACA 5-digit"):
            d = name.split()[1]
            text = [("h", name),
                    ("p", f"NACA 5-digit series LPQTT: L = {d[0]} → design lift coefficient {0.15 * int(d[0]):.2f}; "
                          f"P = {d[1]} → max camber at about {int(d[1]) * 5} % chord; Q = {d[2]} → "
                          f"{'reflexed' if d[2] == '1' else 'standard'} mean line; TT = {d[3:]} → max thickness "
                          f"{int(d[3:])} % chord."),
                    ("p", "Same thickness as the 4-digit series, with a cubic camber line that puts the max camber "
                          "further forward (higher max lift):"), thick,
                    ("f", "z_c = k1/6·(x³ − 3m·x² + m²(3 − m)·x)  for x < m,     z_c = k1·m³/6·(1 − x)  for x ≥ m"
                     if d[2] == "0" else
                     "z_c = k1/6·[(x − m)³ − r(1 − m)³x − m³x + m³]  for x < m\n"
                     "z_c = k1/6·[r(x − m)³ − r(1 − m)³x − m³x + m³]  for x ≥ m,     r = k2/k1")]
            if d[2] == "1":
                text.append(("p", "Reflexed mean line: the rear of the camber line bends upwards so that the "
                                  "pitching moment about the quarter chord is nearly zero (tailless wings)."))
            return text
        if fam == "Joukowski":
            return [("h", name),
                    ("p", "A theoretical airfoil from potential-flow theory: the conformal map ζ = z + 1/z turns a "
                          "circle through z = 1 into an airfoil with a cusped trailing edge. Moving the circle "
                          "centre left (ε) gives thickness, moving it up (δ) gives camber."),
                    ("f", "circle: z = (−ε + iδ) + R·e^(iθ),   R = |1 + ε − iδ|,   ζ = z + 1/z")]
        return [("h", wing.SAMPLE_AIRFOIL),
                ("p", "The airfoil of the sample wing (upper_point.dat, lower_point.dat). Choose it to compare the "
                      "results with the MATLAB code.")]


class RibsPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "3  Wing Geometry › Ribs", scroll=True)
        self.add_action("+ Add rib", self._add)
        self.add_action("Sort", self._sort)
        left = ttk.LabelFrame(self.body, text="RIB POSITIONS  y (mm)", padding=10)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        self.rows = ttk.Frame(left)
        self.rows.pack()
        right = ttk.LabelFrame(self.body, text="RIBS ON THE PLANFORM", padding=8)
        right.grid(row=0, column=1, sticky="nsew")
        self.body.columnconfigure(1, weight=1)
        self.canvas = tk.Canvas(right, height=260, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._redraw())
        self.err = ttk.Label(right, text="", style="Error.TLabel")
        self.err.pack(anchor="w")
        self._build()

    @property
    def ribs(self):
        return self.project.geometry.setdefault("ribs", [])

    def _build(self):
        for w in self.rows.winfo_children():
            w.destroy()
        self._vars = []
        for i, text in enumerate(self.ribs):
            ttk.Label(self.rows, text=f"{i + 1}", width=3).grid(row=i, column=0, sticky="w")
            v = tk.StringVar(value=text)
            ttk.Entry(self.rows, textvariable=v, width=10, justify="right").grid(row=i, column=1, pady=1)
            v.trace_add("write", lambda *_, i=i, v=v: self._set(i, v.get()))
            ttk.Button(self.rows, text="✕", style="Info.TButton", command=lambda i=i: self._delete(i)).grid(
                row=i, column=2, padx=4)
            self._vars.append(v)
        self._redraw()

    def _changed(self):
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._redraw()

    def _set(self, i, text):
        self.ribs[i] = text
        self._changed()

    def _add(self):
        last = self.ribs[-1] if self.ribs else "0"
        self.ribs.append(last)
        self._build()
        self._changed()

    def _delete(self, i):
        del self.ribs[i]
        self._build()
        self._changed()

    def _sort(self):
        try:
            self.ribs.sort(key=lambda t: float(t))
        except ValueError:
            self.err.configure(text="Fix the invalid positions before sorting.")
            return
        self._build()
        self._changed()

    def _redraw(self):
        try:
            w = self.project.wing()
        except wing.GeometryError as e:
            draw_error(self.canvas, str(e))
            self.err.configure(text=str(e))
            return
        self.err.configure(text=f"{w.ignored_ribs} rib(s) beyond the tip are ignored." if w.ignored_ribs else "")
        draw_planform(self.canvas, w, highlight_ribs=True)

    def default_explanation(self):
        return [("h", "Ribs"),
                ("p", "Rib positions along the half span (mm). The rib spacing a of the bay around a section "
                      "sets the rib mass per metre and the length of the skin panels used in the buckling check:"),
                ("f", "rib mass per metre = ρ_rib · t_rib · (h_front + h_rear)/2 · (x_rear − x_front)·c / a")]
