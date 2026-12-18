"""Compare the ANSYS MAPDL results (gen.py inputs, run with run_all.bat) with the WingStruct beam and plate models.

    python tools/ansys_compare/compare.py RESULT_DIR [OUT_DIR] [--vi]   (--vi: nhãn hình tiếng Việt)

RESULT_DIR holds meta.json and the files MAPDL wrote (*.txt, *.out). Writes into OUT_DIR (default RESULT_DIR/compare):
    results.json   every number of the comparison
    summary.md     the tables
    *.png          figures (mode shapes, static deflection, safety factor along the span, fin)
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from cwl import model, plate      # noqa: E402

THEORY = {"eb": "Euler-Bernoulli", "timo": "Timoshenko"}
N_BEAM_MODES = 6


# ---------------------------------------------------------------- reading MAPDL files
def read_table(path):
    rows = []
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            rows.append([float(v) for v in line.split()])
    return np.array(rows)


def read_blocks(path):
    """Files written mode by mode: '# k' then rows node UX UY UZ."""
    blocks, cur = {}, None
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            cur = int(float(line[1:]))
            blocks[cur] = []
        else:
            blocks[cur].append([float(v) for v in line.split()])
    return {k: np.array(v) for k, v in blocks.items()}


NUM = r"[-+]?\d*\.?\d+(?:[EeDd][-+]?\d+)?"


def mass_summary(path):
    """Total mass, centre of mass and inertia about it from the PRECISE MASS SUMMARY (IRLF,-1), MAPDL 2023 R1 layout:
    "TOTAL MASS = m", "CENTER OF MASS (X,Y,Z)= x y z", "TOTAL INERTIA ABOUT CENTER OF MASS" + 3x3 matrix."""
    text = Path(path).read_text(errors="replace")
    k = text.find("TOTAL MASS =")
    if k < 0:
        return None
    block = text[k:k + 2000]
    out = {"mass": float(re.search(r"TOTAL MASS\s*=\s*(" + NUM + ")", block).group(1))}
    xyz = re.search(r"CENTER OF MASS \(X,Y,Z\)=(.*)", block).group(1)
    out["xc"], out["yc"], out["zc"] = [float(v) for v in re.findall(NUM, xyz)][:3]
    rows = block[block.index("TOTAL INERTIA ABOUT CENTER OF MASS"):].splitlines()[1:4]
    I = [[float(v) for v in re.findall(NUM, r)][:3] for r in rows]
    out["IXX"], out["IYY"], out["IZZ"] = I[0][0], I[1][1], I[2][2]
    return out


# ---------------------------------------------------------------- software results
def software_uav():
    p = model.new_project("uav", "sample_uav")
    p.run_section_analysis()
    p.run_modal()
    p.run_static()
    return p


def interp_rows(rows, y, key):
    ys = [r["y"] for r in rows]
    return float(np.interp(y, ys, [r[key] for r in rows]))


def beam_shape(mode, ys_nodes):
    """(w, phi, u) of a beam mode at the beam nodes."""
    h = np.array(mode["half"]).reshape(-1, 5)
    return h[:, 0], h[:, 2], h[:, 3]


def mac(a, b):
    return float(np.dot(a, b) ** 2 / (np.dot(a, a) * np.dot(b, b)))


# ---------------------------------------------------------------- FEM post-processing of the UAV wing
def fem_lines(meta, disp, p):
    """w at the elastic axis, twist phi and chordwise u of every station from the spar-node displacements.
    disp: rows node UX UY UZ in the order of meta nodes_out (4 per station: front up, front low, rear up,
    rear low)."""
    xyz = {int(k): v for k, v in meta["node_xyz"].items()}
    rows = p.section["rows"]
    ny, span = meta["ny"], meta["span"]
    d = {int(r[0]): r[1:] for r in disp}
    nl = meta["nodes_out"]
    ys, w, phi, u = [], [], [], []
    for j in range(ny + 1):
        a = nl[4 * j:4 * j + 4]
        Xf = (xyz[a[0]][0] + xyz[a[1]][0]) / 2
        Xr = (xyz[a[2]][0] + xyz[a[3]][0]) / 2
        wf = (d[a[0]][2] + d[a[1]][2]) / 2
        wr = (d[a[2]][2] + d[a[3]][2]) / 2
        y = span * j / ny
        c, xle = interp_rows(rows, y, "c"), interp_rows(rows, y, "x_LE")
        XE = xle - interp_rows(rows, y, "x_E") * c
        ph = (wf - wr) / (Xf - Xr)
        ys.append(y)
        phi.append(ph)
        w.append(wr + ph * (XE - Xr))
        u.append(np.mean([d[n][0] for n in a]))
    return np.array(ys), np.array(w), np.array(phi), np.array(u)


def uav_modal(meta, res, p):
    freq = read_table(res / "uav_freq.txt")
    blocks = read_blocks(res / "uav_modes.txt")
    out = {"fem": [], "pairs": {}}
    fem_shapes = {}
    for k, f in freq:
        k = int(k)
        ys, w, phi, u = fem_lines(meta, blocks[k], p)
        fem_shapes[k] = (w, phi, u)
        out["fem"].append({"k": k, "f": float(f)})
    ys_fem = ys
    bref = p.wing().root / 2
    for th in ("eb", "timo"):
        sw = [m for m in p.modal[th] if m["symmetry"] == "sym"][:N_BEAM_MODES]
        ybeam = np.linspace(0, p.wing().span, len(sw[0]["half"]) // 5)
        macs = np.zeros((len(sw), len(fem_shapes)))
        keys = sorted(fem_shapes)
        for i, m in enumerate(sw):
            wb, pb, ub = beam_shape(m, ybeam)
            vb = np.concatenate([np.interp(ys_fem, ybeam, wb), bref * np.interp(ys_fem, ybeam, pb),
                                 np.interp(ys_fem, ybeam, ub)])
            for j, k in enumerate(keys):
                w, phi, u = fem_shapes[k]
                macs[i, j] = mac(vb, np.concatenate([w, bref * phi, u]))
        # one-to-one pairing: the largest MAC first, each FEM mode used once
        match, used = {}, set()
        for flat in np.argsort(-macs, axis=None):
            i, j = divmod(int(flat), macs.shape[1])
            if i not in match and j not in used:
                match[i] = j
                used.add(j)
        pairs = []
        for i, m in enumerate(sw):
            k = keys[match[i]]
            ff = freq[k - 1][1]
            pairs.append({"beam": i + 1, "kind": m["kind"], "f_beam": m["f"], "fem_mode": k, "f_fem": float(ff),
                          "err_pct": 100 * (m["f"] - ff) / ff, "mac": float(macs[i, match[i]])})
        out.setdefault("mac_matrix", {})[th] = macs[:, :12].tolist()
        out["pairs"][th] = pairs
    out["shapes"] = {k: [list(map(float, v)) for v in s] for k, s in fem_shapes.items()}
    out["y"] = list(map(float, ys_fem))
    return out


def uav_static(meta, res, p):
    disp = read_table(res / "uav_static.txt")
    ys, w, phi, u = fem_lines(meta, disp, p)
    out = {"y": ys.tolist(), "w": w.tolist(), "phi": phi.tolist(), "u": u.tolist(), "beam": {}}
    for th in ("eb", "timo"):
        st = p.static[th]
        yb = [s["y"] for s in st]
        wb = np.interp(ys, yb, [s["w"] for s in st])
        pb = np.interp(ys, yb, [s["phi"] for s in st])
        out["beam"][th] = {"w": wb.tolist(), "phi": pb.tolist(), "w_tip": st[-1]["w"], "phi_tip": st[-1]["phi"]}
    out["w_tip"], out["phi_tip"] = float(w[-1]), float(phi[-1])
    reac = res / "uav_reac.txt"
    if reac.exists():
        out["reaction"] = read_table(reac)[0].tolist()
    return out


SF_PARTS = {  # comparison item: (FEM categories, WingStruct strength checks)
    "Front cap, upper": (["FCAP1U"], [8]), "Front cap, lower": (["FCAP1L"], [9]),
    "Rear cap, upper": (["FCAP2U"], [10]), "Rear cap, lower": (["FCAP2L"], [11]),
    "Skin, upper": (["FSKINU"], [0]), "Skin, lower": (["FSKINL"], [1]),
}


def uav_strength(meta, res, p):
    t = read_table(res / "uav_tsai.txt")
    cats = meta["cats"]
    ny, span = meta["ny"], meta["span"]
    row = {e[0]: e[2] for e in meta["elems"]}
    fmax = {c: np.zeros(ny) for c in cats}
    for r in t:
        j = min(row[int(r[0])], ny - 1)        # the tip rib belongs to the last bay
        for c, v in zip(cats, r[1:]):
            fmax[c][j] = max(fmax[c][j], v)
    y_fem = (np.arange(ny) + 0.5) * span / ny
    st = p.static["strength"]
    yb = np.array([s["y"] for s in st])
    out = {"y_fem": y_fem.tolist(), "y_beam": yb.tolist(), "parts": {}}
    for name, (fc, chk) in SF_PARTS.items():
        f_fem = np.max([fmax[c] for c in fc if c in fmax], axis=0)
        f_beam = np.max([[s["f"][k] for k in chk] for s in st], axis=1) if len(chk) > 1 else \
            np.array([s["f"][chk[0]] for s in st])
        sf_fem = np.where(f_fem > 0, 1 / np.maximum(f_fem, 1e-12), np.inf)
        sf_beam = np.where(f_beam > 0, 1 / np.maximum(f_beam, 1e-12), np.inf)
        out["parts"][name] = {"sf_fem": sf_fem.tolist(), "sf_beam": sf_beam.tolist()}
    return out


# ---------------------------------------------------------------- section properties from the segment models
def rigid_fit(sec, disp, row):
    """Section motion of one row: translations and rotations (least squares over the row's nodes).
    UX = ux + ty*(z-Z0); UZ = uz - ty*(x-X0); UY = uy + tz*(x-X0) - tx*(z-Z0)."""
    xyz = {int(k): v for k, v in sec["node_xyz"].items()}
    d = {int(r[0]): r[1:] for r in disp}
    X0, Z0 = sec["X0"], sec["Z0"]
    A1, b1, A2, b2 = [], [], [], []
    for n in sec["rows"][row]:
        x, _, z = xyz[n]
        ux, uy, uz = d[n]
        A1 += [[1, 0, z - Z0], [0, 1, -(x - X0)]]
        b1 += [ux, uz]
        A2.append([1, x - X0, -(z - Z0)])
        b2.append(uy)
    (ux, uz, ty), *_ = np.linalg.lstsq(np.array(A1), np.array(b1), rcond=None)
    (uy, tz, tx), *_ = np.linalg.lstsq(np.array(A2), np.array(b2), rcond=None)
    return {"ux": ux, "uy": uy, "uz": uz, "tx": tx, "ty": ty, "tz": tz}


def section_props(sec, res, tag):
    """EA, EI (vertical), EI_z (in-plane), EI_xz, neutral axis, GJ, shear centre, mass properties."""
    X0, Z0 = sec["X0"], sec["Z0"]
    dy = sec["y_rows"]["54"] - sec["y_rows"]["42"]
    rates = []
    for k in range(1, len(sec["loads"]) + 1):
        disp = read_table(res / f"sec_{tag}_{k}.txt")
        a, b = rigid_fit(sec, disp, "42"), rigid_fit(sec, disp, "54")
        rates.append({q: (b[q] - a[q]) / dy for q in a})
    # axial strain field eps(x, z) = e0 + tz'(x - X0) - tx'(z - Z0); generalised strains d = (e0, tz', -tx')
    D = np.array([[r["uy"], r["tz"], -r["tx"]] for r in rates[:3]]).T
    # generalised forces (N, int sigma (x-X0), int sigma (z-Z0)) of the cases FY, MX, MZ applied at (X0, Z0)
    loads = dict((lab, v) for lab, v in sec["loads"])
    G = np.array([[loads["FY"], 0, 0], [0, 0, loads["MZ"]], [0, -loads["MX"], 0]], float)
    K = G @ np.linalg.inv(D)
    EA = K[0, 0]
    xN, zN = K[0, 1] / EA, K[0, 2] / EA
    EIz = K[1, 1] - EA * xN ** 2
    EI = K[2, 2] - EA * zN ** 2
    EIxz = K[1, 2] - EA * xN * zN
    GJ = loads["MY"] / rates[3]["ty"]
    # FZ at X0: torque about the shear centre -(X0 - Xsc) FZ = GJ ty'
    Xsc = X0 + rates[4]["ty"] * GJ / loads["FZ"]
    c, xle = sec["c"], sec["x_le"]
    out = {"EA": EA, "EI": EI, "EI_z": EIz, "EI_xz": EIxz, "GJ": GJ,
           "x_N": (xle - (X0 + xN)) / c, "z_N": (Z0 + zN) / c, "x_E": (xle - Xsc) / c,
           "K_sym": float(abs(K[0, 1] - K[1, 0]) / max(abs(K[0, 1]), 1e-30))}
    ms = mass_summary(res / f"sec_{tag}.out") if (res / f"sec_{tag}.out").exists() else None
    L = sec["L"]
    if ms:
        out["m"] = ms["mass"] / L
        out["x_C"] = (xle - ms["xc"]) / c
        out["z_C"] = ms["zc"] / c
        # IYY about the centre of mass (about the span axis) -> per length, about the elastic axis
        dx, dz = ms["xc"] - Xsc, ms["zc"] - 0.0
        out["Im_cg"] = ms["IYY"] / L
        out["Im_E_noz"] = ms["IYY"] / L + ms["mass"] / L * dx ** 2
    else:
        out["m"] = sum(sec["mass"].values()) / L
    return out


# ---------------------------------------------------------------- missile fin
def fin_compare(meta, res):
    p = model.new_project("fin", "sample_fin")
    f = p.fin()
    fm = meta["fin"]
    sw = plate.modal_analysis(f, fm["level"], n_modes=6)
    ss = plate.static_analysis(f, fm["level"], p.fin_loads())
    m = sw["mesh"]
    xy = {int(k): v for k, v in fm["node_xy"].items()}
    # software nodes coincide with every refine-th FEM node
    lookup = {(round(x, 9), round(y, 9)): n for n, (x, y) in xy.items()}
    sw_nodes = [lookup[(round(x, 9), round(y, 9))] for x, y in m["nodes"]]
    freq = read_table(res / "fin_freq.txt")
    blocks = read_blocks(res / "fin_modes.txt")
    fem = {int(k): {int(r[0]): r[3] for r in blocks[int(k)]} for k, _ in freq}
    pairs = []
    for i, mode in enumerate(sw["modes"]):
        ws = np.array([v[0] for v in mode["shape"]])
        best = max(((k, mac(ws, np.array([fem[k][n] for n in sw_nodes]))) for k in fem), key=lambda t: t[1])
        ff = float(freq[best[0] - 1][1])
        wf = np.array([fem[best[0]][n] for n in sw_nodes])
        wf = wf / np.max(np.abs(wf)) * (1.0 if np.dot(wf, ws) >= 0 else -1.0)
        pairs.append({"plate": i + 1, "kind": mode["kind"], "f_plate": mode["f"], "fem_mode": best[0], "f_fem": ff,
                      "err_pct": 100 * (mode["f"] - ff) / ff, "mac": best[1],
                      "shape_plate": (ws / np.max(np.abs(ws))).tolist(), "shape_fem": wf.tolist()})
    st = read_table(res / "fin_static.txt")
    wz = {int(r[0]): r[3] for r in st}
    w_fem = np.array([wz[n] for n in sw_nodes])
    w_sw = np.array([d[0] for d in ss["disp"]])
    sign = 1.0 if np.dot(w_fem, w_sw) >= 0 else -1.0
    out = {"modes": pairs, "w_max_plate": float(np.max(np.abs(w_sw))), "w_max_fem": float(max(abs(v) for v in wz.values())),
           "mass_plate": plate.mesh_mass(m), "mass_fem_mesh": fm["mass"],
           "w_nodes": {"plate": w_sw.tolist(), "fem": (sign * w_fem).tolist(), "xy": [list(v) for v in m["nodes"]]}}
    reac = res / "fin_reac.txt"
    if reac.exists():
        out["reaction"] = float(read_table(reac)[0][0])
    out["design_force"] = fm["design_force"]
    ms = mass_summary(res / "fin.out") if (res / "fin.out").exists() else None
    if ms:
        out["mass_fem"] = ms["mass"]
    return out


# ---------------------------------------------------------------- figures and tables
TEXT = {
    "en": {"shell": "ANSYS (shell)", "vertical bending": "vertical bending", "torsion": "torsion",
           "in-plane bending": "in-plane bending", "Front cap": "Front cap", "Rear cap": "Rear cap", "Skin": "Skin",
           "upper": "upper", "lower": "lower", "mode": "Mode", "ws": "WingStruct"},
    "vi": {"shell": "ANSYS (vỏ)", "vertical bending": "uốn thẳng đứng", "torsion": "xoắn",
           "in-plane bending": "uốn trong mặt phẳng cánh", "Front cap": "Mũ dầm trước", "Rear cap": "Mũ dầm sau",
           "Skin": "Vỏ cánh", "upper": "trên", "lower": "dưới", "mode": "Mode", "ws": "WingStruct"},
}


def figures(out_dir, R, p, lang="en"):
    T = TEXT[lang]
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans"})
    # static deflection and twist
    s = R["uav_static"]
    fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8))
    y = np.array(s["y"])
    ax[0].plot(y, 1e3 * np.array(s["w"]), "k-", lw=1.6, label=T["shell"])
    ax[1].plot(y, np.degrees(s["phi"]), "k-", lw=1.6, label=T["shell"])
    for th, st in (("eb", "--"), ("timo", ":")):
        ax[0].plot(y, 1e3 * np.array(s["beam"][th]["w"]), st, lw=1.4, label=THEORY[th])
        ax[1].plot(y, np.degrees(s["beam"][th]["phi"]), st, lw=1.4, label=THEORY[th])
    ax[0].set(xlabel="y (m)", ylabel="w (mm)")
    ax[1].set(xlabel="y (m)", ylabel="φ (°)")
    for a in ax:
        a.grid(alpha=0.3)
    ax[0].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_dir / "uav_static.png", dpi=200)
    plt.close(fig)
    # mode shapes
    md = R["uav_modal"]
    pairs = md["pairs"]["timo"]
    sw = [m for m in p.modal["timo"] if m["symmetry"] == "sym"][:N_BEAM_MODES]
    yb = np.linspace(0, p.wing().span, len(sw[0]["half"]) // 5)
    yf = np.array(md["y"])
    fig, axs = plt.subplots(2, 3, figsize=(7.2, 4.4))
    for a, pr, m in zip(axs.flat, pairs, sw):
        wb, pb, ub = beam_shape(m, yb)
        w, phi, u = (np.array(v) for v in md["shapes"][pr["fem_mode"]])
        comp = {"vertical bending": (wb, w, "w"), "torsion": (pb, phi, "φ"), "in-plane bending": (ub, u, "u")}
        b, f, lab = comp.get(m["kind"], (wb, w, "w"))
        fi = np.interp(yb, yf, f)
        scale_b = b[np.argmax(np.abs(b))]
        scale_f = fi[np.argmax(np.abs(fi))] or 1.0
        a.plot(yf, f / scale_f, "k-", lw=1.6, label="ANSYS")
        a.plot(yb, b / scale_b, "--", lw=1.4, label="Timoshenko")
        a.set_title(f"{T[m['kind']]} ({lab})\n{pr['f_fem']:.1f} / {pr['f_beam']:.1f} Hz, MAC {pr['mac']:.3f}", fontsize=8)
        a.grid(alpha=0.3)
        a.set_xlabel("y (m)", fontsize=8)
    axs.flat[0].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(out_dir / "uav_modes.png", dpi=200)
    plt.close(fig)
    # safety factor along the span
    sr = R["uav_strength"]
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.8), sharey=True)
    groups = [("Front cap", ["Front cap, upper", "Front cap, lower"]), ("Rear cap", ["Rear cap, upper", "Rear cap, lower"]),
              ("Skin", ["Skin, upper", "Skin, lower"])]
    for a, (title, names) in zip(axs, groups):
        for name, col in zip(names, ("C0", "C3")):
            d = sr["parts"][name]
            a.plot(sr["y_fem"], d["sf_fem"], "-", color=col, lw=1.4, label=T[name.split(", ")[1]] + " – ANSYS")
            a.plot(sr["y_beam"], d["sf_beam"], "--", color=col, lw=1.2, label=T[name.split(", ")[1]] + " – WingStruct")
        a.set_title(T[title])
        a.set_xlabel("y (m)")
        a.set_yscale("log")
        a.grid(alpha=0.3, which="both")
    axs[0].set_ylabel("SF (Tsai-Hill)")
    axs[0].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(out_dir / "uav_sf.png", dpi=200)
    plt.close(fig)
    # fin deflection along the root-to-tip mid chord and the tip
    if "fin" in R:
        fr = R["fin"]
        xy = np.array(fr["w_nodes"]["xy"])
        wp, wf = np.array(fr["w_nodes"]["plate"]), np.array(fr["w_nodes"]["fem"])
        fig, ax = plt.subplots(figsize=(3.6, 2.8))
        ax.plot(1e3 * wf, 1e3 * wp, "o", ms=2.5)
        lim = 1e3 * max(np.max(np.abs(wf)), np.max(np.abs(wp)))
        ax.plot([0, lim], [0, lim], "k-", lw=0.8)
        ax.set(xlabel="w ANSYS (mm)", ylabel="w WingStruct (mm)")
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(out_dir / "fin_static.png", dpi=200)
        plt.close(fig)
        # fin mode shapes: ANSYS (top) and plate model (bottom), first four modes
        fm = R["fin"]["modes"][:4]
        xy = np.array(R["fin"]["w_nodes"]["xy"]) * 1e3
        fig, ax = plt.subplots(2, len(fm), figsize=(7.2, 3.6))
        lev = np.linspace(-1, 1, 21)
        for j, pr in enumerate(fm):
            for i, (key, lab) in enumerate((("shape_fem", "ANSYS"), ("shape_plate", "WingStruct"))):
                a = ax[i, j]
                a.tricontourf(xy[:, 0], xy[:, 1], pr[key], levels=lev, cmap="RdBu_r")
                a.tricontour(xy[:, 0], xy[:, 1], pr[key], levels=[0], colors="k", linewidths=0.6)
                a.set_aspect("equal")
                a.set_xticks([]); a.set_yticks([])
                if j == 0:
                    a.set_ylabel(lab)
                if i == 0:
                    a.set_title(f"{T['mode']} {pr['plate']}: {pr['f_fem']:.0f} / {pr['f_plate']:.0f} Hz\nMAC {pr['mac']:.3f}",
                                fontsize=8)
        fig.tight_layout()
        fig.savefig(out_dir / "fin_modes.png", dpi=200)
        plt.close(fig)


def summary(R):
    L = ["# WingStruct vs ANSYS MAPDL", ""]
    m = R.get("uav_mass", {})
    L += ["## UAV wing", "", f"Mass of the half wing: WingStruct {m.get('beam', 0):.4f} kg, "
          f"ANSYS {m.get('fem', float('nan')):.4f} kg", ""]
    L += ["| Mode | Kind | ANSYS (Hz) | EB (Hz) | err | MAC | Timoshenko (Hz) | err | MAC |", "|---|---|---|---|---|---|---|---|---|"]
    for a, b in zip(R["uav_modal"]["pairs"]["eb"], R["uav_modal"]["pairs"]["timo"]):
        L.append(f"| {a['beam']} | {a['kind']} | {b['f_fem']:.2f} | {a['f_beam']:.2f} | {a['err_pct']:+.1f} % | {a['mac']:.3f} | "
                 f"{b['f_beam']:.2f} | {b['err_pct']:+.1f} % | {b['mac']:.3f} |")
    s = R["uav_static"]
    L += ["", f"Tip deflection: ANSYS {1e3 * s['w_tip']:.2f} mm, EB {1e3 * s['beam']['eb']['w_tip']:.2f} mm, "
          f"Timoshenko {1e3 * s['beam']['timo']['w_tip']:.2f} mm; tip twist ANSYS {math.degrees(s['phi_tip']):.3f}°, "
          f"beam {math.degrees(s['beam']['eb']['phi_tip']):.3f}°", ""]
    L += ["| Section | Quantity | ANSYS | WingStruct | err |", "|---|---|---|---|---|"]
    for tag, d in R["sections"].items():
        for q in ("EA", "EI", "EI_z", "GJ", "x_E", "x_N", "m", "x_C", "Im_cg"):
            if q in d["fem"] and q in d["beam"]:
                a, b = d["fem"][q], d["beam"][q]
                L.append(f"| {tag} | {q} | {a:.5g} | {b:.5g} | {100 * (b - a) / a:+.1f} % |")
    if "fin" in R:
        fr = R["fin"]
        L += ["", "## Missile fin", "", f"Max deflection: ANSYS {1e3 * fr['w_max_fem']:.3f} mm, plate model "
              f"{1e3 * fr['w_max_plate']:.3f} mm", "", "| Mode | Kind | ANSYS (Hz) | Plate (Hz) | err | MAC |", "|---|---|---|---|---|---|"]
        for a in fr["modes"]:
            L.append(f"| {a['plate']} | {a['kind']} | {a['f_fem']:.1f} | {a['f_plate']:.1f} | {a['err_pct']:+.1f} % | {a['mac']:.3f} |")
    return "\n".join(L) + "\n"


def main(res_dir, out_dir=None, lang="en"):
    res = Path(res_dir)
    out = Path(out_dir) if out_dir else res / "compare"
    out.mkdir(parents=True, exist_ok=True)
    meta = json.loads((res / "meta.json").read_text())
    p = software_uav()
    R = {}
    rows = p.section["rows"]
    mb = np.trapezoid([r["m"] for r in rows], [r["y"] for r in rows])
    ms = mass_summary(res / "uav.out") if (res / "uav.out").exists() else None
    R["uav_mass"] = {"beam": float(mb), "fem": ms["mass"] if ms else sum(meta["uav"]["mass"].values()),
                     "fem_mesh": sum(meta["uav"]["mass"].values())}
    R["uav_modal"] = uav_modal(meta["uav"], res, p)
    R["uav_static"] = uav_static(meta["uav"], res, p)
    R["uav_strength"] = uav_strength(meta["uav"], res, p)
    R["sections"] = {}
    for tag, sec in meta["sections"].items():
        fem = section_props(sec, res, tag)
        row = {q: interp_rows(rows, sec["y"], q) for q in ("EA", "EI", "EI_z", "EI_xz", "GJ", "x_E", "x_N", "m", "x_C",
                                                           "z_C", "Im", "kGA")}
        row["Im_E_noz"] = row["Im"]
        # polar mass moment of inertia about the centre of mass (WingStruct Im is about the elastic axis)
        c_sec = sec["c"]
        row["Im_cg"] = row["Im"] - row["m"] * ((row["x_C"] - row["x_E"]) * c_sec) ** 2
        R["sections"][tag] = {"fem": fem, "beam": row}
    if (res / "fin_freq.txt").exists():
        R["fin"] = fin_compare(meta, res)
    (out / "results.json").write_text(json.dumps(R, indent=1, default=float))
    (out / "summary.md").write_text(summary(R))
    figures(out, R, p, lang)
    print((out / "summary.md").read_text())


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--vi"]
    main(*args, lang="vi" if "--vi" in sys.argv else "en")
