"""Project data: plies and laminates, plus .cwl (JSON) save/load.

Units: moduli GPa, strengths MPa, density kg/m3, thickness mm, angles deg.
User inputs are kept as the text typed (so expressions like '2*pi/180' survive
a save/load); computed properties are kept as numbers.
"""
import json
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import beam, mech, solvers, strength, wing
from .expr import eval_expr, EXPR_ERRORS

FILE_VERSION = 1
FILE_EXTENSION = ".cwl"

PROP_KEYS = ["E1c", "E2c", "G12c", "nju12_c", "sLc_tens", "sLc_compr", "sTc_tens", "sTc_compr", "sLTc", "rho_c"]
PROP_LABELS = {
    "E1c": ("E1", "GPa", "Longitudinal modulus"),
    "E2c": ("E2", "GPa", "Transverse modulus"),
    "G12c": ("G12", "GPa", "In-plane shear modulus"),
    "nju12_c": ("ν12", "", "Major Poisson's ratio"),
    "sLc_tens": ("XT", "MPa", "Longitudinal tensile strength"),
    "sLc_compr": ("XC", "MPa", "Longitudinal compressive strength"),
    "sTc_tens": ("YT", "MPa", "Transverse tensile strength"),
    "sTc_compr": ("YC", "MPa", "Transverse compressive strength"),
    "sLTc": ("S", "MPa", "In-plane shear strength"),
    "rho_c": ("ρ", "kg/m³", "Density"),
}

KIND_LABELS = {
    "fiber_matrix": "Fiber & matrix",
    "woven": "Woven",
    "manual": "Manual",
    "core": "Core (isotropic)",
    "library": "Library",
}

# Inputs of each ply kind: key -> (label, unit)
FIBER_MATRIX_INPUTS = {
    "fiber": [("E1f", "E1f", "GPa"), ("E2f", "E2f", "GPa"), ("G12f", "G12f", "GPa"), ("nju12_f", "ν12f", ""),
              ("sLf_tens", "σf tension", "MPa"), ("rho_f", "ρf", "kg/m³"),
              ("vf", "Volume fraction vf", "0–1"), ("phi", "Misalignment φ", "rad")],
    "matrix": [("Em", "Em", "GPa"), ("G12m", "Gm", "GPa"), ("nju12_m", "νm", ""),
               ("sLm_tens", "σm tension", "MPa"), ("sLm_compr", "σm compression", "MPa"),
               ("sLTm", "τm shear", "MPa"), ("rho_m", "ρm", "kg/m³")],
}
CORE_INPUTS = [("E", "Young's modulus E", "GPa"), ("G", "Shear modulus G", "GPa"), ("nu", "Poisson's ratio ν", ""),
               ("s_tens", "Tensile strength", "MPa"), ("s_compr", "Compressive strength", "MPa"),
               ("s_shear", "Shear strength", "MPa"), ("rho", "Density ρ", "kg/m³")]
WOVEN_INPUTS = [("areal_weight", "Fiber areal weight per UD layer", "g/m²"),
                ("rho_f", "Fiber density ρf", "kg/m³"), ("vf", "Fiber volume fraction vf", "0–1")]


class InputError(ValueError):
    """Bad user input; the message names the field."""


def _num(text, label, positive=False, nonneg=False, unit_interval=False):
    try:
        v = eval_expr(text)
    except EXPR_ERRORS:
        raise InputError(f"{label}: enter a number") from None
    if positive and v <= 0:
        raise InputError(f"{label}: must be greater than 0")
    if nonneg and v < 0:
        raise InputError(f"{label}: must not be negative")
    if unit_interval and not 0 < v < 1:
        raise InputError(f"{label}: must be between 0 and 1")
    return v


def _new_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


