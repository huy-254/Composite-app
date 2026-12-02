"""Run the MATLAB code of the sample wing (main_CW.m) with GNU Octave, for checking the software.

    python tools/octave_reference.py OUTDIR [--fix-shear-flow]

Copies the .m/.dat files and aerodynamic_load.txt to OUTDIR, adds do-nothing plot functions
(Octave on a server has no graphics), replaces the MATLAB string arrays of coupled_beam.m by cell
arrays (Octave has no strings()), and runs main_CW.m. Results in OUTDIR:
    equivalent_beam_full_wing.txt   as written by main_CW.m
    run.log                         printed frequencies and wing mass
    tip.txt                         deflection(end-4), deflection(end-2) (deg), deflection(end-1)
    tsai_hill.txt                   largest Tsai-Hill index of every check at every station
--fix-shear-flow applies the correction of the software to shear_flow.m (q_b terms / 2A).
Only for development: the software itself never needs Octave or MATLAB.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLOT_FUNCS = ["figure", "plot", "plot3", "hold", "axis", "xlabel", "ylabel", "zlabel", "title", "legend", "grid",
              "surf", "colorbar", "colormap", "view", "drawnow", "text", "subplot", "shading", "lighting",
              "camlight", "caxis", "clim", "set", "box", "daspect", "pause", "xlim", "ylim", "zlim", "gcf", "gca"]
CHECK_ARRAYS = ["f_u_skin", "f_l_skin", "f_u_skin_reinf", "f_l_skin_reinf", "f_u_spar_1", "f_l_spar_1",
                "f_u_spar_2", "f_l_spar_2", "f_u_cap_1", "f_l_cap_1", "f_u_cap_2", "f_l_cap_2", "f_front_rib",
                "f_rear_rib", "f_u_side_cap_1", "f_l_side_cap_1", "f_u_side_cap_2", "f_l_side_cap_2"]
REPLACE = {
    "coupled_beam.m": [
        ("mode_type = strings(1,modeNumber_f);", "mode_type = cell(1,modeNumber_f);"),
        ('types = [repmat("doi xung",1,sum(s>tol)) repmat("phan doi xung",1,sum(a>tol))];',
         "types = [repmat({'doi xung'},1,sum(s>tol)) repmat({'phan doi xung'},1,sum(a>tol))];"),
        ('types = "doi xung";', "types = {'doi xung'};"),
        ('types = "phan doi xung";', "types = {'phan doi xung'};"),
        ('group_name = ["uon dung", "xoan", "uon ngang"];', "group_name = {'uon dung', 'xoan', 'uon ngang'};"),
        ("mode_kind = strings(1,modeNumber_f);", "mode_kind = cell(1,modeNumber_f);")],
    "main_CW.m": [
        ("mode_type(kk), mode_kind(kk), 100*mode_energy(:,kk));", "mode_type{kk}, mode_kind{kk}, 100*mode_energy(:,kk));"),
        ("char(mode_kind(kk)), ', ', char(mode_type(kk))", "mode_kind{kk}, ', ', mode_type{kk}")],
}
SHEAR_FLOW_FIX = [("""    Qb = [-q_b1*delta_12;...
        q_b1*delta_12-q_b2*delta_23;...
        q_b2*delta_23;...""", """    Qb = [-q_b1*delta_12/2/A1;...
        (q_b1*delta_12-q_b2*delta_23)/2/A2;...
        q_b2*delta_23/2/A3;...""")]


def _patch(path, pairs):
    text = path.read_text(encoding="utf-8", errors="surrogateescape")
    for old, new in pairs:
        if old not in text:
            raise SystemExit(f"{path.name}: text to replace not found:\n{old}")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8", errors="surrogateescape")


def main():
    if len(sys.argv) < 2 or shutil.which("octave") is None:
        raise SystemExit(__doc__ + "\nOctave must be installed (e.g. apt-get install octave).")
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for f in list(ROOT.glob("*.m")) + list(ROOT.glob("*.dat")) + [ROOT / "aerodynamic_load.txt"]:
        shutil.copy(f, out / f.name)
    stubs = out / "plot_stubs"
    stubs.mkdir(exist_ok=True)
    for name in PLOT_FUNCS:
        (stubs / f"{name}.m").write_text(f"function varargout = {name}(varargin)\n"
                                         "  for k = 1:nargout, varargout{k} = struct(); end\nend\n")
    (stubs / "close.m").write_text("function close(varargin)\nend\n")
    (stubs / "compose.m").write_text("function c = compose(fmt, v)\n"
                                     "  c = arrayfun(@(x) sprintf(fmt, x), v, 'UniformOutput', false);\nend\n")
    for name, pairs in REPLACE.items():
        _patch(out / name, pairs)
    if "--fix-shear-flow" in sys.argv:
        _patch(out / "shear_flow.m", SHEAR_FLOW_FIX)
    cols = ", ".join(f"max({a}, [], 2)" for a in CHECK_ARRAYS)
    script = (f"warning('off', 'all'); addpath('{stubs.as_posix()}'); main_CW; "
              "fid = fopen('tip.txt', 'w'); fprintf(fid, '%.8f %.8f %.8f\\n', deflection(end-4), "
              "deflection(end-2)*180/pi, deflection(end-1)); fclose(fid); "
              f"dlmwrite('tsai_hill.txt', [y_coord(:) {cols}], 'delimiter', ' ', 'precision', '%.10e');")
    with open(out / "run.log", "w") as log:
        r = subprocess.run(["octave", "--no-gui", "-q", "--eval", script], cwd=out, stdout=log, stderr=subprocess.STDOUT)
    print((out / "run.log").read_text(errors="replace")[-2500:])
    print("exit code", r.returncode, "- results in", out)
    sys.exit(r.returncode)


if __name__ == "__main__":
    main()
