# PyInstaller spec of Composite Wing Lab (one folder with CompositeWingLab.exe and everything it needs).
# Build from the project root:   pyinstaller packaging/CompositeWingLab.spec
import os
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
EXT = ".exe" if sys.platform.startswith("win") else ""
solvers = [(os.path.join(ROOT, f"{name}{EXT}"), ".") for name in ("ply_calc", "laminate_calc", "section_calc",
                                                                   "beam_calc")]
datas = solvers + [
    (os.path.join(ROOT, "cwl", "ui", "app_icon.png"), os.path.join("cwl", "ui")),
    (os.path.join(ROOT, "cwl", "ui", "fonts"), os.path.join("cwl", "ui", "fonts")),
    (os.path.join(ROOT, "README.txt"), "."),
    (os.path.join(ROOT, "equivalent_beam_full_wing.txt"), "."),
    (os.path.join(ROOT, "aerodynamic_load.txt"), "."),
]

a = Analysis(
    [os.path.join(ROOT, "app.py")],
    pathex=[ROOT],
    datas=datas,
    hiddenimports=["materials_library", "matplotlib.backends.backend_tkagg", "mpl_toolkits.mplot3d"],
    excludes=["scipy", "pandas", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "notebook", "pytest",
              "matplotlib.backends.backend_qtagg", "matplotlib.backends.backend_qt5agg",
              "matplotlib.backends.backend_gtk3agg", "matplotlib.backends.backend_gtk4agg",
              "matplotlib.backends.backend_wxagg", "matplotlib.backends.backend_webagg", "matplotlib.tests",
              "numpy.f2py", "tkinter.test", "lib2to3", "pydoc_data"],
    noarchive=False,
)


def _needed(dest):
    """Leave out matplotlib data the program never uses: sample data, AFM/PDF core fonts, the fonts for
    TeX-style mathematics (STIX, Computer Modern) and the serif fonts. DejaVu Sans stays as fallback."""
    d = dest.replace("\\", "/")
    if "mpl-data/sample_data" in d or "mpl-data/fonts/afm" in d or "mpl-data/fonts/pdfcorefonts" in d:
        return False
    if "mpl-data/fonts/ttf/" in d:
        name = d.rsplit("/", 1)[-1]
        return name.startswith(("DejaVuSans.", "DejaVuSans-", "DejaVuSansMono", "LastResort", "LICENSE"))
    return True


a.datas = [entry for entry in a.datas if _needed(entry[0])]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CompositeWingLab",
    console=False,
    icon=os.path.join(SPECPATH, "app.ico"),
    version=os.path.join(SPECPATH, "version_info.txt"),   # product name and version in the .exe properties
)
coll = COLLECT(exe, a.binaries, a.datas, name="CompositeWingLab")
