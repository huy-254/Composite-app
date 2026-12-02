"""Wrappers around the Fortran solvers.

The executables live in the project root:
    ply_calc(.exe)      ply properties from fiber + matrix (ply.f90)
    laminate_calc(.exe) A, B, D matrices of a laminate (laminate.f90)
    section_calc(.exe)  wing cross-section properties along the span (section.f90)
On Windows the .exe files are used; on Linux/macOS the native builds from
build_fortran.sh (same names without extension).
"""
import os
import subprocess
import sys
from pathlib import Path

if getattr(sys, "frozen", False):          # inside the PyInstaller bundle
    ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
else:
    ROOT = Path(__file__).resolve().parent.parent

# Order must match the read statement in ply_calc.f90
PLY_INPUT_ORDER = ["E1f", "E2f", "G12f", "Em", "G12m", "vf", "sLf_tens", "sLm_tens",
                   "phi", "sLm_compr", "sLTm", "rho_f", "rho_m", "nju12_f", "nju12_m"]
# Order of the ply_calc output line
PLY_OUTPUT_KEYS = ["E1c", "E2c", "G12c", "nju12_c", "sLc_tens", "sLc_compr",
                   "sTc_tens", "sTc_compr", "sLTc", "rho_c"]


class SolverError(Exception):
    pass


def executable(name):
    """Path of a solver executable for this OS."""
    if os.name == "nt":
        candidates = [ROOT / f"{name}.exe"]
    else:
        candidates = [ROOT / name]
        if sys.platform.startswith("win"):
            candidates.append(ROOT / f"{name}.exe")
    for path in candidates:
        if path.exists():
            return path
    hint = "" if os.name == "nt" else " Run ./build_fortran.sh to build it."
    raise SolverError(f"{candidates[0].name} not found in {ROOT}.{hint}")


# On Windows a console program started from the windowed application would open its own
# black console window for a moment: start the solvers without a window.
_NO_WINDOW = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)} if os.name == "nt" else {}


def run_text(name, text, timeout=120):
    """Run a solver with a text input (stdin) and return its text output (stdout)."""
    exe = executable(name)
    try:
        result = subprocess.run([str(exe)], input=text, capture_output=True, text=True,
                                cwd=str(exe.parent), timeout=timeout, **_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SolverError(f"Cannot run {exe.name}: {e}") from e
    if result.returncode != 0:
        raise SolverError(result.stderr.strip() or result.stdout.strip() or f"{exe.name} failed")
    return result.stdout


def _run(name, text):
    out = run_text(name, text)
    try:
        return [float(v) for v in out.split()]
    except ValueError:
        raise SolverError(f"Unexpected output from {name}:\n{out[:500]}") from None


def run_raw(name, text):
    """Run a solver with a text input; return all numbers it prints."""
    return _run(name, text)


def ply_properties(inputs):
    """Ply properties from fiber/matrix inputs.

    inputs: dict with the keys of PLY_INPUT_ORDER as numbers (GPa, MPa, kg/m3, rad).
    Returns dict PLY_OUTPUT_KEYS -> value (GPa, MPa, kg/m3).
    """
    values = _run("ply_calc", " ".join(repr(float(inputs[k])) for k in PLY_INPUT_ORDER) + "\n")
    if len(values) != len(PLY_OUTPUT_KEYS):
        raise SolverError("ply_calc returned an unexpected number of values")
    return dict(zip(PLY_OUTPUT_KEYS, values))


def laminate_abd(layers, h0_mm=0.0):
    """A (N/m), B (N), D (N.m) of a laminate.

    layers: list of (E1 GPa, E2 GPa, G12 GPa, nu12, angle deg, thickness mm); layer 1 = bottom.
    """
    if not layers:
        raise SolverError("The laminate has no plies.")
    lines = [f"{len(layers)} {float(h0_mm)!r}"]
    for layer in layers:
        lines.append(" ".join(repr(float(v)) for v in layer))
    values = _run("laminate_calc", "\n".join(lines) + "\n")
    if len(values) != 27:
        raise SolverError("laminate_calc returned an unexpected number of values")
    rows = [values[i:i + 3] for i in range(0, 27, 3)]
    return rows[0:3], rows[3:6], rows[6:9]
