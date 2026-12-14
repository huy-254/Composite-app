"""Content panels, one per kind of tree node."""
from .materials import MaterialsPanel, PlyPanel
from .laminates import LaminatesPanel, LaminatePanel
from .geometry import AirfoilPanel, GeometryPanel
from .planned import PlannedPanel
from .solution import (BeamPanel, DeformationPanel, FrequenciesPanel, LoadsPanel, ModeShapesPanel,
                       SolutionPanel, StaticPanel)
from .safety import PlyDetailPanel, SafetyFactorPanel
from .structure import SectionPanel, StructurePanel, ViewerPanel
from .uav import UavGeometryPanel, UavLoadsPanel, UavStructurePanel
from .fin import FinGeometryPanel, FinLayupPanel, PlateModelPanel
from .fin_results import (FinDeformationPanel, FinLoadsPanel, FinModalPanel, FinModesPanel, FinSafetyPanel,
                          FinSolutionPanel, FinStaticPanel)

SIMPLE = {"geometry": GeometryPanel, "airfoil": AirfoilPanel, "structure": StructurePanel,
          "section": SectionPanel, "viewer": ViewerPanel, "beam": BeamPanel, "solution": SolutionPanel,
          "loads": LoadsPanel, "freq": FrequenciesPanel, "modes": ModeShapesPanel, "static": StaticPanel,
          "total": DeformationPanel, "sf": SafetyFactorPanel, "plydetail": PlyDetailPanel}
FIN_RESULTS = {"solution": FinSolutionPanel, "loads": FinLoadsPanel, "modal": FinModalPanel, "modes": FinModesPanel,
               "static": FinStaticPanel, "total": FinDeformationPanel, "sf": FinSafetyPanel}   # missile fin
UAV = {"geometry": UavGeometryPanel, "structure": UavStructurePanel, "loads": UavLoadsPanel}   # small UAV wing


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
    if app.project.is_fin and node in FIN_RESULTS:
        return FIN_RESULTS[node](parent, app)
    if node == "modal":
        return FrequenciesPanel(parent, app, "Solution › Modal Analysis")
    if node in ("dir_x", "dir_y", "dir_z"):
        return DeformationPanel(parent, app, direction=node[-1].upper())
    if app.project.is_fin:                       # missile fin
        if node == "airfoil":
            return AirfoilPanel(parent, app)
        if node == "fingeo":
            return FinGeometryPanel(parent, app)
        if node == "finlayup":
            return FinLayupPanel(parent, app)
        if node == "plate":
            return PlateModelPanel(parent, app)
        return PlannedPanel(parent, app, node)
    if node in UAV and app.project.geometry.get("layout") == "uav":
        return UAV[node](parent, app)
    if node in SIMPLE:
        return SIMPLE[node](parent, app)
    return PlannedPanel(parent, app, node)
