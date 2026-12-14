"""Step 3 - Wing Geometry: planform, airfoil and ribs."""
import tkinter as tk
from tkinter import ttk

from ... import wing, edition
from .. import theme
from ..widgets import FormGrid, fmt, AutoScrollbar, ScrollFrame
from .base import Panel

SPAR = "#C2410C"
RIB = "#9CA3AF"
CLAMP = "#7C3AED"
ZONE_FILL = ["#EFF6FF", "#F0FDF4", "#FEFCE8"]
ZONE_SHORT = {"full": ["Zone 1", "Zone 2", "Outer"], "tapered": ["Inner zone", "Outer zone"], "uav": [""]}


def draw_planform(c, w, highlight_ribs=False, legend=True):
    """Top view of the half wing on a tk Canvas: root on the left, leading edge at the top.
    Returns (X, Y, lead): canvas x of a span position y, canvas y of a chordwise distance from
    the root leading edge, and the leading-edge offset lead(y)."""
    c.delete("all")
    W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 120)
    pad_l, pad_r, pad_t, pad_b = (40, 30, 26, 46) if legend else (40, 30, 22, 26)
    depth = max(w.root, w.le + w.tip)
    k = min((W - pad_l - pad_r) / w.span, (H - pad_t - pad_b) / depth)
    pad_t += max(0.0, (H - pad_t - pad_b - depth * k) / 2)        # centre a slender wing vertically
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
    limits = [0.0] + [min(lim, w.span) for lim in w.zone_limits()] + [w.span]
    short = ZONE_SHORT[w.layout]
    for i in range(len(limits) - 1):
        if limits[i + 1] > limits[i]:
            c.create_polygon(*outline(limits[i], limits[i + 1]), fill=ZONE_FILL[i], outline="")
            c.create_text((X(limits[i]) + X(limits[i + 1])) / 2, pad_t - 12, text=short[i],
                          fill=theme.MUTED, font=(theme.FAMILY, 8))
    for y in w.ribs:
        if y <= w.span:
            c.create_line(X(y), Y(lead(y)), X(y), Y(lead(y) + w.chord(y)),
                          fill="#2563EB" if highlight_ribs else RIB, width=2 if highlight_ribs else 1)
    ys = [0.0, w.inner, w.span]
    for frac in (w.fs, w.rs):
        c.create_line(*[v for y in ys for v in (X(y), Y(lead(y) + frac * w.chord(y)))], fill=SPAR, width=2)
    c.create_polygon(*outline(0.0, w.span), fill="", outline=theme.TEXT, width=2)
    if w.inner > 0:
        c.create_line(X(w.inner), pad_t - 4, X(w.inner), Y(depth) + 6, fill=theme.MUTED, dash=(4, 3))
    c.create_line(X(w.clamp), pad_t - 4, X(w.clamp), Y(depth) + 6, fill=CLAMP, width=2)
    base = Y(depth) + 20
    c.create_text(X(0), base, text="root", anchor="w", fill=theme.TEXT, font=(theme.FAMILY, 9))
    if w.inner > 0:
        c.create_text(X(w.inner), base, text=f"{fmt(w.inner, 4)} m", fill=theme.TEXT, font=(theme.FAMILY, 9))
    c.create_text(X(w.span), base, text=f"tip  {fmt(w.span, 4)} m", anchor="e", fill=theme.TEXT,
                  font=(theme.FAMILY, 9))
    if legend:
        items = [("— spars", SPAR), ("— ribs", "#2563EB" if highlight_ribs else RIB), ("| clamp", CLAMP)]
        if w.inner > 0:
            items.append(("- - end of constant-chord section", theme.MUTED))
        x = pad_l
        for text, color in items:
            item = c.create_text(x, H - 8, text=text, anchor="w", fill=color, font=(theme.FAMILY, 9))
            x = c.bbox(item)[2] + 18
    c.create_text(W - 6, 6, text="true scale", anchor="ne", fill=theme.MUTED, font=(theme.FAMILY, 8))
    return X, Y, lead


