"""The model tree on the left of the main window.

Node ids:
    materials, ply:<id>, laminates, lam:<id>, geometry, airfoil, ribs,
    structure, section, viewer, beam, solution, loads, modal, freq, modes,
    static, total, dir_x, dir_y, dir_z, sf, plydetail
"""
import base64
import tkinter as tk
from tkinter import ttk

from .icons_data import ICONS

# (node id, parent id, label, icon)
FIXED_NODES = [
    ("materials", "", "1  Materials", "materials"),
    ("laminates", "", "2  Laminates", "laminates"),
    ("geometry", "", "3  Wing Geometry", "geometry"),
    ("airfoil", "geometry", "Airfoil", "airfoil"),
    ("ribs", "geometry", "Ribs", "ribs"),
    ("structure", "", "4  Structure Details", "structure"),
    ("section", "structure", "Section Analysis", "section"),
    ("viewer", "structure", "Section Viewer", "viewer"),
    ("beam", "", "5  Beam Model", "beam"),
    ("solution", "", "6  Solution", "solution"),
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


class ModelTree(ttk.Frame):
    def __init__(self, parent, on_select, on_context, **kw):
        super().__init__(parent, style="Panel.TFrame", **kw)
        self.on_select = on_select
        self.on_context = on_context
        self.images = {name: tk.PhotoImage(data=base64.b64decode(data)) for name, data in ICONS.items()}
        ttk.Label(self, text="MODEL TREE", style="Section.TLabel", padding=(12, 8, 12, 6)).pack(anchor="w")
        self.tree = ttk.Treeview(self, show="tree", selectmode="browse")
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=(0, 4))
        sb.pack(side="right", fill="y")
        self.tree.column("#0", width=250)
        self.tree.tag_configure("top", font=("TkDefaultFont", 10, "bold"))
        self.tree.tag_configure("warn", foreground="#B45309")
        self.tree.bind("<<TreeviewSelect>>", self._selected)
        self.tree.bind("<Button-3>", self._context)
        self.tree.bind("<Button-2>", self._context)  # macOS right click
        self._ignore = None  # a selection made in code that must not trigger on_select

    def build(self, project):
        """Rebuild the whole tree for a project, keeping open/selected state where possible."""
        selected = self.selected()
        open_nodes = {n for n in self._all() if self.tree.item(n, "open")}
        self.tree.delete(*self.tree.get_children())
        for node, parent, label, icon in FIXED_NODES:
            self.tree.insert(parent, "end", iid=node, text="  " + label, image=self.images[icon],
                             tags=("top",) if parent == "" else ())
            if node == "materials":
                for ply in project.plies:
                    tags = ("warn",) if ply.status() != "ok" else ()
                    mark = "" if ply.status() == "ok" else "  ⚠"
                    self.tree.insert("materials", "end", iid=f"ply:{ply.id}", text="  " + ply.name + mark,
                                     image=self.images["ply"], tags=tags)
            if node == "laminates":
                for lam in project.laminates:
                    tags = ("warn",) if lam.status() != "ok" else ()
                    mark = "" if lam.status() == "ok" else "  ⚠"
                    self.tree.insert("laminates", "end", iid=f"lam:{lam.id}", text="  " + lam.name + mark,
                                     image=self.images["laminate"], tags=tags)
        self.refresh_marks(project)
        for n in self._all():
            if not open_nodes or n in open_nodes or n in ("materials", "laminates", "geometry", "structure",
                                                           "solution", "modal", "static"):
                self.tree.item(n, open=True)
        if selected and self.tree.exists(selected):
            self.select(selected, notify=False)

    def refresh_marks(self, project):
        """Status marks of analysis nodes: ✓ done, ⟳ inputs changed since the last run."""
        for node, label, status in (("section", "Section Analysis", project.section_status()),
                                    ("modal", "Modal Analysis", project.modal_status()),
                                    ("static", "Static Analysis", project.static_status())):
            mark = {"ok": "  ✓", "inputs changed": "  ⟳"}.get(status, "")
            self.tree.item(node, text="  " + label + mark, tags=("warn",) if status == "inputs changed" else ())

    def _all(self, parent=""):
        out = []
        for c in self.tree.get_children(parent):
            out.append(c)
            out.extend(self._all(c))
        return out

    def selected(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    def select(self, node, notify=True):
        if not self.tree.exists(node):
            return
        parent = self.tree.parent(node)
        while parent:
            self.tree.item(parent, open=True)
            parent = self.tree.parent(parent)
        if not notify and self.selected() != node:
            self._ignore = node
        self.tree.selection_set(node)
        self.tree.focus(node)
        self.tree.see(node)

    def _selected(self, _event):
        node = self.selected()
        if node is None:
            return
        if node == self._ignore:
            self._ignore = None
            return
        self._ignore = None
        self.on_select(node)

    def _context(self, event):
        node = self.tree.identify_row(event.y)
        if node:
            self.select(node)
            self.on_context(node, event.x_root, event.y_root)
