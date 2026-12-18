"""Generate the ANSYS MAPDL inputs that check the WingStruct beam and plate models of the sample wings.

    python tools/ansys_compare/gen.py OUT_DIR

Writes into OUT_DIR:
    uav.inp           UAV half wing, shell model: mass, 30 modes, static flight load, Tsai-Hill along the span
    sec_root.inp, sec_mid.inp, sec_tip.inp
                      straight segments with the section of y = 0, 0.75, 1.5 m: unit load cases that give
                      EA, EI, EI_z, GJ, the shear centre, neutral axis, mass centre and inertia per length
    fin.inp           missile fin, layered shell: 10 modes, static pressure load
    run_all.bat       runs the five inputs with MAPDL 2023 R1 in batch mode
    meta.json         node and element maps used by compare.py
"""
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cwl import beam, model, plate, wing as W          # noqa: E402
from cwl import fin as fin_model                         # noqa: E402
import apdl                                             # noqa: E402
import uav_mesh as U                                    # noqa: E402

N_MODES_UAV = 30
N_MODES_FIN = 10
SEC_LOADS = [("FY", 1000.0), ("MX", 10.0), ("MZ", 100.0), ("MY", 10.0), ("FZ", 100.0)]


def strengths(w):
    p, _ = W.ud_ply(w.ply_t)
    ud = tuple(p[k] * 1e6 for k in ("sLc_tens", "sLc_compr", "sTc_tens", "sTc_compr", "sLTc"))
    return {1: ud, 2: W.CORE_STRENGTHS}


def model_lines(m, ud, title):
    L = apdl.header(title) + apdl.materials(ud)
    for name, s in m.sections.items():
        L += apdl.section(s["id"], name, s["layers"], s["offset"])
    L += apdl.nodes(m.nodes)
    L.append("TYPE,1")
    cur = None
    for eid, sec, nn, _ in m.elems:
        sid = m.sections[sec]["id"]
        if sid != cur:
            L += [f"SECNUM,{sid}", "MAT,1"]
            cur = sid
        L.append(f"EN,{eid},{nn[0]},{nn[1]},{nn[2]},{nn[3]}")
    neq = 0
    for b, a, dz in m.links:            # rigid link: web end node b follows skin node a (offset dz in z)
        neq += 1; L.append(f"CE,{neq},0,{b},UX,1,{a},UX,-1,{a},ROTY,{-dz:.8e}")
        neq += 1; L.append(f"CE,{neq},0,{b},UY,1,{a},UY,-1,{a},ROTX,{dz:.8e}")
        for lab in ("UZ", "ROTX", "ROTY", "ROTZ"):
            neq += 1; L.append(f"CE,{neq},0,{b},{lab},1,{a},{lab},-1")
    L += [f"D,{n},ALL,0" for n in m.fixed]
    return L, neq


def solu_print(L):
    """/NOPR keeps the long node and element lists out of the output; print again from the first solution on
    (the PRECISE MASS SUMMARY of IRLF,-1 is read by compare.py)."""
    k = L.index("/SOLU")
    L.insert(k, "/GOPR")
    return L


def tsai_blocks(m, st):
    blocks, cats = [], set()
    for name, s in m.sections.items():
        for k, lay in enumerate(s["layers"], start=1):
            cat = "F" + lay[3].replace("_", "").upper()[:6]
            cats.add(cat)
            blocks.append((s["id"], k, cat, st[lay[0]]))
    return blocks, sorted(cats)


def spar_nodes(m):
    """Output nodes: upper and lower skin node on the front and rear spar line at every station."""
    up, lo, ks = m.info["up"], m.info["lo"], m.info["kspar"]
    out = []
    for j in range(len(up)):
        out += [up[j][ks[1]], lo[j][ks[1]], up[j][ks[2]], lo[j][ks[2]]]
    return out


