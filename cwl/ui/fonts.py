"""Fonts shipped with the program: Roboto (interface) and JetBrains Mono (formulas).

The font files in cwl/ui/fonts are registered for this process only - nothing is installed on the
computer, no administrator rights are needed. If registering fails, the system fonts are used.
    Windows : AddFontResourceEx with FR_PRIVATE (GDI, used by Tk)
    Linux   : FcConfigAppFontAddFile (fontconfig, used by Tk/Xft)
Matplotlib gets the same files through its font manager.
"""
import ctypes
import ctypes.util
import os
import sys
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent / "fonts"
UI_FAMILY = "Roboto"
MONO_FAMILY = "JetBrains Mono"
_registered = None


def font_files():
    return sorted(p for p in FONT_DIR.glob("*") if p.suffix.lower() in (".otf", ".ttf"))


def register():
    """Register the shipped fonts with the operating system for this process (once)."""
    global _registered
    if _registered is not None:
        return _registered
    ok = False
    files = font_files()
    try:
        if os.name == "nt":
            gdi = ctypes.windll.gdi32
            FR_PRIVATE = 0x10
            ok = all(gdi.AddFontResourceExW(str(f), FR_PRIVATE, 0) > 0 for f in files) and bool(files)
        elif sys.platform.startswith("linux"):
            lib = ctypes.util.find_library("fontconfig")
            if lib:
                fc = ctypes.CDLL(lib)
                fc.FcConfigGetCurrent.restype = ctypes.c_void_p
                fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
                cfg = fc.FcConfigGetCurrent()
                ok = all(fc.FcConfigAppFontAddFile(cfg, str(f).encode()) for f in files) and bool(files)
    except (OSError, AttributeError):
        ok = False
    _registered = ok
    return ok


def setup_matplotlib():
    """Use Roboto in the plots as well."""
    try:
        from matplotlib import font_manager, rcParams
        for f in font_files():
            font_manager.fontManager.addfont(str(f))
        rcParams["font.family"] = "sans-serif"
        rcParams["font.sans-serif"] = [UI_FAMILY] + list(rcParams["font.sans-serif"])
    except Exception:  # noqa: BLE001 - plots then use the default font
        pass
