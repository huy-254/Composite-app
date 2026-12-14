"""Main window: menu, model tree (left), content area + explanation (right), status bar."""
import tkinter as tk
import traceback
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from .. import APP_VERSION, edition, model, solvers
from . import theme
from .explain import ExplanationPanel
from .panels import panel_for
from .start import CONFIG_DIR, StartWindow, add_recent
from .tree import ModelTree

# (editions that show the step, text); the steps are numbered for the edition at hand
QUICK_GUIDE_STEPS = [
    (("full", "wing", "laminate"), "File › {sample} (or start a new project)."),
    (("full", "laminate"), "Create Ply and Create Laminate: create plies and laminates, press Calculate, press ⓘ "
                           "next to a result to see how it is computed."),
    (("full",), "(Create Ply and Create Laminate are for learning composites; the wing uses the sample layup.)"),
    (("full", "wing"), "Airfoil: preview an airfoil, or type the parameters of a NACA 4-digit, diamond or hexagon one; Choose this airfoil."),
    (("full", "wing"), "Wing Geometry: change span, chords, spar positions and ribs; the planform and the airfoil redraw."),
    (("full", "wing"), "Structure Details › Section Analysis: ▶ Run gives the equivalent beam properties along the "
                       "span. Section Viewer shows the cross-section at any y."),
    (("full", "wing"), "Beam Model: Euler-Bernoulli, Timoshenko or both."),
    (("full", "wing"), "Solution: set the Loads, then ▶ Solve all. Frequencies and Mode Shapes (animated), Static "
                       "Analysis, Total / X / Y / Z Deformation, Safety Factor and Ply Detail."),
]


def quick_guide_blocks():
    ed = edition()
    blocks, n = [("h", f"Quick guide — {ed.name}")], 0
    for keys, text in QUICK_GUIDE_STEPS:
        if ed.key in keys:
            text = text.format(sample=ed.sample)
            if text.startswith("("):
                blocks.append(("p", text))
            else:
                n += 1
                blocks.append(("p", f"{n}. {text}"))
    blocks.append(("p", "Marks in the model tree: ✓ (green) = results up to date; ⚡ (yellow) = not calculated yet "
                        "or an input changed, calculate / solve again; ? (red) = an input is missing or wrong. "
                        "Save with Ctrl+S."))
    return blocks

FILETYPES = [("AeroComp project", "*" + model.FILE_EXTENSION), ("All files", "*.*")]


