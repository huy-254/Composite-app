"""Content panels, one per kind of tree node."""
from .base import Panel
from .materials import MaterialsPanel, PlyPanel
from .laminates import LaminatesPanel, LaminatePanel
from .geometry import AirfoilPanel, GeometryPanel, RibsPanel
from .planned import PlannedPanel
from .solution import (BeamPanel, DeformationPanel, FrequenciesPanel, LoadsPanel, ModeShapesPanel,
                       SolutionPanel, StaticPanel)
from .safety import PlyDetailPanel, SafetyFactorPanel
from .structure import SectionPanel, StructurePanel, ViewerPanel

SIMPLE = {"geometry": GeometryPanel, "airfoil": AirfoilPanel, "ribs": RibsPanel, "structure": StructurePanel,
          "section": SectionPanel, "viewer": ViewerPanel, "beam": BeamPanel, "solution": SolutionPanel,
          "loads": LoadsPanel, "freq": FrequenciesPanel, "modes": ModeShapesPanel, "static": StaticPanel,
          "total": DeformationPanel, "sf": SafetyFactorPanel, "plydetail": PlyDetailPanel}


def panel_for(node, parent, app):
    """Create the panel for a tree node id."""
    if node == "materials":
        return MaterialsPanel(parent, app)
    if node.startswith("ply:"):
        ply = app.project.ply(node[4:])
        if ply is not None:
            return PlyPanel(parent, app, ply)
    if node == "laminates":
        return LaminatesPanel(parent, app)
    if node.startswith("lam:"):
        lam = app.project.laminate(node[4:])
        if lam is not None:
            return LaminatePanel(parent, app, lam)
    if node == "modal":
        return FrequenciesPanel(parent, app, "6  Solution › Modal Analysis")
    if node in ("dir_x", "dir_y", "dir_z"):
        return DeformationPanel(parent, app, direction=node[-1].upper())
    if node in SIMPLE:
        return SIMPLE[node](parent, app)
    return PlannedPanel(parent, app, node)