def draw_error(c, text):
    c.delete("all")
    W, H = max(c.winfo_width(), 200), max(c.winfo_height(), 120)
    c.create_rectangle(10, 10, W - 10, H - 10, fill=theme.ERROR_BG, outline=theme.ERROR)
    c.create_text(W / 2, H / 2, text=text, fill=theme.ERROR, width=W - 60, font=(theme.FAMILY, 11))


def draw_profile(c, name, fs, rs, title=None):
    """The airfoil on a tk Canvas (chord across the width, true scale) with dashed spar lines."""
    c.delete("all")
    W, H = max(c.winfo_width(), 300), max(c.winfo_height(), 100)
    up, lo = wing.smooth_airfoil(name, 160)
    k = W - 80
    z0 = H / 2 + 4
    X = lambda x: 40 + x * k
    Z = lambda z: z0 - z * k
    pts = [v for x, z in up for v in (X(x), Z(z))] + [v for x, z in reversed(lo) for v in (X(x), Z(z))]
    c.create_polygon(*pts, fill="#DBEAFE", outline="#1D4ED8", width=2)
    for label, f in (("front spar", fs), ("rear spar", rs)):
        zu, zl = wing.surface_z(name, f)
        c.create_line(X(f), Z(zu) - 12, X(f), Z(zl) + 12, fill=SPAR, width=2, dash=(5, 3))
        c.create_text(X(f), Z(zl) + 22, text=f"{label}  {f * 100:g} %", fill=SPAR, font=(theme.FAMILY, 9))
    if title:
        c.create_text(8, 6, text=title, anchor="nw", fill=theme.MUTED, font=(theme.FAMILY, 9))


class Segmented(ttk.Frame):
    """Two-way switch: clickable segments, the selected one filled with the accent colour."""

    def __init__(self, parent, options, value, command):
        super().__init__(parent)
        self.command, self.labels, self.value = command, {}, value
        box = tk.Frame(self, background=theme.ACCENT, padx=1, pady=1)
        box.pack(side="left")
        for i, (key, text) in enumerate(options):
            lab = tk.Label(box, text=text, padx=10, pady=3, cursor="hand2", font=(theme.FAMILY, 9))
            lab.pack(side="left", padx=(0 if i == 0 else 1, 0))
            lab.bind("<Button-1>", lambda e, k=key: self._click(k))
            self.labels[key] = lab
        self.set(value)

    def set(self, value):
        self.value = value
        for key, lab in self.labels.items():
            on = key == value
            lab.configure(background=theme.ACCENT if on else "#E2E8F0", foreground="#FFFFFF" if on else "#94A3B8")

    def text(self, key, text):
        self.labels[key].configure(text=text)

    def _click(self, key):
        if key != self.value and self.command(key) is not False:
            self.set(key)


