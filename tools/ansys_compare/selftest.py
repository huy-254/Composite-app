"""Self-test of compare.py without ANSYS: writes MAPDL-like result files made from the WingStruct beam and
plate solutions themselves (and section properties from known stiffnesses), then runs compare.py on them.
Every error must come out near zero and every MAC near one.

    python tools/ansys_compare/selftest.py WORK_DIR
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))

import compare as C          # noqa: E402
import gen                   # noqa: E402
from cwl import model, plate  # noqa: E402

MASS_OUT = """
   *** PRECISE MASS SUMMARY ***

   TOTAL RIGID BODY MASS MATRIX ABOUT ORIGIN
   TOTAL MASS =  {m:.6E}

                           MOM. OF INERTIA         MOM. OF INERTIA
  CENTER OF MASS            ABOUT ORIGIN        ABOUT CENTER OF MASS
  XC = {xc:12.5E}         IXX =   1.000E+00         IXX =   1.000E+00
  YC = {yc:12.5E}         IYY = {iyy0:12.5E}         IYY = {iyy:12.5E}
  ZC = {zc:12.5E}         IZZ =   1.000E+00         IZZ =   1.000E+00
"""


def write_disp(path, rows, label=None, append=False):
    with open(path, "a" if append else "w") as fh:
        if label is not None:
            fh.write(f"# {label:12.0f}\n")
        for n, ux, uy, uz in rows:
            fh.write(f"{n:9.0f}{ux:18.9E}{uy:18.9E}{uz:18.9E}\n")


def beam_disp(meta, p, w, phi, u, ys):
    """Node displacements of the spar nodes: UZ = w + phi (X - X_E), UX = u."""
    rows = p.section["rows"]
    out = []
    for n in meta["nodes_out"]:
        x, y, _ = meta["node_xyz"][str(n)] if str(n) in meta["node_xyz"] else meta["node_xyz"][n]
        c, xle = C.interp_rows(rows, y, "c"), C.interp_rows(rows, y, "x_LE")
        XE = xle - C.interp_rows(rows, y, "x_E") * c
        wy, py, uy_ = (float(np.interp(y, ys, v)) for v in (w, phi, u))
        out.append((n, uy_, 0.0, wy + py * (x - XE)))
    return out


def main(work):
    work = Path(work)
    gen.main(work)
    meta = json.loads((work / "meta.json").read_text())
    mu = meta["uav"]
    p = C.software_uav()
    rows = p.section["rows"]
    # modes: the Timoshenko sym modes, 2 % higher, with two 'local' modes in between
    sw = [m for m in p.modal["timo"] if m["symmetry"] == "sym"][:C.N_BEAM_MODES]
    yb = np.linspace(0, p.wing().span, len(sw[0]["half"]) // 5)
    rng = np.random.default_rng(1)
    shapes, freqs = [], []
    for i, m in enumerate(sw):
        wb, pb, ub = C.beam_shape(m, yb)
        shapes.append((wb, pb, ub))
        freqs.append(1.02 * m["f"])
        if i in (2, 4):
            shapes.append((rng.normal(size=len(yb)), rng.normal(size=len(yb)), rng.normal(size=len(yb))))
            freqs.append(1.02 * m["f"] + 1)
    with open(work / "uav_freq.txt", "w") as fh:
        for k, f in enumerate(freqs, start=1):
            fh.write(f"{k:6.0f}{f:18.9E}\n")
    (work / "uav_modes.txt").unlink(missing_ok=True)
    for k, (w, ph, u) in enumerate(shapes, start=1):
        write_disp(work / "uav_modes.txt", beam_disp(mu, p, w, ph, u, yb), label=k, append=True)
    st = p.static["timo"]
    ys = [s["y"] for s in st]
    write_disp(work / "uav_static.txt", beam_disp(mu, p, [s["w"] for s in st], [s["phi"] for s in st],
                                                  [s["u"] for s in st], ys))
    # Tsai-Hill: the WingStruct values of the station of each element row
    stg = p.static["strength"]
    yst = [s["y"] for s in stg]
    cat_chk = {"FCAP1U": 8, "FCAP1L": 9, "FCAP2U": 10, "FCAP2L": 11, "FSKINU": 0, "FSKINL": 1}
    with open(work / "uav_tsai.txt", "w") as fh:
        for eid, sec, j in mu["elems"]:
            y = (j + 0.5) * mu["span"] / mu["ny"]
            vals = [float(np.interp(y, yst, [s["f"][cat_chk[c]] for s in stg])) if c in cat_chk else 0.01
                    for c in mu["cats"]]
            fh.write(f"{eid:9.0f}" + "".join(f"{v:13.5E}" for v in vals) + "\n")
    mass = sum(mu["mass"].values())
    (work / "uav.out").write_text(MASS_OUT.format(m=mass, xc=0.2, yc=0.7, zc=0.01, iyy0=1.0, iyy=1.0))
    # section segments: displacements of a cantilever with the WingStruct stiffnesses of the row
    for tag, sec in meta["sections"].items():
        r = {q: C.interp_rows(rows, sec["y"], q) for q in rows[0] if isinstance(rows[0][q], float)}
        c, xle, X0, Z0 = sec["c"], sec["x_le"], sec["X0"], sec["Z0"]
        XN, ZN = xle - r["x_N"] * c, r["z_E"] * c
        XE = xle - r["x_E"] * c
        dx, dz = XN - X0, ZN - Z0
        EA = r["EA"]
        K = np.array([[EA, EA * dx, EA * dz], [EA * dx, r["EI_z"] + EA * dx * dx, r["EI_xz"] + EA * dx * dz],
                      [EA * dz, r["EI_xz"] + EA * dx * dz, r["EI"] + EA * dz * dz]])
        loads = dict(sec["loads"])
        G = {"FY": [loads["FY"], 0, 0], "MX": [0, 0, -loads["MX"]], "MZ": [0, loads["MZ"], 0]}
        nodes = sec["rows"]["42"] + sec["rows"]["54"]
        for k, (lab, val) in enumerate(sec["loads"], start=1):
            out = []
            for n in nodes:
                x, y, z = sec["node_xyz"][str(n)]
                if lab in G:
                    e0, a, b = np.linalg.solve(K, G[lab])
                    out.append((n, 0.0, y * (e0 + a * (x - X0) + b * (z - Z0)), 0.0))
                else:
                    rate = val / r["GJ"] if lab == "MY" else -(X0 - XE) * val / r["GJ"]
                    ty = rate * y
                    out.append((n, ty * (z - Z0), 0.0, -ty * (x - X0)))
            write_disp(work / f"sec_{tag}_{k}.txt", out)
        L = sec["L"]
        XC = xle - r["x_C"] * c
        (work / f"sec_{tag}.out").write_text(MASS_OUT.format(m=r["m"] * L, xc=XC, yc=L / 2, zc=r["z_C"] * c,
                                                             iyy0=1.0, iyy=(r["Im"] - r["m"] * (XC - XE) ** 2) * L))
    # fin: plate solution at the software nodes
    pf = model.new_project("fin", "sample_fin")
    f = pf.fin()
    fm = meta["fin"]
    swm = plate.modal_analysis(f, fm["level"], n_modes=6)
    ss = plate.static_analysis(f, fm["level"], pf.fin_loads())
    lookup = {(round(v[0], 9), round(v[1], 9)): int(n) for n, v in fm["node_xy"].items()}
    nodes = [lookup[(round(x, 9), round(y, 9))] for x, y in swm["mesh"]["nodes"]]
    with open(work / "fin_freq.txt", "w") as fh:
        for k, m in enumerate(swm["modes"], start=1):
            fh.write(f"{k:6.0f}{1.03 * m['f']:18.9E}\n")
    (work / "fin_modes.txt").unlink(missing_ok=True)
    for k, m in enumerate(swm["modes"], start=1):
        write_disp(work / "fin_modes.txt", [(n, 0.0, 0.0, v[0]) for n, v in zip(nodes, m["shape"])], label=k,
                   append=True)
    write_disp(work / "fin_static.txt", [(n, 0.0, 0.0, d[0]) for n, d in zip(nodes, ss["disp"])])
    C.main(work, work / "compare")
    R = json.loads((work / "compare" / "results.json").read_text())
    worst = []
    for th in ("timo",):          # the fake FEM modes are the Timoshenko modes
        for pr in R["uav_modal"]["pairs"][th]:
            worst.append((f"uav {th} mode {pr['beam']} MAC", pr["mac"], 0.999))
    for tag, d in R["sections"].items():
        for q in ("EA", "EI", "EI_z", "GJ", "x_E", "x_N", "m", "x_C", "Im_E_noz"):
            a, b = d["fem"][q], d["beam"][q]
            worst.append((f"section {tag} {q} rel err", abs(a - b) / abs(b), 1e-4))   # 5 digits in the mass summary
    for pr in R["fin"]["modes"]:
        worst.append((f"fin mode {pr['plate']} MAC", pr["mac"], 0.999))
    bad = [w for w in worst if (w[1] < w[2] if "MAC" in w[0] else w[1] > w[2])]
    for w in bad:
        print("FAIL", w)
    print("self-test", "FAILED" if bad else "passed", f"({len(worst)} checks)")
    return not bad


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1] if len(sys.argv) > 1 else "selftest_out") else 1)
