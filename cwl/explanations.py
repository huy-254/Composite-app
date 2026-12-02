"""Explanation texts (formulas with the numbers substituted) for the Explanation panel.

Pure Python, no tkinter, so it can be tested on its own. Blocks are tuples:
("h", title), ("p", paragraph), ("f", formula line), ("table", header, rows).
"""
import math

from .expr import try_eval


def fmt(v, digits=5):
    if v is None:
        return "—"
    if v == 0:
        return "0"
    return f"{v:.{digits}g}"


def fiber_matrix_explanation(key, i, p):
    """Formula and intermediate values for one property of a fiber & matrix ply.

    i: evaluated inputs (GPa, MPa, kg/m3, rad); p: computed ply properties.
    """
    vf = i["vf"]
    sv = math.sqrt(vf)
    if key == "E1c":
        return [("p", "Rule of mixtures along the fibers:"),
                ("f", "E1 = E1f·vf + Em·(1 − vf)"),
                ("f", f"   = {fmt(i['E1f'])}·{fmt(vf)} + {fmt(i['Em'])}·{fmt(1 - vf)} = {fmt(p['E1c'])} GPa")]
    if key == "E2c":
        return [("p", "Transverse modulus (square-root rule of mixtures):"),
                ("f", "E2 = Em·[(1 − √vf) + √vf / (1 − √vf·(1 − Em/E2f))]"),
                ("f", f"√vf = {fmt(sv)},  Em/E2f = {fmt(i['Em'] / i['E2f'])}"),
                ("f", f"E2 = {fmt(p['E2c'])} GPa")]
    if key == "G12c":
        return [("p", "In-plane shear modulus (same form as E2):"),
                ("f", "G12 = Gm·[(1 − √vf) + √vf / (1 − √vf·(1 − Gm/G12f))]"),
                ("f", f"√vf = {fmt(sv)},  Gm/G12f = {fmt(i['G12m'] / i['G12f'])}"),
                ("f", f"G12 = {fmt(p['G12c'])} GPa")]
    if key == "nju12_c":
        return [("f", "ν12 = ν12f·vf + νm·(1 − vf)"),
                ("f", f"    = {fmt(i['nju12_f'])}·{fmt(vf)} + {fmt(i['nju12_m'])}·{fmt(1 - vf)} = {fmt(p['nju12_c'])}")]
    if key == "rho_c":
        return [("f", "ρ = ρf·vf + ρm·(1 − vf)"),
                ("f", f"  = {fmt(i['rho_f'])}·{fmt(vf)} + {fmt(i['rho_m'])}·{fmt(1 - vf)} = {fmt(p['rho_c'])} kg/m³")]
    if key == "sLc_tens":
        ef = i["sLf_tens"] / i["E1f"] / 1000
        em = i["sLm_tens"] / i["Em"] / 1000
        out = [("p", "Failure strains of fiber and matrix:"),
               ("f", f"εf = σf/E1f = {fmt(ef)},   εm = σm/Em = {fmt(em)}")]
        if ef < em:
            vmin = (i["sLm_tens"] - ef * i["Em"] * 1000) / (i["sLf_tens"] - ef * i["Em"] * 1000)
            if vf < vmin:
                out += [("p", f"The fibers break first, but vf = {fmt(vf)} is below vf,min = {fmt(vmin)}: "
                              "the matrix carries the load after the fibers break."),
                        ("f", f"XT = σm·(1 − vf) = {fmt(p['sLc_tens'])} MPa")]
            else:
                out += [("p", "The fibers break first (εf < εm):"),
                        ("f", f"XT = εf·E1 = {fmt(ef)}·{fmt(p['E1c'])} GPa = {fmt(p['sLc_tens'])} MPa")]
        else:
            out += [("p", "The matrix cracks first (εm < εf):"),
                    ("f", f"XT = εm·E1 = {fmt(em)}·{fmt(p['E1c'])} GPa = {fmt(p['sLc_tens'])} MPa")]
        return out
    ds = math.sqrt(4 * vf / math.pi)
    if key in ("sTc_tens", "sTc_compr"):
        F = 1 / (ds * (i["Em"] / i["E2f"] - 1) + 1)
        sm = i["sLm_tens"] if key == "sTc_tens" else i["sLm_compr"]
        label = "YT" if key == "sTc_tens" else "YC"
        return [("p", "The fibers raise the strain in the matrix between them by the factor F:"),
                ("f", "d/s = √(4·vf/π),   F = 1 / [d/s·(Em/E2f − 1) + 1]"),
                ("f", f"d/s = {fmt(ds)},   F = {fmt(F)}"),
                ("f", f"{label} = E2·σm / (Em·F) = {fmt(p['E2c'])}·{fmt(sm)} / ({fmt(i['Em'])}·{fmt(F)}) "
                      f"= {fmt(p[key])} MPa")]
    if key == "sLTc":
        F = 1 / (ds * (i["G12m"] / i["G12f"] - 1) + 1)
        return [("f", "F = 1 / [d/s·(Gm/G12f − 1) + 1]"),
                ("f", f"d/s = {fmt(ds)},   F = {fmt(F)}"),
                ("f", f"S = G12·τm / (Gm·F) = {fmt(p['G12c'])}·{fmt(i['sLTm'])} / ({fmt(i['G12m'])}·{fmt(F)}) "
                      f"= {fmt(p['sLTc'])} MPa")]
    if key == "sLc_compr":
        Em, E1f, Gm, tm, phi = i["Em"] * 1e3, i["E1f"] * 1e3, i["G12m"] * 1e3, i["sLTm"], i["phi"]
        ext = 2 * vf * math.sqrt(vf * Em * E1f / 3 / (1 - vf))
        shear = tm / (tm / (Gm / (1 - vf)) + phi)
        F = 1 / (ds * (i["Em"] / i["E2f"] - 1) + 1)
        eT = i["sLm_tens"] / Em / F
        rupt = p["E1c"] * 1e3 * eT / p["nju12_c"]
        rows = [["fiber microbuckling, extension mode", fmt(ext)],
                ["fiber microbuckling, shear mode (with φ)", fmt(shear)],
                ["transverse tensile rupture", fmt(rupt)]]
        return [("p", "XC is the smallest of three failure modes (MPa):"),
                ("f", "extension:  2·vf·√(vf·Em·E1f / (3·(1 − vf)))"),
                ("f", "shear:      τm / (τm·(1 − vf)/Gm + φ)"),
                ("f", "rupture:    E1·εT / ν12,   εT = εm / F"),
                ("table", ["mode", "MPa"], rows),
                ("f", f"XC = {fmt(p['sLc_compr'])} MPa")]
    return []


