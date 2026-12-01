"""Panels for tree nodes that are planned for later stages (G2-G4)."""
from tkinter import ttk

from .base import Panel

PLANNED = {
    "sf": ("6  Solution › Static Analysis › Safety Factor", "G4",
           ["Tsai-Hill safety factor of every component along the span, buckling safety factor"]),
    "plydetail": ("6  Solution › Safety Factor › Ply Detail", "G4",
                  ["Stresses, Tsai-Hill index and safety factor of every ply at a chosen section"]),
}


class PlannedPanel(Panel):
    def __init__(self, parent, app, node):
        title, stage, items = PLANNED.get(node, (node, "a later stage", []))
        super().__init__(parent, app, title)
        box = ttk.Frame(self.body)
        box.pack(anchor="nw")
        ttk.Label(box, text=f"This part will be available in stage {stage}.", style="Value.TLabel").pack(
            anchor="w", pady=(0, 8))
        ttk.Label(box, text="It will show:", style="Muted.TLabel").pack(anchor="w")
        for item in items:
            ttk.Label(box, text="•  " + item, wraplength=700).pack(anchor="w", padx=(8, 0), pady=1)
        self.stage = stage
