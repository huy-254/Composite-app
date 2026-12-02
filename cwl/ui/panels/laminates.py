"""Step 2 - Laminates: the laminate list and the layup editor with A, B, D."""
import tkinter as tk
from tkinter import ttk

from ... import model, solvers
from .. import theme
from ..widgets import Banner, FormGrid, MatrixView, fmt
from .base import Panel


class LaminatesPanel(Panel):
    def __init__(self, parent, app):
        super().__init__(parent, app, "Create Laminate")
        ttk.Button(self.body, text="New laminate", command=app.new_laminate).pack(anchor="w", pady=(0, 10))
        cols = [("name", "Name", 220), ("n", "Plies", 60), ("t", "Thickness (mm)", 110), ("layup", "Layup", 320),
                ("status", "Status", 110)]
        frame = ttk.Frame(self.body)
        frame.pack(fill="both", expand=True)
        self.table = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings", style="Table.Treeview")
        for key, text, width in cols:
            self.table.heading(key, text=text)
            self.table.column(key, width=width, anchor="e" if key in ("n", "t") else "w")
        self.table.pack(fill="both", expand=True)
        self.table.bind("<Double-1>", self._open)
        ttk.Label(self.body, text="Double-click a laminate to edit it.", style="Muted.TLabel").pack(
            anchor="w", pady=(8, 0))
        for lam in self.project.laminates:
            angles = "/".join(x.get("angle", "?") for x in lam.layers)
            t = (lam.results or {}).get("thickness")
            self.table.insert("", "end", iid=lam.id, values=(lam.name, len(lam.layers), fmt(t, 4),
                                                             f"[{angles}]", lam.status()))

    def _open(self, _event):
        sel = self.table.selection()
        if sel:
            self.app.select(f"lam:{sel[0]}")

    def default_explanation(self):
        return [("h", "Laminates"),
                ("p", "A laminate is a stack of plies, each at its own angle. Classical laminate theory (CLT) "
                      "gives its stiffness as three 3×3 matrices:"),
                ("f", "[N]   [A  B] [ε⁰]        A — in-plane stiffness (N/m)"),
                ("f", "[M] = [B  D] [κ ]        B — coupling (N),  D — bending stiffness (N·m)")]