def woven_explanation(key, project, ply):
    p = ply.props or {}
    base = project.ply(ply.inputs.get("base"))
    m_f = try_eval(ply.inputs.get("areal_weight", ""))
    rho_f = try_eval(ply.inputs.get("rho_f", ""))
    vf = try_eval(ply.inputs.get("vf", ""))
    t_ud = p.get("_t_ud")
    out = [("p", "The woven ply is modelled as two UD layers of the base ply, at 0° and 90°."),
           ("f", f"t_UD = m_f / (ρf·vf) = {fmt(m_f)} / ({fmt(rho_f)}·{fmt(vf)}) = {fmt(t_ud, 4)} mm,"
                 f"   t = 2·t_UD = {fmt(p.get('_thickness'), 4)} mm")]
    if key in ("E1c", "E2c", "G12c", "nju12_c"):
        out += [("p", "The A matrix of the [0/90] pair divided by its thickness gives the in-plane stiffness; "
                      "its inverse gives the engineering constants:"),
                ("f", "[S] = (A / t)⁻¹,   E1 = 1/S11,   E2 = 1/S22,   G12 = 1/S66,   ν12 = −S21/S11")]
    elif key == "rho_c":
        out += [("p", "Same density as the base ply.")]
    else:
        out += [("p", "Apply a unit stress in one direction, find the strain of the [0/90] pair, then the stress "
                      "in each UD layer. The strength is 1 / (largest Tsai-Hill index of the two layers):"),
                ("f", "f = √[(σ1/X)² − σ1·σ2/X² + (σ2/Y)² + (τ12/S)²],   strength = 1 / max(f)")]
    if base is not None:
        out.append(("p", f"Base ply: {base.name}"))
    return out