def uav_input(prj, out):
    w = prj.wing()
    m = U.build(w)
    _, ud = W.ud_ply(w.ply_t)
    L, _ = model_lines(m, ud, "WingStruct UAV half wing")
    nl = spar_nodes(m)
    L += ["FINISH", "/SOLU", "ANTYPE,MODAL", f"MODOPT,LANB,{N_MODES_UAV}", f"MXPAND,{N_MODES_UAV},,,NO",
          "SOLVE", "FINISH", "/POST1"]
    L += apdl.array("NL_", nl)
    L += ["*GET,NSET_,ACTIVE,0,SET,NSET", "*CFOPEN,uav_freq,txt", "*DO,IM_,1,NSET_", "SET,1,IM_",
          "*GET,FR_,ACTIVE,0,SET,FREQ", "*VWRITE,IM_,FR_", "(F6.0,E18.9)", "*ENDDO", "*CFCLOS"]
    L += ["/DELETE,uav_modes,txt", "*DO,IM_,1,NSET_", "SET,1,IM_"] + \
        apdl.write_disp("uav_modes", "NL_", len(nl), append=True, label="IM_") + ["*ENDDO", "FINISH"]
    # static flight load: lift at the quarter chord (front / rear spar share), weight relief by ACEL
    loads = beam.evaluate_loads(prj.loads, w.span, w)     # flight case: loads.n = n * sf
    up, ks, ny = m.info["up"], m.info["kspar"], m.info["ny"]
    fz = {}
    for y, F in zip(loads.y, loads.F):
        s = y / w.span * ny
        j0 = min(int(s), ny - 1)
        t = s - j0
        for j, wt in ((j0, 1 - t), (j0 + 1, t)):
            for i, share in ((1, loads.front_share), (2, 1 - loads.front_share)):
                n = up[j][ks[i]]
                fz[n] = fz.get(n, 0.0) + F * wt * share
    L += ["/SOLU", "ANTYPE,STATIC", "IRLF,-1", f"ACEL,0,0,{loads.n * beam.G:.8e}"]
    L += [f"F,{n},FZ,{v:.8e}" for n, v in fz.items()]
    L += ["SOLVE", "FINISH", "/POST1", "SET,LAST", "RSYS,0"]
    L += apdl.write_disp("uav_static", "NL_", len(nl))
    L += apdl.array("RN_", m.fixed)
    L += ["RX_=0", "RY_=0", "RZ_=0", f"*DO,K_,1,{len(m.fixed)}", "*GET,V_,NODE,RN_(K_),RF,FX", "RX_=RX_+V_",
          "*GET,V_,NODE,RN_(K_),RF,FY", "RY_=RY_+V_", "*GET,V_,NODE,RN_(K_),RF,FZ", "RZ_=RZ_+V_", "*ENDDO",
          "*CFOPEN,uav_reac,txt", "*VWRITE,RX_,RY_,RZ_", "(3E18.9)", "*CFCLOS"]
    blocks, cats = tsai_blocks(m, strengths(w))
    L += apdl.tsai_hill_layers(blocks, len(m.elems), cats)
    L += apdl.write_columns("uav_tsai", cats, len(m.elems))
    L += ["FINISH", "/EXIT,NOSAVE"]
    (out / "uav.inp").write_text("\n".join(solu_print(L)) + "\n")
    meta = {"nodes_out": nl, "elems": [(e[0], e[1], e[3]) for e in m.elems], "cats": cats,
            "ny": ny, "span": w.span, "fz_total": sum(fz.values()), "n_g": loads.n * beam.G,
            "mass": U.mass(m, {1: ud[4], 2: W.CORE["rho"]}), "ribs": m.info["ribs"],
            "node_xyz": {n: m.nodes[n] for n in nl}}
    return meta


