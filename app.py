"""Composite Wing Lab - start the program with:  python app.py

    python app.py --selftest [report.txt]   checks the installation without opening the window
    python app.py --edition laminate        Composite Lab: plies and laminates only
    python app.py --edition wing            Wing Structure Lab: wing geometry to safety factor
The two halves also have their own start files: composite_lab.py and wing_structure_lab.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main(edition=None):
    from cwl import set_edition
    args = sys.argv[1:]
    if "--edition" in args:
        i = args.index("--edition")
        edition = args[i + 1] if len(args) > i + 1 else edition
    set_edition(edition or "full")
    if "--selftest" in args:
        from cwl import selftest
        i = args.index("--selftest")
        report = args[i + 1] if len(args) > i + 1 and not args[i + 1].startswith("--") else None
        sys.exit(selftest.run(report))
    from cwl.ui.main_window import run
    run()


if __name__ == "__main__":
    main()