def section_explanation(key, row):
    """Explanation of one section property at one station (row from wing.section_analysis)."""
    y, c = row["y"], row["c"]
    head = ("p", f"Values at y = {fmt(y, 4)} m (chord c = {fmt(c, 4)} m).")
    if key == "EA":
        return [("h", f"Axial stiffness  EA = {fmt(row['EA'])} N"), head,
                ("f", "EA = Σ Ex,i · A_i      (skin, spar webs, caps, side caps, reinforcement strips)"),
                ("p", "Ex,i is the effective modulus of each part along the span, from its laminate: "
                      "Ex = 1/S11 with S = (A/t)⁻¹. Foam cores count with their own (small) modulus.")]
    if key == "EI":
        return [("h", f"Bending stiffness (vertical)  EI = {fmt(row['EI'])} N·m²"), head,
                ("f", "z_E = Σ Ex,i·A_i·z_i / Σ Ex,i·A_i" + f"   = {fmt(row['z_E'], 4)}·c   (neutral axis)"),
                ("f", "EI = Σ Ex,i·(I_i + A_i·(z_i − z_E)²)"),
                ("p", "The spar caps use the bending stiffness of their own laminate (D matrix) about the neutral "
                      "axis; the skin is split into 2 × 100 strips that follow the airfoil.")]
    if key == "EI_z":
        return [("h", f"Bending stiffness (chordwise)  EI_z = {fmt(row['EI_z'])} N·m²"), head,
                ("f", "x_N = Σ Ex,i·A_i·x_i / Σ Ex,i·A_i" + f"   = {fmt(row['x_N'], 4)}·c"),
                ("f", "EI_z = Σ Ex,i·(I_i,own + A_i·(x_i − x_N)²)"),
                ("f", "EI_xz = −Σ Ex,i·A_i·(x_i − x_N)·(z_i − z_E)" + f"   = {fmt(row['EI_xz'])} N·m²"),
                ("p", "EI_xz couples vertical and chordwise bending: it is not zero because the section is not "
                      "symmetric about the chord line.")]
    if key == "GJ":
        return [("h", f"Torsional stiffness  GJ = {fmt(row['GJ'])} N·m²"), head,
                ("p", "Three closed cells (nose, box between the spars, trailing cell). For a torque T the shear "
                      "flows q1, q2, q3 must give the same twist rate in every cell:"),
                ("f", "dθ/dy = 1/(2·A_R·G) ∮ q ds/t   (same for R = 1, 2, 3)"),
                ("f", "T = 2·(A1·q1 + A2·q2 + A3·q3),        GJ = T / (dθ/dy)"),
                ("table", ["cell", "area (m²)", "q for T = 1 N·m (N/m)"],
                 [[str(i + 1), fmt(row[f"A{i + 1}"] * c * c), fmt(row[f"q{i + 1}"])] for i in range(3)])]
    if key == "x_E":
        return [("h", f"Shear centre  x_E = {fmt(row['x_E'], 4)}·c from the leading edge"), head,
                ("p", "A shear force through the shear centre bends the wing without twisting it. Cut the three "
                      "cells open, find the open-section shear flow in the spar webs, then close the cells with "
                      "constant flows so that the twist is zero. Moments about the leading edge give x_E."),
                ("p", f"Centre of mass x_C = {fmt(row['x_C'], 4)}·c. The distance (x_C − x_E)·c couples "
                      "bending and torsion in the vibration modes.")]
    if key == "kGA":
        return [("h", f"Transverse shear stiffness  κGA = {fmt(row['kGA'])} N"), head,
                ("p", "From the complementary strain energy of the shear flows caused by a shear force S "
                      "through the shear centre:"),
                ("f", "κGA = S² / ∮ q²/(G·t) ds"),
                ("p", "Used by the Timoshenko beam (stage G3).")]
    if key == "m":
        return [("h", f"Mass per unit length  m = {fmt(row['m'])} kg/m"), head,
                ("f", "m = Σ ρ_i·A_i + rib mass / rib spacing"),
                ("f", f"I_m = {fmt(row['Im'])} kg·m   (about the elastic axis),   ρI = {fmt(row['rhoI'])} kg·m"),
                ("p", "The ribs are smeared along the span using the spacing of the rib bay around the section.")]
    return [("p", "")]


def beam_explanation(theory):
    out = [("h", "Equivalent beam model"),
           ("p", "The full wing is a beam along y, clamped at the fuselage (all 5 degrees of freedom fixed at "
                 "y = ±clamp). Each node has 5 degrees of freedom: w, θ (vertical bending), φ (twist), u, ψ "
                 "(in-plane bending). The section properties come from 4 Structure Details."),
           ("f", "U = ½∫ [EI·w''² + 2·EI_xz·w''·u'' + EI_z·u''² + GJ·φ'²] dy"),
           ("f", "T = ½∫ [m·((ẇ − e·φ̇)² + (u̇ − e_z·φ̇)²) + I_m·φ̇²] dy"),
           ("p", "e and e_z are the distances from the shear centre (elastic axis) to the centre of mass: they "
                 "couple bending and torsion through the mass matrix.")]
    if theory in ("timo", "both"):
        out += [("p", "Timoshenko: vertical bending also includes the shear deformation (κGA) and the rotary "
                      "inertia ρI, with Φ = 12·EI/(κGA·L²). As κGA → ∞ it becomes the Euler-Bernoulli beam.")]
    return out


def modal_explanation():
    return [("h", "Natural frequencies"),
            ("f", "K·φ = ω²·M·φ,     f = ω / 2π"),
            ("p", "The wing is symmetric about y = 0, so every mode is either symmetric (w, φ, u the same on "
                  "both halves) or antisymmetric (opposite signs). Because both halves are clamped at the "
                  "fuselage, most modes come in symmetric/antisymmetric pairs with the same frequency."),
            ("p", "The type of a mode is the group of degrees of freedom with the largest share of the kinetic "
                  "energy φᵀ·M·φ: vertical bending (w, θ), torsion (φ) or in-plane bending (u, ψ).")]


def static_explanation():
    return [("h", "Static analysis"),
            ("p", "Point loads (split between the front and rear spar) and the weight n·g·m act on the wing. "
                  "At each station the shear force and the torque about the shear centre of all loads outboard "
                  "are computed; their changes between stations are applied as nodal forces and moments:"),
            ("f", "K·d = F"),
            ("p", "Every section turns by the twist φ about its shear centre and moves by w (vertical) and u "
                  "(chordwise). A point of the airfoil at (d_x, d_z) from the shear centre moves by:"),
            ("f", "u_x = u + d_x·(cos φ − 1) − d_z·sin φ\nu_z = w + d_x·sin φ + d_z·(cos φ − 1)\n"
                  "|u| = √(u_x² + u_z²)"),
            ("p", "The wing is drawn with its real airfoil at true proportions (display scale × 1).")]
