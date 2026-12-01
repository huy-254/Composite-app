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