class GeometryPanel(Panel):
    """Planform, spars, support and ribs; top view and airfoil drawn below. No explanation pane."""
    SHOW_EXPLANATION = False

    def __init__(self, parent, app):
        super().__init__(parent, app, "Wing Geometry", scroll=True)
        g = self.project.geometry
        left = ttk.Frame(self.body)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 20))
        right = ttk.Frame(self.body)
        right.grid(row=0, column=1, sticky="new")       # fixed-size drawings, not stretched by the ribs list
        self.body.columnconfigure(1, weight=1)

        planform = ["span", "inner", "root", "tip", "le"]
        if g.get("layout", "full") == "tapered":          # tapered wing: no constant-chord inner section
            planform.remove("inner")
        groups = [("PLANFORM", planform), ("SPARS, SUPPORT AND ANALYSIS", ["fs", "rs", "clamp", "dy"])]
        info = {key: (label, unit) for key, label, unit, _ in wing.GEOMETRY_FIELDS}
        self.vars = {}
        for title, keys in groups:
            box = ttk.LabelFrame(left, text=title, padding=10)
            box.pack(fill="x", pady=(0, 10))
            grid = FormGrid(box, entry_width=7)
            grid.pack(fill="x")
            for key in keys:
                var = tk.StringVar(value=g.get(key, ""))
                label, unit = info[key]
                grid.add(key, label, unit, var)
                var.trace_add("write", lambda *_, k=key, v=var: self._changed(k, v.get()))
                self.vars[key] = var
        self._build_ribs(left)

        box = ttk.LabelFrame(right, text="PLANFORM (TOP VIEW) — redraws as you type", padding=8)
        box.pack(fill="x")
        self.canvas = tk.Canvas(box, height=190, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda e: self._redraw())
        stats = ttk.Frame(right)
        stats.pack(fill="x", pady=(8, 0))
        self.stat_vars = {}
        for key, label in (("area", "Wing area S (full)"), ("ar", "Aspect ratio"), ("taper", "Taper ratio")):
            f = ttk.Frame(stats)
            f.pack(side="left", padx=(0, 24))
            ttk.Label(f, text=label, style="Muted.TLabel").pack(anchor="w")
            v = tk.StringVar(value="—")
            ttk.Label(f, textvariable=v, style="Value.TLabel").pack(anchor="w")
            self.stat_vars[key] = v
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

    # ------------------------------------------------------------ ribs
    def _build_ribs(self, parent):
        g = self.project.geometry
        box = ttk.LabelFrame(parent, text="RIBS", padding=10)
        box.pack(fill="x", pady=(0, 10))
        row = ttk.Frame(box)
        row.pack(fill="x")
        ttk.Label(row, text="Positions").pack(side="left", padx=(0, 8))
        units = g.get("rib_units", "mm")
        self.units = Segmented(row, [("abs", "Absolute y (mm)" if units == "mm" else "Absolute y (m)"),
                                     ("rel", "Relative (% half span)")],
                               "rel" if units == "%" else "abs", self._switch_units)
        self.units.pack(side="left")
        row = ttk.Frame(box)
        row.pack(fill="x", pady=(8, 4))
        ttk.Label(row, text="Number of ribs").pack(side="left")
        self.count = tk.StringVar(value=str(len(g.get("ribs", []))))
        sp = ttk.Spinbox(row, from_=2, to=60, width=5, textvariable=self.count, justify="right",
                         command=self._count_changed)
        sp.pack(side="left", padx=8)
        sp.bind("<Return>", lambda e: self._count_changed())
        sp.bind("<FocusOut>", lambda e: self._count_changed())
        ttk.Button(row, text="Space evenly", command=self._space_evenly).pack(side="left")
        sf = ScrollFrame(box)                      # one rib per row, scrolled: any number of ribs
        sf.canvas.configure(height=170, width=220, background=ttk.Style().lookup("TLabelframe", "background") or theme.CARD)
        sf.pack(fill="x", pady=(4, 0))
        self.rib_grid = sf.inner
        self._fill_ribs()

    @property
    def ribs(self):
        return self.project.geometry.setdefault("ribs", [])

    def _unit(self):
        return self.project.geometry.get("rib_units", "mm")

    def _fill_ribs(self):
        for w in self.rib_grid.winfo_children():
            w.destroy()
        unit = {"mm": "mm", "m": "m", "%": "% half span"}[self._unit()]
        for i, text in enumerate(self.ribs):
            ttk.Label(self.rib_grid, text=f"Rib {i + 1}", style="Muted.TLabel", width=7).grid(
                row=i, column=0, sticky="w", pady=2)
            v = tk.StringVar(value=text)
            ttk.Entry(self.rib_grid, textvariable=v, width=8, justify="right").grid(
                row=i, column=1, padx=(4, 6), pady=2)
            ttk.Label(self.rib_grid, text=unit, style="Muted.TLabel").grid(row=i, column=2, sticky="w")
            v.trace_add("write", lambda *_, i=i, v=v: self._set_rib(i, v.get()))

    def _set_rib(self, i, text):
        self.ribs[i] = text
        self._touch()

    def _positions(self):
        """Rib positions in m, or None (with the error shown) when one is not a number."""
        try:
            w = self.project.wing()
        except wing.GeometryError as e:
            self.err.configure(text=str(e))
            return None, None
        scale = {"mm": 0.001, "m": 1.0, "%": w.span / 100}[self._unit()]
        return [wing.eval_expr(t) * scale for t in self.ribs], w.span

    def _write(self, ys, span, unit):
        """Set the rib texts from positions ys (m) in the given unit."""
        conv = {"mm": lambda y: y * 1000, "m": lambda y: y, "%": lambda y: y / span * 100}[unit]
        self.project.geometry["rib_units"] = unit
        self.project.geometry["ribs"] = [f"{round(conv(y), 4):g}" for y in ys]
        self._fill_ribs()
        self.count.set(str(len(ys)))
        self._touch()

    def _switch_units(self, key):
        ys, span = self._positions()
        if ys is None:
            return False
        self._write(ys, span, "%" if key == "rel" else "m")
        self.units.text("abs", "Absolute y (m)")
        return True

    def _count_changed(self):
        try:
            n = max(2, min(60, int(self.count.get())))
        except ValueError:
            return
        if n == len(self.ribs):
            return
        ys, span = self._positions()
        if ys is None:
            return
        ys = sorted(ys)[:n]
        while len(ys) < n:                         # new ribs halfway between the last one and the tip
            ys.append((ys[-1] + span) / 2 if ys else 0.0)
        self._write(ys, span, self._unit())

    def _space_evenly(self):
        ys, span = self._positions()
        if ys is None:
            return
        n = max(2, len(ys))
        self._write([span * i / (n - 1) for i in range(n)], span, self._unit())

    # ------------------------------------------------------------ drawing
    def _changed(self, key, value):
        self.project.geometry[key] = value
        self._touch()

    def _touch(self):
        self.app.mark_dirty()
        self.app.refresh_marks()
        self._redraw()

    def _redraw(self):
        g = self.project.geometry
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
        self.profile_title.configure(text=f"AIRFOIL — {g.get('airfoil', '')}")
        draw_profile(self.profile, w.airfoil, w.fs, w.rs)
        self.stat_vars["area"].set(f"{w.area():.4g} m²")
        self.stat_vars["ar"].set(f"{w.aspect_ratio():.3g}")
        self.stat_vars["taper"].set(f"{w.tip / w.root:.3g}")


