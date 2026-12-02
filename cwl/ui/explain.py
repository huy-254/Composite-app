"""The Explanation panel under the content area: formulas and intermediate values.

Content is a list of blocks:
    ("h", "title")                 heading
    ("p", "text")                  paragraph
    ("f", "E1 = E1f·vf + ...")     formula line (monospace)
    ("table", header, rows)        small table of strings
No literature citations are shown (see PRD UI rule T1).
"""
import tkinter as tk
from tkinter import ttk

from . import theme
from .widgets import AutoScrollbar


def _is_num(text):
    try:
        float(str(text).replace("—", "nan"))
        return True
    except ValueError:
        return False


class ExplanationPanel(ttk.Frame):
    def __init__(self, parent, mono, **kw):
        super().__init__(parent, **kw)
        ttk.Separator(self, orient="horizontal").pack(fill="x")
        bar = ttk.Frame(self, style="ExplainBar.TFrame")
        bar.pack(fill="x")
        ttk.Label(bar, text="ⓘ  Explanation", style="ExplainBar.TLabel").pack(side="left", padx=10, pady=4)
        self.toggle_btn = ttk.Button(bar, text="Hide", style="ExplainBar.TButton", command=self.toggle)
        self.toggle_btn.pack(side="right", padx=6, pady=2)
        self.body = ttk.Frame(self)
        self.body.pack(fill="both", expand=True)
        self.text = tk.Text(self.body, height=7, wrap="word", relief="flat", padx=12, pady=8, font="TkDefaultFont",
                            background=theme.BG, foreground=theme.TEXT, cursor="arrow")
        sb = AutoScrollbar(self.body, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.text.tag_configure("h", font=(theme.FAMILY, 10, "bold"), spacing1=4, spacing3=2)
        self.text.tag_configure("p", spacing3=3)
        self.text.tag_configure("f", font=mono, foreground=theme.INFO, lmargin1=14, lmargin2=14, spacing3=2)
        self.text.tag_configure("t", font=mono, lmargin1=14, lmargin2=14)
        self.text.tag_configure("muted", foreground=theme.MUTED)
        self.collapsed = False
        self.show([("p", "Select an item in the model tree. Press ⓘ next to a result to see how it is computed.")])

    def toggle(self):
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.body.pack_forget()
            self.toggle_btn.configure(text="Show")
        else:
            self.body.pack(fill="both", expand=True)
            self.toggle_btn.configure(text="Hide")

    def show(self, blocks):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        for block in blocks:
            kind = block[0]
            if kind == "table":
                _, header, rows = block
                widths = [max(len(str(r[i])) for r in [header] + rows) for i in range(len(header))]
                numeric = [all(_is_num(r[i]) for r in rows) for i in range(len(header))]
                line = lambda r: "  ".join(str(c).rjust(w) if num else str(c).ljust(w)
                                           for c, w, num in zip(r, widths, numeric))
                self.text.insert("end", line(header) + "\n", ("t", "muted"))
                for r in rows:
                    self.text.insert("end", line(r) + "\n", "t")
            else:
                self.text.insert("end", block[1] + "\n", kind)
        self.text.configure(state="disabled")
        self.text.yview_moveto(0)
        if self.collapsed:
            self.toggle()