def section_input(prj, out, y, tag):
    """Straight segment with the section of the wing at y: clamped at Y = 0, rigid end at Y = L."""
    w = prj.wing()
    c, xl = w.chord(y), w.x_le(y)
    Ls = 8 * w.rib_spacing(0.0)
    m = U.build(w, ny=96, prismatic=(c, xl, Ls), rib_every=12, rib_root=False)
    m.links = [k for k in m.links if abs(m.nodes[k[0]][1] - Ls) > 1e-9]   # loaded end: all nodes on the master
    _, ud = W.ud_ply(w.ply_t)
    L, neq = model_lines(m, ud, f"WingStruct section segment y = {y} m")
    ny = m.info["ny"]
    X0, Z0 = xl - 0.4 * c, 0.0
    master = max(m.nodes) + 1
    L += [f"N,{master},{X0:.8e},{Ls:.8e},{Z0:.8e}", "ET,3,MASS21", "R,3,1e-9,1e-9,1e-9,1e-12,1e-12,1e-12",
          "TYPE,3", "REAL,3", f"EN,{len(m.elems) + 1},{master}"]
    ring = [n for n, p in m.nodes.items() if abs(p[1] - Ls) < 1e-9]
    for s in ring:
        x, _, z = m.nodes[s]
        rx, rz = x - X0, z - Z0
        neq += 1; L.append(f"CE,{neq},0,{s},UX,1,{master},UX,-1,{master},ROTY,{-rz:.8e}")
        neq += 1; L.append(f"CE,{neq},0,{s},UY,1,{master},UY,-1,{master},ROTZ,{-rx:.8e}")
        L.append(f"CE,{neq},0,{master},ROTX,{rz:.8e}")
        neq += 1; L.append(f"CE,{neq},0,{s},UZ,1,{master},UZ,-1,{master},ROTY,{rx:.8e}")
        for lab in ("ROTX", "ROTY", "ROTZ"):
            neq += 1; L.append(f"CE,{neq},0,{s},{lab},1,{master},{lab},-1")
    up, lo = m.info["up"], m.info["lo"]
    meas = {}
    for j in (42, 54):
        meas[j] = up[j] + lo[j][1:-1]
    nl = meas[42] + meas[54]
    L.append("FINISH")
    first = True
    for k, (lab, val) in enumerate(SEC_LOADS, start=1):
        L += ["/SOLU", "ANTYPE,STATIC"] + (["IRLF,-1"] if first else ["IRLF,0"]) + ["FDELE,ALL,ALL",
              f"F,{master},{lab},{val:.8e}", "SOLVE", "FINISH", "/POST1", "SET,LAST", "RSYS,0"]
        if first:
            L += apdl.array("NL_", nl)
        L += apdl.write_disp(f"sec_{tag}_{k}", "NL_", len(nl)) + ["FINISH"]
        first = False
    L += ["/EXIT,NOSAVE"]
    (out / f"sec_{tag}.inp").write_text("\n".join(solu_print(L)) + "\n")
    return {"y": y, "c": c, "x_le": xl, "L": Ls, "X0": X0, "Z0": Z0, "rows": {"42": meas[42], "54": meas[54]},
            "y_rows": {"42": Ls * 42 / ny, "54": Ls * 54 / ny}, "loads": SEC_LOADS,
            "node_xyz": {n: m.nodes[n] for n in nl},
            "mass": U.mass(m, {1: ud[4], 2: W.CORE["rho"]})}


