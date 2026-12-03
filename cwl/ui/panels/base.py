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
        header = ttk.Frame(self, padding=(20, 12, 20, 10))
        header.pack(fill="x")
        self.header = header
        # two-line title: the path in small grey text above, the page name large
        titles = ttk.Frame(header)
        titles.pack(side="left")
        self.crumb_label = ttk.Label(titles, text="", style="Crumb.TLabel")
        self.title_label = ttk.Label(titles, text="", style="Header.TLabel")
        self.title_label.pack(side="bottom", anchor="w")
        self.set_title(title)
        self.actions = ttk.Frame(header)
        self.actions.pack(side="right", anchor="s")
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

    def set_title(self, title):
        parts = title.split(" › ")
        self.title_label.configure(text=parts[-1])
        if len(parts) > 1:
            self.crumb_label.configure(text=" › ".join(parts[:-1]))
            self.crumb_label.pack(side="top", anchor="w")
        else:
            self.crumb_label.pack_forget()

    @property
    def project(self):
        return self.app.project

    MAIN_ACTIONS = ("Calculate", "▶ Run", "▶ Solve", "▶ Solve all")

    def add_action(self, text, command, accent=False):
        b = ttk.Button(self.actions, text=text, command=command, style="Accent.TButton" if accent else "TButton")
        b.pack(side="left", padx=(6, 0))
        if text in self.MAIN_ACTIONS:
            self.main_action = b
        return b

    def mark_up_to_date(self, ok):
        """Hide the Calculate / Run / Solve button while the results are up to date (a green
        '✓ Up to date' takes its place); show it again as soon as an input changes."""
        b = getattr(self, "main_action", None)
        if b is None:
            return
        if not hasattr(self, "_ok_label"):
            self._ok_label = ttk.Label(self.actions, text="✓ Up to date", style="Ok.TLabel")
        if ok:
            b.pack_forget()
            self._ok_label.pack(side="left", padx=(12, 0))
        else:
            self._ok_label.pack_forget()
            b.pack(side="left", padx=(6, 0))

    def explain(self, blocks):
        self.app.explanation.show(blocks)

    def default_explanation(self):
        return None

    # ---------- showing / hiding (the main window keeps built panels and shows them again) ----------
    def after_shown(self, func):
        """Run func (typically: draw the plots) just after the panel is on screen, so the page
        appears at once and the slow drawing follows; a 'Drawing…' note covers the wait."""
        if not hasattr(self, "_deferred"):
            self._deferred = []
            self._busy = ttk.Label(self.body, text="Drawing…", style="Muted.TLabel", padding=(14, 8))
            self._busy.place(relx=0.5, rely=0.45, anchor="center")
        self._deferred.append(func)

    def run_deferred(self):
        funcs, self._deferred = getattr(self, "_deferred", []), []
        try:
            for func in funcs:
                if self.winfo_exists():
                    func()
        finally:
            busy = getattr(self, "_busy", None)
            if busy is not None and busy.winfo_exists():
                busy.destroy()
            self._busy = None

    def on_shown(self):
        """Called every time the panel is shown (first time and when shown again from the cache)."""
        blocks = self.default_explanation()
        if blocks:
            self.explain(blocks)

    def on_hidden(self):
        """Called when another panel replaces this one (it stays in memory and can be shown again)."""