class AirfoilPanel(Panel):
    """Clicking an airfoil in the list only previews it; 'Choose this airfoil' makes it the wing airfoil."""

    def __init__(self, parent, app):
        super().__init__(parent, app, "Airfoil")
        self.choose_btn = self.add_action("Choose this airfoil", self._choose, accent=True)
        self.current = self.project.geometry.get("airfoil", wing.SAMPLE_AIRFOIL)
        self.preview = self.current
        left = ttk.LabelFrame(self.body, text="AIRFOILS", padding=8)
        left.pack(side="left", fill="y", padx=(0, 16))
        self.list = ttk.Treeview(left, show="tree", selectmode="browse", height=12)
        self.list.column("#0", width=290)
        sb = AutoScrollbar(left, orient="vertical", command=self.list.yview)
        self.list.configure(yscrollcommand=lambda f, l: (sb.set(f, l), self._place_params_later()))
        self.list.bind("<Configure>", lambda e: self._place_params_later())
        self.list.pack(side="left", fill="y", expand=True)
        sb.pack(side="left", fill="y")
        self.list.tag_configure("family", font=(theme.FAMILY, 10, "bold"))
        self.list.tag_configure("current", foreground="#1D4ED8", font=(theme.FAMILY, 10, "bold"))
        self.list.tag_configure("custom", foreground=theme.ACCENT)
        uav = self.project.geometry.get("layout") == "uav"
        is_fin = self.project.is_fin
        for fam, names in wing.AIRFOIL_FAMILIES:
            sharp = wing.CUSTOM_FAMILIES.get(fam) in ("diamond", "hexagon")
            if uav and sharp or is_fin and not sharp:
                continue                      # UAV wing: rounded airfoils only; missile fin: sharp ones only
            fid = "fam:" + fam
            self.list.insert("", "end", iid=fid, text=fam, open=True, tags=("family",))
            for name in names:
                self.list.insert(fid, "end", iid=name, text=name)
            if fam in wing.CUSTOM_FAMILIES:
                kind = wing.CUSTOM_FAMILIES[fam]
                self.list.insert(fid, "end", iid="custom:" + kind, text="", tags=("custom",))
                for key, *_ in self.PARAM_ROWS[kind]:      # rows under "Enter…": entries are placed on them
                    self.list.insert("custom:" + kind, "end", iid=f"param:{kind}:{key}", text="")
        # parameters of the custom airfoils (texts in % chord)
        self.params = {"naca4": {"digits": tk.StringVar(value="2412")},
                       "diamond": {"t": tk.StringVar(value="6")},
                       "hexagon": {"a": tk.StringVar(value="20"), "b": tk.StringVar(value="20"),
                                   "t": tk.StringVar(value="6")}}
        self.kind = None                      # custom kind being edited, None for a listed airfoil
        start = self.current
        if not self.list.exists(start) and wing.is_airfoil(start):
            kind, prm = wing.parse_airfoil(start)
            if kind in self.params:
                self._fill_params(kind, prm)
                start = "custom:" + kind
        self._mark_current()
        if self.list.exists(start):
            self.list.selection_set(start)
            self.list.see(start)
        self.list.bind("<<TreeviewSelect>>", lambda e: self._select())
        self.list.bind("<Double-1>", lambda e: self._choose())
        right = ttk.Frame(self.body)
        right.pack(side="left", fill="both", expand=True)
        self._build_params()
        box = ttk.LabelFrame(right, text="PREVIEW", padding=8)
        box.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(box, height=260, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._draw())
        self._select()

    # ------------------------------------------------------------ custom airfoils
    PARAM_ROWS = {"naca4": [("digits", "NACA", "", "digits m p tt")],
                  "diamond": [("t", "t =", "%", "max thickness")],
                  "hexagon": [("a", "a =", "%", "front wedge"),
                              ("b", "b =", "%", "rear wedge"),
                              ("t", "t =", "%", "middle thickness")]}
    CUSTOM_TEXT = {"naca4": "Enter 4 digits…", "diamond": "Enter thickness t…", "hexagon": "Enter a, b, t…"}
    PARAM_X = 52                      # left edge of the parameter rows in the list (under "✎ Enter…")

    def _build_params(self):
        """One small form per parameter, laid over its row of the list (shown when the row is visible)."""
        self.param_rows = {}
        bg = ttk.Style().lookup("Treeview", "fieldbackground") or "#FFFFFF"
        for kind, rows in self.PARAM_ROWS.items():
            if not self.list.exists("custom:" + kind):
                continue
            for key, label, unit, hint in rows:
                f = tk.Frame(self.list, background=bg)
                tk.Label(f, text=label, background=bg, foreground=theme.TEXT, width=5, anchor="e",
                         font=(theme.FAMILY, 10, "bold")).pack(side="left")
                ttk.Entry(f, textvariable=self.params[kind][key], width=6, justify="right").pack(
                    side="left", padx=(4, 4))
                tk.Label(f, text=f"{unit}   {hint}" if unit else hint, background=bg, foreground=theme.MUTED,
                         font=(theme.FAMILY, 9)).pack(side="left")
                self.params[kind][key].trace_add("write", lambda *_: self._params_changed())
                self.param_rows[f"param:{kind}:{key}"] = f

    def _place_params_later(self):
        if not getattr(self, "_place_pending", False):
            self._place_pending = True
            self.list.after_idle(self._place_params)

    def _place_params(self):
        self._place_pending = False
        if not self.list.winfo_exists() or not hasattr(self, "param_rows"):
            return
        width = self.list.winfo_width()
        for iid, f in self.param_rows.items():
            bb = self.list.bbox(iid)
            if bb and self.list.item(self.list.parent(iid), "open"):
                f.place(x=self.PARAM_X, y=bb[1] + 1, width=max(width - self.PARAM_X - 4, 50), height=bb[3] - 2)
            else:
                f.place_forget()

    def _fill_params(self, kind, prm):
        if kind == "naca4":
            self.params[kind]["digits"].set(f"{prm['m']}{prm['p']}{prm['t']:02d}")
        else:
            for key, v in prm.items():
                self.params[kind][key].set(f"{v:g}")

    def _custom_name(self, kind):
        """Airfoil name built from the parameter fields; raises ValueError with a message."""
        v = {k: var.get().strip().replace(",", ".") for k, var in self.params[kind].items()}
        if kind == "naca4":
            if not (len(v["digits"]) == 4 and v["digits"].isdigit()):
                raise ValueError("Enter exactly 4 digits, e.g. 2412")
            name = "NACA " + v["digits"]
        else:
            try:
                num = {k: float(x) for k, x in v.items()}
            except ValueError:
                raise ValueError("Enter numbers in % chord") from None
            name = wing.diamond_name(num["t"]) if kind == "diamond" else \
                wing.hexagon_name(num["t"], num["a"], num["b"])
        wing.parse_airfoil(name)            # raises ValueError for impossible values
        return name

    def _params_changed(self):
        if self.kind:
            self._show_custom()

    def _show_custom(self):
        try:
            name = self._custom_name(self.kind)
        except ValueError as e:
            self.choose_btn.state(["disabled"])
            self.bad = str(e)
            draw_error(self.canvas, self.bad)
            return
        self.bad = None
        self.preview = name
        self._update_state()
        self._draw()
        self.explain(self.default_explanation())

    # ------------------------------------------------------------ list
    def _mark_current(self):
        for _, names in wing.AIRFOIL_FAMILIES:
            for name in (n for n in names if self.list.exists(n)):
                cur = name == self.current
                self.list.item(name, text=("✓ " if cur else "    ") + name, tags=("current",) if cur else ())
        cur_kind = None
        if not self.list.exists(self.current) and wing.is_airfoil(self.current):
            cur_kind = wing.parse_airfoil(self.current)[0]
        for kind, text in self.CUSTOM_TEXT.items():
            if not self.list.exists("custom:" + kind):
                continue
            if kind == cur_kind:
                self.list.item("custom:" + kind, text=f"✓ {self.current}", tags=("current",))
            else:
                self.list.item("custom:" + kind, text="    ✎ " + text, tags=("custom",))

    def _update_state(self):
        same = self.preview == self.current
        self.choose_btn.state(["disabled"] if same else ["!disabled"])

    def _select(self):
        sel = self.list.selection()
        if not sel or sel[0].startswith("fam:"):
            return
        if sel[0].startswith("param:"):               # a parameter row belongs to its "Enter…" item
            self.list.selection_set(self.list.parent(sel[0]))
            return
        self.kind = sel[0][7:] if sel[0].startswith("custom:") else None
        for kind in self.PARAM_ROWS:
            if self.list.exists("custom:" + kind):
                self.list.item("custom:" + kind, open=kind == self.kind)
        self._place_params_later()
        if self.kind:
            last = self.list.get_children("custom:" + self.kind)[-1]
            self.list.after_idle(lambda: (self.list.see(last), self._place_params()))
            self._show_custom()
        else:
            self.bad = None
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
        if self.project.is_fin:
            self.app.set_status(f"Fin airfoil: {self.current}.")
        else:
            self.app.set_status(f"Wing airfoil: {self.current}. Run the section analysis again to update the results.")

    def _draw(self):
        c = self.canvas
        if getattr(self, "bad", None):
            draw_error(c, self.bad)
            return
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
        corners = wing.polygon_corners(name)
        if corners:
            self._dimensions(c, corners, X, Z, name)
        c.create_text(W - 8, 6, text=name, anchor="ne", fill=theme.MUTED, font=(theme.FAMILY, 9))

    def _dimensions(self, c, corners, X, Z, name):
        """Dimension lines a, b, t of a diamond or hexagon profile, with the values."""
        col, font = "#0F766E", (theme.FAMILY, 10, "bold")
        prm = wing.parse_airfoil(name)[1]
        h = corners[1][1]
        z_dim = Z(-h) + 40                               # chordwise dimensions below the profile

        def hdim(x0, x1, text, z):
            for x in (x0, x1):
                c.create_line(X(x), Z(-h) + 6 if x not in (0.0, 1.0) else Z(0) + 6, X(x), z + 6, fill=col)
            c.create_line(X(x0), z, X(x1), z, fill=col, arrow="both", arrowshape=(8, 9, 3))
            c.create_text((X(x0) + X(x1)) / 2, z + 12, text=text, fill=col, font=font)

        if len(corners) == 4:
            hdim(0.0, prm["a"] / 100, f"a = {prm['a']:g} %", z_dim)
            hdim(1 - prm["b"] / 100, 1.0, f"b = {prm['b']:g} %", z_dim)
            xt = 0.5 * (corners[1][0] + corners[2][0])
        else:
            xt = 0.5
        hdim(0.0, 1.0, "c = 100 %", z_dim + 34)
        # thickness: vertical dimension at xt, text above the profile
        # thickness: arrow tips on the upper and lower surfaces (flat part of a hexagon, apex of a diamond)
        c.create_line(X(xt), Z(h), X(xt), Z(-h), fill=col, width=1.5, arrow="both", arrowshape=(5, 6, 3))
        c.create_line(X(xt), Z(h) - 2, X(xt) + 18, Z(h) - 22, fill=col)
        c.create_text(X(xt) + 21, Z(h) - 22, text=f"t = {prm['t']:g} %", anchor="w", fill=col, font=font)

    def default_explanation(self):
        """Where airfoils of the previewed family are used: vehicles, speeds, strengths."""
        name = getattr(self, "preview", self.project.geometry.get("airfoil", ""))
        fam = wing.airfoil_family(name)
        info = AIRFOIL_USES.get(fam)
        if fam == "NACA 4-digit" and wing.is_airfoil(name):
            prm = wing.parse_airfoil(name)[1]
            info = AIRFOIL_USES["NACA 4-digit, symmetric" if prm["m"] == 0 else fam]
        if info is None:
            return [("h", name)]
        blocks = [("h", f"{name}  ·  {info['title']}")]
        for label in ("Used on", "Speed", "Thickness", "Strengths", "Limits"):
            if label in info:
                blocks.append(("p", f"{label}: {info[label]}"))
        return blocks


