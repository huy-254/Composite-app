"""matplotlib embedded in tkinter, with a friendly message when matplotlib is not installed."""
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
        widget = self.canvas.get_tk_widget()
        widget.pack(fill="both", expand=True)
        # Draw only once the widget has its real size: a figure drawn before that appears for a moment
        # at its default size in the top-left corner and then jumps to the final layout.
        self._sized = False
        widget.bind("<Configure>", self._first_size, add="+")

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

    def draw(self, fig, X, Z, values, vmin, vmax, label="", view=(25, -55), axis=True, ref=True, lims=None,
             zoom=1.4):
        """Draw on a cleared figure: 3D axes centred, colour bar on the right. Returns the axes."""
        import numpy as np
        from matplotlib.colors import BoundaryNorm
        fig.clear()
        try:
            fig.set_layout_engine("none")
        except (AttributeError, TypeError, ValueError):
            pass
        ax = fig.add_axes([0.0, 0.0, 0.9, 1.0], projection="3d")
        cax = fig.add_axes([0.91, 0.2, 0.014, 0.6])
        if vmax - vmin < 1e-15:
            vmax = vmin + 1e-15
        levels = np.linspace(vmin, vmax, len(BANDS) + 1)
        norm = BoundaryNorm(levels, len(BANDS))
        cmap = band_cmap()
        V = np.asarray(values)
        Vf = (V[:-1, :-1] + V[1:, 1:] + V[:-1, 1:] + V[1:, :-1]) / 4
        fc = cmap(norm(Vf))
        ax.plot_surface(X, self.Y, Z, facecolors=fc, shade=True, lightsource=None, linewidth=0,
                        antialiased=False, rstride=1, cstride=1)
        if ref:
            n = X.shape[0] // 2
            for row in (0, n):        # undeformed leading and trailing edges
                ax.plot(self.X0[row], self.y, self.Z0[row], "--", color="#9CA3AF", lw=0.7)
        xl, yl, zl = lims or self.limits(X, Z)
        ax.set_xlim(*xl)
        ax.set_ylim(*yl)
        ax.set_zlim(*zl)
        try:
            ax.set_box_aspect((xl[1] - xl[0], yl[1] - yl[0], zl[1] - zl[0]), zoom=zoom)
        except TypeError:
            ax.set_box_aspect((xl[1] - xl[0], yl[1] - yl[0], zl[1] - zl[0]))
        ax.view_init(*view)
        if axis:
            from matplotlib.ticker import MaxNLocator
            ax.set_xlabel("x (m)", labelpad=2)
            ax.set_ylabel("y (m)", labelpad=6)
            ax.set_zlabel("z (m)", labelpad=2)
            ax.xaxis.set_major_locator(MaxNLocator(2))
            ax.yaxis.set_major_locator(MaxNLocator(5))
            ax.zaxis.set_major_locator(MaxNLocator(2))
            ax.tick_params(labelsize=7, pad=0)
            for a in (ax.xaxis, ax.yaxis, ax.zaxis):
                a._axinfo["grid"]["color"] = (0.85, 0.85, 0.85, 0.6)
                a._axinfo["grid"]["linewidth"] = 0.5
        else:
            ax.set_axis_off()
        import matplotlib.cm as cm
        sm = cm.ScalarMappable(norm=norm, cmap=cmap)
        cb = fig.colorbar(sm, cax=cax, ticks=levels)
        cb.ax.set_yticklabels([f"{v:.3g}" for v in levels], fontsize=8)
        cb.set_label(label)
        return ax
