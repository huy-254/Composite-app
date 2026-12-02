"""Colours, fonts and ttk styles shared by the whole UI (flat, light look; Inter font)."""
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from . import fonts

# ---------------------------------------------------------------- colours
BG = "#FFFFFF"            # content area, cards
PANEL_BG = "#F5F6F8"      # model tree, canvases behind drawings
BORDER = "#E5E7EB"        # thin lines and card borders
FIELD_BORDER = "#D1D5DB"  # entry / button borders
TEXT = "#111827"
MUTED = "#6B7280"
ACCENT = "#2563EB"
ACCENT_HOVER = "#1D4ED8"
ACCENT_BG = "#E8EFFE"     # selection
ACCENT_TEXT = "#1E40AF"
ERROR = "#B91C1C"
ERROR_BG = "#FEF2F2"
WARN = "#9A3412"
WARN_BG = "#FFF7E6"
INFO = "#1E3A8A"
INFO_BG = "#EFF6FF"
OK = "#16A34A"
STATUS_SOLVE = "#FACC15"  # lightning in the model tree: needs to be (re)calculated

# Colours used to draw plies in the laminate stack (repeat if more plies)
PLY_COLORS = ["#93C5FD", "#FDBA74", "#86EFAC", "#F9A8D4", "#C4B5FD", "#FDE68A", "#67E8F9", "#FCA5A5"]

# font families, set by setup()
FAMILY = "TkDefaultFont"
MONO = "TkFixedFont"


def font(size=10, weight="normal"):
    return (FAMILY, size, weight)