AIRFOIL_USES = {
    "Sample wing": {
        "title": "airfoil of the sample wing",
        "Used on": "the composite wing of the course example (main_CW.m); measured coordinates, about 14 % thick.",
        "Speed": "low subsonic (light aircraft, UAV, glider class).",
        "Strengths": "the reference case: choose it to compare the results with the MATLAB code."},
    "NACA 4-digit, symmetric": {
        "title": "symmetric NACA 4-digit",
        "Used on": "horizontal and vertical tails, rudders and elevators, aerobatic aircraft (same behaviour "
                   "upright and inverted), helicopter rotor blades, wind-tunnel and teaching models.",
        "Speed": "low subsonic, up to about Mach 0.5.",
        "Thickness": "9–12 % for tails and rotors, 15–18 % where a deep spar is needed.",
        "Strengths": "no lift and no pitching moment at zero angle of attack; gentle stall.",
        "Limits": "less maximum lift than a cambered airfoil of the same thickness."},
    "NACA 4-digit": {
        "title": "cambered NACA 4-digit",
        "Used on": "light general-aviation aircraft and trainers (2412 is a classic wing airfoil of single-engine "
                   "high-wing aircraft), homebuilt aircraft, small UAVs and model aircraft; 4418–4421 at thick "
                   "wing roots.",
        "Speed": "low subsonic, about 100–350 km/h.",
        "Thickness": "12–15 % for wings, 18–21 % at roots where the spar must be deep.",
        "Strengths": "good maximum lift, gentle stall, well documented (NACA Report 824).",
        "Limits": "more drag than laminar-flow airfoils at cruise; not for high subsonic speed."},
    "NACA 5-digit": {
        "title": "NACA 5-digit (230xx family)",
        "Used on": "twin-engine and fast single-engine piston aircraft, business aircraft and helicopters; "
                   "often 23018 at the root tapering to 23012 or 23009 at the tip.",
        "Speed": "subsonic, about 250–550 km/h.",
        "Thickness": "12–18 %.",
        "Strengths": "max camber far forward: higher maximum lift and lower pitching moment than the 4-digit "
                     "series.",
        "Limits": "abrupt stall (leading-edge separation); needs washout or stall strips."},
    "NACA 5-digit, reflexed": {
        "title": "reflexed NACA 5-digit",
        "Used on": "flying wings and tailless aircraft: flying-wing UAVs, tailless gliders, hang gliders.",
        "Speed": "low subsonic.",
        "Strengths": "the trailing edge turns up, so the pitching moment is close to zero: the wing is stable "
                     "without a tail.",
        "Limits": "less maximum lift than an ordinary cambered airfoil."},
    "Joukowski": {
        "title": "Joukowski (theoretical)",
        "Used on": "teaching and checking potential-flow and panel codes: the exact pressure distribution is "
                   "known.",
        "Speed": "—",
        "Limits": "cusped trailing edge of zero thickness: not built in practice."},
    "Diamond (double wedge)": {
        "title": "diamond (double wedge)",
        "Used on": "fins, wings and control surfaces of supersonic missiles and rockets, supersonic target "
                   "drones, supersonic wind-tunnel models.",
        "Speed": "supersonic, about Mach 1.5–4.",
        "Thickness": "3–10 % (missile fins 4–6 %).",
        "Strengths": "sharp edges keep the shock waves attached and weak: low wave drag; simple to analyse with "
                     "shock-expansion theory.",
        "Limits": "poor at low speed (the sharp leading edge stalls early); thin, so the structure must be "
                  "thin too — the caps and the skin core are reduced to fit."},
    "Hexagon (flat middle part)": {
        "title": "hexagon (modified double wedge)",
        "Used on": "missile control fins and canards, sounding-rocket fins, supersonic tail surfaces: a flat "
                   "plate with bevelled front and rear edges.",
        "Speed": "supersonic, about Mach 1.2–4; also flies acceptably in the transonic range.",
        "Thickness": "3–8 %, bevels a and b about 15–30 % of the chord.",
        "Strengths": "easy to make (machined or laminated flat plate); for the same thickness it has more room "
                     "for spars and the actuator shaft and is stiffer than a diamond.",
        "Limits": "slightly more wave drag than a diamond of the same thickness; the caps and the skin core "
                  "are reduced to fit the thin section."},
}