# ---------------------------------------------------------------- missile fin
def fin_input(prj, out, refine=3):
    f = prj.fin()
    level = prj.fin_level()
    _, nu0, nv0 = plate.MESHES[level]
    nu, nv = nu0 * refine, nv0 * refine
    E1, E2, G12, nu12 = plate.ud()
    ud = (E1, E2, G12, nu12, fin_model.WOVEN_RHO)
    nodes, index = {}, {}
    for j in range(nv + 1):
        y = f.span * j / nv
        c = f.chord(y)
        if c <= 1e-9:
            index[(None, j)] = len(nodes) + 1
            nodes[len(nodes) + 1] = (f.x_le(y), y, 0.0)
            continue
        for i in range(nu + 1):
            index[(i, j)] = len(nodes) + 1
            nodes[len(nodes) + 1] = (f.x_le(y) + c * i / nu, y, 0.0)
    node = lambda i, j: index.get((i, j), index.get((None, j)))
    elems = []
    for j in range(nv):
        for i in range(nu):
            elems.append((node(i, j), node(i + 1, j), node(i + 1, j + 1), node(i, j + 1)))
    s = f.n_woven * fin_model.WOVEN_T
    t = fin_model.WOVEN_T / 2
    secs, sec_of = {}, []
    for e in elems:
        pts = [nodes[k] for k in e]
        if e[2] == e[3]:
            pts = pts[:3]
        x = sum(p[0] for p in pts) / len(pts)
        y = sum(p[1] for p in pts) / len(pts)
        h = max(f.depth(x, y), plate.MIN_DEPTH)
        core = h - 2 * s
        if core > 1e-9:
            face = [(1, t, a) for a in [45.0, -45.0] * f.n_woven]          # outer surface inwards
            lay = list(reversed(face)) + [(2, core, 0.0)] + face
            key = ("s", round(core * 1e6))
        else:
            q = h / 8
            lay = [(1, q, a) for a in (45.0, -45.0, 45.0, -45.0, -45.0, 45.0, -45.0, 45.0)]
            key = ("w", round(h * 1e6))
        if key not in secs:
            secs[key] = (len(secs) + 1, lay)
        sec_of.append(secs[key][0])
    L = apdl.header("WingStruct missile fin") + apdl.materials(ud, rho_ud=fin_model.WOVEN_RHO,
                                                               foam=(plate.FOAM_E, plate.FOAM_NU,
                                                                     fin_model.FOAM_RHO))
    for key, (sid, lay) in secs.items():
        L += apdl.section(sid, f"S{sid}", lay, "MID")
    L += apdl.nodes(nodes) + ["TYPE,1", "MAT,1"]
    cur = None
    for k, (e, sid) in enumerate(zip(elems, sec_of), start=1):
        if sid != cur:
            L.append(f"SECNUM,{sid}")
            cur = sid
        L.append(f"EN,{k},{e[0]},{e[1]},{e[2]},{e[3]}")
    fixed = [n for n, p in nodes.items() if abs(p[1]) < 1e-12]
    L += [f"D,{n},ALL,0" for n in fixed]
    allnodes = list(nodes)
    L += ["FINISH", "/SOLU", "ANTYPE,MODAL", f"MODOPT,LANB,{N_MODES_FIN}", f"MXPAND,{N_MODES_FIN},,,NO",
          "SOLVE", "FINISH", "/POST1"]
    L += apdl.array("NL_", allnodes)
    L += ["*GET,NSET_,ACTIVE,0,SET,NSET", "*CFOPEN,fin_freq,txt", "*DO,IM_,1,NSET_", "SET,1,IM_",
          "*GET,FR_,ACTIVE,0,SET,FREQ", "*VWRITE,IM_,FR_", "(F6.0,E18.9)", "*ENDDO", "*CFCLOS"]
    L += ["/DELETE,fin_modes,txt", "*DO,IM_,1,NSET_", "SET,1,IM_"] + apdl.write_disp("fin_modes", "NL_", len(allnodes), append=True,
                                                           label="IM_") + ["*ENDDO", "FINISH"]
    # static: linear pressure on the elements with the resultant N*SF at the centre of pressure (as WingStruct)
    loads = prj.fin_loads()
    mm = {"nodes": [(p[0], p[1]) for p in nodes.values()], "elements": [tuple(k - 1 for k in e) for e in elems]}
    p = plate.pressure_field(mm, loads)
    L += ["/SOLU", "ANTYPE,STATIC", "IRLF,-1"] + [f"SFE,{k},1,PRES,,{-v:.8e}" for k, v in enumerate(p, start=1)]
    L += ["SOLVE", "FINISH", "/POST1", "SET,LAST", "RSYS,0"]
    L += apdl.write_disp("fin_static", "NL_", len(allnodes))
    L += apdl.array("RN_", fixed)
    L += ["RZ_=0", f"*DO,K_,1,{len(fixed)}", "*GET,V_,NODE,RN_(K_),RF,FZ", "RZ_=RZ_+V_", "*ENDDO",
          "*CFOPEN,fin_reac,txt", "*VWRITE,RZ_", "(E18.9)", "*CFCLOS", "FINISH", "/EXIT,NOSAVE"]
    (out / "fin.inp").write_text("\n".join(solu_print(L)) + "\n")
    mass = 0.0
    for e, sid in zip(elems, sec_of):
        lay = [v for v in secs.values() if v[0] == sid][0][1]
        rhoh = sum((fin_model.WOVEN_RHO if l[0] == 1 else fin_model.FOAM_RHO) * l[1] for l in lay)
        pts = [nodes[k] for k in e]
        x1, y1, _ = pts[0]; x2, y2, _ = pts[1]; x3, y3, _ = pts[2]; x4, y4, _ = pts[3]
        area = abs((x1 * y2 - x2 * y1) + (x2 * y3 - x3 * y2) + (x3 * y4 - x4 * y3) + (x4 * y1 - x1 * y4)) / 2
        mass += area * rhoh
    return {"nu": nu, "nv": nv, "refine": refine, "level": level, "nodes": allnodes,
            "node_xy": {n: nodes[n][:2] for n in allnodes}, "design_force": loads.design, "mass": mass,
            "n_sections": len(secs)}


