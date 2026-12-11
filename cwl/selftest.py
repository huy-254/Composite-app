"""Self test of an installation: runs the whole chain on the sample wing without the user interface.

    CompositeWingLab.exe --selftest report.txt      (or: python app.py --selftest report.txt)

Checks that the Fortran solvers run on this computer and give the reference results
(section properties from the MATLAB code, closed-form beam results). Exit code 0 = passed.
"""
import math
import time

from . import APP_VERSION, beam, edition, model, strength, wing

# Root section of the sample wing, from equivalent_beam_full_wing.txt (MATLAB)
REFERENCE_ROOT = {"EI": 1.362415e6, "GJ": 8.366676e5, "EA": 5.153235e8, "m": 11.975964, "x_E": 0.256232}


def run(report_path=None):
    lines = [f"{edition().name} {APP_VERSION} - self test", ""]
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and cond
        lines.append(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")

    t0 = time.time()
    try:
        from .ui import fonts
        check("interface fonts (Roboto, JetBrains Mono)", fonts.register(),
              f"{len(fonts.font_files())} files in {fonts.FONT_DIR.name}")
        prj = model.sample_project()
        # the MATLAB reference is the full sample wing (Wing Structure Lab starts from its tapered part)
        prj.geometry = wing.default_geometry("full")
        prj.loads = beam.default_loads("full")
        check("plies and laminate", prj.laminates[0].status() == "ok",
              f"D11 = {prj.laminates[0].results['D'][0][0]:.4f} N.m (expected 3574.6)")
        check("laminate D11", abs(prj.laminates[0].results["D"][0][0] - 3574.6) < 0.1)
        rows = prj.run_section_analysis()
        for key, ref in REFERENCE_ROOT.items():
            check(f"section {key} at the root", abs(rows[0][key] - ref) <= 2e-6 * abs(ref) + 1e-9,
                  f"{rows[0][key]:.7g} (MATLAB {ref:.7g})")
        ne, L = 100, 0.05
        props = [[1e5, 5e4, 2.0, 0.1, 0.0, 4e5, 0.0, 0.0, 1e300, 0.0]] * ne
        lam, _, _, d, _ = beam.run_beam_raw(props, L, "eb", 1, [1, 2, 3, 4, 5], ([0.0] * ne + [100.0], [0.0] * (ne + 1)))
        f1 = math.sqrt(lam[0]) / 2 / math.pi
        exact = 1.875104 ** 2 / (2 * math.pi * 25) * math.sqrt(1e5 / 2)
        check("cantilever first frequency", abs(f1 - exact) < 1e-3 * exact, f"{f1:.5f} Hz (exact {exact:.5f})")
        check("cantilever tip deflection", abs(d[5 * ne] - 100 * 125 / 3e5) < 1e-9, f"{d[5 * ne]:.6f} m")
        res = prj.run_modal()
        check("modal analysis", len(res["eb"]) == 20 and res["info"]["eb"]["sym"]["missing"] == 0,
              f"f1 = {res['eb'][0]['f']:.4f} Hz")
        st = prj.run_static()
        sf, r, k = strength.critical(st["strength"])
        check("static analysis and safety factor", 0.5 < sf < 2.0,
              f"tip w = {st['eb'][-1]['w']:.4f} m, min SF = {sf:.3f} ({strength.CHECKS[k][0]}, y = {r['y']:.2f} m)")
    except Exception as e:  # noqa: BLE001 - report anything
        check("exception", False, repr(e))
    lines += ["", f"Time: {time.time() - t0:.2f} s", "RESULT: " + ("PASSED" if ok else "FAILED")]
    text = "\n".join(lines) + "\n"
    if report_path:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)
    return 0 if ok else 1