def setup(root):
    """Register the shipped fonts, choose the families and configure all ttk styles."""
    global FAMILY, MONO
    fonts.register()
    available = set(tkfont.families(root))
    FAMILY = fonts.UI_FAMILY if fonts.UI_FAMILY in available else tkfont.nametofont("TkDefaultFont").actual("family")
    MONO = next((f for f in (fonts.MONO_FAMILY, "Consolas", "DejaVu Sans Mono", "Menlo", "Courier New")
                 if f in available), "TkFixedFont")
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont",
                 "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont"):
        try:
            tkfont.nametofont(name).configure(family=FAMILY, size=10)
        except tk.TclError:
            pass
    try:
        tkfont.nametofont("TkFixedFont").configure(family=MONO, size=10)
    except tk.TclError:
        pass
    fam = FAMILY

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")
    style.configure(".", background=BG, foreground=TEXT, bordercolor=BORDER, lightcolor=BG, darkcolor=BG,
                    focuscolor=BG, troughcolor=PANEL_BG, font=(fam, 10))
    style.configure("TFrame", background=BG)
    style.configure("Panel.TFrame", background=PANEL_BG)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Muted.TLabel", foreground=MUTED)
    style.configure("Panel.TLabel", background=PANEL_BG)
    style.configure("Header.TLabel", font=(fam, 15, "bold"))
    style.configure("Section.TLabel", font=(fam, 9, "bold"), foreground=MUTED)
    style.configure("TreeTitle.TLabel", font=(fam, 9, "bold"), foreground=MUTED, background=PANEL_BG)
    style.configure("Value.TLabel", font=(fam, 10, "bold"))
    style.configure("Error.TLabel", foreground=ERROR)
    style.configure("Warn.TLabel", background=WARN_BG, foreground=WARN)
    style.configure("Info.TLabel", background=INFO_BG, foreground=INFO)
    style.configure("Ok.TLabel", foreground=OK, font=(fam, 10, "bold"))
    style.configure("TLabelframe", background=BG, bordercolor=BORDER, relief="solid", borderwidth=1)
    style.configure("TLabelframe.Label", background=BG, foreground=MUTED, font=(fam, 9, "bold"))
    style.configure("TCheckbutton", background=BG)
    style.configure("TRadiobutton", background=BG)
    # buttons: flat; the accent one is solid blue
    style.configure("TButton", padding=(14, 5), relief="flat", background=BG, bordercolor=FIELD_BORDER,
                    lightcolor=BG, darkcolor=BG)
    style.map("TButton", background=[("active", "#F3F4F6"), ("pressed", "#E5E7EB")],
              bordercolor=[("active", "#9CA3AF")], foreground=[("disabled", "#9CA3AF")])
    style.configure("Accent.TButton", background=ACCENT, foreground="#FFFFFF", bordercolor=ACCENT,
                    lightcolor=ACCENT, darkcolor=ACCENT, font=(fam, 10, "bold"))
    style.map("Accent.TButton", background=[("active", ACCENT_HOVER), ("disabled", "#93C5FD")],
              bordercolor=[("active", ACCENT_HOVER)], lightcolor=[("active", ACCENT_HOVER)],
              darkcolor=[("active", ACCENT_HOVER)], foreground=[("disabled", "#FFFFFF")])
    style.configure("Link.TButton", padding=(8, 3), relief="flat", background=BG, bordercolor=BG,
                    lightcolor=BG, darkcolor=BG, foreground=ACCENT)
    style.map("Link.TButton", background=[("active", "#F3F4F6")], bordercolor=[("active", "#F3F4F6")],
              foreground=[("active", ACCENT_HOVER)])
    style.configure("Info.TButton", padding=(2, 0), width=2, relief="flat", bordercolor=BG, foreground=MUTED)
    style.map("Info.TButton", background=[("active", "#F3F4F6")], foreground=[("active", ACCENT)])
    style.configure("Small.TButton", padding=(6, 2), width=0)
    style.configure("Chip.TButton", padding=(8, 2), relief="flat", background="#F3F4F6", bordercolor="#F3F4F6",
                    lightcolor="#F3F4F6", darkcolor="#F3F4F6", foreground=TEXT)
    style.map("Chip.TButton", background=[("active", ACCENT_BG)], foreground=[("active", ACCENT_TEXT)],
              bordercolor=[("active", ACCENT_BG)])
    # entries and combo boxes: thin border, blue when focused, read-only fields slightly grey
    style.configure("TEntry", fieldbackground=BG, bordercolor=FIELD_BORDER, lightcolor=FIELD_BORDER,
                    darkcolor=FIELD_BORDER, padding=(6, 3))
    style.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              fieldbackground=[("readonly", "#F9FAFB")])
    style.configure("TCombobox", fieldbackground=BG, background=BG, bordercolor=FIELD_BORDER,
                    lightcolor=FIELD_BORDER, darkcolor=FIELD_BORDER, arrowsize=14, padding=(6, 3))
    style.map("TCombobox", fieldbackground=[("readonly", BG)], bordercolor=[("focus", ACCENT)],
              background=[("active", "#F3F4F6")])
    style.configure("TSpinbox", fieldbackground=BG, bordercolor=FIELD_BORDER, lightcolor=FIELD_BORDER,
                    darkcolor=FIELD_BORDER, arrowsize=12, padding=(4, 2))
    # tables
    style.configure("Treeview", rowheight=28, background=BG, fieldbackground=BG, bordercolor=BORDER,
                    lightcolor=BG, darkcolor=BG)
    style.map("Treeview", background=[("selected", ACCENT_BG)], foreground=[("selected", ACCENT_TEXT)])
    style.configure("Table.Treeview", background=BG, fieldbackground=BG, rowheight=28, bordercolor=BORDER)
    style.configure("Table.Treeview.Heading", font=(fam, 9, "bold"), background="#F9FAFB", foreground=MUTED,
                    relief="flat", bordercolor=BORDER, lightcolor="#F9FAFB", darkcolor="#F9FAFB", padding=(6, 5))
    style.configure("Treeview.Heading", font=(fam, 9, "bold"), background="#F9FAFB", foreground=MUTED,
                    relief="flat", bordercolor=BORDER, lightcolor="#F9FAFB", darkcolor="#F9FAFB", padding=(6, 5))
    style.map("Treeview.Heading", background=[("active", "#F3F4F6")])
    # notebook tabs: flat, selected tab white with blue text
    style.configure("TNotebook", background=BG, bordercolor=BORDER, tabmargins=(0, 0, 0, 0))
    style.configure("TNotebook.Tab", padding=(14, 6), background=PANEL_BG, bordercolor=BORDER, foreground=MUTED,
                    lightcolor=PANEL_BG)
    style.map("TNotebook.Tab", background=[("selected", BG)], foreground=[("selected", ACCENT)],
              lightcolor=[("selected", BG)])
    # thin scroll bars
    for orient in ("Vertical", "Horizontal"):
        style.configure(f"{orient}.TScrollbar", background="#CBD5E1", troughcolor=PANEL_BG, bordercolor=PANEL_BG,
                        arrowcolor=MUTED, lightcolor="#CBD5E1", darkcolor="#CBD5E1", arrowsize=11, gripcount=0)
        style.map(f"{orient}.TScrollbar", background=[("active", "#94A3B8")])
    # invisible variants: an AutoScrollbar keeps its place but is not drawn while everything fits
    for prefix, bg in (("Hidden", BG), ("PanelHidden", PANEL_BG)):
        for orient in ("Vertical", "Horizontal"):
            style.configure(f"{prefix}.{orient}.TScrollbar", background=bg, troughcolor=bg, bordercolor=bg,
                            arrowcolor=bg, lightcolor=bg, darkcolor=bg, arrowsize=11, gripcount=0)
            style.map(f"{prefix}.{orient}.TScrollbar", background=[("active", bg)], arrowcolor=[("active", bg)])
    style.configure("TSeparator", background=BORDER)
    style.configure("TPanedwindow", background=BORDER)
    style.configure("Sash", sashthickness=4, gripcount=0, background=BORDER)
    style.configure("Status.TLabel", background=BG, foreground=MUTED, padding=(12, 4))
    style.configure("ExplainBar.TFrame", background=BG)
    style.configure("ExplainBar.TLabel", background=BG, font=(fam, 10, "bold"))
    style.configure("ExplainBar.TButton", padding=(8, 1), relief="flat", bordercolor=BG, lightcolor=BG,
                    darkcolor=BG, foreground=ACCENT)
    style.map("ExplainBar.TButton", background=[("active", "#F3F4F6")])
    root.option_add("*Menu.font", (fam, 10))
    root.option_add("*TCombobox*Listbox.font", (fam, 10))
    root.option_add("*Listbox.font", (fam, 10))
    return fam


def mono_font(root=None):
    return (MONO, 10)
