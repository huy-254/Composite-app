"""Tests for stage G4: section loads, ply stresses, Tsai-Hill safety factor, buckling."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cwl import beam, mech, model, strength, wing  # noqa: E402


class StrengthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = wing.evaluate_geometry(wing.default_geometry())
        cls.rows = wing.section_analysis(cls.w)
        cls.loads = beam.evaluate_loads(beam.default_loads(), cls.w.span)
        cls.res = strength.strength_analysis(cls.rows, cls.w, cls.loads)

    def test_bending_moment(self):
        M_b, F_shear, M_t, _ = strength.station_loads(self.rows, self.w, self.loads)
        self.assertEqual(M_b[-1], 0.0)
        # just outboard of the clamp: moment of the outboard loads (point loads - weight)
        i = 20
        y0 = self.rows[i]["y"]
        dy = self.rows[1]["y"] - self.rows[0]["y"]
        weight_moment = sum(beam.G * (a["m"] + b["m"]) / 2 * dy * (a["y"] + dy / 2 - y0)
                            for a, b in zip(self.rows[i:], self.rows[i + 1:]))
        air = sum(F * (yp - y0) for yp, F in zip(self.loads.y, self.loads.F) if yp > y0)
        self.assertAlmostEqual(M_b[i], air - weight_moment, delta=1e-6 * abs(air))
        # inboard of the clamp the shear force is zero (the reaction balances the loads)
        self.assertAlmostEqual(F_shear[0], 0.0, delta=1e-6)

    def test_detail_matches_summary(self):
        for index in (0, 100, 250):
            detail = strength.ply_detail(self.rows, self.w, self.loads, index)
            for k, chk in enumerate(detail):
                if chk["layers"]:
                    self.assertAlmostEqual(max(l["f"] for l in chk["layers"]), self.res[index]["f"][k], places=6)

    def test_tsai_hill_of_a_ply(self):
        """Recompute one ply of the front cap with the Python implementation."""
        detail = strength.ply_detail(self.rows, self.w, self.loads, 50)
        cap = detail[8]
        p, ud = wing.ud_ply()
        strain = cap["strain"]
        for l in cap["layers"][:6]:
            s = mech.ply_stresses(ud[0], ud[1], ud[2], ud[3], math.radians(l["angle"]), strain)
            self.assertAlmostEqual(s[0], l["s1"], delta=abs(l["s1"]) * 1e-6 + 1)
            f = mech.tsai_hill(s, p["sLc_tens"] * 1e6, p["sLc_compr"] * 1e6, p["sTc_tens"] * 1e6,
                               p["sTc_compr"] * 1e6, p["sLTc"] * 1e6)
            self.assertAlmostEqual(f, l["f"], delta=1e-6)

    def test_safety_factor_scales_with_load(self):
        d = beam.default_loads()
        d["multiplier"] = "2*(1/2*1.3*3.8)"
        d["load_factor"] = "2"
        double = strength.strength_analysis(self.rows, self.w, beam.evaluate_loads(d, self.w.span))
        for index in (40, 150):
            for a, b in zip(self.res[index]["f"], double[index]["f"]):
                if a > 1e-3:
                    self.assertAlmostEqual(b / a, 2.0, delta=1e-3)

    def test_critical_point_of_sample_wing(self):
        sf, r, k = strength.critical(self.res)
        self.assertTrue(0.5 < sf < 2.0)
        self.assertGreater(r["y"], self.w.clamp)

    def test_reinforcement_only_in_outer_wing(self):
        self.assertEqual(self.res[10]["f"][2], 0.0)
        self.assertGreater(self.res[300]["f"][2], 0.0)


class ProjectTests(unittest.TestCase):
    def test_static_solve_includes_strength(self):
        prj = model.sample_project()
        prj.run_static()
        self.assertIn("strength", prj.static)
        self.assertEqual(len(prj.static["strength"]), 401)


if __name__ == "__main__":
    unittest.main()
