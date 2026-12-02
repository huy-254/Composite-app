"""matplotlib embedded in tkinter, with a friendly message when matplotlib is not installed."""
import tkinter as tk
from tkinter import ttk

try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
    from matplotlib.figure import Figure
    HAVE_MPL = True
    from .fonts import setup_matplotlib
    setup_matplotlib()
except ImportError:  # pragma: no cover - depends on the installation
    HAVE_MPL = False

ISO_VIEW = (25, -60)   # default 3D view (elevation, azimuth)
COLORS = ["#2563EB", "#C2410C", "#047857", "#7C3AED", "#B45309", "#DB2777"]


class PlotArea(ttk.Frame):
    """A matplotlib figure with the standard zoom/pan toolbar."""

    def __init__(self, parent, figsize=(9, 5), toolbar=True, **kw):
        super().__init__(parent, **kw)
        if not HAVE_MPL:
            ttk.Label(self, text="Plots need matplotlib. Install it with:\n\n    pip install matplotlib numpy\n\n"
                                 "then restart the program.", style="Error.TLabel", justify="left").pack(
                anchor="nw", padx=10, pady=10)
            self.figure = None
            return
        self.figure = Figure(figsize=figsize, dpi=90, layout="constrained")
        self.canvas = FigureCanvasTkAgg(self.figure, master=self)
        self.toolbar = None
        if toolbar:
            bar = NavigationToolbar2Tk(self.canvas, self, pack_toolbar=False)
            bar.update()
            bar.pack(side="bottom", fill="x")
            self.toolbar = bar
            self._flatten(bar)
        widget = self.canvas.get_tk_widget()
        widget.pack(fill="both", expand=True)
        # Draw only once the widget has its real size: a figure drawn before that appears for a moment
        # at its default size in the top-left corner and then jumps to the final layout.
        self._sized = False
        widget.bind("<Configure>", self._first_size, add="+")

    @staticmethod
    def _flatten(widget):
        """White, borderless toolbar (matching the flat look of the program)."""
        import tkinter as tk
        for opt, val in (("background", "#FFFFFF"), ("relief", "flat"), ("borderwidth", 0),
                         ("highlightthickness", 0), ("activebackground", "#F3F4F6")):
            try:
                widget.configure(**{opt: val})
            except tk.TclError:
                pass
        for child in widget.winfo_children():
            PlotArea._flatten(child)

    def _first_size(self, event):
        if not self._sized and event.width > 20 and event.height > 20:
            self._sized = True        # matplotlib's own <Configure> handler resizes and redraws the figure

    def draw(self):
        if self.figure is not None and self._sized:
            self.canvas.draw_idle()

    def navigating(self):
        """True while the zoom or pan tool of the toolbar is active (clicks belong to the tool)."""
        return bool(self.toolbar is not None and str(getattr(self.toolbar, "mode", "")))


# 9-band colour scale from blue (min) to red (max), as the ANSYS contour plots of main_CW.m
BANDS = ["#0000FF", "#00B3FF", "#00FFFF", "#00FFB3", "#00FF00", "#B3FF00", "#FFFF00", "#FFB300", "#FF0000"]


def band_cmap():
    from matplotlib.colors import ListedColormap
    return ListedColormap(BANDS)


