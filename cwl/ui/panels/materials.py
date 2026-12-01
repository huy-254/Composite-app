"""Step 1 - Materials: the ply list and the ply editor."""
import tkinter as tk
from tkinter import ttk

from ... import model, solvers
from ...expr import try_eval
from ...explanations import fiber_matrix_explanation, woven_explanation
from ..widgets import Banner, FormGrid, fmt
from .base import Panel

SHORT_DESC = {"E1c": "fiber dir.", "E2c": "transverse", "G12c": "shear", "nju12_c": "Poisson",
              "sLc_tens": "long. tens.", "sLc_compr": "long. comp.", "sTc_tens": "trans. tens.",
              "sTc_compr": "trans. comp.", "sLTc": "shear", "rho_c": "density"}

NEW_PLY_BUTTONS = [("fiber_matrix", "Fiber & matrix"), ("woven", "Woven"), ("manual", "Manual"),
                   ("core", "Core (foam)"), ("library", "From library")]


class MaterialsPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "1  Materials")
        row = ttk.Frame(self.body)
        row.pack(fill="x", pady=(0, 10))
        ttk.Label(row, text="New ply:").pack(side="left", padx=(0, 8))
        for kind, label in NEW_PLY_BUTTONS:
            ttk.Button(row, text=label, command=lambda k=kind: app.new_ply(k)).pack(side="left", padx=(0, 6))

        cols = [("name", "Name", 200), ("kind", "Type", 120), ("t", "t (mm)", 70), ("E1", "E1 (GPa)", 80),
                ("E2", "E2 (GPa)", 80), ("G12", "G12 (GPa)", 80), ("nu", "ν12", 60), ("rho", "ρ (kg/m³)", 80),
                ("status", "Status", 110)]
        table = ttk.Frame(self.body)
        table.pack(fill="both", expand=True)
        self.table = ttk.Treeview(table, columns=[c[0] for c in cols], show="headings", style="Table.Treeview")
        for key, text, width in cols:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="w" if key in ("name", "kind", "status") else "e")
        sb = ttk.Scrollbar(table, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=sb.set)
        self.table.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.table.bind("<Double-1>", self._open)
        ttk.Label(self.body, text="Double-click a ply to edit it. Right-click a ply in the model tree to rename, "
                                  "duplicate or delete it.", style="Muted.TLabel").pack(anchor="w", pady=(8, 0))
        for ply in self.project.plies:
            p = ply.props or {}
            self.table.insert("", "end", iid=ply.id, values=(
                ply.name, model.KIND_LABELS.get(ply.kind, ply.kind), fmt(ply.thickness_mm(), 4),
                fmt(p.get("E1c"), 4), fmt(p.get("E2c"), 4), fmt(p.get("G12c"), 4), fmt(p.get("nju12_c"), 3),
                fmt(p.get("rho_c"), 5), ply.status()))

    def _open(self, _event):
        sel = self.table.selection()
        if sel:
            self.app.select(f"ply:{sel[0]}")

    def default_explanation(self):
        return [("h", "Plies"),
                ("p", "A ply (lamina) is one layer of composite. Create plies in one of five ways:"),
                ("p", "•  Fiber & matrix — properties from the fiber and matrix by micromechanics."),
                ("p", "•  Woven — a balanced 0/90 fabric built from two UD layers of an existing ply."),
                ("p", "•  Manual — type the ply properties directly."),
                ("p", "•  Core (foam) — an isotropic core material: E1 = E2 = E."),
                ("p", "•  From library — reference data for common prepregs and foams.")]


