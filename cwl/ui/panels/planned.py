"""Panels for tree nodes that are planned for later stages (G2-G4)."""
from tkinter import ttk

from .base import Panel

PLANNED = {
    "geometry": ("3  Wing Geometry", "G2",
                 ["Half span, inner (constant-chord) section length, root and tip chord, leading-edge offset",
                  "Front and rear spar positions (% chord), fuselage clamp position",
                  "Planform drawing that updates as you type, wing area, aspect ratio, taper ratio"]),
    "airfoil": ("3  Wing Geometry › Airfoil", "G2",
                ["List of NACA 4-digit airfoils and the sample wing airfoil",
                 "Preview of the selected airfoil with the spar positions"]),
    "ribs": ("3  Wing Geometry › Ribs", "G2", ["Table of rib positions along the span"]),
    "structure": ("4  Structure Details", "G2",
                  ["Read-only table of the sample wing layup: skin, spar webs, spar caps, side caps, ribs",
                   "Three spanwise zones: zone 1 (< 1.75 m), zone 2 (1.75–3.75 m), outer wing"]),
    "section": ("4  Structure Details › Section Analysis", "G2",
                ["Three-cell thin-walled section: EA, EI, EI_z, EI_xz, GJ, κGA, mass, shear centre",
                 "Plots along the span and export of the equivalent beam table"]),
    "viewer": ("4  Structure Details › Section Viewer", "G2",
               ["Cross-section drawing at any spanwise position, with centroid, shear centre and shear flow"]),
    "beam": ("5  Beam Model", "G3", ["Euler-Bernoulli and/or Timoshenko beam elements, number of modes"]),
    "solution": ("6  Solution", "G3", ["Loads, modal analysis and static analysis of the full wing"]),
    "loads": ("6  Solution › Loads", "G3",
              ["Point loads along the span, load multiplier, front/rear spar share, load factor n"]),
    "modal": ("6  Solution › Modal Analysis", "G3", ["Natural frequencies and mode shapes"]),
    "freq": ("6  Solution › Modal Analysis › Frequencies", "G3",
             ["Table of natural frequencies: symmetric / antisymmetric, dominant mode type"]),
    "modes": ("6  Solution › Modal Analysis › Mode Shapes", "G3", ["Animated 3D mode shapes"]),
    "static": ("6  Solution › Static Analysis", "G3", ["Deformation and safety factor under the loads"]),
    "total": ("6  Solution › Static Analysis › Total Deformation", "G3",
              ["Deformed wing coloured by total deformation"]),
    "dir": ("6  Solution › Static Analysis › Directional Deformation", "G3",
            ["Deformation in X (chordwise), Y (spanwise) or Z (vertical)"]),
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
