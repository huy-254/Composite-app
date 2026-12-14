"""WingStruct missile fin (step 2): geometry, layup, project and pages."""
import math
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cwl import fin, model, wing  # noqa: E402


def fin_g(**changes):
    g = fin.default_geometry()
    g.update(changes)
    return g


class FinGeometryTest(unittest.TestCase):
    def test_sample(self):
        f = fin.evaluate_fin(fin_g())
        self.assertAlmostEqual(f.root, 0.30)
        self.assertAlmostEqual(f.tip, 0.10)
        self.assertAlmostEqual(f.span, 0.20)
        self.assertAlmostEqual(math.degrees(f.sweep), 45.0)      # clipped delta: unswept trailing edge
        self.assertAlmostEqual(f.te_sweep(), 0.0)
        self.assertAlmostEqual(f.area(), 0.04)
        self.assertAlmostEqual(f.aspect_ratio(), 2.0)
        self.assertAlmostEqual(f.max_depth(), 0.018)

    def test_shapes(self):
        f = fin.evaluate_fin(fin_g(shape="delta", tip="50"))
        self.assertEqual(f.tip, 0.0)                              # delta: pointed tip, tip chord ignored
        self.assertAlmostEqual(math.tan(f.sweep), 0.30 / 0.20)
        f = fin.evaluate_fin(fin_g(shape="trapezoid", sweep="60"))
        self.assertAlmostEqual(math.degrees(f.sweep), 60.0)
        self.assertGreater(f.te_sweep(), 0.0)

    def test_errors(self):
        for g, text in ((fin_g(root="10"), "Root chord"), (fin_g(tip="300"), "Tip chord"),
                        (fin_g(airfoil="NACA 2412"), "diamond or hexagon"), (fin_g(n_woven="0"), "Woven plies"),
                        (fin_g(n_woven="2.5"), "whole number"), (fin_g(shape="trapezoid", sweep="85"), "sweep"),
                        (fin_g(airfoil="Diamond 4 %", root="50", tip="20", n_woven="10"), "at most")):
            with self.assertRaises(fin.FinError) as e:
                fin.evaluate_fin(g)
            self.assertIn(text, str(e.exception))

    def test_core_and_mass(self):
        f = fin.evaluate_fin(fin_g(n_woven="2"))
        x = f.root / 2
        self.assertAlmostEqual(f.core(x, 0.0), 0.018 - 4 * fin.WOVEN_T)
        self.assertEqual(f.core(0.001, 0.0), 0.0)                  # sharp leading edge: woven only
        self.assertEqual(f.depth(-0.01, 0.0), 0.0)                  # outside the fin
        # mass of the flat middle part of the root strip is close to the hand calculation
        light = fin.evaluate_fin(fin_g(n_woven="1")).mass()
        heavy = fin.evaluate_fin(fin_g(n_woven="6")).mass()
        self.assertGreater(heavy, light)
        # volume = mean thickness ratio (hexagon 6 %, a = b = 25 %: 0.06 · 0.75) · ∫ c² dy, c = 0.3 → 0.1 m
        volume = 0.06 * 0.75 * (0.3 ** 3 - 0.1 ** 3) / 3
        self.assertTrue(volume * fin.FOAM_RHO < f.mass() < volume * fin.WOVEN_RHO)


class FinProjectTest(unittest.TestCase):
    def test_new_and_saved(self):
        p = model.new_project("fin")
        self.assertTrue(p.is_fin)
        self.assertEqual(p.loads, __import__("cwl.plate").plate.default_loads())
        with self.assertRaises(wing.GeometryError):
            p.wing()
        q = model.Project.from_dict(p.to_dict())
        self.assertTrue(q.is_fin)
        self.assertEqual(q.fin(), p.fin())

    def test_sample(self):
        p = model.sample_project("fin")
        self.assertEqual(p.name, "sample_fin")
        self.assertFalse(p.dirty)


try:
    import tkinter as tk
    _root = tk.Tk()
    _root.destroy()
    HAVE_DISPLAY = True
except Exception:  # noqa: BLE001
    HAVE_DISPLAY = False


@unittest.skipUnless(HAVE_DISPLAY and not os.environ.get("CWL_NO_UI"), "tkinter display not available")
class FinPagesTest(unittest.TestCase):
    def test_every_page(self):
        import cwl
        from cwl.ui.main_window import MainWindow
        cwl.set_edition("wing")
        root = tk.Tk()
        errors = []
        try:
            app = MainWindow(root)
            root.report_callback_exception = lambda exc, val, tb: errors.append(f"{exc.__name__}: {val}")
            app._set_project(model.sample_project("fin"))
            root.update()
            self.assertEqual(app.tree.nodes["finlayup"]["status"], "ok")
            for node in app.tree.order:
                app.select(node)
                end = time.time() + 0.2
                while time.time() < end:
                    root.update()
                    time.sleep(0.02)
            # plate model page: change the mesh, run the quick frequency check
            app.select("plate")
            root.update()
            app.panel._mesh("coarse")
            app.panel._check()
            root.update()
            self.assertIn("f1 = ", app.panel.freq.cget("text"))
            self.assertEqual(app.project.geometry["mesh"], "coarse")
            # results: solve everything, then every result page again
            self.assertEqual(app.tree.order, ["airfoil", "fingeo", "finlayup", "loads", "plate", "solution",
                                              "modal", "modes", "static", "total", "sf"])
            app.select("solution")
            root.update()
            app.panel.solve_all()
            self.assertEqual(app.tree.nodes["sf"]["status"], "ok")
            for node in ("modal", "modes", "static", "total", "sf", "loads"):
                app.select(node)
                end = time.time() + 0.4
                while time.time() < end:
                    root.update()
                    time.sleep(0.02)
            app.select("loads")
            app.panel.vars["N"].set("x")
            app.refresh_marks()
            self.assertEqual(app.tree.nodes["sf"]["status"], "error")
            app.panel.vars["N"].set("1500")
            # a layup that does not fit marks the fin nodes red
            app.select("finlayup")
            app.panel.var.set("10")
            app.project.geometry.update(airfoil="Diamond 4 %", root="100", tip="50")
            app.refresh_marks()
            root.update()
            self.assertEqual(app.tree.nodes["finlayup"]["status"], "error")
            self.assertEqual(errors, [])
        finally:
            root.destroy()
            cwl.set_edition("full")


if __name__ == "__main__":
    unittest.main()