@dataclass
class Ply:
    name: str
    kind: str
    inputs: dict = field(default_factory=dict)   # texts as typed
    thickness: str = ""                          # mm, text (not used for woven: computed)
    props: dict = None                           # computed properties, or None
    id: str = field(default_factory=lambda: _new_id("ply"))

    def thickness_mm(self):
        if self.kind == "woven":
            return (self.props or {}).get("_thickness")
        try:
            t = eval_expr(self.thickness)
        except EXPR_ERRORS:
            return None
        return t if t > 0 else None

    def signature(self):
        """Text that changes whenever an input changes (to detect outdated results)."""
        return json.dumps({"kind": self.kind, "inputs": self.inputs, "t": self.thickness}, sort_keys=True)

    def is_outdated(self):
        return self.props is not None and self.props.get("_sig") != self.signature()

    def status(self):
        if self.props is None:
            return "not calculated"
        if self.is_outdated():
            return "inputs changed"
        return "ok"

    def to_dict(self):
        return {"id": self.id, "name": self.name, "kind": self.kind, "inputs": self.inputs,
                "thickness": self.thickness, "props": self.props}

    @classmethod
    def from_dict(cls, d):
        return cls(name=d["name"], kind=d["kind"], inputs=dict(d.get("inputs", {})),
                   thickness=d.get("thickness", ""), props=d.get("props"), id=d["id"])


@dataclass
class Laminate:
    name: str
    layers: list = field(default_factory=list)   # [{"ply": ply id, "angle": text}], layer 1 = bottom
    h0: str = "0"
    results: dict = None                         # {"A","B","D","thickness","z"} or None
    id: str = field(default_factory=lambda: _new_id("lam"))

    def signature(self):
        return json.dumps({"layers": self.layers, "h0": self.h0}, sort_keys=True)

    def status(self):
        if self.results is None:
            return "not calculated"
        if self.results.get("_sig") != self.signature():
            return "inputs changed"
        return "ok"

    def to_dict(self):
        return {"id": self.id, "name": self.name, "layers": self.layers, "h0": self.h0, "results": self.results}

    @classmethod
    def from_dict(cls, d):
        return cls(name=d["name"], layers=[dict(x) for x in d.get("layers", [])], h0=d.get("h0", "0"),
                   results=d.get("results"), id=d["id"])


