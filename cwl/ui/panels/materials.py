"""Step 1 - Materials: the ply list and the ply editor."""
import tkinter as tk
from tkinter import ttk

from ... import model, solvers
from ...expr import try_eval
from ...explanations import fiber_matrix_explanation, woven_explanation
from .. import theme
from ..widgets import Banner, FormGrid, fmt, AutoScrollbar
from .base import Panel

SHORT_DESC = {"E1c": "fiber dir.", "E2c": "transverse", "G12c": "shear", "nju12_c": "Poisson",
              "sLc_tens": "long. tens.", "sLc_compr": "long. comp.", "sTc_tens": "trans. tens.",
              "sTc_compr": "trans. comp.", "sLTc": "shear", "rho_c": "density"}

# "…" = the button opens a window
NEW_PLY_BUTTONS = [("fiber_matrix", "Fiber and matrix…"), ("woven", "Woven…"), ("manual", "Manual…"),
                   ("core", "Core (foam)…"), ("library", "From library…")]
NEW_PLY_NAMES = {"fiber_matrix": "UD ply", "woven": "Woven ply", "manual": "Ply", "core": "Foam core",
                 "library": "Library ply"}
DIALOG_INFO = {
    "fiber_matrix": "Create a unidirectional ply from the properties of its fiber and matrix (micromechanics).",
    "woven": "Create a balanced 0/90 woven ply from an existing UD ply and the fiber areal weight of the fabric.",
    "manual": "Create a ply by typing its elastic and strength properties directly.",
    "core": "Create an isotropic core material (foam) for sandwich laminates.",
    "library": "Create a ply from the reference data of a common prepreg or foam in the material library."}
TILE_ICONS = {"fiber_matrix": "ply", "woven": "laminate", "manual": "plydetail", "core": "laminates",
              "library": "materials"}
DIALOG_TITLES = {"fiber_matrix": "Create Ply from Fiber and Matrix", "woven": "Create Woven Ply",
                 "manual": "Create Ply from Properties", "core": "Create Core Material",
                 "library": "Create Ply from Library"}


class MaterialsPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Create Ply")
        row = ttk.Frame(self.body)
        row.pack(fill="x", pady=(0, 16))
        ttk.Label(row, text="CREATE NEW PLY", style="Section.TLabel").grid(row=0, column=0, columnspan=5, sticky="w",
                                                                            pady=(0, 6))
        for i, (kind, label) in enumerate(NEW_PLY_BUTTONS):
            self._tile(row, i, kind, label)

        cols = [("name", "Name", 200), ("kind", "Type", 120), ("t", "t (mm)", 70), ("E1", "E1 (GPa)", 80),
                ("E2", "E2 (GPa)", 80), ("G12", "G12 (GPa)", 80), ("nu", "ν12", 60), ("rho", "ρ (kg/m³)", 80),
                ("status", "Status", 110)]
        table = ttk.Frame(self.body)
        table.pack(fill="both", expand=True)
        self.table = ttk.Treeview(table, columns=[c[0] for c in cols], show="headings", style="Table.Treeview")
        for key, text, width in cols:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="w" if key in ("name", "kind", "status") else "e")
        sb = AutoScrollbar(table, orient="vertical", command=self.table.yview)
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

    def _tile(self, row, i, kind, label):
        """A clickable card: icon, name and the one-line description of the window it opens."""
        card, hover = theme.CARD, "#EEF4FF"
        f = tk.Frame(row, background=card, highlightthickness=1, highlightbackground=theme.BORDER, cursor="hand2")
        f.grid(row=1, column=i, sticky="nsew", padx=(0, 10) if i < 4 else 0)
        row.columnconfigure(i, weight=1, uniform="tiles")
        icon = tk.Label(f, image=self.app.tree.images[TILE_ICONS[kind]], background=card)
        icon.pack(anchor="w", padx=12, pady=(10, 2))
        name = tk.Label(f, text=label, background=card, foreground=theme.ACCENT, font=(theme.FAMILY, 10, "bold"),
                        anchor="w")
        name.pack(fill="x", padx=12)
        text = DIALOG_INFO[kind].replace("Create ", "", 1)
        desc = tk.Label(f, text=text[0].upper() + text[1:], background=card, foreground=theme.MUTED,
                        font=(theme.FAMILY, 9), justify="left", anchor="nw")
        desc.pack(fill="both", expand=True, padx=12, pady=(2, 12))
        f.bind("<Configure>", lambda e: desc.configure(wraplength=max(60, e.width - 26)))
        parts = (f, icon, name, desc)

        def paint(color, border):
            f.configure(highlightbackground=border)
            for w in parts:
                w.configure(background=color)
        for w in parts:
            w.bind("<Button-1>", lambda e: self.app.new_ply(kind))
            w.bind("<Enter>", lambda e: paint(hover, theme.ACCENT))
            w.bind("<Leave>", lambda e: paint(card, theme.BORDER))

    def _open(self, _event):
        sel = self.table.selection()
        if sel:
            self.app.select(f"ply:{sel[0]}")

    def default_explanation(self):
        blocks = [("h", "Create Ply"),
                  ("p", "A ply (lamina) is one layer of composite. Each card above opens a window that creates a "
                        "ply: Apply adds the ply to the project, OK adds it and closes the window, Cancel closes "
                        "it without adding. Double-click a ply in the table to edit it.")]
        for kind, label in NEW_PLY_BUTTONS:
            blocks += [("h", label), ("p", DIALOG_INFO[kind])]
        return blocks


