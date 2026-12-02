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
    excludes=["scipy", "pandas", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "notebook", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CompositeWingLab",
    console=False,
    icon=os.path.join(SPECPATH, "app.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="CompositeWingLab")
