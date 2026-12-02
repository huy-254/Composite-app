"""Tests for stage G2: wing geometry, airfoils and the section analysis (section_calc).

The reference file equivalent_beam_full_wing.txt was written by the MATLAB code (main_CW.m).
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cwl import model, wing  # noqa: E402

REFERENCE = ROOT / "equivalent_beam_full_wing.txt"


class SectionVsMatlab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        w = wing.evaluate_geometry(wing.default_geometry())
        cls.rows = wing.full_wing(wing.section_analysis(w))

    @unittest.skipUnless(REFERENCE.exists(), "MATLAB reference file not found")
    def test_all_columns_match_matlab(self):
        ref = [[float(v) for v in line.split()] for line in REFERENCE.read_text().splitlines()[2:] if line.strip()]
        self.assertEqual(len(ref), len(self.rows))
        cols = [c for c, _ in wing.EXPORT_COLUMNS]
        for i, c in enumerate(cols):
            for r, f in zip(self.rows, ref):
                if c in ("y", "c", "x_LE"):  # printed with 4 decimals
                    self.assertAlmostEqual(r[c], f[i], delta=6e-5, msg=f"{c} at y={f[0]}")
                else:                        # printed with 7 significant digits
                    self.assertLess(abs(r[c] - f[i]) / abs(f[i]), 3e-5, msg=f"{c} at y={f[0]}")

    def test_export_format(self):
        text = wing.export_text(wing.section_analysis(wing.evaluate_geometry(wing.default_geometry())))
        lines = text.splitlines()
        self.assertEqual(lines[0].split(), [c for c, _ in wing.EXPORT_COLUMNS])
        self.assertEqual(len(lines), 2 + 801)


class GeometryTests(unittest.TestCase):
    def test_chord_and_leading_edge(self):
        w = wing.evaluate_geometry(wing.default_geometry())
        self.assertAlmostEqual(w.chord(1.0), 0.8)
        self.assertAlmostEqual(w.chord(8.0), 0.4)
        self.assertAlmostEqual(w.x_le(8.0), 0.72)
        self.assertAlmostEqual(w.chord(1.75 + 6.25 / 2), 0.6)
        self.assertEqual(len(w.stations()), 401)

    def test_rib_spacing_like_matlab(self):
        w = wing.evaluate_geometry(wing.default_geometry())
        self.assertAlmostEqual(w.rib_spacing(0.0), 0.375)     # first bay
        self.assertAlmostEqual(w.rib_spacing(0.375), 0.375)   # on a rib: the bay inboard
        self.assertAlmostEqual(w.rib_spacing(0.38), 0.505)
        self.assertAlmostEqual(w.rib_spacing(7.98), 0.25)     # beyond the last rib: last bay

    def test_errors_and_ignored_ribs(self):
        g = wing.default_geometry()
        g["rs"] = "15"
        with self.assertRaises(wing.GeometryError):
            wing.evaluate_geometry(g)
        g = wing.default_geometry()
        g["span"] = "6"
        w = wing.evaluate_geometry(g)
        self.assertEqual(w.ignored_ribs, 4)

    def test_naca_airfoils(self):
        info = wing.airfoil_info("NACA 2412")
        self.assertAlmostEqual(info["t_max"], 0.12, delta=0.002)
        self.assertAlmostEqual(info["camber"], 0.02, delta=0.001)
        info = wing.airfoil_info("NACA 0012")
        self.assertAlmostEqual(info["camber"], 0.0, delta=1e-9)
        up, lo = wing.naca4("NACA 4415")
        self.assertTrue(all(b[0] > a[0] for a, b in zip(up, up[1:])))
        self.assertTrue(all(b[0] > a[0] for a, b in zip(lo, lo[1:])))

    def test_other_airfoil_families(self):
        # NACA 23012: max camber 1.83 % near 15 % chord (Abbott & von Doenhoff)
        info = wing.airfoil_info("NACA 23012")
        self.assertAlmostEqual(info["t_max"], 0.12, delta=0.002)
        self.assertAlmostEqual(info["camber"], 0.0183, delta=0.0005)
        self.assertAlmostEqual(info["x_camber"], 0.15, delta=0.02)
        # reflexed mean line: concave upwards near the trailing edge (the standard one is straight there)
        def curvature(name):
            up, lo = wing.airfoil_points(name)
            c = [(wing._interp(up, x) + wing._interp(lo, x)) / 2 for x in (0.9, 0.95, 1.0)]
            return c[0] - 2 * c[1] + c[2]
        self.assertGreater(curvature("NACA 23112"), 1e-4)
        self.assertAlmostEqual(curvature("NACA 23012"), 0.0, delta=2e-5)
        for name, (t, f) in wing.JOUKOWSKI.items():
            info = wing.airfoil_info(name)
            self.assertAlmostEqual(info["t_max"], t, delta=0.001, msg=name)
            self.assertAlmostEqual(info["camber"], f, delta=0.001, msg=name)

    def test_section_runs_for_every_airfoil(self):
        for name in wing.AIRFOILS:
            g = wing.default_geometry()
            g["airfoil"] = name
            rows = wing.section_analysis(wing.evaluate_geometry(g), [0.0, 5.0])
            for r in rows:
                self.assertGreater(r["EI"], 0, name)
                self.assertGreater(r["GJ"], 0, name)
                self.assertTrue(0 < r["x_E"] < 1, name)

    def test_thicker_airfoil_is_stiffer(self):
        def ei(name):
            g = wing.default_geometry()
            g["airfoil"] = name
            return wing.section_analysis(wing.evaluate_geometry(g), [0.0])[0]["EI"]
        self.assertGreater(ei("NACA 0018"), ei("NACA 0012"))


class ProjectGeometryTests(unittest.TestCase):
    def test_geometry_saved_and_section_status(self):
        prj = model.sample_project()
        prj.geometry["tip"] = "0.35"
        prj.geometry["airfoil"] = "NACA 2415"
        prj.run_section_analysis()
        self.assertEqual(prj.section_status(), "ok")
        with tempfile.TemporaryDirectory() as d:
            prj.save(Path(d) / "w.cwl")
            back = model.Project.load(Path(d) / "w.cwl")
        self.assertEqual(back.geometry["tip"], "0.35")
        self.assertEqual(back.geometry["airfoil"], "NACA 2415")
        self.assertEqual(back.section_status(), "not calculated")  # results are recomputed, not saved
        prj.geometry["tip"] = "0.3"
        self.assertEqual(prj.section_status(), "inputs changed")


if __name__ == "__main__":
    unittest.main()