class PlyPanel(Panel):
    """Editor of one ply. With draft=True it is the body of a PlyDialog: the ply is not in the project
    until the dialog's Apply / OK, so the model tree and the project are not touched before that."""

    def __init__(self, parent, app, ply, draft=False):
        super().__init__(parent, app, f"Create Ply › {ply.name}", scroll=True)
        self.ply = ply
        self.draft = draft
        if draft:
            self.header.pack_forget()
            self.header_line.pack_forget()
        else:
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

    def _live(self):
        """True when the ply belongs to the project (always, except in a dialog before Apply)."""
        return any(p is self.ply for p in self.project.plies)

    def _dirty(self):
        if self._live():
            self.app.mark_dirty()

    def _changed(self, key, value, setter):
        if setter:
            setter(value)
        else:
            self.ply.inputs[key] = value
        self._dirty()
        self._refresh_status()

    def _set_name(self, value):
        name = value.strip()
        if name:
            self.ply.name = name
            self.set_title(f"Create Ply › {name}")
            if self._live():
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
        self._dirty()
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
        old = self.ply.inputs.get("material", "")
        name = self.vars["name"].get().strip()
        if name in ("", old) or name.startswith(NEW_PLY_NAMES["library"]):
            self.vars["name"].set(self.lib_var.get())      # suggested name; the user may change it
        self.ply.inputs["material"] = self.lib_var.get()
        self._show_library_desc()
        self._dirty()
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
        if self.draft and (not self._live() or status == "ok"):
            self.banner.show(DIALOG_INFO[self.ply.kind], "info")     # what this window does
        elif status == "not calculated":
            self.banner.show("Not calculated yet — fill in the inputs and press Calculate.")
        elif status == "inputs changed":
            self.banner.show("Inputs changed since the last calculation — press Calculate to update the results.")
        else:
            self.banner.hide()
        if not self.draft:
            self.mark_up_to_date(status == "ok")
        if self._live():
            self.app.refresh_tree_item(f"ply:{self.ply.id}")

    def calculate(self):
        try:
            self.project.calculate_ply(self.ply)
        except (model.InputError, solvers.SolverError) as e:
            self.banner.show(str(e), "error")
            self.app.set_status(f"Ply '{self.ply.name}': {e}")
            return False
        if self.draft:
            self._refresh()
            self.explain(self.explain_prop("E1c"))
            return True
        self._refresh()
        self.app.mark_dirty()
        self.app.refresh_tree()
        self.app.set_status(f"Ply '{self.ply.name}' calculated.")
        self.explain(self.explain_prop("E1c"))
        return True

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


class PlyDialog(tk.Toplevel):
    """Window that creates a new ply: Apply computes it and adds it to the project, OK does the same
    and closes the window, Cancel closes it without adding anything (a ply added by an earlier Apply
    stays). After the first Apply, further Applies update the same ply."""

    def __init__(self, app, kind):
        super().__init__(app.root)
        self.app = app
        self.title(DIALOG_TITLES[kind])
        self.transient(app.root)
        self.configure(background=theme.BG)
        ply = model.Ply(NEW_PLY_NAMES[kind], kind)
        if kind == "woven":
            base = next((p for p in app.project.plies if p.kind == "fiber_matrix"), None)
            if base is not None:
                ply.inputs.update(base=base.id, rho_f=base.inputs.get("rho_f", ""), vf=base.inputs.get("vf", ""))
        ply.name = app.project.unique_name(ply.name, app.project.plies)
        self.ply = ply
        bar = ttk.Frame(self, padding=(16, 10))
        bar.pack(side="bottom", fill="x")
        ttk.Separator(self, orient="horizontal").pack(side="bottom", fill="x")
        for text, cmd, accent in (("Cancel", self.cancel, False), ("Apply", self.apply, False),
                                  ("OK", self.ok, True)):
            ttk.Button(bar, text=text, command=cmd, width=10,
                       style="Accent.TButton" if accent else "TButton").pack(side="right", padx=(8, 0))
        self.panel = PlyPanel(self, app, ply, draft=True)
        self.panel.pack(fill="both", expand=True)
        self.panel.on_shown()
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.bind("<Escape>", lambda e: self.cancel())
        w, h = 940, 640
        x = app.root.winfo_rootx() + max(0, (app.root.winfo_width() - w) // 2)
        y = app.root.winfo_rooty() + max(0, (app.root.winfo_height() - h) // 3)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(700, 450)
        self.grab_set()
        self.focus_set()

    def apply(self):
        if not self.panel.calculate():
            return False
        prj = self.app.project
        if not any(p is self.ply for p in prj.plies):
            prj.add_ply(self.ply)
            self.app.set_status(f"Ply '{self.ply.name}' added.")
        else:
            self.app.set_status(f"Ply '{self.ply.name}' updated.")
        self.panel._refresh_status()
        self.app.mark_dirty()
        self.app.refresh_tree()
        if self.app.current_node in ("materials", f"ply:{self.ply.id}"):
            self.app._show(self.app.current_node)     # the ply table shows the new ply
        return True

    def ok(self):
        if self.apply():
            self.destroy()

    def cancel(self):
        self.destroy()
