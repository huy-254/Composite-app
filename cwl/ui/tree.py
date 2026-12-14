"""The model tree on the left of the main window, drawn like the ANSYS Mechanical outline:
dotted connector lines, ⊟/⊞ boxes, a status mark and an icon in front of every item.

Status marks:   ✓ green  = up to date
                ⚡ yellow = not calculated yet, or an input changed: calculate / solve again
                ? red    = an input is missing or wrong

Node ids:
    materials, ply:<id>, laminates, lam:<id>, geometry, airfoil, ribs,
    structure, section, viewer, beam, solution, loads, modal, freq, modes,
    static, total, dir_x, dir_y, dir_z, sf, plydetail
"""
import base64
import tkinter as tk
from tkinter import ttk

from . import theme
from .icons_data import ICONS
from .widgets import AutoScrollbar

# (node id, parent id, label, icon)
FIXED_NODES = [
    ("materials", "", "Create Ply", "materials"),
    ("laminates", "", "Create Laminate", "laminates"),
    ("airfoil", "", "Airfoil", "airfoil"),
    ("geometry", "", "Wing Geometry", "geometry"),
    ("structure", "", "Structure Details", "structure"),
    ("section", "structure", "Section Analysis", "section"),
    ("viewer", "structure", "Section Viewer", "viewer"),
    ("beam", "", "Beam Model", "beam"),
    ("solution", "", "Solution", "solution"),
    ("loads", "solution", "Loads", "loads"),
    ("modal", "solution", "Modal Analysis", "modal"),
    ("freq", "modal", "Frequencies", "result"),
    ("modes", "modal", "Mode Shapes", "result"),
    ("static", "solution", "Static Analysis", "static"),
    ("total", "static", "Total Deformation", "result"),
    ("dir_x", "static", "X Deformation", "result"),
    ("dir_y", "static", "Y Deformation", "result"),
    ("dir_z", "static", "Z Deformation", "result"),
    ("sf", "static", "Safety Factor", "safety"),
    ("plydetail", "sf", "Ply Detail", "plydetail"),
]
STATIC_RESULTS = ("static", "total", "dir_x", "dir_y", "dir_z", "sf", "plydetail")
# missile fin (WingStruct, plate model): replaces the wing nodes in a fin project
FIN_NODES = [
    ("airfoil", "", "Airfoil", "airfoil"),
    ("fingeo", "", "Fin Geometry", "fingeo"),
    ("finlayup", "", "Fin Layup", "finlayup"),
    ("plate", "", "Plate Model", "plate"),
    ("solution", "", "Solution", "solution"),
    ("loads", "solution", "Loads", "loads"),
    ("modal", "solution", "Modal Analysis", "modal"),
    ("modes", "modal", "Mode Shapes", "result"),
    ("static", "solution", "Static Analysis", "static"),
    ("total", "static", "Total Deformation", "result"),
    ("sf", "static", "Safety Factor", "safety"),
]


def tree_nodes(project):
    """Fixed items of the tree for this project. In WingStruct the loads are an item of their own before
    the beam / plate model (in AeroComp Studio they stay under Solution, as in ANSYS)."""
    from .. import edition
    nodes = FIN_NODES if project.is_fin else FIXED_NODES
    if edition().key != "wing":
        return nodes
    loads = ("loads", "", "Loads", "loads")
    out = [n for n in nodes if n[0] != "loads"]
    at = next(i for i, n in enumerate(out) if n[0] in ("beam", "plate"))
    return out[:at] + [loads] + out[at:]


