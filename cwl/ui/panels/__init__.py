"""Content panels, one per kind of tree node."""
from .base import Panel
from .materials import MaterialsPanel, PlyPanel
from .laminates import LaminatesPanel, LaminatePanel
from .planned import PlannedPanel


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
    return PlannedPanel(parent, app, node)
