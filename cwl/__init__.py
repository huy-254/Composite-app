"""Composite Wing Lab - teaching software for composite wing structures.

Package layout:
    expr      safe evaluation of numeric input expressions ("2*pi/180")
    mech      small 3x3 linear algebra, CLT helpers, Tsai-Hill, woven ply
    solvers   wrappers around the Fortran executables (ply_calc, laminate_calc)
    model     project data (plies, laminates) and .cwl file save/load
    ui        tkinter user interface (model tree + content area)
"""

APP_NAME = "Composite Wing Lab"
APP_VERSION = "0.1 (G1)"