class MainWindow:
    def __init__(self, root):
        self.root = root
        theme.setup(root)
        root.title(edition().name)
        root.geometry("1280x800")
        root.minsize(1000, 640)
        root.configure(background=theme.BG)
        try:
            name = {"full": "app_icon.png"}.get(edition().key, f"app_icon_{edition().key}.png")
            self._icon = tk.PhotoImage(file=str(Path(__file__).with_name(name)))
            root.iconphoto(True, self._icon)
        except tk.TclError:
            pass
        root.report_callback_exception = self._report_error
        self.project = model.Project()
        self.panel = None
        self.current_node = None
        self.selected_mode = 0
        self.detail_target = None
        self.panels = {}           # (node, target) -> (panel, project revision when built)
        self._panel_key = None
        self.revision = 0          # increases with every change of the project

        self._build_menu()
        # dark bar with the program name and the project file
        bar = tk.Frame(root, background=theme.BRAND, height=38)
        bar.pack(side="top", fill="x")
        bar.pack_propagate(False)
        try:
            self._bar_icon = self._icon.subsample(max(1, self._icon.width() // 20))
            tk.Label(bar, image=self._bar_icon, background=theme.BRAND).pack(side="left", padx=(14, 8))
        except (AttributeError, tk.TclError):
            pass
        tk.Label(bar, text=edition().name, background=theme.BRAND, foreground="#FFFFFF",
                 font=(theme.FAMILY, 11, "bold")).pack(side="left")
        self.bar_project = tk.Label(bar, text="", background=theme.BRAND, foreground="#94A3B8",
                                    font=(theme.FAMILY, 10))
        self.bar_project.pack(side="left")
        outer = ttk.PanedWindow(root, orient="horizontal")
        outer.pack(fill="both", expand=True)
        self.tree = ModelTree(outer, self._on_select, self._on_context, width=270)
        outer.add(self.tree, weight=0)
        right = ttk.PanedWindow(outer, orient="vertical")
        outer.add(right, weight=1)
        self.content = ttk.Frame(right)
        right.add(self.content, weight=1)
        self.explanation = ExplanationPanel(right, theme.mono_font(root))
        if edition().explanation:
            right.add(self.explanation, weight=0)
        self.right_pane = right
        self.status = ttk.Label(root, text="Ready", style="Status.TLabel", anchor="w")
        self.status.pack(fill="x", side="bottom")
        ttk.Separator(root, orient="horizontal").pack(fill="x", side="bottom")

        root.protocol("WM_DELETE_WINDOW", self.exit)
        for seq, cmd in (("<Control-s>", self.save), ("<Control-o>", self.open), ("<Control-n>", self.new)):
            root.bind(seq, lambda e, c=cmd: c())
        self._set_project(self.project)

    # ---------- menu ----------
    def _build_menu(self):
        bar = tk.Menu(self.root)
        f = tk.Menu(bar, tearoff=0)
        f.add_command(label="New UAV wing" if edition().key == "wing" else "New project", accelerator="Ctrl+N",
                      command=self.new)
        if edition().key == "wing":
            f.add_command(label="New missile fin", command=lambda: self.new("fin"))
        f.add_command(label="Open project…", accelerator="Ctrl+O", command=self.open)
        f.add_command(label=edition().sample, command=self.open_sample)
        f.add_separator()
        f.add_command(label="Save", accelerator="Ctrl+S", command=self.save)
        f.add_command(label="Save as…", command=self.save_as)
        f.add_separator()
        f.add_command(label="Exit", command=self.exit)
        bar.add_cascade(label="File", menu=f)
        h = tk.Menu(bar, tearoff=0)
        h.add_command(label="Quick guide", command=self.quick_guide)
        h.add_command(label="About", command=lambda: messagebox.showinfo(
            "About", f"{edition().name}\nVersion {APP_VERSION}\n\n" + {
                "full": "Teaching software for composite wing structures:\nply → laminate → wing section → "
                        "equivalent beam → vibration and static response.",
                "laminate": "Teaching software for composites:\nply properties (micromechanics, woven fabrics, "
                            "library) and laminates (A, B, D matrices).",
                "wing": "Teaching software for composite wing structures:\nwing section → equivalent beam → "
                        "vibration and static response."}[edition().key],
            parent=self.root))
        bar.add_cascade(label="Help", menu=h)
        self.root.configure(menu=bar)

    # ---------- help and errors ----------
    def quick_guide(self):
        if not edition().explanation:          # no explanation pane: the guide opens in a window of its own
            win = tk.Toplevel(self.root)
            win.title("Quick guide")
            win.geometry("720x460")
            win.transient(self.root)
            pane = ExplanationPanel(win, theme.mono_font(self.root))
            pane.pack(fill="both", expand=True)
            pane.show(quick_guide_blocks())
            return
        self.explanation.show(quick_guide_blocks())
        if self.explanation.collapsed:
            self.explanation.toggle()

    def _report_error(self, exc, value, tb):
        """Any unexpected error: tell the user and keep a log instead of closing the program."""
        text = "".join(traceback.format_exception(exc, value, tb))
        log = CONFIG_DIR / "error.log"
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:
                f.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}")
        except OSError:
            pass
        messagebox.showerror("Unexpected error",
                             f"{value}\n\nThe program keeps running. Details were saved to:\n{log}",
                             parent=self.root)
        self.set_status(f"Unexpected error: {value}")

    # ---------- start ----------
    def show_start(self):
        self.root.update_idletasks()
        win = StartWindow(self.root)
        self.root.wait_window(win)
        kind = win.choice[0]
        layout = win.choice[1] if kind in ("sample", "new") and len(win.choice) > 1 else None
        if kind == "sample":
            self.open_sample(layout)
        elif kind == "new" and layout:
            self.new(layout)
        elif kind == "open":
            self.open()
        elif kind == "recent":
            self._load(win.choice[1])

    # ---------- project handling ----------
    def _set_project(self, project, select=None):
        select = select or edition().first
        self.project = project
        self.current_node = None
        self.revision += 1
        self.clear_panels()
        self.tree.build(project)
        self._update_title()
        self.select(select)

    def _update_title(self):
        star = "*" if self.project.dirty else ""
        self.root.title(f"{star}{self.project.name} — {edition().name}")
        if hasattr(self, "bar_project"):
            self.bar_project.configure(text=f"   ·   {self.project.name}{' (modified)' if star else ''}")

    def mark_dirty(self):
        self.revision += 1             # pages built before this change are rebuilt when shown again
        self.project.dirty = True
        self._update_title()

    def _confirm_discard(self):
        if not self.project.dirty:
            return True
        answer = messagebox.askyesnocancel("Unsaved changes", f"Save changes to '{self.project.name}'?",
                                           parent=self.root)
        if answer is None:
            return False
        if answer:
            return self.save()
        return True

    def new(self, layout=None):
        if self._confirm_discard():
            self._set_project(model.new_project(layout))
            self.set_status("New missile fin." if layout == "fin" else "New project.")

    def open_sample(self, layout=None):
        if not self._confirm_discard():
            return
        if layout == "fin":
            self._set_project(model.sample_project("fin"))
            self.set_status("Sample missile fin loaded (foam core, woven carbon skin).")
            return
        try:
            prj = model.sample_project()
        except (model.InputError, solvers.SolverError) as e:
            messagebox.showerror("Sample wing", f"Cannot build the sample wing:\n{e}", parent=self.root)
            return
        self._set_project(prj)
        self.set_status("Sample wing loaded (materials of the sample wing: AS4/3501-6, woven AS4, PVC foam).")

    def open(self):
        if not self._confirm_discard():
            return
        path = filedialog.askopenfilename(parent=self.root, filetypes=FILETYPES, title="Open project")
        if path:
            self._load(path)

    def _load(self, path):
        try:
            prj = model.Project.load(path)
        except (OSError, ValueError, KeyError) as e:
            messagebox.showerror("Open project", f"Cannot open {Path(path).name}:\n{e}", parent=self.root)
            return
        add_recent(path)
        self._set_project(prj)
        self.set_status(f"Opened {path}")

    def save(self):
        if self.project.path is None:
            return self.save_as()
        return self._save_to(self.project.path)

    def save_as(self):
        path = filedialog.asksaveasfilename(parent=self.root, filetypes=FILETYPES,
                                            defaultextension=model.FILE_EXTENSION,
                                            initialfile=self.project.name + model.FILE_EXTENSION)
        if not path:
            return False
        return self._save_to(path)

    def _save_to(self, path):
        try:
            self.project.save(path)
        except OSError as e:
            messagebox.showerror("Save project", f"Cannot save:\n{e}", parent=self.root)
            return False
        add_recent(path)
        self._update_title()
        self.set_status(f"Saved {path}")
        return True

    def exit(self):
        if self._confirm_discard():
            self.root.destroy()

    # ---------- tree and panels ----------
    def select(self, node):
        if self.tree.exists(node):
            self.tree.select(node, notify=False)
        self._show(node)

    def _on_select(self, node):
        if node != self.current_node:
            self._show(node)

    # ---------- panels: built once, kept, shown again while the project has not changed ----------
    CACHE_SIZE = 30

    def _cache_key(self, node):
        # panels that open on a target chosen elsewhere are kept per target
        if node == "modes":
            return node, self.selected_mode
        if node == "plydetail":
            return node, self.detail_target
        return node, None

    def _show(self, node):
        old = self.panel
        self.current_node = node
        key = self._cache_key(node)
        entry = self.panels.get(key)
        if entry is not None and (entry[1] != self.revision or not entry[0].winfo_exists()):
            if entry[0].winfo_exists() and entry[0] is not old:
                entry[0].destroy()
            del self.panels[key]
            entry = None
        if entry is not None and entry[0] is old:
            # the same page again (e.g. after Solve): rebuild it
            del self.panels[key]
            entry = None
        if old is not None:
            old.on_hidden()
            if self._panel_key is not None and self._panel_key in self.panels:
                # the page we leave shows the current state (its own edits included)
                self.panels[self._panel_key] = (old, self.revision)
        if entry is None:
            self.root.config(cursor="watch")
            try:
                new = panel_for(node, self.content, self)
            finally:
                self.root.config(cursor="")
            self.panels[key] = (new, self.revision)
            if old is not None and old.winfo_exists():
                # lay the new page out over the old one, then swap: no empty or half-drawn frame
                new.place(in_=old, x=0, y=0, relwidth=1, relheight=1)
                self.root.update_idletasks()
                new.place_forget()
        else:
            new = entry[0]
        self.panels[key] = self.panels.pop(key)            # most recently used last
        if old is not None and old.winfo_exists():
            if any(p is old for p, _ in self.panels.values()):
                old.pack_forget()
            else:
                old.destroy()
        self.panel = new
        self._panel_key = key
        new.pack(fill="both", expand=True)
        shown = str(self.explanation) in self.right_pane.panes()
        if (edition().explanation and getattr(new, "SHOW_EXPLANATION", True)) != shown:      # some pages have no explanation
            if shown:
                self.right_pane.forget(self.explanation)
            else:
                self.right_pane.add(self.explanation, weight=0)
        new.on_shown()
        if getattr(new, "_deferred", None):
            self.root.after(15, new.run_deferred)
        while len(self.panels) > self.CACHE_SIZE:          # forget the least recently used pages
            k = next(iter(self.panels))
            p, _ = self.panels.pop(k)
            if p is not new and p.winfo_exists():
                p.destroy()

    def clear_panels(self):
        for p, _ in self.panels.values():
            if p is not self.panel and p.winfo_exists():
                p.destroy()
        self.panels = {}
        self._panel_key = None

    def refresh_tree(self):
        self.revision += 1
        self.tree.build(self.project)

    def refresh_tree_item(self, node):
        """Update the name and the status marks after a ply / laminate changed (no rebuild)."""
        if not self.tree.exists(node):
            return
        obj = self.project.ply(node[4:]) if node.startswith("ply:") else self.project.laminate(node[4:])
        if obj is None:
            return
        self.tree.nodes[node]["label"] = obj.name
        self.tree.refresh_marks(self.project)

    def refresh_marks(self):
        self.tree.refresh_marks(self.project)

    def rename_tree_item(self, node, _name):
        self.refresh_tree_item(node)

    def set_status(self, text):
        self.status.configure(text=text)

    def new_ply(self, kind):
        """Open the window that creates a ply of this kind (the main window stays as it is)."""
        from .panels.materials import PlyDialog
        PlyDialog(self, kind)

    def new_laminate(self):
        lam = self.project.add_laminate(model.Laminate("Laminate"))
        self.mark_dirty()
        self.refresh_tree()
        self.select(f"lam:{lam.id}")

    def _on_context(self, node, x, y):
        menu = tk.Menu(self.root, tearoff=0)
        if node == "materials":
            sub = tk.Menu(menu, tearoff=0)
            from .panels.materials import NEW_PLY_BUTTONS
            for kind, label in NEW_PLY_BUTTONS:
                sub.add_command(label=label, command=lambda k=kind: self.new_ply(k))
            menu.add_cascade(label="New ply", menu=sub)
        elif node == "laminates":
            menu.add_command(label="New laminate", command=self.new_laminate)
        elif node.startswith("ply:") or node.startswith("lam:"):
            menu.add_command(label="Rename…", command=lambda: self._rename(node))
            if node.startswith("ply:"):
                menu.add_command(label="Duplicate", command=lambda: self._duplicate_ply(node[4:]))
            menu.add_separator()
            menu.add_command(label="Delete", command=lambda: self._delete(node))
        else:
            return
        menu.tk_popup(x, y)

    def _rename(self, node):
        obj = self.project.ply(node[4:]) if node.startswith("ply:") else self.project.laminate(node[4:])
        name = simpledialog.askstring("Rename", "New name:", initialvalue=obj.name, parent=self.root)
        if name and name.strip():
            obj.name = name.strip()
            self.mark_dirty()
            self.refresh_tree()
            self._show(node)

    def _duplicate_ply(self, ply_id):
        src = self.project.ply(ply_id)
        copy = model.Ply.from_dict(src.to_dict())
        copy.id = model._new_id("ply")
        copy.name = src.name + " copy"
        self.project.add_ply(copy)
        self.mark_dirty()
        self.refresh_tree()
        self.select(f"ply:{copy.id}")

    def _delete(self, node):
        if node.startswith("ply:"):
            ply = self.project.ply(node[4:])
            woven, lams = self.project.users_of_ply(ply.id)
            users = [p.name for p in woven] + [l.name for l in lams]
            msg = f"Delete ply '{ply.name}'?"
            if users:
                msg += "\n\nIt is used by: " + ", ".join(users) + "\nThose will need to be updated."
            if messagebox.askyesno("Delete ply", msg, parent=self.root):
                self.project.delete_ply(ply.id)
                self.refresh_tree()
                self.select("materials")
        else:
            lam = self.project.laminate(node[4:])
            if messagebox.askyesno("Delete laminate", f"Delete laminate '{lam.name}'?", parent=self.root):
                self.project.delete_laminate(lam.id)
                self.refresh_tree()
                self.select("laminates")
        self._update_title()


def run():
    root = tk.Tk()
    app = MainWindow(root)
    root.after(100, app.show_start)
    root.mainloop()
