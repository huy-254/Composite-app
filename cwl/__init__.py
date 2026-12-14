"""AeroComp Studio - teaching software for composite wing structures.

Package layout:
    expr      safe evaluation of numeric input expressions ("2*pi/180")
    mech      small 3x3 linear algebra, CLT helpers, Tsai-Hill, woven ply
    solvers   wrappers around the Fortran executables (ply_calc, laminate_calc)
    model     project data (plies, laminates) and .cwl file save/load
    ui        tkinter user interface (model tree + content area)
"""

from dataclasses import dataclass

APP_NAME = "AeroComp Studio"
APP_VERSION = "1.0"

# Tree nodes of the two halves of the program
LAMINATE_NODES = ("materials", "laminates")
WING_NODES = ("airfoil", "geometry", "structure", "section", "viewer", "beam", "solution", "loads", "modal",
              "freq", "modes", "static", "total", "dir_x", "dir_y", "dir_z", "sf", "plydetail",
              "fingeo", "finlayup", "plate")   # the last three: missile fin (plate model)


@dataclass(frozen=True)
class Edition:
    """One program built from this code: the full AeroComp Studio, or one of its two halves."""
    key: str
    name: str          # window title and name in the program
    tagline: str       # under the name in the start window
    exe: str           # name of the Windows program
    nodes: tuple       # model-tree nodes shown (their plies / laminates included)
    first: str         # node selected when a project opens
    sample: str        # text of the "open the sample" command
    explanation: bool = True   # explanation pane under the pages (WingStruct: none, the plots get the room)

    def has(self, node):
        """True if this edition shows a tree node (ply:… and lam:… follow their parent)."""
        base = {"ply": "materials", "lam": "laminates"}.get(node.split(":", 1)[0], node) if ":" in node else node
        return base in self.nodes


EDITIONS = {
    "full": Edition("full", "AeroComp Studio", "Composite wing structures — teaching edition", "AeroCompStudio",
                    LAMINATE_NODES + WING_NODES, "materials", "Open sample wing"),
    "laminate": Edition("laminate", "LamiCalc", "Plies and laminates — teaching edition", "LamiCalc",
                        LAMINATE_NODES, "materials", "Open sample plies and laminate"),
    "wing": Edition("wing", "WingStruct", "Wing structure analysis — teaching edition", "WingStruct",
                    WING_NODES, "airfoil", "Open sample wing", explanation=False),
}
_current = EDITIONS["full"]


def edition():
    """The edition this program runs as (set once at start, see app.py)."""
    return _current


def set_edition(key):
    global _current
    if key not in EDITIONS:
        raise ValueError(f"unknown edition {key!r}; choose one of {', '.join(EDITIONS)}")
    _current = EDITIONS[key]
    return _current
