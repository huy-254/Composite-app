"""Base class for the content shown on the right when a tree node is selected."""
from tkinter import ttk

from ..widgets import ScrollFrame


class Panel(ttk.Frame):
    """Header (title + action buttons) and a body frame.

    Subclasses build into self.body and may override default_explanation().
    `app` is the MainWindow: it gives access to the project, tree, explanation and status bar.
    """

    def __init__(self, parent, app, title, scroll=False):
        super().__init__(parent)
        self.app = app
        header = ttk.Frame(self, padding=(16, 10, 16, 8))
        header.pack(fill="x")
        self.header = header
        self.title_label = ttk.Label(header, text=title, style="Header.TLabel")
        self.title_label.pack(side="left")
        self.actions = ttk.Frame(header)
        self.actions.pack(side="right")
        self.header_line = ttk.Separator(self, orient="horizontal")
        self.header_line.pack(fill="x")
        if scroll:
            sf = ScrollFrame(self)
            sf.pack(fill="both", expand=True)
            self.body = ttk.Frame(sf.inner, padding=16)
            self.body.pack(fill="both", expand=True)
        else:
            self.body = ttk.Frame(self, padding=16)
            self.body.pack(fill="both", expand=True)

    @property
    def project(self):
        return self.app.project

    def add_action(self, text, command, accent=False):
        b = ttk.Button(self.actions, text=text, command=command, style="Accent.TButton" if accent else "TButton")
        b.pack(side="left", padx=(6, 0))
        return b

    def explain(self, blocks):
        self.app.explanation.show(blocks)

    def default_explanation(self):
        return None

    def on_shown(self):
        blocks = self.default_explanation()
        if blocks:
            self.explain(blocks)
