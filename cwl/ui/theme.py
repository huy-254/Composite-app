"""Colours, fonts and ttk styles shared by the whole UI."""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#FFFFFF"
PANEL_BG = "#FAFAFB"
BORDER = "#D1D5DB"
TEXT = "#1F2937"
MUTED = "#4B5563"
ACCENT = "#2563EB"
ACCENT_BG = "#DBEAFE"
ERROR = "#B91C1C"
ERROR_BG = "#FEF2F2"
WARN = "#92400E"
WARN_BG = "#FEF3C7"
OK = "#047857"

# Colours used to draw plies in the laminate stack (repeat if more plies)
PLY_COLORS = ["#93C5FD", "#FDBA74", "#86EFAC", "#F9A8D4", "#C4B5FD", "#FDE68A", "#67E8F9", "#FCA5A5"]


def setup(root):
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")
    base = tkfont.nametofont("TkDefaultFont")
    base.configure(size=10)
    for name in ("TkTextFont", "TkMenuFont", "TkHeadingFont"):
        tkfont.nametofont(name).configure(size=10)
    family = base.actual("family")

    style.configure(".", background=BG, foreground=TEXT)
    style.configure("TFrame", background=BG)
    style.configure("Panel.TFrame", background=PANEL_BG)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Panel.TLabel", background=PANEL_BG)
    style.configure("Header.TLabel", font=(family, 13, "bold"))
    style.configure("Section.TLabel", font=(family, 9, "bold"), foreground=MUTED)
    style.configure("Value.TLabel", font=(family, 10, "bold"))
    style.configure("Error.TLabel", foreground=ERROR)
    style.configure("Warn.TLabel", background=WARN_BG, foreground=WARN)
    style.configure("Ok.TLabel", foreground=OK)
    style.configure("TLabelframe", background=BG, bordercolor=BORDER)
    style.configure("TLabelframe.Label", background=BG, foreground=MUTED, font=(family, 9, "bold"))
    style.configure("TButton", padding=(10, 4))
    style.configure("Accent.TButton", background=ACCENT, foreground="#FFFFFF", bordercolor=ACCENT)
    style.map("Accent.TButton", background=[("active", "#1D4ED8"), ("disabled", "#93C5FD")],
              foreground=[("disabled", "#FFFFFF")])
    style.configure("Info.TButton", padding=(2, 0), width=2)
    style.configure("Small.TButton", padding=(6, 1))
    style.configure("Treeview", rowheight=26, background=PANEL_BG, fieldbackground=PANEL_BG, bordercolor=BORDER)
    style.map("Treeview", background=[("selected", ACCENT_BG)], foreground=[("selected", "#1E3A8A")])
    style.configure("Table.Treeview", background=BG, fieldbackground=BG, rowheight=24)
    style.configure("Table.Treeview.Heading", font=(family, 9, "bold"))
    style.configure("Status.TLabel", background="#F3F4F6", foreground=MUTED, padding=(10, 3))
    style.configure("ExplainBar.TFrame", background="#F3F4F6")
    style.configure("ExplainBar.TLabel", background="#F3F4F6", font=(family, 9, "bold"))
    style.configure("ExplainBar.TButton", padding=(6, 0))
    return family


def mono_font(root):
    for fam in ("Consolas", "DejaVu Sans Mono", "Menlo", "Courier New"):
        if fam in tkfont.families(root):
            return (fam, 10)
    return ("TkFixedFont", 10)
