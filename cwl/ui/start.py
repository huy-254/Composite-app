"""Start window shown when the program opens, and the list of recent projects."""
import json
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from .. import APP_NAME, APP_VERSION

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
        self.title(APP_NAME)
        self.resizable(False, False)
        self.transient(parent)
        self.choice = ("new",)
        self.configure(background="#FFFFFF")
        main = ttk.Frame(self, padding=28)
        main.pack(fill="both", expand=True)
        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="nw", padx=(0, 28))
        ttk.Label(left, text=APP_NAME, style="Header.TLabel").pack(anchor="w")
        ttk.Label(left, text="Composite wing structures — teaching edition", style="Muted.TLabel").pack(
            anchor="w", pady=(2, 18))
        for text, choice, accent in (("Open sample wing", ("sample",), True), ("New project", ("new",), False),
                                     ("Open project…", ("open",), False)):
            ttk.Button(left, text=text, width=26, style="Accent.TButton" if accent else "TButton",
                       command=lambda c=choice: self._choose(c)).pack(anchor="w", pady=4)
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

    def _choose(self, choice):
        self.choice = choice
        self.grab_release()
        self.destroy()
