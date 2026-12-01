"""Tests for stage G1: ply and laminate calculations, woven ply, project files.

Run from the project root:  python -m unittest discover tests
The Fortran solvers must be built first (build_fortran.sh / build_fortran.bat).
"""
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cwl import mech, model, solvers  # noqa: E402
from cwl.explanations import fiber_matrix_explanation  # noqa: E402


def reference_abd(layers, h0):
    """Independent CLT (pure Python): layers = (E1, E2, G12, nu12 [GPa], angle deg, t mm); ply 1 at bottom."""
    t = [l[5] * 1e-3 for l in layers]
    z = [-sum(t) / 2 + h0 * 1e-3]
    for ti in t:
        z.append(z[-1] + ti)
    A = [[0.0] * 3 for _ in range(3)]
    B = [[0.0] * 3 for _ in range(3)]
    D = [[0.0] * 3 for _ in range(3)]
    for k, (E1, E2, G12, nu12, ang, _) in enumerate(layers):
        E1, E2, G12 = E1 * 1e9, E2 * 1e9, G12 * 1e9
        nu21 = nu12 * E2 / E1
        d = 1 - nu12 * nu21
        Q11, Q22, Q12, Q66 = E1 / d, E2 / d, nu12 * E2 / d, G12
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        Qb = [[0.0] * 3 for _ in range(3)]
        Qb[0][0] = Q11 * c**4 + 2 * (Q12 + 2 * Q66) * s**2 * c**2 + Q22 * s**4
        Qb[1][1] = Q11 * s**4 + 2 * (Q12 + 2 * Q66) * s**2 * c**2 + Q22 * c**4
        Qb[0][1] = Qb[1][0] = (Q11 + Q22 - 4 * Q66) * s**2 * c**2 + Q12 * (s**4 + c**4)
        Qb[2][2] = (Q11 + Q22 - 2 * Q12 - 2 * Q66) * s**2 * c**2 + Q66 * (s**4 + c**4)
        Qb[0][2] = Qb[2][0] = (Q11 - Q12 - 2 * Q66) * s * c**3 + (Q12 - Q22 + 2 * Q66) * s**3 * c
        Qb[1][2] = Qb[2][1] = (Q11 - Q12 - 2 * Q66) * s**3 * c + (Q12 - Q22 + 2 * Q66) * s * c**3
        for i in range(3):
            for j in range(3):
                A[i][j] += Qb[i][j] * (z[k + 1] - z[k])
                B[i][j] += Qb[i][j] * (z[k + 1] ** 2 - z[k] ** 2) / 2
                D[i][j] += Qb[i][j] * (z[k + 1] ** 3 - z[k] ** 3) / 3
    return A, B, D


def rel_err(M, R):
    scale = max(abs(v) for row in R for v in row) or 1.0
    return max(abs(M[i][j] - R[i][j]) for i in range(3) for j in range(3)) / scale


class LaminateTests(unittest.TestCase):
    def test_random_layups_match_reference_clt(self):
        rng = random.Random(7)
        for _ in range(150):
            n = rng.randint(1, 8)
            layers = [(rng.uniform(5, 200), rng.uniform(1, 15), rng.uniform(1, 8), rng.uniform(0.2, 0.4),
                       rng.choice([0, 30, 45, -45, 60, 90, rng.uniform(-90, 90)]), rng.uniform(0.05, 5))
                      for _ in range(n)]
            h0 = rng.uniform(-2, 2)
            A, B, D = solvers.laminate_abd(layers, h0)
            Ar, Br, Dr = reference_abd(layers, h0)
            self.assertLess(rel_err(A, Ar), 1e-6)
            self.assertLess(rel_err(D, Dr), 1e-6)
            # B can be ~0 for symmetric cases: compare against the D/A scale
            scale = math.sqrt(max(abs(v) for r in Ar for v in r) * max(abs(v) for r in Dr for v in r))
            self.assertLess(max(abs(B[i][j] - Br[i][j]) for i in range(3) for j in range(3)) / scale, 1e-6)

    def test_unequal_thickness_D(self):
        """The D-matrix bug fixed in G1: carbon 0.125 mm / foam 10 mm."""
        _, _, D = solvers.laminate_abd([(121, 8.6, 4.7, 0.27, 0, 0.125), (0.31, 0.31, 0.073, 0.3, 0, 10)])
        self.assertAlmostEqual(D[0][0], 408.52, delta=0.01)

    def test_symmetric_layup_has_zero_B(self):
        prj = model.sample_project()
        r = prj.laminates[0].results
        scale = max(abs(v) for row in r["A"] for v in row) * 1e-3
        self.assertTrue(all(abs(v) < 1e-9 * scale for row in r["B"] for v in row))