class LaminatePanel(Panel):
    def __init__(self, parent, app, lam):
        super().__init__(parent, app, f"Create Laminate › {lam.name}", scroll=True)
        self.lam = lam
        self.add_action("Calculate", self.calculate, accent=True)
        self.banner = Banner(self.body)
        self.banner.place_grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        left = ttk.Frame(self.body)
        left.grid(row=1, column=0, sticky="nw", padx=(0, 24))
        right = ttk.Frame(self.body)
        right.grid(row=1, column=1, sticky="nsew")
        self.body.columnconfigure(1, weight=1)
        self.body.rowconfigure(1, weight=1)

        top = FormGrid(left, entry_width=26)
        top.pack(fill="x", pady=(0, 8))
        self.name_var = tk.StringVar(value=lam.name)
        top.add("name", "Name", "", self.name_var)
        self.name_var.trace_add("write", lambda *_: self._set_name())

        box = ttk.LabelFrame(left, text="LAYUP  (row 1 = bottom ply)", padding=10)
        box.pack(fill="x")
        self.rows_frame = ttk.Frame(box)
        self.rows_frame.pack(fill="x")
        ttk.Button(box, text="+ Add ply", command=self._add_row).pack(anchor="w", pady=(8, 0))

        bottom = FormGrid(left, entry_width=10)
        bottom.pack(fill="x", pady=(10, 0))
        self.h0_var = tk.StringVar(value=lam.h0)
        bottom.add("h0", "Reference plane offset h0", "mm", self.h0_var)
        self.h0_var.trace_add("write", lambda *_: self._set_h0())
        self.total_var = tk.StringVar()
        ttk.Label(left, textvariable=self.total_var, style="Value.TLabel").pack(anchor="w", pady=(8, 0))

        stack_box = ttk.LabelFrame(right, text="STACK (to scale, thin plies enlarged)", padding=8)
        stack_box.pack(fill="x")
        self.canvas = tk.Canvas(stack_box, height=140, background=theme.PANEL_BG, highlightthickness=0)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda e: self._draw_stack())
        mats = ttk.Frame(right)
        mats.pack(fill="x", pady=(10, 0))
        self.mA = MatrixView(mats, "A — in-plane stiffness (N/m)", lambda: self.explain(self.explain_matrix("A")))
        self.mB = MatrixView(mats, "B — coupling stiffness (N)", lambda: self.explain(self.explain_matrix("B")))
        self.mD = MatrixView(mats, "D — bending stiffness (N·m)", lambda: self.explain(self.explain_matrix("D")))
        self.mA.pack(fill="x")
        self.mB.pack(fill="x", pady=6)
        self.mD.pack(fill="x")
        self._build_rows()
        self._show_results()

    # ---------- editing ----------
    def _plies(self):
        return self.project.plies

    def _build_rows(self):
        for w in self.rows_frame.winfo_children():
            w.destroy()
        hdr = ["#", "Ply", "Angle (°)", ""]
        for c, text in enumerate(hdr):
            ttk.Label(self.rows_frame, text=text, style="Section.TLabel").grid(row=0, column=c, sticky="w", padx=3)
        names = [p.name for p in self._plies()]
        self._row_vars = []  # keep references: tkinter variables vanish when garbage collected
        for i, layer in enumerate(self.lam.layers):
            r = i + 1
            ttk.Label(self.rows_frame, text=str(r)).grid(row=r, column=0, sticky="w", padx=3)
            ply = self.project.ply(layer.get("ply"))
            var = tk.StringVar(value=ply.name if ply else "")
            combo = ttk.Combobox(self.rows_frame, textvariable=var, values=names, state="readonly", width=22)
            combo.grid(row=r, column=1, padx=3, pady=2)
            combo.bind("<<ComboboxSelected>>", lambda e, i=i, c=combo: self._set_ply(i, c.current()))
            avar = tk.StringVar(value=layer.get("angle", "0"))
            self._row_vars += [var, avar]
            ttk.Entry(self.rows_frame, textvariable=avar, width=8, justify="right").grid(row=r, column=2, padx=3)
            avar.trace_add("write", lambda *_, i=i, v=avar: self._set_angle(i, v.get()))
            btns = ttk.Frame(self.rows_frame)
            btns.grid(row=r, column=3, padx=3)
            for text, cmd in (("▲", lambda i=i: self._move(i, -1)), ("▼", lambda i=i: self._move(i, 1)),
                              ("✕", lambda i=i: self._delete(i))):
                ttk.Button(btns, text=text, style="Info.TButton", command=cmd).pack(side="left", padx=1)
        if not self.lam.layers:
            ttk.Label(self.rows_frame, text="No plies yet — press “+ Add ply”.", style="Muted.TLabel").grid(
                row=1, column=0, columnspan=4, sticky="w", pady=4)
        self._update_info()

    def _edited(self, rebuild=True):
        if rebuild:
            self._build_rows()
            return
        self.app.mark_dirty()
        self._update_info()

    def _update_info(self):
        thick = [p.thickness_mm() for p in (self.project.ply(x.get("ply")) for x in self.lam.layers) if p]
        total = sum(t for t in thick if t)
        self.total_var.set(f"Total thickness: {fmt(total, 5)} mm  ·  {len(self.lam.layers)} plies")
        self._draw_stack()
        self._refresh_status()

    def _add_row(self):
        plies = self._plies()
        last = self.lam.layers[-1]["ply"] if self.lam.layers else (plies[0].id if plies else "")
        self.lam.layers.append({"ply": last, "angle": "0"})
        self._edited()

    def _set_ply(self, i, index):
        if index >= 0:
            self.lam.layers[i]["ply"] = self._plies()[index].id
            self._edited(rebuild=False)

    def _set_angle(self, i, text):
        if i < len(self.lam.layers):
            self.lam.layers[i]["angle"] = text
            self._edited(rebuild=False)

    def _move(self, i, step):
        j = i + step
        if 0 <= j < len(self.lam.layers):
            self.lam.layers[i], self.lam.layers[j] = self.lam.layers[j], self.lam.layers[i]
            self._edited()

    def _delete(self, i):
        del self.lam.layers[i]
        self._edited()

    def _set_name(self):
        name = self.name_var.get().strip()
        if name:
            self.lam.name = name
            self.title_label.configure(text=f"Create Laminate › {name}")
            self.app.rename_tree_item(f"lam:{self.lam.id}", name)
            self.app.mark_dirty()

    def _set_h0(self):
        self.lam.h0 = self.h0_var.get()
        self._edited(rebuild=False)

    def _refresh_status(self):
        status = self.lam.status()
        if status == "not calculated":
            self.banner.show("Not calculated yet — press Calculate.")
        elif status == "inputs changed":
            self.banner.show("Layup changed since the last calculation — press Calculate to update A, B, D.")
        else:
            self.banner.hide()
        self.mark_up_to_date(status == "ok")
        self.app.refresh_tree_item(f"lam:{self.lam.id}")

    # ---------- drawing ----------
    def _draw_stack(self):
        c = self.canvas
        c.delete("all")
        w = max(c.winfo_width(), 300)
        h = int(c["height"])
        layers = [(self.project.ply(x.get("ply")), x.get("angle", "")) for x in self.lam.layers]
        layers = [(p, a) for p, a in layers if p is not None]
        if not layers:
            c.create_text(w / 2, h / 2, text="No plies", fill=theme.MUTED)
            return
        thick = [p.thickness_mm() or 0.0 for p, _ in layers]
        total = sum(thick) or 1.0
        min_h = 12
        heights = [max(min_h, (h - 20) * t / total) for t in thick]
        scale = (h - 20) / sum(heights)
        heights = [x * scale for x in heights]
        colors = {}
        y = h - 10
        x0, x1 = 34, w - 230
        for (p, angle), hh in zip(layers, heights):
            color = colors.setdefault(p.id, theme.PLY_COLORS[len(colors) % len(theme.PLY_COLORS)])
            c.create_rectangle(x0, y - hh, x1, y, fill=color, outline="#6B7280")
            if hh >= 11:
                c.create_text(x1 + 10, y - hh / 2, anchor="w", text=f"{p.name}  {angle}°", fill=theme.TEXT,
                              font=(theme.FAMILY, 9))
            y -= hh
        c.create_text(x0 - 4, 10, anchor="ne", text="top", fill=theme.MUTED, font=(theme.FAMILY, 8))
        c.create_text(x0 - 4, h - 10, anchor="se", text="1", fill=theme.MUTED, font=(theme.FAMILY, 8))

    # ---------- results ----------
    def _show_results(self):
        r = self.lam.results
        for view, key in ((self.mA, "A"), (self.mB, "B"), (self.mD, "D")):
            view.set(r[key] if r else None)
        self._refresh_status()

    def calculate(self):
        try:
            self.project.calculate_laminate(self.lam)
        except (model.InputError, solvers.SolverError) as e:
            self.banner.show(str(e), "error")
            self.app.set_status(f"Laminate '{self.lam.name}': {e}")
            return
        self._show_results()
        self.app.mark_dirty()
        self.app.set_status(f"Laminate '{self.lam.name}' calculated.")
        self.explain(self.explain_matrix("D"))

    # ---------- explanations ----------
    def default_explanation(self):
        if self.lam.results:
            return self.explain_matrix("A")
        return LaminatesPanel.default_explanation(self)

    def _z_table(self):
        r = self.lam.results
        rows = []
        for i, (layer, (zb, zt)) in enumerate(zip(self.lam.layers, r["z"]), start=1):
            ply = self.project.ply(layer.get("ply"))
            rows.append([str(i), ply.name if ply else "?", layer.get("angle", ""), fmt(zt - zb, 4),
                         fmt(zb, 4), fmt(zt, 4)])
        return ("table", ["ply", "name", "angle", "t (mm)", "z bottom", "z top"], rows)

    def explain_matrix(self, which):
        """What the matrix means for the laminate (physical meaning of every term), then how it is computed."""
        r = self.lam.results
        law = [("p", "The laminate is treated as one plate. Per metre of width, the in-plane forces N (N/m) and "
                     "the bending moments M (N·m/m) are linked to the mid-plane strains ε⁰ and curvatures κ by:"),
               ("f", "⎡N⎤   ⎡A  B⎤ ⎡ε⁰⎤        N = (Nx, Ny, Nxy),   ε⁰ = (εx, εy, γxy)\n"
                     "⎣M⎦ = ⎣B  D⎦ ⎣κ ⎦        M = (Mx, My, Mxy),   κ  = (κx, κy, κxy)")]
        layout = ("f", "position in the matrix:   [ 11  12  16 ]\n"
                       "                          [ 12  22  26 ]      1 = x (0° direction), 2 = y, 6 = shear / twist\n"
                       "                          [ 16  26  66 ]")
        if which == "A":
            body = [("h", "A — in-plane (membrane) stiffness, N/m"),
                    ("p", "A says how hard it is to stretch or shear the laminate in its own plane: N = A·ε⁰. "
                          "It is the plate version of the axial stiffness EA of a bar, per metre of width "
                          "(for one homogeneous material A = Q·h)."), layout,
                    ("p", "A11, A22: stretching stiffness along x and along y.  A12: Poisson coupling (pulling "
                          "along x also changes the force along y).  A66: in-plane shear stiffness.  A16, A26: "
                          "stretching–shearing coupling — pulling along x makes the laminate shear. They are zero "
                          "for a balanced layup (every +θ ply has a −θ ply)."),
                    ("p", "A depends only on the plies and their angles, not on their order through the thickness.")]
            if r:
                A = r["A"]
                bal = abs(A[0][2]) + abs(A[1][2]) <= 1e-6 * A[0][0]
                body.append(("p", f"This laminate: A11 = {fmt(A[0][0])}, A22 = {fmt(A[1][1])}, A66 = {fmt(A[2][2])} N/m; "
                                  + ("A16 = A26 = 0 (balanced layup)." if bal else
                                     f"A16 = {fmt(A[0][2])}, A26 = {fmt(A[1][2])} N/m (not balanced).")))
            how = ("f", "A = Σ Qbar_k · (z_k − z_k−1)")
        elif which == "B":
            body = [("h", "B — coupling stiffness, N"),
                    ("p", "B couples stretching and bending: with B ≠ 0 an in-plane force also bends or twists "
                          "the laminate (N = A·ε⁰ + B·κ), and a bending moment also stretches it "
                          "(M = B·ε⁰ + D·κ). A homogeneous plate has no such coupling."), layout,
                    ("p", "B11, B22, B12: stretching ↔ bending.  B66: shearing ↔ twisting.  B16, B26: stretching ↔ "
                          "twisting and shearing ↔ bending."),
                    ("p", "B = 0 when the layup is symmetric about the mid-plane (same ply, same angle at +z and −z). "
                          "Unsymmetric laminates warp when they cool down after curing, so structures normally use "
                          "symmetric layups.")]
            if r:
                zero = max(abs(v) for row in r["B"] for v in row) <= 1e-9 * max(abs(v) for row in r["A"] for v in row)
                body.append(("p", "This laminate: B = 0, stretching and bending are uncoupled." if zero else
                             f"This laminate: B ≠ 0 (B11 = {fmt(r['B'][0][0])} N): the layup is not symmetric "
                             "about the reference plane."))
            how = ("f", "B = ½ · Σ Qbar_k · (z_k² − z_k−1²)")
        else:
            body = [("h", "D — bending stiffness, N·m"),
                    ("p", "D says how hard it is to bend or twist the laminate: M = D·κ. It is the plate version of "
                          "the bending stiffness EI of a beam, per metre of width (for one homogeneous material "
                          "D = Q·h³/12)."), layout,
                    ("p", "D11: bending in the x direction (curvature κx).  D22: bending in the y direction.  "
                          "D12: Poisson coupling of the two curvatures (anticlastic, saddle shape).  D66: twisting "
                          "stiffness.  D16, D26: bending–twisting coupling — bending along x also twists the "
                          "laminate. They are not zero even for balanced layups, unless every ±θ pair is at the "
                          "same distance from the mid-plane."),
                    ("p", "Plies far from the mid-plane count most (z³): putting the 0° plies outside raises D11, "
                          "the same reason why a sandwich with a light core is so stiff in bending.")]
            if r:
                D = r["D"]
                body.append(("p", f"This laminate: D11 = {fmt(D[0][0])}, D22 = {fmt(D[1][1])}, D66 = {fmt(D[2][2])} "
                                  f"N·m; D16 = {fmt(D[0][2])}, D26 = {fmt(D[1][2])} N·m."))
            how = ("f", "D = ⅓ · Σ Qbar_k · (z_k³ − z_k−1³)")
        tail = [("h", "How it is computed"), how,
                ("p", "Each ply's stiffness Q is rotated to the laminate axes (Qbar = T⁻¹·Q·T) and summed through the "
                      "thickness; z_k is the top of ply k measured from the reference plane.")]
        if not r:
            return body + law + tail + [("p", "Press Calculate to see the values of this laminate.")]
        return body + law + tail + [self._z_table()]