def node_statuses(project):
    """Status mark of every node: 'ok', 'solve' or 'error'."""
    from .. import beam, wing
    solve = lambda s: "ok" if s == "ok" else "solve"
    if project.is_fin:
        from .. import fin
        try:
            project.fin()
            geo = "ok"
        except fin.FinError:
            geo = "error"
        from .. import plate
        try:
            project.fin_loads()
            loads = "ok"
        except (fin.FinError, plate.PlateError):
            loads = "error"
        out = {"airfoil": geo, "fingeo": geo, "finlayup": geo, "plate": geo, "loads": loads}
        for n in ("modal", "modes"):
            out[n] = solve(project.modal_status()) if geo == "ok" else "error"
        for n in ("static", "total", "sf"):
            out[n] = solve(project.static_status()) if loads == "ok" else "error"
        out["solution"] = "ok" if out["modal"] == out["static"] == "ok" else "solve"
        return out
    out = {}
    for p in project.plies:
        out[f"ply:{p.id}"] = solve(p.status())
    for lam in project.laminates:
        out[f"lam:{lam.id}"] = solve(lam.status())
    out["materials"] = "ok" if project.plies and all(p.status() == "ok" for p in project.plies) else "solve"
    out["laminates"] = "ok" if project.laminates and all(l.status() == "ok" for l in project.laminates) else "solve"
    try:
        w = project.wing()
        geo = "ok"
    except wing.GeometryError:
        w, geo = None, "error"
    for n in ("geometry", "airfoil", "viewer"):
        out[n] = geo
    out["structure"] = out["section"] = solve(project.section_status()) if geo == "ok" else "error"
    try:
        beam.evaluate_settings(project.beam)
        out["beam"] = "ok"
    except beam.BeamError:
        out["beam"] = "error"
    try:
        beam.evaluate_loads(project.loads, w.span if w else 1e9, w)
        out["loads"] = "ok"
    except beam.BeamError:
        out["loads"] = "error"
    for n in ("modal", "freq", "modes"):
        out[n] = solve(project.modal_status())
    for n in STATIC_RESULTS:
        out[n] = solve(project.static_status())
    out["solution"] = "ok" if out["modal"] == out["static"] == "ok" else "solve"
    return out


