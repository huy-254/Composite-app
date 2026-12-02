"""Results of the whole chain compared with the MATLAB code (main_CW.m) of the sample wing.

The reference numbers come from main_CW.m run with tools/octave_reference.py (Octave runs the
original code unchanged except for plots; with the old zone-2 layup it reproduces the MATLAB file
equivalent_beam_full_wing.txt byte for byte). For the Tsai-Hill indices the shear-flow fix of the
software (shear_flow.m divided by 2A, PRD section 7 row 6) was applied to the MATLAB code as well;
the taper slope fix (PRD section 7 row 7) is in cross_section_analysis_CW.m itself.
"""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cwl import model, strength  # noqa: E402

# main_CW.m: natural frequencies (Hz), each one twice (symmetric / antisymmetric)
MATLAB_FREQ = [3.885, 12.093, 17.423, 42.810, 54.517, 71.281, 81.388, 130.135, 132.409, 153.020]
# main_CW.m: deflection(end-4), deflection(end-2) in degrees, deflection(end-1)
MATLAB_TIP = {"w": 1.340075, "phi_deg": -0.198958, "u": -0.013493}
# cross_section_analysis_CW.m: largest Tsai-Hill index along the half span, per check
MATLAB_TSAI_HILL = {"Skin, upper": 1.03456, "Skin, lower": 1.03688, "Front cap, upper": 0.76546,
                    "Front cap, lower": 0.84819, "Rear cap, upper": 0.38254, "Rear cap, lower": 0.50969,
                    "Front spar web, lower end": 0.90968, "Front spar web, upper end": 0.82254, "Front side cap, lower": 0.90049,
                    "Skin reinforcement, upper": 0.52989, "Rib, front edge": 0.07892}


class ChainVsMatlab(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prj = model.sample_project()
        cls.prj.run_section_analysis()
        cls.modal = cls.prj.run_modal()
        cls.static = cls.prj.run_static()

    def test_frequencies(self):
        f = [m["f"] for m in self.modal["eb"]]
        for k, ref in enumerate(MATLAB_FREQ):
            self.assertAlmostEqual(f[2 * k], ref, delta=6e-4, msg=f"mode {2 * k + 1}")
            self.assertAlmostEqual(f[2 * k + 1], ref, delta=6e-4, msg=f"mode {2 * k + 2}")

    def test_tip_deflection(self):
        tip = self.static["eb"][-1]
        self.assertAlmostEqual(tip["w"], MATLAB_TIP["w"], delta=2e-6)
        self.assertAlmostEqual(math.degrees(tip["phi"]), MATLAB_TIP["phi_deg"], delta=2e-6)
        self.assertAlmostEqual(tip["u"], MATLAB_TIP["u"], delta=2e-6)

    def test_tsai_hill(self):
        res = self.static["strength"]
        labels = [c[0] for c in strength.CHECKS]
        for label, ref in MATLAB_TSAI_HILL.items():
            k = labels.index(label)
            self.assertAlmostEqual(max(r["f"][k] for r in res), ref, delta=6e-6, msg=label)


if __name__ == "__main__":
    unittest.main()
