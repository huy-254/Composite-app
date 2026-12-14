"""Smoke test of the user interface: open the sample wing, solve, show every page of the model tree,
open the windows that create plies and use the axis triad. Any exception inside the interface (which
the program would show in an error box) makes the test fail.

Skipped when tkinter or a display is not available (e.g. a server without X). Runs on the Windows
build of GitHub Actions.
"""
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

try:
    import tkinter as tk
    _root = tk.Tk()
    _root.destroy()
    HAVE_DISPLAY = True
except Exception:  # noqa: BLE001 - no tkinter or no display
    HAVE_DISPLAY = False


@unittest.skipUnless(HAVE_DISPLAY, "tkinter display not available")
class InterfaceSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from cwl import model
        from cwl.ui.main_window import MainWindow
        cls.root = tk.Tk()
        cls.root.geometry("1280x800")
        cls.app = MainWindow(cls.root)
        cls.errors = []
        # collect errors instead of showing the error box
        cls.root.report_callback_exception = lambda exc, val, tb: cls.errors.append(f"{exc.__name__}: {val}")
        prj = model.sample_project()
        prj.run_section_analysis()
        prj.run_modal()
        prj.run_static()
        cls.prj = prj
        cls.app._set_project(prj)
        cls.pump(0.3)

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    @classmethod
    def pump(cls, seconds):
        """Process events (and the drawing done just after a page appears) for a while."""
        end = time.time() + seconds
        while time.time() < end:
            cls.root.update()
            time.sleep(0.02)

    def assertNoErrors(self, where):
        errors, self.errors[:] = list(self.errors), []
        self.assertEqual(errors, [], f"errors in the interface ({where})")

    def test_every_page(self):
        from cwl.ui.tree import FIXED_NODES
        nodes = [n for n, *_ in FIXED_NODES]
        nodes += [f"ply:{p.id}" for p in self.prj.plies] + [f"lam:{l.id}" for l in self.prj.laminates]
        for node in nodes:
            self.app.select(node)
            self.pump(0.25)
            self.assertEqual(self.app.current_node, node)
            self.assertNoErrors(node)
        for node in ("sf", "total", "materials"):          # shown again from the kept pages
            self.app.select(node)
            self.pump(0.1)
            self.assertNoErrors(f"{node} again")

    def test_create_ply_windows(self):
        from cwl.ui.panels.materials import NEW_PLY_BUTTONS
        for kind, _ in NEW_PLY_BUTTONS:
            n = len(self.prj.plies)
            self.app.new_ply(kind)
            self.pump(0.1)
            dialog = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
            dialog.cancel()
            self.pump(0.05)
            self.assertEqual(len(self.prj.plies), n, f"Cancel must not add a ply ({kind})")
            self.assertNoErrors(f"window {kind}")

    def test_axis_triad_and_views(self):
        import types
        self.app.select("total")
        self.pump(0.4)
        panel = self.app.panel
        tips = panel.triad._tips()
        for name in ("X", "-Y", "Z", "iso"):
            panel.triad._click(types.SimpleNamespace(x=tips[name][0], y=tips[name][1]))
            self.pump(0.1)
            tips = panel.triad._tips()
        self.assertEqual(panel.view, (25, -60))
        self.assertNoErrors("triad")


@unittest.skipUnless(HAVE_DISPLAY, "tkinter display not available")
class EditionsTest(unittest.TestCase):
    """LamiCalc and WingStruct: the tree shows only their part and every page opens."""

    def _run(self, key, expected_first, absent):
        import cwl
        from cwl import model
        from cwl.ui.main_window import MainWindow
        cwl.set_edition(key)
        root = tk.Tk()
        errors = []
        try:
            app = MainWindow(root)
            root.report_callback_exception = lambda exc, val, tb: errors.append(f"{exc.__name__}: {val}")
            prj = model.sample_project()
            if key == "wing":
                prj.run_section_analysis()
                prj.run_modal()
                prj.run_static()
            app._set_project(prj)
            root.update()
            self.assertEqual(app.current_node, expected_first)
            self.assertIn(cwl.edition().name, root.title())
            for node in absent:
                self.assertFalse(app.tree.exists(node), node)
            if key == "wing":     # loads before the beam model, no explanation pane on any page
                order = app.tree.order
                self.assertEqual(order.index("loads") + 1, order.index("beam"))
                self.assertEqual(app.tree.nodes["loads"]["parent"], "")
            for node in app.tree.order:
                app.select(node)
                end = time.time() + 0.15
                while time.time() < end:
                    root.update()
                    time.sleep(0.02)
                if key == "wing":
                    self.assertNotIn(str(app.explanation), app.right_pane.panes(), node)
            self.assertEqual(errors, [])
        finally:
            root.destroy()
            cwl.set_edition("full")

    def test_composite_lab(self):
        self._run("laminate", "materials", ["geometry", "section", "solution", "sf"])

    def test_wing_structure_lab(self):
        self._run("wing", "airfoil", ["materials", "laminates", "ribs"])