class ModelTree(ttk.Frame):
    ROW = 24          # row height (px)
    INDENT = 19       # indentation per level (px)
    TOP = 6           # space above the first row

    def __init__(self, parent, on_select, on_context, width=270, **kw):
        super().__init__(parent, style="Sidebar.TFrame", width=width, **kw)
        self.on_select = on_select
        self.on_context = on_context
        self.images = {name: tk.PhotoImage(data=base64.b64decode(data)) for name, data in ICONS.items()}
        ttk.Label(self, text="MODEL TREE", style="TreeTitle.TLabel", padding=(14, 10, 12, 4)).pack(anchor="w")
        box = ttk.Frame(self, style="Sidebar.TFrame")
        box.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(box, background=theme.SIDEBAR, highlightthickness=0, borderwidth=0,
                                width=width - 16, takefocus=1)
        sb = AutoScrollbar(box, orient="vertical", on_panel=True, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, 2), pady=(0, 4))
        self.canvas.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=(0, 4))
        self.nodes = {}            # id -> dict(parent, label, icon, bold, open, status)
        self.order = []
        self._selected = None
        self._hover = None
        self._rows = []            # visible rows: (node, depth)
        self._children = None      # cache: parent -> children
        self._hover_item = None    # the hover highlight: one canvas item that is moved, not redrawn
        c = self.canvas
        c.bind("<Configure>", lambda e: self.redraw())
        c.bind("<Button-1>", self._click)
        c.bind("<Button-3>", self._context)
        c.bind("<Button-2>", self._context)        # macOS right click
        c.bind("<Motion>", self._motion)
        c.bind("<Leave>", lambda e: self._set_hover(None))
        c.bind("<MouseWheel>", lambda e: c.yview_scroll(int(-e.delta / 120), "units"))
        c.bind("<Button-4>", lambda e: c.yview_scroll(-1, "units"))
        c.bind("<Button-5>", lambda e: c.yview_scroll(1, "units"))
        for key, step in (("<Up>", -1), ("<Down>", 1)):
            c.bind(key, lambda e, s=step: self._move(s))
        c.bind("<Left>", lambda e: self._left())
        c.bind("<Right>", lambda e: self._right())
        c.configure(yscrollincrement=self.ROW)

    # ------------------------------------------------------------ content
    def build(self, project):
        """Rebuild the whole tree for a project, keeping open/closed state where possible."""
        was_open = {n: d["open"] for n, d in self.nodes.items()}
        self.nodes, self.order = {}, []
        from .. import edition
        ed = edition()
        for node, parent, label, icon in tree_nodes(project):
            if not ed.has(node):
                continue
            self._add(node, parent, label, icon, bold=parent == "", is_open=was_open.get(node, True))
            if node == "materials":
                for ply in project.plies:
                    self._add(f"ply:{ply.id}", "materials", ply.name, "ply")
            if node == "laminates":
                for lam in project.laminates:
                    self._add(f"lam:{lam.id}", "laminates", lam.name, "laminate")
        if self._selected not in self.nodes:
            self._selected = None
        self.refresh_marks(project)

    def _add(self, node, parent, label, icon, bold=False, is_open=True):
        self.nodes[node] = dict(parent=parent, label=label, icon=icon, bold=bold, open=is_open, status=None)
        self.order.append(node)
        self._children = None

    def refresh_marks(self, project):
        """Recompute the status marks and redraw."""
        for node, status in node_statuses(project).items():
            if node in self.nodes:
                self.nodes[node]["status"] = status
        self.redraw()

    def exists(self, node):
        return node in self.nodes

    def selected(self):
        return self._selected

    def select(self, node, notify=True):
        if node not in self.nodes:
            return
        parent = self.nodes[node]["parent"]
        while parent:
            self.nodes[parent]["open"] = True
            parent = self.nodes[parent]["parent"]
        changed = node != self._selected
        self._selected = node
        self.redraw()
        self._see(node)
        if notify and changed:
            self.on_select(node)

    # ------------------------------------------------------------ drawing
    def _kids(self, node):
        if self._children is None:                     # parent -> children, rebuilt when the items change
            self._children = {}
            for n in self.order:
                self._children.setdefault(self.nodes[n]["parent"], []).append(n)
        return self._children.get(node, [])

    def _visible(self, node="", depth=0):
        out = []
        for c in self._kids(node):
            out.append((c, depth))
            if self.nodes[c]["open"]:
                out += self._visible(c, depth + 1)
        return out

    def _y(self, i):
        return self.TOP + i * self.ROW + self.ROW / 2

    def _status_mark(self, x, y, kind):
        c = self.canvas
        if kind == "ok":
            c.create_line(x - 4, y, x - 1, y + 4, x + 5, y - 4, fill=theme.OK, width=2.4, capstyle="round",
                          joinstyle="round")
        elif kind == "solve":
            c.create_polygon(x + 1, y - 6, x - 4, y + 1, x - 0.5, y + 1, x - 2, y + 6, x + 4, y - 1,
                             x + 0.5, y - 1, x + 2, y - 6, fill=theme.STATUS_SOLVE, outline="#A16207")
        elif kind == "error":
            c.create_text(x, y, text="?", fill="#DC2626", font=(theme.FAMILY, 11, "bold"))

    def redraw(self):
        c = self.canvas
        c.delete("all")
        self._rows = rows = self._visible()
        W = max(c.winfo_width(), 150)
        index = {n: i for i, (n, _) in enumerate(rows)}
        line = "#9CA3AF"
        for i, (n, d) in enumerate(rows):
            nd = self.nodes[n]
            y = self._y(i)
            xb = 12 + d * self.INDENT                    # centre of the ⊟/⊞ box column of this level
            kids = self._kids(n)
            if n == self._selected:
                c.create_rectangle(xb + 24, y - 11, W - 2, y + 11, fill=theme.ACCENT_BG, outline="#B6CCF5")
            if nd["parent"]:                            # from the parent's vertical line to this item
                c.create_line(xb - self.INDENT, y, xb + (-5 if kids else 6), y, fill=line, dash=(1, 2))
            if kids and nd["open"]:                     # vertical line under the ⊟ box, down to the last child
                last = index[kids[-1]]
                c.create_line(xb, y + 5, xb, self._y(last), fill=line, dash=(1, 2))
            if kids:
                c.create_rectangle(xb - 4.5, y - 4.5, xb + 4.5, y + 4.5, fill="#FFFFFF", outline="#6B7280")
                c.create_line(xb - 2.5, y, xb + 3, y, fill=theme.TEXT)
                if not nd["open"]:
                    c.create_line(xb, y - 2.5, xb, y + 3, fill=theme.TEXT)
            self._status_mark(xb + 15, y, nd["status"])
            c.create_image(xb + 33, y, image=self.images[nd["icon"]])
            c.create_text(xb + 45, y, text=nd["label"], anchor="w",
                          fill=theme.ACCENT_TEXT if n == self._selected else theme.TEXT,
                          font=(theme.FAMILY, 10, "bold" if nd["bold"] else "normal"))
        c.configure(scrollregion=(0, 0, W, 2 * self.TOP + len(rows) * self.ROW))
        self._hover_item = c.create_rectangle(0, 0, 0, 0, fill="#DDE5F0", outline="", state="hidden")
        c.tag_lower(self._hover_item)
        self._place_hover()

    def _place_hover(self):
        """Move the hover highlight to the row under the mouse (no redraw of the tree)."""
        c = self.canvas
        if self._hover_item is None:
            return
        rows = {n: (i, d) for i, (n, d) in enumerate(self._rows)}
        if self._hover in rows and self._hover != self._selected:
            i, d = rows[self._hover]
            y, xb = self._y(i), 12 + d * self.INDENT
            c.coords(self._hover_item, xb + 24, y - 11, max(c.winfo_width(), 150) - 2, y + 11)
            c.itemconfigure(self._hover_item, state="normal")
        else:
            c.itemconfigure(self._hover_item, state="hidden")

    def _see(self, node):
        rows = [n for n, _ in self._rows]
        if node not in rows:
            return
        i = rows.index(node)
        total = 2 * self.TOP + len(rows) * self.ROW
        top, bottom = (f * total for f in self.canvas.yview())
        y0, y1 = self.TOP + i * self.ROW, self.TOP + (i + 1) * self.ROW
        if y0 < top:
            self.canvas.yview_moveto(y0 / total)
        elif y1 > bottom:
            self.canvas.yview_moveto((y1 - (bottom - top)) / total)

    # ------------------------------------------------------------ mouse and keyboard
    def _row_at(self, event):
        y = self.canvas.canvasy(event.y)
        i = int((y - self.TOP) // self.ROW)
        return (i, self._rows[i]) if 0 <= i < len(self._rows) else (None, None)

    def _click(self, event):
        self.canvas.focus_set()
        i, row = self._row_at(event)
        if row is None:
            return
        node, depth = row
        xb = 12 + depth * self.INDENT
        if self._kids(node) and abs(self.canvas.canvasx(event.x) - xb) <= 8:
            self.nodes[node]["open"] = not self.nodes[node]["open"]      # ⊟/⊞ box
            self.redraw()
            return
        self.select(node)

    def _context(self, event):
        i, row = self._row_at(event)
        if row is not None:
            self.select(row[0])
            self.on_context(row[0], event.x_root, event.y_root)

    def _motion(self, event):
        _, row = self._row_at(event)
        self._set_hover(row[0] if row else None)

    def _set_hover(self, node):
        if node != self._hover:
            self._hover = node
            self._place_hover()

    def _move(self, step):
        rows = [n for n, _ in self._rows]
        if not rows:
            return
        i = rows.index(self._selected) + step if self._selected in rows else 0
        self.select(rows[min(max(i, 0), len(rows) - 1)])

    def _left(self):
        n = self._selected
        if n is None:
            return
        if self._kids(n) and self.nodes[n]["open"]:
            self.nodes[n]["open"] = False
            self.redraw()
        elif self.nodes[n]["parent"]:
            self.select(self.nodes[n]["parent"])

    def _right(self):
        n = self._selected
        if n is not None and self._kids(n) and not self.nodes[n]["open"]:
            self.nodes[n]["open"] = True
            self.redraw()
