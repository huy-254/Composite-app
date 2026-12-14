"""Start window shown when the program opens, and the list of recent projects."""
import json
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from .. import APP_VERSION, edition

CONFIG_DIR = Path.home() / ".composite_wing_lab"
RECENT_FILE = CONFIG_DIR / "recent.json"
MAX_RECENT = 8


def load_recent():
    try:
        paths = json.loads(RECENT_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [p for p in paths if isinstance(p, str) and Path(p).exists()]


def add_recent(path):
    paths = [str(Path(path).resolve())] + [p for p in load_recent() if p != str(Path(path).resolve())]
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        RECENT_FILE.write_text(json.dumps(paths[:MAX_RECENT], indent=1), encoding="utf-8")
    except OSError:
        pass  # recent list is a convenience only


class StartWindow(tk.Toplevel):
    """Modal start dialog. self.choice becomes ("sample",), ("new",), ("open",) or ("recent", path)."""

    def __init__(self, parent):
        super().__init__(parent)
        self.title(edition().name)
        self.resizable(False, False)
        self.transient(parent)
        self.choice = ("new",)
        self.configure(background="#FFFFFF")
        main = ttk.Frame(self, padding=28)
        main.pack(fill="both", expand=True)
        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 28))
        ttk.Label(left, text=edition().name, style="Header.TLabel").pack(anchor="w")
        ttk.Label(left, text=edition().tagline, style="Muted.TLabel").pack(
            anchor="w", pady=(2, 18))
        if edition().key == "wing":
            self._wing_types(left)
        layout = lambda: getattr(self, "layout", None)
        buttons = []
        for text, choice, accent in ((edition().sample, "sample", True), ("New project", "new", False),
                                     ("Open project…", "open", False)):
            b = ttk.Button(left, text=text, width=26, style="Accent.TButton" if accent else "TButton",
                           command=lambda c=choice: self._choose((c, layout()) if c != "open" else (c,)))
            b.pack(anchor="w", pady=4)
            buttons.append(b)
        if edition().key == "wing":
            self.sample_btn, self.new_btn = buttons[0], buttons[1]
            self._pick(self.layout)
        ttk.Label(left, text=f"Version {APP_VERSION}", style="Muted.TLabel").pack(anchor="w", pady=(18, 0))

        right = ttk.Frame(main)
        right.grid(row=0, column=1, sticky="nw")
        ttk.Label(right, text="RECENT PROJECTS", style="Section.TLabel").pack(anchor="w", pady=(4, 6))
        recent = load_recent()
        if not recent:
            ttk.Label(right, text="No recent projects.", style="Muted.TLabel").pack(anchor="w")
        for path in recent:
            ttk.Button(right, text=Path(path).name, width=34,
                       command=lambda p=path: self._choose(("recent", p))).pack(anchor="w", pady=2)
        self.protocol("WM_DELETE_WINDOW", lambda: self._choose(("new",)))
        self.bind("<Escape>", lambda e: self._choose(("new",)))
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.grab_set()

    def _wing_types(self, parent):
        """The two kinds of wing project: click a card to choose; the buttons below open or create it."""
        from . import theme
        ttk.Label(parent, text="WING TYPE", style="Section.TLabel").pack(anchor="w", pady=(0, 6))
        row = ttk.Frame(parent)
        row.pack(anchor="w", pady=(0, 14))
        self.layout = "uav"
        self.cards = {}
        for key, title, lines in (("uav", "Small UAV wing", "Beam model · span 2–4 m\nrectangular or tapered\n"
                                                             "NACA, Joukowski"),
                                  ("fin", "Missile fin", "Plate model · delta, trapezoid\nfoam core, woven skin\n"
                                                         "diamond, hexagon")):
            card = tk.Frame(row, padx=2, pady=2, cursor="hand2")
            card.pack(side="left", padx=(0, 10))
            inner = tk.Frame(card, padx=12, pady=8, cursor="hand2")
            inner.pack()
            head = tk.Label(inner, text=title, font=(theme.FAMILY, 10, "bold"), cursor="hand2")
            head.pack(anchor="w")
            body = tk.Label(inner, text=lines, justify="left", font=(theme.FAMILY, 9), cursor="hand2")
            body.pack(anchor="w")
            for w in (card, inner, head, body):
                w.bind("<Button-1>", lambda e, k=key: self._pick(k))
            self.cards[key] = (card, inner, head, body, title)
        self._pick("uav")

    def _pick(self, key):
        from . import theme
        self.layout = key
        for k, (card, inner, head, body, title) in self.cards.items():
            on = k == key
            bg = "#EFF6FF" if on else "#F8FAFC"
            card.configure(background=theme.ACCENT if on else "#E2E8F0")
            inner.configure(background=bg)
            head.configure(background=bg, text=("● " if on else "○ ") + title,
                           foreground=theme.ACCENT_TEXT if on else theme.MUTED)
            body.configure(background=bg, foreground=theme.TEXT if on else theme.MUTED)
        if hasattr(self, "sample_btn"):
            self.sample_btn.configure(text="Open sample missile fin" if key == "fin" else edition().sample)
            self.new_btn.configure(text="New missile fin" if key == "fin" else "New UAV wing")

    def _choose(self, choice):
        self.choice = choice
        self.grab_release()
        self.destroy()
