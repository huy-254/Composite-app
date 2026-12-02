"""Composite Wing Lab - start the program with:  python app.py

    python app.py --selftest [report.txt]   checks the installation without opening the window
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    if "--selftest" in sys.argv:
        from cwl import selftest
        i = sys.argv.index("--selftest")
        report = sys.argv[i + 1] if len(sys.argv) > i + 1 else None
        sys.exit(selftest.run(report))
    from cwl.ui.main_window import run
    run()


if __name__ == "__main__":
    main()
