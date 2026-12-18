"""Hình 5.1 báo cáo LamiCalc: đặc trưng lớp AS4/3501-6 theo tỷ lệ sợi, LamiCalc so với
các mô hình và thực nghiệm do Al-Hadidi và cs. (2026) tổng hợp. Chạy: python ch5_figures.py THU_MUC_RA"""
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cwl import solvers
OUT = sys.argv[1]
plt.rcParams.update({'font.family': 'Liberation Serif', 'mathtext.fontset': 'stix', 'font.size': 12})
Gm = 4.2 / (2 * 1.34)
base = dict(E1f=225, E2f=15, G12f=15, Em=4.2, G12m=Gm, sLf_tens=3950, sLm_tens=69, phi=0.02, sLm_compr=250,
            sLTm=50, rho_f=1780, rho_m=1270, nju12_f=0.2, nju12_m=0.34)
vfs = [0.40, 0.45, 0.50, 0.55, 0.60]
res = [solvers.ply_properties(dict(base, vf=v)) for v in vfs]
# Al-Hadidi và cs. (2026), Bảng 4, 5 và Hình 8: các mô hình tại Vf = 40 %, 60 %; thực nghiệm tại 60 %
models = {
    'E1c': {'Quy tắc hỗn hợp': (91.80, 136.20)},
    'E2c': {'Halpin–Tsai': (7.05, 9.12), 'Chamis': (7.71, 9.50), 'Nielsen': (5.89, 6.72)},
    'G12c': {'Halpin–Tsai': (3.07, 4.75), 'Chamis': (3.61, 5.12), 'Nielsen': (2.80, 3.70)},
    'nju12_c': {'Quy tắc hỗn hợp': (0.28, 0.26)},
}
exp = {'E1c': 126, 'E2c': 11.0, 'G12c': 6.6, 'nju12_c': 0.28}
lab = {'E1c': '$E_1$ (GPa)', 'E2c': '$E_2$ (GPa)', 'G12c': '$G_{12}$ (GPa)', 'nju12_c': r'$\nu_{12}$'}
mk = {'Quy tắc hỗn hợp': 's', 'Halpin–Tsai': '^', 'Chamis': 'D', 'Nielsen': 'v'}
fig, axs = plt.subplots(2, 2, figsize=(7.6, 6.0))
comma = FuncFormatter(lambda v, p: f'{v:g}'.replace('.', ','))
for ax, (key, title) in zip(axs.flat, (('E1c', 'a)'), ('E2c', 'b)'), ('G12c', 'c)'), ('nju12_c', 'd)'))):
    ax.plot([v*100 for v in vfs], [r[key] for r in res], '-o', color='#2e75b6', lw=1.8, ms=4, label='LamiCalc')
    for name, (a, b) in models[key].items():
        ax.plot([40, 60], [a, b], mk[name], color='#7f8c8d', mfc='white', ms=7, ls='none', label=name + ' [6]')
    ax.plot([60], [exp[key]], 'x', color='#c0392b', ms=10, mew=2.2, ls='none', label='Thực nghiệm [6], [7]')
    ax.set_xlabel('Tỷ lệ thể tích sợi $v_f$ (%)'); ax.set_ylabel(lab[key]); ax.set_title(title, loc='left', fontsize=12)
    ax.grid(color='#e5e8ec', lw=0.7); ax.set_xticks([40, 45, 50, 55, 60])
    ax.yaxis.set_major_formatter(comma)
    for s in ('top', 'right'): ax.spines[s].set_visible(False)
    ax.legend(fontsize=9, frameon=False, loc='best')
fig.tight_layout()
fig.savefig(f'{OUT}/fig_ply.png', dpi=220)
for v, r in zip(vfs, res):
    print(v, {k: round(r[k], 3) for k in exp})
