"""Mindlin plate solver plate_calc (MITC4) against classical results, and the plate model of the fin."""
import math
import unittest

from cwl import fin, model, plate


def isotropic(E, nu, h, rho):
    D = E * h ** 3 / (12 * (1 - nu * nu))
    G = E / (2 * (1 + nu))
    return {"D": [[D, nu * D, 0], [nu * D, D, 0], [0, 0, (1 - nu) / 2 * D]],
            "S": [[5 / 6 * G * h, 0], [0, 5 / 6 * G * h]], "rhoh": rho * h, "rhoI": rho * h ** 3 / 12}, D


def rectangle(a, b, nx, ny, prop):
    """Plate a (x) by b (y) clamped along y = 0."""
    nodes, fixed, els = [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            nodes.append((a * i / nx, b * j / ny))
            fixed.append(j == 0)
    for j in range(ny):
        for i in range(nx):
            n = j * (nx + 1) + i
            els.append((n, n + 1, n + nx + 2, n + nx + 1))
    return nodes, fixed, els, [prop] * len(els)


class SolverTest(unittest.TestCase):
    def test_square_cantilever_leissa(self):
        """Square cantilever plate (CFFF), thin, nu = 0.3: lambda = w a² sqrt(rho h / D)."""
        a, h, rho = 1.0, 0.01, 2700
        p, D = isotropic(70e9, 0.3, h, rho)
        r = plate.run_plate(*rectangle(a, a, 16, 16, p), "modal", 5)
        self.assertEqual(r["missing"], 0)
        lam = [math.sqrt(v) * a * a * math.sqrt(rho * h / D) for v in r["lam"]]
        for got, ref in zip(lam, (3.471, 8.506, 21.28, 27.20, 30.95)):
            self.assertAlmostEqual(got, ref, delta=0.012 * ref)

    def test_strip_is_a_beam(self):
        """A long cantilever strip (nu = 0): frequency and tip deflection of Euler-Bernoulli beam theory."""
        E, h, L, b, rho, q = 70e9, 0.01, 1.0, 0.1, 2700, 1000.0
        p, _ = isotropic(E, 0.0, h, rho)
        EI, m = E * b * h ** 3 / 12, rho * b * h
        nodes, fixed, els, props = rectangle(b, L, 2, 20, p)
        r = plate.run_plate(nodes, fixed, els, props, "both", 2, pressure=[q] * len(els))
        f1 = math.sqrt(r["lam"][0]) / (2 * math.pi)
        self.assertAlmostEqual(f1, 1.875104 ** 2 * math.sqrt(EI / (m * L ** 4)) / (2 * math.pi), delta=0.002 * f1)
        w = max(abs(d[0]) for d in r["disp"])
        self.assertAlmostEqual(w, q * b * L ** 4 / (8 * EI), delta=0.002 * w)
        self.assertEqual(len(r["strains"]), len(els))

    def test_convergence(self):
        a, h, rho = 1.0, 0.01, 2700
        p, D = isotropic(70e9, 0.3, h, rho)
        err = []
        for n in (4, 8, 16):
            r = plate.run_plate(*rectangle(a, a, n, n, p), "modal", 2)
            err.append(abs(math.sqrt(r["lam"][1]) * a * a * math.sqrt(rho * h / D) - 8.506))
        self.assertTrue(err[0] > err[1] > err[2])


class FinPlateTest(unittest.TestCase):
    def test_section(self):
        s = plate.local_section(0.018, 3)
        self.assertGreater(s["core"], 0)
        self.assertAlmostEqual(s["rhoh"], 2 * 0.75e-3 * fin.WOVEN_RHO + 0.0165 * fin.FOAM_RHO)
        thin = plate.local_section(0.001, 3)              # thinner than two skins: woven only
        self.assertEqual(thin["core"], 0.0)
        self.assertAlmostEqual(thin["D"][0][2], 0.0, delta=1e-9 * thin["D"][0][0])

    def test_sample_fin(self):
        f = model.sample_project("fin").fin()
        m = plate.mesh(f, "medium")
        self.assertAlmostEqual(plate.mesh_mass(m), f.mass(), delta=0.01 * f.mass())
        r = plate.modal(f, "medium")
        self.assertEqual(r["missing"], 0)
        self.assertTrue(all(b > a > 0 for a, b in zip(r["f"], r["f"][1:])))
        self.assertAlmostEqual(r["f"][0], 330, delta=10)

    def test_delta_tip(self):
        g = dict(model.sample_project("fin").geometry, shape="delta")
        f = fin.evaluate_fin(g)
        m = plate.mesh(f, "coarse")
        tip = [k for k, (x, y) in enumerate(m["nodes"]) if abs(y - f.span) < 1e-12]
        self.assertEqual(len(tip), 1)
        self.assertGreater(plate.modal(f, "coarse")["f"][0], 0)

    def test_bad_mesh(self):
        with self.assertRaises(plate.PlateError):
            plate.mesh(model.sample_project("fin").fin(), "huge")


if __name__ == "__main__":
    unittest.main()


class FinLoadsTest(unittest.TestCase):
    def setUp(self):
        self.prj = model.sample_project("fin")
        self.f = self.prj.fin()

    def test_pressure_resultant(self):
        """The linear pressure adds up to N·SF acting at the centre of pressure."""
        d = dict(self.prj.loads, centroid="0", x_cp="200", y_cp="60")
        loads = plate.evaluate_loads(d, self.f)
        m = plate.mesh(self.f, "medium")
        p = plate.pressure_field(m, loads)
        F = Fx = Fy = 0.0
        for v, e in zip(p, m["elements"]):
            (x, y), a = plate.element_centre(m, e)
            F += v * a
            Fx += v * a * x
            Fy += v * a * y
        self.assertAlmostEqual(F, 1500 * 1.5, delta=1e-6 * F)
        self.assertAlmostEqual(Fx / F, 0.200, delta=1e-9)
        self.assertAlmostEqual(Fy / F, 0.060, delta=1e-9)

    def test_load_errors(self):
        for bad in ({"N": "abc"}, {"N": "-5"}, {"sf": "0.5"}, {"centroid": "0", "x_cp": "10", "y_cp": "190"}):
            with self.assertRaises(plate.PlateError):
                plate.evaluate_loads(dict(self.prj.loads, **bad), self.f)

    def test_static_and_strength(self):
        self.prj.run_static()
        res = self.prj.static["fin"]
        self.assertEqual(self.prj.static_status(), "ok")
        self.assertAlmostEqual(res["w_max"], 8.07e-3, delta=0.2e-3)
        sf, k, where = res["min"]
        self.assertAlmostEqual(sf, 1.27, delta=0.05)
        # twice the load: deflection and failure indices double (linear model)
        self.prj.loads["N"] = "3000"
        self.prj.run_static()
        res2 = self.prj.static["fin"]
        self.assertAlmostEqual(res2["w_max"], 2 * res["w_max"], delta=1e-9)
        self.assertAlmostEqual(res2["min"][0], sf / 2, delta=1e-9)
        items = plate.element_strength(self.f, res["mesh"], k, res["strains"][k])
        self.assertEqual(len(items), 4 * self.f.n_woven + 1)       # 2 faces x (+45, -45) x n, + the core

    def test_ply_stress_rotation(self):
        """Pure curvature kx: at +45° and -45° the ply stresses sigma1 and sigma2 are equal, tau12 opposite."""
        a = plate.ply_stresses((1.0, 0.0, 0.0), 0.01, 45.0)
        b = plate.ply_stresses((1.0, 0.0, 0.0), 0.01, -45.0)
        self.assertAlmostEqual(a[0], b[0])
        self.assertAlmostEqual(a[1], b[1])
        self.assertAlmostEqual(a[2], -b[2])

    def test_modal_project(self):
        self.prj.run_modal()
        modes = self.prj.modal["fin"]["modes"]
        self.assertEqual(len(modes), plate.N_MODES)
        self.assertEqual(modes[0]["kind"], "1st bending")
        self.assertEqual(self.prj.modal_status(), "ok")
        self.prj.geometry["mesh"] = "coarse"
        self.assertEqual(self.prj.modal_status(), "inputs changed")
