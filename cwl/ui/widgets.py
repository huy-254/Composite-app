"""Small reusable widgets."""
import tkinter as tk
from tkinter import ttk

from . import theme


def fmt(v, digits=5):
    """Compact number formatting for results."""
    if v is None:
        return "—"
    if v == 0:
        return "0"
    return f"{v:.{digits}g}"


def matrix_text(M):
    """Values of a 3x3 matrix as strings, with round-off zeros removed."""
    scale = max((abs(v) for row in M for v in row), default=0.0)
    out = []
    for row in M:
        out.append(["0" if scale == 0 or abs(v) < 1e-9 * scale else f"{v:.5g}" for v in row])
    return out


class FormGrid(ttk.Frame):
    """Rows of  label | entry | unit , entries bound to StringVars."""

    def __init__(self, parent, entry_width=14, **kw):
        super().__init__(parent, **kw)
        self.entry_width = entry_width
        self.row = 0
        self.entries = {}

    def add(self, key, label, unit, var, readonly=False):
        ttk.Label(self, text=label).grid(row=self.row, column=0, sticky="w", padx=(0, 10), pady=3)
        e = ttk.Entry(self, textvariable=var, width=self.entry_width, justify="right",
                      state="readonly" if readonly else "normal")
        e.grid(row=self.row, column=1, sticky="ew", pady=3)
        ttk.Label(self, text=unit, style="Muted.TLabel").grid(row=self.row, column=2, sticky="w", padx=(6, 0))
        self.columnconfigure(1, weight=1)
        self.entries[key] = e
        self.row += 1
        return e


class Banner(ttk.Label):
    """One-line message bar in a strip that is always reserved: when there is no message the strip
    stays empty, so the layout below never moves when a message appears or disappears."""

    def __init__(self, parent, **kw):
        super().__init__(parent, padding=(10, 5), text=" ", anchor="w", **kw)
        self._grid = None

    def show(self, text, kind="warn"):
        self.configure(text=text, style={"warn": "Warn.TLabel", "error": "Error.TLabel",
                                         "info": "Info.TLabel"}.get(kind, "TLabel"))

    def hide(self):
        self.configure(text=" ", style="TLabel")

    def place_grid(self, **opts):
        self._grid = opts
        self.grid(**opts)


class MatrixView(ttk.LabelFrame):
    """Read-only 3x3 matrix display."""

    def __init__(self, parent, title, info_command=None, **kw):
        super().__init__(parent, text=title, padding=8, **kw)
        self.vars = [[tk.StringVar(value="—") for _ in range(3)] for _ in range(3)]
        for i in range(3):
            for j in range(3):
                ttk.Entry(self, textvariable=self.vars[i][j], width=12, justify="right",
                          state="readonly").grid(row=i, column=j, padx=2, pady=2, sticky="ew")
            self.columnconfigure(i, weight=1)
        if info_command:
            ttk.Button(self, text="ⓘ", style="Info.TButton", command=info_command).grid(
                row=0, column=3, padx=(6, 0), sticky="n")

    def set(self, M):
        if M is None:
            for row in self.vars:
                for v in row:
                    v.set("—")
            return
        for i, row in enumerate(matrix_text(M)):
            for j, text in enumerate(row):
                self.vars[i][j].set(text)


class AutoScrollbar(ttk.Scrollbar):
    """Scrollbar that is drawn only when the content does not fit. Its space stays reserved, so the
    layout never moves when it appears. on_panel=True for widgets on the grey panel background."""

    def __init__(self, parent, orient="vertical", on_panel=False, **kw):
        self._orient = "Vertical" if orient == "vertical" else "Horizontal"
        self._hidden_style = f"{'PanelHidden' if on_panel else 'Hidden'}.{self._orient}.TScrollbar"
        super().__init__(parent, orient=orient, style=self._hidden_style, **kw)

    def set(self, first, last):
        super().set(first, last)
        full = float(first) <= 0.0 and float(last) >= 1.0
        self.configure(style=self._hidden_style if full else f"{self._orient}.TScrollbar")


class ScrollFrame(ttk.Frame):
    """A frame with a vertical scrollbar; put content in .inner."""

    def __init__(self, parent, **kw):
        super().__init__(parent, **kw)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0, background=theme.BG)
        sb = AutoScrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win, width=e.width))
        self.canvas.bind("<Enter>", lambda e: self.canvas.bind_all("<MouseWheel>", self._wheel))
        self.canvas.bind("<Leave>", lambda e: self.canvas.unbind_all("<MouseWheel>"))

    def _wheel(self, event):
        if self.canvas.yview() != (0.0, 1.0):
            self.canvas.yview_scroll(int(-event.delta / 120), "units")