class PlyTests(unittest.TestCase):
    def example_inputs(self, phi):
        return {"E1f": 230, "E2f": 15, "G12f": 7, "Em": 3.5, "G12m": 1.2, "vf": 0.6, "sLf_tens": 3500,
                "sLm_tens": 50, "phi": phi, "sLm_compr": 150, "sLTm": 60, "rho_f": 1600, "rho_m": 1200,
                "nju12_f": 0.25, "nju12_m": 0.35}

    def test_example_data(self):
        """Expected values listed in example_data.txt (carbon/epoxy, phi = 2 deg)."""
        p = solvers.ply_properties(self.example_inputs(2 * math.pi / 180))
        expected = {"E1c": 139.4, "E2c": 7.464, "G12c": 2.866, "nju12_c": 0.29, "sLc_tens": 1991.43,
                    "sLc_compr": 1092.8, "sTc_tens": 35.18, "sTc_compr": 105.53, "sLTc": 39.51, "rho_c": 1440}
        for k, v in expected.items():
            self.assertAlmostEqual(p[k], v, delta=abs(v) * 1e-3, msg=k)

    def test_explanation_compressive_modes_match_solver(self):
        """XC shown in the explanation is the minimum of the three modes computed by the solver."""
        inputs = self.example_inputs(2 * math.pi / 180)
        p = solvers.ply_properties(inputs)
        blocks = fiber_matrix_explanation("sLc_compr", inputs, p)
        table = next(b for b in blocks if b[0] == "table")
        modes = [float(row[1]) for row in table[2]]
        self.assertAlmostEqual(min(modes), p["sLc_compr"], delta=p["sLc_compr"] * 1e-4)

    def test_woven_ply(self):
        prj = model.sample_project()
        ud, woven = prj.plies[0], prj.plies[1]
        w = woven.props
        self.assertAlmostEqual(w["E1c"], w["E2c"], places=6)  # balanced weave
        self.assertAlmostEqual(w["_t_ud"], 300 / (1810 * 0.63), places=9)
        self.assertAlmostEqual(woven.thickness_mm(), 2 * 300 / (1810 * 0.63), places=9)
        # in-plane shear of a 0/90 pair equals the UD G12
        self.assertAlmostEqual(w["G12c"], ud.props["G12c"], places=6)
        # E1 of [0/90] from the A matrix
        Ar, _, _ = reference_abd([(ud.props["E1c"], ud.props["E2c"], ud.props["G12c"], ud.props["nju12_c"], a,
                                   w["_t_ud"]) for a in (0, 90)], 0)
        eng = mech.engineering_constants(Ar, 2 * w["_t_ud"] * 1e-3)
        self.assertAlmostEqual(w["E1c"], eng["E1"] / 1e9, delta=1e-4)
        # shear strength: pure shear in a 0/90 pair loads both plies in pure shear
        self.assertAlmostEqual(w["sLTc"], ud.props["sLTc"], delta=1e-6)


class ProjectTests(unittest.TestCase):
    def test_save_load_roundtrip(self):
        prj = model.sample_project()
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "wing.cwl"
            prj.save(path)
            back = model.Project.load(path)
        self.assertEqual([p.name for p in back.plies], [p.name for p in prj.plies])
        self.assertEqual([p.status() for p in back.plies], ["ok"] * 3)
        self.assertEqual(back.laminates[0].status(), "ok")
        self.assertEqual(back.laminates[0].results["D"], prj.laminates[0].results["D"])

    def test_outdated_detection_and_dependencies(self):
        prj = model.sample_project()
        ud, woven = prj.plies[0], prj.plies[1]
        ud.inputs["vf"] = "0.6"
        self.assertEqual(ud.status(), "inputs changed")
        with self.assertRaises(model.InputError):
            prj.calculate_laminate(prj.laminates[0])
        prj.calculate_ply(ud)
        self.assertEqual(ud.status(), "ok")
        self.assertEqual(woven.status(), "not calculated")  # depends on the UD ply
        self.assertEqual(prj.laminates[0].status(), "not calculated")

    def test_input_errors_name_the_field(self):
        prj = model.Project()
        ply = prj.add_ply(model.Ply("Bad", "core", thickness="10", inputs={"E": "abc"}))
        with self.assertRaises(model.InputError) as cm:
            prj.calculate_ply(ply)
        self.assertIn("Young's modulus", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
