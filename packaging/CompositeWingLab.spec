# PyInstaller spec: one folder with three programs that share the same libraries
#   CompositeWingLab.exe   the full program
#   CompositeLab.exe       plies and laminates only
#   WingStructureLab.exe   wing geometry to safety factor
# Build from the project root:   pyinstaller packaging/CompositeWingLab.spec
import os
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
EXT = ".exe" if sys.platform.startswith("win") else ""
solvers = [(os.path.join(ROOT, f"{name}{EXT}"), ".") for name in ("ply_calc", "laminate_calc", "section_calc",
                                                                   "beam_calc")]
datas = solvers + [
    (os.path.join(ROOT, "cwl", "ui", icon), os.path.join("cwl", "ui"))
    for icon in ("app_icon.png", "app_icon_laminate.png", "app_icon_wing.png")
] + [
    (os.path.join(ROOT, "cwl", "ui", "fonts"), os.path.join("cwl", "ui", "fonts")),
    (os.path.join(ROOT, "README.txt"), "."),
    (os.path.join(ROOT, "equivalent_beam_full_wing.txt"), "."),
    (os.path.join(ROOT, "aerodynamic_load.txt"), "."),
]
EXCLUDES = ["scipy", "pandas", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "notebook", "pytest",
            "matplotlib.backends.backend_qtagg", "matplotlib.backends.backend_qt5agg",
            "matplotlib.backends.backend_gtk3agg", "matplotlib.backends.backend_gtk4agg",
            "matplotlib.backends.backend_wxagg", "matplotlib.backends.backend_webagg", "matplotlib.tests",
            "numpy.f2py", "tkinter.test", "lib2to3", "pydoc_data"]

# (start script, program name, description, .exe name, icon)
PROGRAMS = [
    ("app.py", "Composite Wing Lab", "Composite Wing Lab - teaching software for composite wing structures",
     "CompositeWingLab", "app.ico"),
    ("composite_lab.py", "Composite Lab", "Composite Lab - plies and laminates (teaching software)",
     "CompositeLab", "app_laminate.ico"),
    ("wing_structure_lab.py", "Wing Structure Lab", "Wing Structure Lab - composite wing structure analysis "
     "(teaching software)", "WingStructureLab", "app_wing.ico"),
]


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


def _version_file(name, description, exe):
    """Version resource of one program, from the template packaging/version_info.txt."""
    with open(os.path.join(SPECPATH, "version_info.txt"), encoding="utf-8") as f:
        text = f.read()
    for key, value in (("{name}", name), ("{description}", description), ("{exe}", exe)):
        text = text.replace(key, value)
    path = os.path.join(workpath, f"version_{exe}.txt")
    os.makedirs(workpath, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


parts = []
for script, name, description, exe_name, icon in PROGRAMS:
    a = Analysis(
        [os.path.join(ROOT, script)],
        pathex=[ROOT],
        datas=datas,
        hiddenimports=["materials_library", "matplotlib.backends.backend_tkagg", "mpl_toolkits.mplot3d"],
        excludes=EXCLUDES,
        noarchive=False,
    )
    a.datas = [entry for entry in a.datas if _needed(entry[0])]
    pyz = PYZ(a.pure)
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=exe_name,
        console=False,
        icon=os.path.join(SPECPATH, icon),
        version=_version_file(name, description, exe_name),
    )
    parts += [exe, a.binaries, a.datas]

# one folder; the libraries are shared (the same files are collected only once)
coll = COLLECT(*parts, name="CompositeWingLab")
