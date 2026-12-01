"""Tests for stage G3: beam elements, eigen solver, loads, modal and static analysis (beam_calc)."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cwl import beam, model, wing  # noqa: E402

NE, LTOT = 100, 5.0
EI, GJ, M, IM, EIZ = 1e5, 5e4, 2.0, 0.1, 4e5
CLAMP = [1, 2, 3, 4, 5]


def uniform(kGA=1e300, e=0.0, rhoI=0.0):
    return [[EI, GJ, M, IM, e, EIZ, 0.0, 0.0, kGA, rhoI]] * NE


def tip_load(P):
    return [0.0] * NE + [P], [0.0] * (NE + 1)


class CantileverTests(unittest.TestCase):
    """Uniform cantilever: closed-form results."""

    def test_frequencies(self):
        lam, _, _, _, info = beam.run_beam_raw(uniform(), LTOT / NE, "eb", 6, CLAMP)
        f = sorted(math.sqrt(l) / 2 / math.pi for l in lam)
        k = lambda bl, stiff, mass: bl**2 / (2 * math.pi * LTOT**2) * math.sqrt(stiff / mass)
        expected = sorted([k(1.875104, EI, M), k(4.694091, EI, M), k(7.854757, EI, M), k(1.875104, EIZ, M),
                           k(4.694091, EIZ, M), math.sqrt(GJ / IM) / (4 * LTOT),
                           3 * math.sqrt(GJ / IM) / (4 * LTOT)])[:6]
        for a, b in zip(f, expected):
            self.assertAlmostEqual(a, b, delta=b * 2e-4)
        self.assertEqual(info["missing"], 0)

    def test_static_euler_bernoulli_and_timoshenko(self):
        P = 100.0
        _, _, _, d, _ = beam.run_beam_raw(uniform(), LTOT / NE, "eb", 0, CLAMP, tip_load(P))
        self.assertAlmostEqual(d[5 * NE], P * LTOT**3 / (3 * EI), delta=1e-9)
        kGA = 2e5
        _, _, _, d, _ = beam.run_beam_raw(uniform(kGA), LTOT / NE, "timo", 0, CLAMP, tip_load(P))
        self.assertAlmostEqual(d[5 * NE], P * LTOT**3 / (3 * EI) + P * LTOT / kGA, delta=1e-9)

    def test_tip_torque(self):
        T = 50.0
        _, _, _, d, _ = beam.run_beam_raw(uniform(), LTOT / NE, "eb", 0, CLAMP,
                                          ([0.0] * (NE + 1), [0.0] * NE + [T]))
        self.assertAlmostEqual(d[5 * NE + 2], T * LTOT / GJ, delta=1e-12)

    def test_timoshenko_tends_to_euler_bernoulli(self):
        le, _, _, _, _ = beam.run_beam_raw(uniform(), LTOT / NE, "eb", 4, CLAMP)
        lt, _, _, _, _ = beam.run_beam_raw(uniform(kGA=1e14), LTOT / NE, "timo", 4, CLAMP)
        for a, b in zip(le, lt):
            self.assertAlmostEqual(a, b, delta=a * 1e-8)

    def test_shear_lowers_frequencies(self):
        le, _, _, _, _ = beam.run_beam_raw(uniform(), LTOT / NE, "eb", 1, CLAMP)
        lt, _, _, _, _ = beam.run_beam_raw(uniform(kGA=1e5, rhoI=0.01), LTOT / NE, "timo", 1, CLAMP)
        self.assertLess(lt[0], le[0])

    def test_mass_coupling_mixes_bending_and_torsion(self):
        _, en, _, _, _ = beam.run_beam_raw(uniform(e=0.05), LTOT / NE, "eb", 6, CLAMP)
        self.assertTrue(any(0.05 < e[1] < 0.95 for e in en))


class WingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = wing.evaluate_geometry(wing.default_geometry())
        cls.rows = wing.section_analysis(cls.w)

    def test_half_models_equal_full_model(self):
        """Symmetric + antisymmetric half-wing models give the modes of the full-wing model."""
        props = beam.element_props(self.rows)
        L = self.rows[1]["y"] - self.rows[0]["y"]
        full = list(reversed(props)) + props
        center = len(props) + 1
        k = round(self.w.clamp / L)
        cons = [5 * (center - k - 1) + i for i in range(1, 6)] + [5 * (center + k - 1) + i for i in range(1, 6)]
        lam, _, _, _, _ = beam.run_beam_raw(full, L, "eb", 20, cons)
        full_f = [math.sqrt(l) / 2 / math.pi for l in lam]
        half_f = [m["f"] for m in beam.modal_analysis(self.rows, self.w, "eb", 20)[0]]
        for a, b in zip(half_f, full_f):
            self.assertAlmostEqual(a, b, delta=b * 1e-7)

    def test_static_full_model(self):
        loads = beam.evaluate_loads(beam.default_loads(), self.w.span)
        half = beam.static_analysis(self.rows, self.w, "eb", loads)
        props = beam.element_props(self.rows)
        L = self.rows[1]["y"] - self.rows[0]["y"]
        full = list(reversed(props)) + props
        center = len(props) + 1
        k = round(self.w.clamp / L)
        cons = [5 * (center - k - 1) + i for i in range(1, 6)] + [5 * (center + k - 1) + i for i in range(1, 6)]
        Fw, Mp = beam.nodal_loads(*beam.section_loads(self.rows, self.w, loads))
        Fw_full = list(reversed(Fw[1:])) + [2 * Fw[0]] + Fw[1:]   # as coupled_beam.m: centre node gets both halves
        Mp_full = list(reversed(Mp[1:])) + [2 * Mp[0]] + Mp[1:]
        _, _, _, d, _ = beam.run_beam_raw(full, L, "eb", 0, cons, (Fw_full, Mp_full))
        tip = 5 * (len(full))
        self.assertAlmostEqual(d[tip], half[-1]["w"], delta=1e-10)
        self.assertAlmostEqual(d[tip + 2], half[-1]["phi"], delta=1e-12)

    def test_loads_balance(self):
        """Root shear = sum of point loads - weight outboard of the root."""
        loads = beam.evaluate_loads(beam.default_loads(), self.w.span)
        F_shear, _ = beam.section_loads(self.rows, self.w, loads)
        dy = self.rows[1]["y"] - self.rows[0]["y"]
        weight = sum((a["m"] + b["m"]) / 2 * dy for a, b in zip(self.rows, self.rows[1:])) * beam.G
        self.assertAlmostEqual(F_shear[0], sum(loads.F) - weight, delta=1e-6)
        self.assertAlmostEqual(sum(loads.F), 9600 * 1.3 * 3.8 / 2, delta=1e-6)

    def test_modes_come_in_pairs(self):
        modes, info = beam.modal_analysis(self.rows, self.w, "timo", 20)
        self.assertEqual(info["sym"]["missing"], 0)
        self.assertEqual(info["anti"]["missing"], 0)
        for a, b in zip(modes[0::2], modes[1::2]):
            self.assertAlmostEqual(a["f"], b["f"], delta=a["f"] * 1e-6)
            self.assertNotEqual(a["symmetry"], b["symmetry"])
        self.assertEqual(modes[0]["kind"], "vertical bending")


class ProjectSolveTests(unittest.TestCase):
    def test_solve_and_status(self):
        prj = model.sample_project()
        prj.run_modal()
        prj.run_static()
        self.assertEqual(prj.modal_status(), "ok")
        self.assertEqual(prj.static_status(), "ok")
        self.assertIn("eb", prj.modal)
        self.assertIn("timo", prj.static)
        prj.loads["load_factor"] = "2"
        self.assertEqual(prj.static_status(), "inputs changed")
        self.assertEqual(prj.modal_status(), "ok")   # loads do not change the modes
        prj.beam["theory"] = "eb"
        self.assertEqual(prj.modal_status(), "inputs changed")


if __name__ == "__main__":
    unittest.main()
