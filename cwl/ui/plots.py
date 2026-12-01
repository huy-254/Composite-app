"""matplotlib embedded in tkinter, with a friendly message when matplotlib is not installed."""
from tkinter import ttk

try:
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
    from matplotlib.figure import Figure
    HAVE_MPL = True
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
        if toolbar:
            bar = NavigationToolbar2Tk(self.canvas, self, pack_toolbar=False)
            bar.update()
            bar.pack(side="bottom", fill="x")
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def draw(self):
        if self.figure is not None:
            self.canvas.draw_idle()


# 9-band colour scale from blue (min) to red (max), as the ANSYS contour plots of main_CW.m
BANDS = ["#0000FF", "#00B3FF", "#00FFFF", "#00FFB3", "#00FF00", "#B3FF00", "#FFFF00", "#FFB300", "#FF0000"]


def band_cmap():
    from matplotlib.colors import ListedColormap
    return ListedColormap(BANDS)


def wing_surface(ax, y, x_le, x_te, z_le, z_te, values, vmin=None, vmax=None, ref=None, label="", cbar_host=None):
    """Draw the wing as a surface between the leading and trailing edges, coloured by `values`
    (2 x n: LE row, TE row). ref = (y, x_le0, x_te0) draws the undeformed outline dashed."""
    import numpy as np
    from matplotlib.colors import BoundaryNorm
    Y = np.array([y, y])
    X = np.array([x_le, x_te])
    Z = np.array([z_le, z_te])
    V = np.array(values)
    vmin = float(V.min()) if vmin is None else vmin
    vmax = float(V.max()) if vmax is None else vmax
    if vmax - vmin < 1e-15:
        vmax = vmin + 1e-15
    levels = np.linspace(vmin, vmax, len(BANDS) + 1)
    norm = BoundaryNorm(levels, len(BANDS))
    cmap = band_cmap()
    ax.plot_surface(X, Y, Z, facecolors=cmap(norm(V)), shade=False,
                    linewidth=0, antialiased=False, rstride=1, cstride=1)
    if ref is not None:
        yr, xl0, xt0 = ref
        ax.plot(xl0, yr, np.zeros(len(yr)), "--", color="#9CA3AF", lw=0.8)
        ax.plot(xt0, yr, np.zeros(len(yr)), "--", color="#9CA3AF", lw=0.8)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.set_zlabel("z (m)")
    span = max(abs(min(y)), abs(max(y)))
    x0, x1 = min(min(x_le), min(x_te)), max(max(x_le), max(x_te))
    pad = 0.05 * (x1 - x0)
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(-span, span)
    zr = max(abs(Z).max(), 0.02 * span) * 1.1
    ax.set_zlim(-zr, zr)
    # true proportions, but at least 12 % of the span in x and z so the wing stays readable
    aspect = (max(x1 - x0 + 2 * pad, 0.12 * 2 * span), 2 * span, max(2 * zr, 0.12 * 2 * span))
    try:
        ax.set_box_aspect(aspect, zoom=1.25)
    except TypeError:
        ax.set_box_aspect(aspect)
    except AttributeError:
        pass
    if cbar_host is not None:
        import matplotlib.cm as cm
        sm = cm.ScalarMappable(norm=norm, cmap=cmap)
        cb = cbar_host.colorbar(sm, ax=ax, ticks=levels, shrink=0.7, pad=0.02)
        cb.ax.set_yticklabels([f"{v:.3g}" for v in levels], fontsize=8)
        cb.set_label(label)
    return levels
