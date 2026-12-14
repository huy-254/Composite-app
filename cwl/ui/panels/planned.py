"""Panels for tree nodes that are planned for later stages (G2-G4)."""
from tkinter import ttk

from .base import Panel

PLANNED = {
    "plate": ("Plate Model", "3 (next version)", [
        "Mindlin plate elements over the fin (mesh Coarse / Medium / Fine), shear of the foam core included",
        "Stiffness from the local layup: woven skins and foam core, thickness following the airfoil",
        "Clamped along the root chord"]),
    "fin_solution": ("Solution", "4 (later version)", [
        "Loads: normal force N and centre of pressure (x_cp, y_cp), safety factor",
        "Modal analysis: natural frequencies and mode shapes of the fin",
        "Static analysis: deflection, stresses and the Tsai-Hill safety factor of the plies"]),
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
        self.title_text = title

    def default_explanation(self):
        return [("h", self.title_text), ("p", f"This part will be available in stage {self.stage}.")]