class PlyPanel(Panel):
    def __init__(self, parent, app, ply):
        super().__init__(parent, app, f"1  Materials › {ply.name}", scroll=True)
        self.ply = ply
        self.calc_button = self.add_action("Calculate", self.calculate, accent=True)
        self.vars = {}

        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        left = ttk.Frame(self.body)
        left.grid(row=1, column=0, sticky="nw", padx=(0, 24))
        right = ttk.Frame(self.body)
        right.grid(row=1, column=1, sticky="nw")
        self.body.columnconfigure(1, weight=1)

        # Name / type / thickness
        top = ttk.LabelFrame(left, text="PLY", padding=10)
        top.pack(fill="x", pady=(0, 10))
        grid = FormGrid(top, entry_width=18)
        grid.pack(fill="x")
        self._bind(grid, "name", "Name", "", ply.name, self._set_name)
        ttk.Label(grid, text="Type").grid(row=grid.row, column=0, sticky="w", pady=3)
        ttk.Label(grid, text=model.KIND_LABELS.get(ply.kind, ply.kind), style="Value.TLabel").grid(
            row=grid.row, column=1, sticky="w")
        grid.row += 1
        if ply.kind != "woven":
            self._bind(grid, "thickness", "Thickness t", "mm", ply.thickness, self._set_thickness)
        else:
            self.woven_t = tk.StringVar()
            grid.add("t", "Thickness t (2 × UD layer)", "mm", self.woven_t, readonly=True)

        builder = {"fiber_matrix": self._build_fiber_matrix, "woven": self._build_woven,
                   "manual": self._build_manual, "core": self._build_core, "library": self._build_library}
        builder[ply.kind](left)
        self._build_results(right)
        self._refresh()

    # ---------- input binding ----------
    def _bind(self, grid, key, label, unit, value, setter=None):
        var = tk.StringVar(value=value)
        grid.add(key, label, unit, var)
        self.vars[key] = var
        var.trace_add("write", lambda *_: self._changed(key, var.get(), setter))
        return var

    def _changed(self, key, value, setter):
        if setter:
            setter(value)
        else:
            self.ply.inputs[key] = value
        self.app.mark_dirty()
        self._refresh_status()

    def _set_name(self, value):
        name = value.strip()
        if name:
            self.ply.name = name
            self.title_label.configure(text=f"1  Materials › {name}")
            self.app.rename_tree_item(f"ply:{self.ply.id}", name)

    def _set_thickness(self, value):
        self.ply.thickness = value

    # ---------- forms per ply kind ----------
    def _build_fiber_matrix(self, parent):
        row = ttk.Frame(parent)
        row.pack(fill="x")
        for col, (group, title) in enumerate((("fiber", "FIBER"), ("matrix", "MATRIX"))):
            box = ttk.LabelFrame(row, text=title, padding=10)
            box.grid(row=0, column=col, sticky="nw", padx=(0, 10) if col == 0 else 0)
            grid = FormGrid(box, entry_width=9)
            grid.pack(fill="x")
            for key, label, unit in model.FIBER_MATRIX_INPUTS[group]:
                self._bind(grid, key, label, unit, self.ply.inputs.get(key, ""))
        ttk.Label(parent, text="Inputs accept expressions, e.g. 2*pi/180 or 300/(1810*0.63).",
                  style="Muted.TLabel").pack(anchor="w", pady=(8, 0))

    def _build_woven(self, parent):
        box = ttk.LabelFrame(parent, text="WEAVE (two UD layers at 0° and 90°)", padding=10)
        box.pack(fill="x")
        grid = FormGrid(box, entry_width=22)
        grid.pack(fill="x")
        ttk.Label(grid, text="Base UD ply").grid(row=0, column=0, sticky="w", pady=3)
        self.base_choices = [p for p in self.project.plies if p.kind != "woven" and p.id != self.ply.id]
        self.base_var = tk.StringVar()
        base = self.project.ply(self.ply.inputs.get("base"))
        if base is not None:
            self.base_var.set(base.name)
        combo = ttk.Combobox(grid, textvariable=self.base_var, state="readonly", width=24,
                             values=[p.name for p in self.base_choices])
        combo.grid(row=0, column=1, sticky="ew", pady=3)
        combo.bind("<<ComboboxSelected>>", lambda e: self._choose_base(combo.current()))
        grid.row = 1
        for key, label, unit in model.WOVEN_INPUTS:
            self._bind(grid, key, label, unit, self.ply.inputs.get(key, ""))
        ttk.Label(parent, text="Each UD layer: t = m_f / (ρf · vf). The woven ply is 2 such layers thick.",
                  style="Muted.TLabel").pack(anchor="w", pady=(8, 0))

    def _choose_base(self, index):
        if index < 0:
            return
        base = self.base_choices[index]
        self.ply.inputs["base"] = base.id
        if base.kind == "fiber_matrix":  # prefill fiber data from the base ply if still empty
            for key in ("rho_f", "vf"):
                if not self.vars[key].get().strip():
                    self.vars[key].set(base.inputs.get(key, ""))
        self.app.mark_dirty()
        self._refresh_status()

    def _build_manual(self, parent):
        box = ttk.LabelFrame(parent, text="PLY PROPERTIES", padding=10)
        box.pack(fill="x")
        grid = FormGrid(box, entry_width=12)
        grid.pack(fill="x")
        for key in model.PROP_KEYS:
            sym, unit, desc = model.PROP_LABELS[key]
            self._bind(grid, key, f"{desc}  {sym}", unit, self.ply.inputs.get(key, ""))

    def _build_core(self, parent):
        box = ttk.LabelFrame(parent, text="ISOTROPIC CORE", padding=10)
        box.pack(fill="x")
        grid = FormGrid(box, entry_width=12)
        grid.pack(fill="x")
        for key, label, unit in model.CORE_INPUTS:
            self._bind(grid, key, label, unit, self.ply.inputs.get(key, ""))

    def _build_library(self, parent):
        box = ttk.LabelFrame(parent, text="LIBRARY MATERIAL", padding=10)
        box.pack(fill="x")
        names = [n for _, group in model.library_names() for n in group]
        self.lib_var = tk.StringVar(value=self.ply.inputs.get("material", ""))
        combo = ttk.Combobox(box, textvariable=self.lib_var, state="readonly", width=40, values=names)
        combo.pack(anchor="w")
        self.lib_desc = ttk.Label(box, text="", style="Muted.TLabel", wraplength=420)
        self.lib_desc.pack(anchor="w", pady=(8, 0))
        combo.bind("<<ComboboxSelected>>", lambda e: self._choose_library())
        self._show_library_desc()

    def _choose_library(self):
        self.ply.inputs["material"] = self.lib_var.get()
        self._show_library_desc()
        self.app.mark_dirty()
        self._refresh_status()

    def _show_library_desc(self):
        mat = model.library_material(self.lib_var.get())
        self.lib_desc.configure(text=mat.get("description", "") if mat else "Choose a material.")

    # ---------- results ----------
    def _build_results(self, parent):
        box = ttk.LabelFrame(parent, text="PLY PROPERTIES (RESULT)", padding=10)
        box.pack(anchor="nw")
        self.result_vars = {}
        for r, key in enumerate(model.PROP_KEYS):
            sym, unit, desc = model.PROP_LABELS[key]
            ttk.Label(box, text=sym, style="Value.TLabel").grid(row=r, column=0, sticky="w", pady=2)
            ttk.Label(box, text=SHORT_DESC[key], style="Muted.TLabel").grid(row=r, column=1, sticky="w", padx=(6, 8))
            var = tk.StringVar(value="—")
            ttk.Entry(box, textvariable=var, width=10, justify="right", state="readonly").grid(
                row=r, column=2, sticky="e", pady=2)
            ttk.Label(box, text=unit, style="Muted.TLabel", width=6).grid(row=r, column=3, sticky="w", padx=(4, 0))
            ttk.Button(box, text="ⓘ", style="Info.TButton",
                       command=lambda k=key: self.explain(self.explain_prop(k))).grid(row=r, column=4, padx=(2, 0))
            self.result_vars[key] = var

    def _refresh(self):
        props = self.ply.props or {}
        for key, var in self.result_vars.items():
            var.set(fmt(props.get(key)))
        if self.ply.kind == "woven":
            self.woven_t.set(fmt(props.get("_thickness"), 4))
        self._refresh_status()

    def _refresh_status(self):
        status = self.ply.status()
        if status == "not calculated":
            self.banner.show("Not calculated yet — fill in the inputs and press Calculate.")
        elif status == "inputs changed":
            self.banner.show("Inputs changed since the last calculation — press Calculate to update the results.")
        else:
            self.banner.hide()
        self.app.refresh_tree_item(f"ply:{self.ply.id}")

    def calculate(self):
        try:
            self.project.calculate_ply(self.ply)
        except (model.InputError, solvers.SolverError) as e:
            self.banner.show(str(e), "error")
            self.app.set_status(f"Ply '{self.ply.name}': {e}")
            return
        self._refresh()
        self.app.mark_dirty()
        self.app.refresh_tree()
        self.app.set_status(f"Ply '{self.ply.name}' calculated.")
        self.explain(self.explain_prop("E1c"))

    # ---------- explanations ----------
    def default_explanation(self):
        if self.ply.props:
            return self.explain_prop("E1c")
        return [("h", model.KIND_LABELS.get(self.ply.kind, "")), ("p", "Fill in the inputs and press Calculate. "
                "Then press ⓘ next to a result to see how it was obtained.")]

    def _in(self, key):
        return try_eval(self.ply.inputs.get(key, ""))

    def explain_prop(self, key):
        sym, unit, desc = model.PROP_LABELS[key]
        props = self.ply.props or {}
        value = props.get(key)
        head = [("h", f"{desc}  {sym} = {fmt(value)} {unit}".rstrip())]
        if value is None:
            return head + [("p", "Press Calculate first.")]
        kind = self.ply.kind
        if kind == "fiber_matrix":
            return head + fiber_matrix_explanation(key, {k: self._in(k) for _, grp in
                                                         model.FIBER_MATRIX_INPUTS.items()
                                                         for k, _, _ in grp}, props)
        if kind == "woven":
            return head + woven_explanation(key, self.project, self.ply)
        if kind == "core":
            return head + [("p", "Core materials are isotropic: E1 = E2 = E, XT = YT, XC = YC. "
                                 "The values are those entered in the form.")]
        if kind == "library":
            mat = model.library_material(self.ply.inputs.get("material", ""))
            return head + [("p", f"Reference value of '{self.ply.inputs.get('material', '')}' from the "
                                 "material library."), ("p", mat.get("description", "") if mat else "")]
        return head + [("p", "Entered directly in the form.")]