BAT = r"""@echo off
rem Runs the WingStruct / ANSYS comparison models with MAPDL 2023 R1 (batch mode, no GUI).
rem Results: *.txt files in this folder (send them back), the MAPDL output in *.out.
setlocal
cd /d "%~dp0"
set "MAPDL=%ANSYS231_DIR%\bin\winx64\MAPDL.exe"
if not exist "%MAPDL%" set "MAPDL=C:\Program Files\ANSYS Inc\v231\ansys\bin\winx64\MAPDL.exe"
if not exist "%MAPDL%" (
  echo MAPDL.exe not found. Edit the MAPDL line of this file.
  pause
  exit /b 1
)
for %%J in (uav sec_root sec_mid sec_tip fin) do (
  echo Running %%J ...
  "%MAPDL%" -b -np 2 -dir "%~dp0." -j %%J -i "%~dp0%%J.inp" -o "%~dp0%%J.out"
  if exist "%~dp0%%J.rst" del "%~dp0%%J.rst"
)
echo All done.
pause
"""


README = """So sanh WingStruct voi ANSYS MAPDL 2023 R1
=========================================

1. Chep ca thu muc nay vao may co ANSYS (vi du E:\\App composite\\sosanhWingStruct_ANSYS).
2. Bam dup run_all.bat. ANSYS chay nen (khong mo giao dien) lan luot 5 mo hinh:
     uav       canh UAV mau, vo SHELL181 xep lop: khoi luong, 30 dao dong, tai bay, Tsai-Hill
     sec_root  doan canh thang voi mat cat goc  (y = 0)    : EA, EI, GJ, tam cat, tam khoi luong
     sec_mid   doan canh thang voi mat cat giua (y = 0.75 m)
     sec_tip   doan canh thang voi mat cat dau  (y = 1.5 m)
     fin       canh ten lua mau, tam sandwich: 10 dao dong, tai ap suat
   Moi mo hinh mat khoang 1-10 phut. Neu khong tim thay MAPDL.exe, sua dong "set MAPDL=" trong run_all.bat.
3. Chay xong, gui lai TAT CA cac file *.txt va *.out trong thu muc (khong can file .inp, .db, .rst).
   Neu co loi, file .out (hoac .err) cua mo hinh do cho biet dong lenh bi loi.
"""


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    uav = model.new_project("uav", "sample_uav")
    meta = {"uav": uav_input(uav, out)}
    meta["sections"] = {tag: section_input(uav, out, y, tag)
                        for tag, y in (("root", 0.0), ("mid", 0.75), ("tip", uav.wing().span))}
    fin = model.new_project("fin", "sample_fin")
    meta["fin"] = fin_input(fin, out)
    (out / "meta.json").write_text(json.dumps(meta))
    (out / "run_all.bat").write_text(BAT.replace("\n", "\r\n"))
    (out / "DOC_TRUOC.txt").write_text(README.replace("\n", "\r\n"), encoding="utf-8")
    for p in sorted(out.iterdir()):
        print(f"{p.name:16s} {p.stat().st_size / 1e6:7.2f} MB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ansys_compare_out")
