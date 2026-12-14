"""WingStruct small UAV wing: geometry, one-zone layup with its limits, flight loads, full analysis."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cwl import beam, model, strength, wing  # noqa: E402


def uav(**changes):
    g = wing.default_geometry("uav")
    g.update(changes)
    return g


class UavGeometryTest(unittest.TestCase):
    def test_sample(self):
        w = wing.evaluate_geometry(uav())
        self.assertEqual(w.layout, "uav")
        self.assertAlmostEqual(w.span, 1.5)
        self.assertAlmostEqual(w.root, 0.32)
        self.assertAlmostEqual(w.tip, 0.20)
        self.assertEqual(len(w.ribs), 9)
        self.assertAlmostEqual(w.ribs[-1], 1.5)
        # straight quarter-chord line
        self.assertAlmostEqual(w.le, 0.25 * (0.32 - 0.20))

    def test_rectangular(self):
        w = wing.evaluate_geometry(uav(shape="rectangular", tip="0.1"))
        self.assertAlmostEqual(w.tip, w.root)

    def test_limits(self):
        for g, text in ((uav(span="5"), "Wing span"), (uav(tip="0.4"), "Tip chord"),
                        (uav(airfoil="Diamond 6 %"), "missile fins"), (uav(cap_1="11"), "Spar 1 cap"),
                        (uav(web_2="0"), "Spar 2 web"), (uav(skin_foam_t="1.3", skin_groups="1.5"), "whole number")):
            with self.assertRaises(wing.GeometryError) as e:
                wing.evaluate_geometry(g)
            self.assertIn(text, str(e.exception))

    def test_caps_must_fit_at_the_tip(self):
        # a thin airfoil and a small tip chord leave room for fewer cap groups
        with self.assertRaises(wing.GeometryError) as e:
            wing.evaluate_geometry(uav(airfoil="NACA 0008", tip="0.12", cap_1="10"))
        self.assertIn("at most", str(e.exception))

    def test_layup(self):
        w = wing.evaluate_geometry(uav(skin_foam=False))
        z = w.zones()[0]
        self.assertEqual(z["skin"]["core"], 0.0)
        self.assertAlmostEqual(wing.stack_thickness(z["skin"], w.ply_t), 2 * 0.625e-3)   # 2 faces of 1 group
        self.assertAlmostEqual(wing.stack_thickness(z["cap_1_u"], w.ply_t), 4 * 0.625e-3)
        self.assertAlmostEqual(z["spar_1"]["core"], wing.UAV_WEB_CORE)


class UavLoadsTest(unittest.TestCase):
    def test_total_and_resultant(self):
        w = wing.evaluate_geometry(uav())
        for dist, ybar in (("elliptic", 4 * w.span / (3 * math.pi)), ("uniform", w.span / 2)):
            d = beam.default_loads("uav")
            d["dist"] = dist
            loads = beam.evaluate_loads(d, w.span, w)
            total = sum(loads.F)
            self.assertAlmostEqual(total, 1.5 * 3.8 * 25 * beam.G / 2, places=6)
            self.assertAlmostEqual(sum(F * y for F, y in zip(loads.F, loads.y)) / total, ybar, delta=2e-3 * w.span)
            self.assertAlmostEqual(loads.front_share, (0.65 - 0.25) / (0.65 - 0.15))
            self.assertAlmostEqual(loads.n, 3.8 * 1.5)

    def test_bad_input(self):
        w = wing.evaluate_geometry(uav())
        for key, value in (("mass", "0"), ("n", "abc"), ("sf", "0.5")):
            d = beam.default_loads("uav")
            d[key] = value
            with self.assertRaises(beam.BeamError):
                beam.evaluate_loads(d, w.span, w)


    def test_point_load(self):
        w = wing.evaluate_geometry(uav())
        d = beam.default_loads("uav")
        d.update(case="point", point_F="200")
        loads = beam.evaluate_loads(d, w.span, w)             # at the tip: as entered, no weight
        self.assertEqual((loads.y, loads.F, loads.n), ([w.span], [200.0], 0.0))
        d.update(point_tip="0", point_y="0.6")
        self.assertEqual(beam.evaluate_loads(d, w.span, w).y, [0.6])
        for key, value in (("point_y", "0"), ("point_y", str(w.span + 0.1)), ("point_F", "-5"), ("point_F", "x")):
            bad = dict(d, **{key: value})
            with self.assertRaises(beam.BeamError):
                beam.evaluate_loads(bad, w.span, w)
        bad = dict(d, point_tip="1", point_y=str(w.span + 1))   # the distance is not used at the tip
        self.assertEqual(beam.evaluate_loads(bad, w.span, w).y, [w.span])

    def test_point_load_strength(self):
        """Half the arm, same force: twice the safety factor (bending at the root governs)."""
        import cwl
        cwl.set_edition("wing")
        try:
            p = model.sample_project()
        finally:
            cwl.set_edition("full")
        p.run_section_analysis()
        p.loads.update(case="point", point_F="200", point_tip="1")
        sf_tip = strength.critical(p.run_static()["strength"])[0]
        p.loads.update(point_tip="0", point_y=str(p.wing().span / 2))
        sf_mid = strength.critical(p.run_static()["strength"])[0]
        self.assertAlmostEqual(sf_mid / sf_tip, 2.0, delta=0.05)


class UavAnalysisTest(unittest.TestCase):
    def test_full_chain(self):
        import cwl
        cwl.set_edition("wing")
        try:
            p = model.sample_project()
        finally:
            cwl.set_edition("full")
        self.assertEqual(p.geometry["layout"], "uav")
        p.run_section_analysis()
        rows = p.section["rows"]
        self.assertEqual(len(rows), wing.UAV_STATIONS + 1)
        self.assertGreater(rows[0]["EI"], rows[-1]["EI"])
        self.assertGreater(rows[-1]["EI"], 0)
        f = [m["f"] for m in p.run_modal()["eb"]]
        self.assertTrue(5 < f[0] < 100)
        st = p.run_static()
        sf, _, _ = strength.critical(st["strength"])
        self.assertGreater(sf, 1.0)

    def test_full_edition_unchanged(self):
        self.assertEqual(wing.default_geometry()["layout"], "full")
        self.assertNotIn("mode", beam.default_loads())


if __name__ == "__main__":
    unittest.main()