class Project:
    def __init__(self, name="Untitled"):
        self.name = name
        self.path = None
        self.plies = []
        self.laminates = []
        self.geometry = wing.default_geometry()   # texts of the Wing Geometry / Ribs forms
        self.section = None                       # {"rows": [...], "_sig": ...} (not saved, recomputed)
        self.beam = beam.default_beam_settings()  # texts of the Beam Model form
        self.loads = beam.default_loads()         # texts of the Loads form
        self.modal = None                         # {"eb"/"timo": modes, "_sig"} (not saved)
        self.static = None                        # {"eb"/"timo": nodes, "_sig"} (not saved)
        self.dirty = False

    # ---------- lookup ----------
    def ply(self, ply_id):
        return next((p for p in self.plies if p.id == ply_id), None)

    def laminate(self, lam_id):
        return next((l for l in self.laminates if l.id == lam_id), None)

    def unique_name(self, base, existing):
        names = {x.name for x in existing}
        if base not in names:
            return base
        i = 2
        while f"{base} {i}" in names:
            i += 1
        return f"{base} {i}"

    # ---------- edit ----------
    def add_ply(self, ply):
        ply.name = self.unique_name(ply.name, self.plies)
        self.plies.append(ply)
        self.dirty = True
        return ply

    def add_laminate(self, lam):
        lam.name = self.unique_name(lam.name, self.laminates)
        self.laminates.append(lam)
        self.dirty = True
        return lam

    def users_of_ply(self, ply_id):
        """Woven plies and laminates that use this ply."""
        woven = [p for p in self.plies if p.kind == "woven" and p.inputs.get("base") == ply_id]
        lams = [l for l in self.laminates if any(x.get("ply") == ply_id for x in l.layers)]
        return woven, lams

    def delete_ply(self, ply_id):
        woven, lams = self.users_of_ply(ply_id)
        for p in woven:
            p.inputs["base"] = ""
            p.props = None
        for l in lams:
            l.layers = [x for x in l.layers if x.get("ply") != ply_id]
            l.results = None
        self.plies = [p for p in self.plies if p.id != ply_id]
        self.dirty = True

    def delete_laminate(self, lam_id):
        self.laminates = [l for l in self.laminates if l.id != lam_id]
        self.dirty = True

    def ply_changed(self, ply_id):
        """A ply's properties changed: clear results that depend on it (recursively for woven)."""
        woven, lams = self.users_of_ply(ply_id)
        for l in lams:
            l.results = None
        for p in woven:
            p.props = None
            self.ply_changed(p.id)
        self.dirty = True

    # ---------- calculations ----------
    def calculate_ply(self, ply):
        """Compute ply.props from its inputs. Raises InputError / SolverError."""
        if ply.kind != "woven":
            _num(ply.thickness, "Ply thickness t", positive=True)   # check only
        inp = ply.inputs
        if ply.kind == "fiber_matrix":
            vals = {}
            for group in FIBER_MATRIX_INPUTS.values():
                for key, label, _ in group:
                    vals[key] = _num(inp.get(key, ""), label, unit_interval=(key == "vf"),
                                     nonneg=(key == "phi"), positive=key not in ("vf", "phi"))
            props = solvers.ply_properties(vals)
        elif ply.kind == "woven":
            base = self.ply(inp.get("base"))
            if base is None:
                raise InputError("Base UD ply: choose a ply")
            if base.props is None:
                raise InputError(f"Base UD ply: calculate '{base.name}' first")
            m_f = _num(inp.get("areal_weight", ""), "Fiber areal weight", positive=True)
            rho_f = _num(inp.get("rho_f", ""), "Fiber density", positive=True)
            vf = _num(inp.get("vf", ""), "Fiber volume fraction", unit_interval=True)
            t_ud = mech.woven_thickness_mm(m_f, rho_f, vf)
            b = base.props
            A, _, _ = solvers.laminate_abd([(b["E1c"], b["E2c"], b["G12c"], b["nju12_c"], 0.0, t_ud),
                                            (b["E1c"], b["E2c"], b["G12c"], b["nju12_c"], 90.0, t_ud)])
            props = mech.woven_properties(b, t_ud, A)
            props["_thickness"] = 2 * t_ud
            props["_t_ud"] = t_ud
        elif ply.kind == "manual":
            props = {}
            for key in PROP_KEYS:
                sym, unit, desc = PROP_LABELS[key]
                props[key] = _num(inp.get(key, ""), f"{desc} {sym}", positive=(key != "nju12_c"))
        elif ply.kind == "core":
            E = _num(inp.get("E", ""), "Young's modulus E", positive=True)
            G = _num(inp.get("G", ""), "Shear modulus G", positive=True)
            nu = _num(inp.get("nu", ""), "Poisson's ratio ν")
            st = _num(inp.get("s_tens", ""), "Tensile strength", positive=True)
            sc = _num(inp.get("s_compr", ""), "Compressive strength", positive=True)
            ss = _num(inp.get("s_shear", ""), "Shear strength", positive=True)
            rho = _num(inp.get("rho", ""), "Density", positive=True)
            props = {"E1c": E, "E2c": E, "G12c": G, "nju12_c": nu, "sLc_tens": st, "sLc_compr": sc,
                     "sTc_tens": st, "sTc_compr": sc, "sLTc": ss, "rho_c": rho}
        elif ply.kind == "library":
            mat = library_material(inp.get("material", ""))
            if mat is None:
                raise InputError("Library material: choose a material")
            props = {k: float(mat[k]) for k in PROP_KEYS}
        else:
            raise InputError(f"Unknown ply type {ply.kind}")
        props["_sig"] = ply.signature()
        ply.props = props
        self.ply_changed(ply.id)
        return props

    def laminate_layers(self, lam):
        """[(ply, angle_deg)] of a laminate. Raises InputError on missing plies or bad angles."""
        out = []
        for i, layer in enumerate(lam.layers, start=1):
            ply = self.ply(layer.get("ply"))
            if ply is None:
                raise InputError(f"Row {i}: choose a ply")
            if ply.props is None:
                raise InputError(f"Row {i}: ply '{ply.name}' is not calculated yet")
            if ply.is_outdated():
                raise InputError(f"Row {i}: inputs of ply '{ply.name}' changed - open it and press Calculate")
            if ply.thickness_mm() is None:
                raise InputError(f"Row {i}: ply '{ply.name}' has no valid thickness")
            angle = _num(layer.get("angle", ""), f"Row {i} angle")
            out.append((ply, angle))
        if not out:
            raise InputError("The laminate has no plies")
        return out

    def calculate_laminate(self, lam):
        layers = self.laminate_layers(lam)
        h0 = _num(lam.h0, "h0")
        data = [(p.props["E1c"], p.props["E2c"], p.props["G12c"], p.props["nju12_c"], a, p.thickness_mm())
                for p, a in layers]
        A, B, D = solvers.laminate_abd(data, h0)
        thick = [p.thickness_mm() for p, _ in layers]
        lam.results = {"A": A, "B": B, "D": D, "thickness": sum(thick),
                       "z": mech.ply_z_coordinates(thick, h0), "h0": h0, "_sig": lam.signature()}
        self.dirty = True
        return lam.results

    # ---------- wing ----------
    def geometry_signature(self):
        return json.dumps(self.geometry, sort_keys=True)

    def wing(self):
        """Evaluated wing geometry; raises wing.GeometryError."""
        return wing.evaluate_geometry(self.geometry)

    @property
    def is_fin(self):
        return self.geometry.get("layout") == "fin"

    def fin(self):
        """Evaluated missile fin; raises fin.FinError."""
        from . import fin
        return fin.evaluate_fin(self.geometry)

    def section_status(self):
        if self.section is None:
            return "not calculated"
        if self.section["_sig"] != self.geometry_signature():
            return "inputs changed"
        return "ok"

    def modal_signature(self):
        return json.dumps({"g": self.geometry, "b": self.beam}, sort_keys=True)

    def static_signature(self):
        return json.dumps({"g": self.geometry, "b": self.beam, "l": self.loads}, sort_keys=True)

    def modal_status(self):
        if self.modal is None:
            return "not calculated"
        return "ok" if self.modal["_sig"] == self.modal_signature() else "inputs changed"

    def static_status(self):
        if self.static is None:
            return "not calculated"
        return "ok" if self.static["_sig"] == self.static_signature() else "inputs changed"

    def theories(self):
        theory, _ = beam.evaluate_settings(self.beam)
        return ["eb", "timo"] if theory == "both" else [theory]

    def _current_section(self):
        if self.section_status() != "ok":
            self.run_section_analysis()
        return self.section["rows"]

    def fin_level(self):
        from . import plate
        level = self.geometry.get("mesh", "medium")
        return level if level in plate.MESHES else "medium"

    def fin_loads(self):
        """Evaluated loads of the missile fin; raises fin.FinError / plate.PlateError."""
        from . import plate
        return plate.evaluate_loads(self.loads, self.fin())

    def run_modal(self):
        """Modal analysis with the selected beam theories (runs the section analysis if needed); a missile
        fin: plate model."""
        if self.is_fin:
            from . import plate
            self.modal = {"_sig": self.modal_signature(), "fin": plate.modal_analysis(self.fin(), self.fin_level())}
            return self.modal
        theory, nmodes = beam.evaluate_settings(self.beam)
        rows = self._current_section()
        w = self.wing()
        res = {"_sig": self.modal_signature(), "info": {}}
        for th in self.theories():
            res[th], res["info"][th] = beam.modal_analysis(rows, w, th, nmodes)
        self.modal = res
        return res

    def run_static(self):
        if self.is_fin:
            from . import plate
            f = self.fin()
            self.static = {"_sig": self.static_signature(),
                           "fin": plate.static_analysis(f, self.fin_level(), plate.evaluate_loads(self.loads, f))}
            return self.static
        rows = self._current_section()
        w = self.wing()
        loads = beam.evaluate_loads(self.loads, w.span, w)
        res = {"_sig": self.static_signature()}
        for th in self.theories():
            res[th] = beam.static_analysis(rows, w, th, loads)
        res["strength"] = strength.strength_analysis(rows, w, loads)
        self.static = res
        return res

    def ply_detail(self, index):
        """Ply-by-ply stresses at station `index` (static results must be up to date)."""
        rows = self._current_section()
        w = self.wing()
        return strength.ply_detail(rows, w, beam.evaluate_loads(self.loads, w.span, w), index)

    def run_section_analysis(self):
        w = self.wing()
        rows = wing.section_analysis(w)
        self.section = {"rows": rows, "_sig": self.geometry_signature()}
        return rows

    # ---------- files ----------
    def to_dict(self):
        return {"format": "Composite Wing Lab project", "version": FILE_VERSION, "name": self.name,
                "plies": [p.to_dict() for p in self.plies],
                "laminates": [l.to_dict() for l in self.laminates], "geometry": self.geometry,
                "beam": self.beam, "loads": self.loads}

    @classmethod
    def from_dict(cls, d):
        if d.get("format") != "Composite Wing Lab project":
            raise ValueError("Not a Composite Wing Lab project file")
        if d.get("version", 0) > FILE_VERSION:
            raise ValueError("This project was saved by a newer version of the software")
        prj = cls(d.get("name", "Untitled"))
        prj.plies = [Ply.from_dict(x) for x in d.get("plies", [])]
        prj.laminates = [Laminate.from_dict(x) for x in d.get("laminates", [])]
        saved = d.get("geometry", {})
        geometry = wing.default_geometry(saved.get("layout", "full"))
        geometry.update(saved)
        if "rib_units" not in saved:            # files of version 1.0: rib positions in mm
            geometry["rib_units"] = "mm"
        prj.geometry = geometry
        settings = beam.default_beam_settings()
        settings.update(d.get("beam", {}))
        prj.beam = settings
        loads = beam.default_loads(saved.get("layout", "full"))
        loads.update(d.get("loads", {}))
        prj.loads = loads
        return prj

    def save(self, path):
        path = Path(path)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        self.path = path
        self.name = path.stem
        self.dirty = False

    @classmethod
    def load(cls, path):
        path = Path(path)
        prj = cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
        prj.path = path
        prj.name = path.stem
        prj.dirty = False
        return prj