# ---------------------------------------------------------------- 3D wing with the real airfoil
class Wing3D:
    """Full wing drawn as a closed airfoil-shaped surface at true proportions.

    rows: half-wing section rows (y >= 0); airfoil: airfoil name. The deformed shape follows the
    beam dofs (w, phi, u) of every full-wing station: each section rotates by the twist phi about
    its shear centre and moves by u (chordwise) and w (vertical).
    """

    def __init__(self, rows, airfoil, n_profile=36, n_span=70):
        import numpy as np
        from ..wing import section_outline
        prof = np.array(section_outline(airfoil, n_profile // 2 + 1))       # chord fractions (x aft, z up)
        step = max(1, (len(rows) - 1) // n_span)
        idx = list(range(0, len(rows), step))
        if idx[-1] != len(rows) - 1:
            idx.append(len(rows) - 1)
        full_rows = list(reversed(rows[1:])) + rows
        # station indices in the full-wing dof list
        nh = len(rows) - 1
        self.full_idx = np.array([nh - i for i in reversed(idx[1:])] + [nh + i for i in idx])
        sel = [full_rows[i] for i in self.full_idx]
        self.y = np.array([(-1 if k < len(idx) - 1 else 1) * r["y"] for k, r in enumerate(sel)])
        c = np.array([r["c"] for r in sel])
        x_le = np.array([r["x_LE"] for r in sel])
        self.xe = x_le - np.array([r["x_E"] for r in sel]) * c
        self.ze = np.array([r["z_E"] for r in sel]) * c
        X0 = x_le[None, :] - prof[:, 0:1] * c[None, :]
        Z0 = prof[:, 1:2] * c[None, :]
        self.dx, self.dz = X0 - self.xe[None, :], Z0 - self.ze[None, :]
        self.X0, self.Z0 = X0, Z0
        self.Y = np.repeat(self.y[None, :], len(prof), axis=0)

    def shape(self, dofs, scale=1.0):
        """Deformed coordinates and displacement components (ux, uz) of every surface point."""
        import numpy as np
        d = np.asarray(dofs, dtype=float)[self.full_idx] * scale
        w, ph, u = d[:, 0][None, :], d[:, 1][None, :], d[:, 2][None, :]
        cs, sn = np.cos(ph), np.sin(ph)
        dxr = self.dx * cs - self.dz * sn
        dzr = self.dx * sn + self.dz * cs
        ux = u + dxr - self.dx
        uz = w + dzr - self.dz
        return self.X0 + ux, self.Z0 + uz, ux, uz

    def limits(self, X, Z):
        """Axis limits with the same scale on x, y and z (true proportions)."""
        import numpy as np
        span = float(np.abs(self.y).max())
        yr = 2 * span
        xm, zm = (X.max() + X.min()) / 2, (Z.max() + Z.min()) / 2
        xr = max(float(X.max() - X.min()) * 1.1, 0.15 * yr)
        zr = max(float(Z.max() - Z.min()) * 1.15, 0.10 * yr)
        return (xm - xr / 2, xm + xr / 2), (-span, span), (zm - zr / 2, zm + zr / 2)

    def draw(self, fig, X, Z, values, vmin, vmax, legend, view=ISO_VIEW, ref=True, lims=None, zoom=1.5):
        """Draw on a cleared figure as ANSYS does: wing without axes, legend in the top right corner.
        legend = (title, [extra lines such as 'Type: …'], unit). Returns the 3D axes."""
        import numpy as np
        from matplotlib.colors import BoundaryNorm
        fig.clear()
        try:
            fig.set_layout_engine("none")
        except (AttributeError, TypeError, ValueError):
            pass
        w_in, h_in = fig.get_size_inches()
        leg_w = min(0.42, 3.0 / max(w_in, 1e-3))          # about 3 inches for the legend
        ax = fig.add_axes([0.0, 0.0, 1.0 - leg_w, 1.0], projection="3d")
        if vmax - vmin < 1e-15:
            vmax = vmin + 1e-15
        levels = np.linspace(vmin, vmax, len(BANDS) + 1)
        norm = BoundaryNorm(levels, len(BANDS))
        cmap = band_cmap()
        V = np.asarray(values)
        Vf = (V[:-1, :-1] + V[1:, 1:] + V[:-1, 1:] + V[1:, :-1]) / 4
        ax.plot_surface(X, self.Y, Z, facecolors=cmap(norm(Vf)), shade=True, linewidth=0,
                        antialiased=False, rstride=1, cstride=1)
        if ref:
            n = X.shape[0] // 2
            for row in (0, n):        # undeformed leading and trailing edges
                ax.plot(self.X0[row], self.y, self.Z0[row], "-", color="#6B7280", lw=0.6)
        xl, yl, zl = lims or self.limits(X, Z)
        ax.set_xlim(*xl)
        ax.set_ylim(*yl)
        ax.set_zlim(*zl)
        try:
            ax.set_box_aspect((xl[1] - xl[0], yl[1] - yl[0], zl[1] - zl[0]), zoom=zoom)
        except TypeError:
            ax.set_box_aspect((xl[1] - xl[0], yl[1] - yl[0], zl[1] - zl[0]))
        ax.view_init(*view)
        ax.set_axis_off()
        bottom = min(0.45, (Triad.SIZE + 16) / fig.dpi / max(h_in, 1e-3))   # keep clear of the axis triad
        legend_box(fig, [1.0 - leg_w + 0.01, bottom, leg_w - 0.02, 0.97 - bottom], legend, levels)
        return ax


# views of the axis triad: camera on the +X side looking back to the origin, and so on
TRIAD_VIEWS = {"X": (0, 0), "-X": (0, 180), "Y": (0, 90), "-Y": (0, -90), "Z": (90, -90), "-Z": (-90, -90),
               "iso": ISO_VIEW}


def legend_box(fig, rect, legend, levels):
    """ANSYS-style legend: title, extra lines, unit, then 9 colour bands with the values at the band
    limits; the largest and the smallest values in bold with Max / Min."""
    from matplotlib.patches import Rectangle
    title, lines, unit = legend
    ax = fig.add_axes(rect)
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    h_in = fig.get_size_inches()[1] * rect[3]
    pt = 1 / 72 / max(h_in, 1e-3)                     # one point as a fraction of the box height
    y = 1.0
    ax.text(0.0, y, title, fontsize=16, fontweight="bold", va="top")
    y -= 22 * pt
    for line in list(lines) + [f"Unit: {unit}"]:
        ax.text(0.0, y, line, fontsize=11, va="top", color="#374151")
        y -= 15 * pt
    y -= 10 * pt
    h = min(20 * pt, (y - 0.01) / len(BANDS))          # 20 pt per band when there is room
    tiny = 1e-6 * max(abs(levels[0]), abs(levels[-1]))
    values = [0.0 if abs(v) < tiny else float(v) for v in levels]
    for i, color in enumerate(reversed(BANDS)):
        ax.add_patch(Rectangle((0.0, y - (i + 1) * h), 0.12, h, color=color, ec="none"))
    for i, v in enumerate(reversed(values)):
        yy = y - i * h
        if i == 0:
            ax.text(0.16, yy, f"{v:.4g} Max", fontsize=16, fontweight="bold", va="center")
        elif i == len(values) - 1:
            ax.text(0.16, yy, f"{v:.4g} Min", fontsize=16, fontweight="bold", va="center")
        else:
            ax.text(0.16, yy, f"{v:.4g}", fontsize=14, va="center")
    return ax


class Triad(tk.Canvas):
    """Axis triad (ANSYS style) for the corner of a 3D view: X red, Y green, Z blue, cyan ball at the
    origin. Click an axis to look along it, the ball for the isometric view. The negative ends are
    hidden; moving the mouse near one shows it, and it can then be clicked."""
    SIZE = 120
    COLORS = {"X": "#DC2626", "Y": "#16A34A", "Z": "#2563EB"}
    LIGHT = {"X": "#FCA5A5", "Y": "#86EFAC", "Z": "#93C5FD"}      # negative ends, shown on hover

    def __init__(self, parent, on_view, background="#FFFFFF"):
        super().__init__(parent, width=self.SIZE, height=self.SIZE, background=background, highlightthickness=0,
                         cursor="hand2")
        self.on_view = on_view
        self.view = ISO_VIEW
        self.hover = None
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self.bind("<Button-1>", self._click)
        self.draw()

    def set_view(self, elev, azim):
        self.view = (elev, azim)
        self.draw()

    def _tips(self):
        """Screen position (pixels in this canvas) of the six axis ends and of the origin."""
        import numpy as np
        el, az = np.radians(self.view[0]), np.radians(self.view[1])
        right = np.array([-np.sin(az), np.cos(az), 0.0])
        up = np.array([-np.cos(az) * np.sin(el), -np.sin(az) * np.sin(el), np.cos(el)])
        c = self.SIZE / 2
        L = self.SIZE * 0.30
        tips = {"iso": (c, c)}
        for name, d in (("X", (1, 0, 0)), ("Y", (0, 1, 0)), ("Z", (0, 0, 1))):
            d = np.array(d, dtype=float)
            px, py = d @ right, d @ up
            tips[name] = (c + L * px, c - L * py)
            tips["-" + name] = (c - L * px, c + L * py)
        return tips

    def draw(self):
        self.delete("all")
        tips = self._tips()
        c = self.SIZE / 2
        font = (theme_family(), 10, "bold")
        if self.hover and self.hover.startswith("-"):
            name = self.hover[1:]
            x, y = tips[self.hover]
            self.create_line(c, c, x, y, fill=self.LIGHT[name], width=3, arrow="last", arrowshape=(9, 11, 4))
            self.create_oval(x - 9, y - 9, x + 9, y + 9, outline="#111827", dash=(2, 2))
            self.create_text(x + (x - c) * 0.35, y + (y - c) * 0.35, text="−" + name, fill=self.COLORS[name],
                             font=font)
        for name in ("X", "Y", "Z"):
            x, y = tips[name]
            if abs(x - c) + abs(y - c) < 3:                # axis points at the viewer
                continue
            self.create_line(c, c, x, y, fill=self.COLORS[name], width=4 if self.hover == name else 3,
                             arrow="last", arrowshape=(9, 11, 4))
            self.create_text(x + (x - c) * 0.35, y + (y - c) * 0.35, text=name, fill=self.COLORS[name], font=font)
        r = 8 if self.hover == "iso" else 7
        self.create_oval(c - r, c - r, c + r, c + r, fill="#22D3EE", outline="#0E7490")
        for name in ("X", "Y", "Z"):                         # axis pointing at the viewer: letter on the ball
            x, y = tips[name]
            if abs(x - c) + abs(y - c) < 3:
                self.create_text(c, c, text=name, fill=self.COLORS[name], font=font)

    def _pick(self, event):
        tips = self._tips()
        best, dist = None, 14.0
        for name, (x, y) in tips.items():
            d = ((event.x - x) ** 2 + (event.y - y) ** 2) ** 0.5
            if d < dist:
                best, dist = name, d
        return best

    def _set_hover(self, name):
        if name != self.hover:
            self.hover = name
            self.draw()

    def _motion(self, event):
        self._set_hover(self._pick(event))

    def _click(self, event):
        name = self._pick(event)
        if name:
            self.view = TRIAD_VIEWS[name]
            self.draw()
            self.on_view(*self.view)


def theme_family():
    from . import theme
    return theme.FAMILY
