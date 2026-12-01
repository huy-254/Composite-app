"""Small mechanics helpers in pure Python (no numpy needed).

Units inside this module are SI (Pa, m) unless a name says otherwise.
The heavy lifting (ply micromechanics, laminate A/B/D) is done by the Fortran
solvers; this module only does the 3x3 algebra around them:
    - engineering constants of a laminate from its A matrix
    - Tsai-Hill failure index of each ply for a given in-plane strain
    - properties of a woven ply built from two UD plies (0/90)
"""
import math

STRENGTH_KEYS = ("sLc_tens", "sLc_compr", "sTc_tens", "sTc_compr", "sLTc")


# ---------- 3x3 algebra ----------
def det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def inv3(m):
    d = det3(m)
    scale = max(abs(v) for row in m for v in row) or 1.0
    if abs(d) <= 1e-12 * scale ** 3:
        raise ValueError("singular matrix")
    c = [[m[1][1] * m[2][2] - m[1][2] * m[2][1], -(m[0][1] * m[2][2] - m[0][2] * m[2][1]),
          m[0][1] * m[1][2] - m[0][2] * m[1][1]],
         [-(m[1][0] * m[2][2] - m[1][2] * m[2][0]), m[0][0] * m[2][2] - m[0][2] * m[2][0],
          -(m[0][0] * m[1][2] - m[0][2] * m[1][0])],
         [m[1][0] * m[2][1] - m[1][1] * m[2][0], -(m[0][0] * m[2][1] - m[0][1] * m[2][0]),
          m[0][0] * m[1][1] - m[0][1] * m[1][0]]]
    return [[c[i][j] / d for j in range(3)] for i in range(3)]


def matvec(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def scale_mat(m, s):
    return [[v * s for v in row] for row in m]


# ---------- ply and laminate ----------
def ply_compliance(E1, E2, G12, nu12):
    """Compliance matrix S (1/Pa) of an orthotropic ply in its material axes."""
    return [[1 / E1, -nu12 / E1, 0.0],
            [-nu12 / E1, 1 / E2, 0.0],
            [0.0, 0.0, 1 / G12]]


def transformation(theta):
    """Stress transformation matrix T(theta), theta in radians."""
    c, s = math.cos(theta), math.sin(theta)
    return [[c * c, s * s, 2 * c * s],
            [s * s, c * c, -2 * c * s],
            [-c * s, c * s, c * c - s * s]]


def engineering_constants(A, thickness_m):
    """Effective in-plane E1, E2, G12 (Pa) and nu12 of a laminate from A (N/m) and thickness (m)."""
    S = inv3(scale_mat(A, 1.0 / thickness_m))
    return {"E1": 1 / S[0][0], "E2": 1 / S[1][1], "G12": 1 / S[2][2], "nu12": -S[1][0] / S[0][0]}


def ply_z_coordinates(thicknesses_mm, h0_mm=0.0):
    """(z_bottom, z_top) in mm of each ply; ply 1 at the bottom, z = 0 at mid-plane shifted by h0."""
    z = -sum(thicknesses_mm) / 2 + h0_mm
    out = []
    for t in thicknesses_mm:
        out.append((z, z + t))
        z += t
    return out


def tsai_hill(sigma12, X_t, X_c, Y_t, Y_c, S):
    """Tsai-Hill failure index f of a ply; f >= 1 means failure. Stresses and strengths in Pa."""
    s1, s2, t12 = sigma12
    X = X_t if s1 > 0 else X_c
    Y = Y_t if s2 > 0 else Y_c
    return math.sqrt((s1 / X) ** 2 - s1 * s2 / X ** 2 + (s2 / Y) ** 2 + (t12 / S) ** 2)


def ply_stresses(E1, E2, G12, nu12, theta, strain_xy):
    """Stress (Pa) in material axes of a ply at angle theta for laminate strain (eps_x, eps_y, gamma_xy)."""
    ex, ey, gxy = strain_xy
    e12 = matvec(transformation(theta), [ex, ey, gxy / 2])  # tensor shear strain
    e12[2] *= 2  # back to engineering shear strain
    Q = inv3(ply_compliance(E1, E2, G12, nu12))
    return matvec(Q, e12)


# ---------- woven ply ----------
def woven_thickness_mm(areal_weight_gsm, rho_f, vf):
    """Thickness (mm) of one UD layer of the weave: t = m_f / (rho_f * vf)."""
    return areal_weight_gsm / (rho_f * vf)


def woven_properties(ud, t_ud_mm, A):
    """Properties of a balanced woven ply modelled as two UD layers [0, 90].

    ud:      UD ply properties (GPa, MPa, kg/m3) - keys E1c, E2c, G12c, nju12_c, strengths, rho_c
    t_ud_mm: thickness of one UD layer (mm)
    A:       A matrix (N/m) of the [0, 90] laminate, from the laminate solver
    Returns the woven ply properties with the same keys (GPa, MPa, kg/m3) plus the
    intermediate values used, for the explanation panel.
    """
    t_m = 2 * t_ud_mm * 1e-3
    eng = engineering_constants(A, t_m)
    S_lam = inv3(scale_mat(A, 1.0 / t_m))
    layer = dict(E1=ud["E1c"] * 1e9, E2=ud["E2c"] * 1e9, G12=ud["G12c"] * 1e9, nu12=ud["nju12_c"])
    strengths = dict(X_t=ud["sLc_tens"] * 1e6, X_c=ud["sLc_compr"] * 1e6, Y_t=ud["sTc_tens"] * 1e6,
                     Y_c=ud["sTc_compr"] * 1e6, S=ud["sLTc"] * 1e6)

    def strength(stress):
        strain = matvec(S_lam, stress)
        f = max(tsai_hill(ply_stresses(theta=th, strain_xy=strain, **layer), **strengths)
                for th in (0.0, math.pi / 2))
        return 1.0 / f / 1e6  # unit stress of 1 Pa -> strength in MPa

    props = {
        "E1c": eng["E1"] / 1e9, "E2c": eng["E2"] / 1e9, "G12c": eng["G12"] / 1e9, "nju12_c": eng["nu12"],
        "sLc_tens": strength([1.0, 0.0, 0.0]), "sLc_compr": strength([-1.0, 0.0, 0.0]),
        "sTc_tens": strength([0.0, 1.0, 0.0]), "sTc_compr": strength([0.0, -1.0, 0.0]),
        "sLTc": strength([0.0, 0.0, 1.0]), "rho_c": ud["rho_c"],
    }
    return props