def new_project(layout=None, name="Untitled"):
    """Empty project; layout "fin" (WingStruct): a missile fin with its sample geometry and layup."""
    prj = Project(name)
    if layout:
        prj.geometry = wing.default_geometry(layout)
        prj.loads = beam.default_loads(layout)
    return prj


def sample_project(layout=None):
    """The sample wing materials: AS4/3501-6 UD ply, woven ply, PVC foam and a zone-1 skin laminate.

    Values from material_2D.m / PVC_Foam.m (Daniel & Ishai Table A.3; ANSYS foam data).
    """
    if layout == "fin":
        prj = new_project("fin", "sample_fin")
        prj.dirty = False
        return prj
    prj = Project("sample_wing")
    ud = prj.add_ply(Ply("UD AS4/3501-6", "fiber_matrix", thickness="300/(1810*0.63)", inputs={
        "E1f": "235", "E2f": "15", "G12f": "27", "nju12_f": "0.2", "sLf_tens": "3700", "rho_f": "1810",
        "vf": "0.63", "phi": "2*pi/180",
        "Em": "4.3", "G12m": "1.6", "nju12_m": "0.35", "sLm_tens": "69", "sLm_compr": "200",
        "sLTm": "100", "rho_m": "1270"}))
    woven = prj.add_ply(Ply("Woven AS4 0/90", "woven", inputs={
        "base": ud.id, "areal_weight": "300", "rho_f": "1810", "vf": "0.63"}))
    foam = prj.add_ply(Ply("PVC foam", "core", thickness="10", inputs={
        "E": "0.07", "G": "0.026923", "nu": "0.3", "s_tens": "1.5", "s_compr": "1.5", "s_shear": "0.93",
        "rho": "60"}))
    for p in (ud, woven, foam):
        prj.calculate_ply(p)
    skin = prj.add_laminate(Laminate("Skin, zone 1", layers=[
        {"ply": woven.id, "angle": "45"}, {"ply": ud.id, "angle": "0"}, {"ply": foam.id, "angle": "0"},
        {"ply": ud.id, "angle": "0"}, {"ply": woven.id, "angle": "45"}]))
    prj.calculate_laminate(skin)
    prj.dirty = False
    return prj


def library_material(name):
    """Material dict from materials_library.py by name, or None."""
    from materials_library import LIBRARY
    for _, materials in LIBRARY:
        for mat in materials:
            if mat["name"] == name:
                return mat
    return None


def library_names():
    from materials_library import LIBRARY
    return [(group, [m["name"] for m in mats]) for group, mats in LIBRARY]
