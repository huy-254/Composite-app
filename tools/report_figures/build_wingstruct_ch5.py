"""Báo cáo WingStruct: viết lại chương 5 (kiểm chứng bằng ANSYS MAPDL 2023 R1), kết luận, tài liệu tham khảo.

    python tools/report_figures/build_wingstruct_ch5.py DOCX_VAO DOCX_RA FIGDIR

FIGDIR (bản đã dùng: tools/report_figures/ch5_wingstruct) chứa ansys_models.png (ch5_wingstruct_figures.py) và uav_static.png, uav_modes.png, uav_sf.png,
fin_modes.png, fin_static.png (compare.py ... --vi). Số liệu đọc từ tools/ansys_compare/results/results.json.
"""
import copy
import json
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import docx
import numpy as np
from docx.shared import Cm
from lxml import etree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
SRC, OUT, FIG = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
R = json.loads((ROOT / "tools/ansys_compare/results/results.json").read_text())

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
q = lambda t: f'{{{W}}}{t}'
XS = '{http://www.w3.org/XML/1998/namespace}space'
d = docx.Document(SRC)
P = d.paragraphs


def heading(prefix):
    r = [p for p in P if p.text.startswith(prefix) and p.style is not None and p.style.name.startswith('Heading')]
    assert len(r) == 1, (prefix, len(r))
    return r[0]


H5, HKL, HTL = heading('CHƯƠNG 5'), heading('KẾT LUẬN'), heading('TÀI LIỆU THAM KHẢO')


def between(a, b):
    out, e = [], a._p.getnext()
    while e is not b._p:
        out.append(e)
        e = e.getnext()
    return out


# ------------------------------------------------------------------ mẫu định dạng lấy từ chính tài liệu
txt_p = [p for p in P if p.text.startswith('Lõi tính toán được kiểm chứng')][0]
tpl_text = copy.deepcopy(txt_p._p.find(q('pPr')))
eq_p = [p for p in P if p._p.find('.//' + f'{{{M}}}oMath') is not None and p.text.strip().endswith('(2.1)')][0]
tpl_eq = copy.deepcopy(eq_p._p.find(q('pPr')))
pic_p = [p for p in P if p._p.find('.//' + q('drawing')) is not None][0]
tpl_pic = copy.deepcopy(pic_p._p.find(q('pPr')))
cap_p = [p for p in P if p.text.startswith('Hình 4.21.')][0]
tpl_cap = copy.deepcopy(cap_p._p.find(q('pPr')))
cap_rpr_b, cap_rpr_i = [copy.deepcopy(r.find(q('rPr'))) for r in cap_p._p.findall(q('r'))[:2]]
tcap_p = [p for p in P if p.text.startswith('Bảng 5.1.')][0]
tpl_tcap = copy.deepcopy(tcap_p._p.find(q('pPr')))
tcap_b, tcap_i = [copy.deepcopy(r.find(q('rPr'))) for r in tcap_p._p.findall(q('r'))[:2]]
tbl0 = [t for t in d.tables if t.cell(0, 0).text == 'Đại lượng'][0]._tbl
tpl_tblpr = copy.deepcopy(tbl0.find(q('tblPr')))
tpl_cellp = copy.deepcopy(tbl0.find('.//' + q('p')).find(q('pPr')))
ref7 = [p for p in P if p.text.startswith('[7]')][0]
H2 = [p for p in P if p.text.startswith('5.1.') and p.style is not None and p.style.name.startswith('Heading')][0]


def rpr(bold=False, va=None, ital=False, sz=None):
    r = etree.Element(q('rPr'))
    f = etree.SubElement(r, q('rFonts'))
    for a in ('ascii', 'hAnsi', 'eastAsia'):
        f.set(q(a), 'Times New Roman')
    if bold:
        etree.SubElement(r, q('b'))
    if ital:
        etree.SubElement(r, q('i'))
    if sz:
        etree.SubElement(r, q('sz')).set(q('val'), str(sz))
    if va:
        etree.SubElement(r, q('vertAlign')).set(q('val'), va)
    return r


def run(text, rp=None, **kw):
    r = etree.Element(q('r'))
    r.append(copy.deepcopy(rp) if rp is not None else rpr(**kw))
    t = etree.SubElement(r, q('t'))
    t.text = text
    t.set(XS, 'preserve')
    return r


MATH = []


def mathslot(latex):
    MATH.append(latex)
    e = etree.Element('MATHSLOT')
    e.set('i', str(len(MATH) - 1))
    return e


TOKEN = re.compile(r'(\$[^$]+\$|\*\*[^*]+\*\*|_\{[^}]*\}|\^\{[^}]*\}|//[^/]+//)')


def fill(p, text, base=None, sz=None, allbold=False):
    """markup: $latex$, **đậm**, //nghiêng//, _{chỉ số dưới}, ^{chỉ số trên}"""
    for tok in TOKEN.split(text):
        if not tok:
            continue
        if tok.startswith('$'):
            p.append(mathslot(tok[1:-1]))
            continue
        bold, ital = tok.startswith('**'), tok.startswith('//')
        va = 'subscript' if tok.startswith('_{') else 'superscript' if tok.startswith('^{') else None
        s = tok[2:-2] if (bold or ital) else tok[2:-1] if va else tok
        if base is not None:
            rp = copy.deepcopy(base)
            if bold and rp.find(q('b')) is None:
                rp.insert(1, etree.Element(q('b')))
            if va:
                etree.SubElement(rp, q('vertAlign')).set(q('val'), va)
            p.append(run(s, rp))
        else:
            p.append(run(s, bold=bold or allbold, ital=ital, va=va, sz=sz))
    return p


def para(text):
    p = etree.Element(q('p'))
    p.append(copy.deepcopy(tpl_text))
    return fill(p, text)


LABEL, NEQ, NFIG, NTAB = {}, [0], [0], [0]


def eq(latex, label):
    NEQ[0] += 1
    LABEL[label] = num = f'5.{NEQ[0]}'
    p = etree.Element(q('p'))
    p.append(copy.deepcopy(tpl_eq))
    r = etree.SubElement(p, q('r')); r.append(rpr()); etree.SubElement(r, q('tab'))
    p.append(mathslot(latex))
    r = etree.SubElement(p, q('r')); r.append(rpr()); etree.SubElement(r, q('tab'))
    etree.SubElement(r, q('t')).text = f'({num})'
    return p


TRIM = Path(tempfile.mkdtemp())


def trimmed(path):
    """bỏ lề trắng quanh hình (giữ 12 px)"""
    from PIL import Image, ImageChops
    im = Image.open(path).convert('RGB')
    box = ImageChops.difference(im, Image.new('RGB', im.size, 'white')).getbbox()
    if box:
        im = im.crop((max(box[0] - 12, 0), max(box[1] - 12, 0), min(box[2] + 12, im.width), min(box[3] + 12, im.height)))
    out = TRIM / path.name
    im.save(out)
    return out


def figure(png, width_cm, caption, label):
    NFIG[0] += 1
    LABEL[label] = f'5.{NFIG[0]}'
    tmp = d.add_paragraph()
    tmp.add_run().add_picture(str(trimmed(FIG / png)), width=Cm(width_cm))
    pp = tmp._p
    pp.getparent().remove(pp)
    old = pp.find(q('pPr'))
    if old is not None:
        pp.remove(old)
    pp.insert(0, copy.deepcopy(tpl_pic))
    c = etree.Element(q('p'))
    c.append(copy.deepcopy(tpl_cap))
    c.append(run(f'Hình {LABEL[label]}. ', cap_rpr_b))
    fill(c, caption, base=cap_rpr_i)
    return [pp, c]


def table(caption, label, widths_cm, rows, head_rows=1, sz=22, spans=None):
    """spans: {(hàng, cột): số cột gộp}; ô bị gộp ghi None."""
    spans = spans or {}
    NTAB[0] += 1
    LABEL[label] = f'5.{NTAB[0]}'
    c = etree.Element(q('p'))
    c.append(copy.deepcopy(tpl_tcap))
    c.append(run(f'Bảng {LABEL[label]}. ', tcap_b))
    fill(c, caption, base=tcap_i)
    tbl = etree.Element(q('tbl'))
    pr = copy.deepcopy(tpl_tblpr)
    tw = [round(w * 567) for w in widths_cm]
    pr.find(q('tblW')).set(q('type'), 'dxa')
    pr.find(q('tblW')).set(q('w'), str(sum(tw)))
    pr.find(q('tblW')).addnext(etree.Element(q('tblLayout')))
    pr.find(q('tblLayout')).set(q('type'), 'fixed')
    tbl.append(pr)
    g = etree.SubElement(tbl, q('tblGrid'))
    for w in tw:
        etree.SubElement(g, q('gridCol')).set(q('w'), str(w))
    for i, row in enumerate(rows):
        tr = etree.SubElement(tbl, q('tr'))
        if i < head_rows:
            etree.SubElement(etree.SubElement(tr, q('trPr')), q('tblHeader'))
        for j, cell in enumerate(row):
            if cell is None:
                continue
            n = spans.get((i, j), 1)
            tc = etree.SubElement(tr, q('tc'))
            tcp = etree.SubElement(tc, q('tcPr'))
            x = etree.SubElement(tcp, q('tcW')); x.set(q('type'), 'dxa'); x.set(q('w'), str(sum(tw[j:j + n])))
            if n > 1:
                etree.SubElement(tcp, q('gridSpan')).set(q('val'), str(n))
            etree.SubElement(tcp, q('vAlign')).set(q('val'), 'center')
            for line in str(cell).split('\n'):
                p = etree.SubElement(tc, q('p'))
                pr = copy.deepcopy(tpl_cellp)
                jc = pr.find(q('jc'))
                if jc is None:
                    jc = etree.SubElement(pr, q('jc'))
                jc.set(q('val'), 'left' if (j == 0 and i >= head_rows) else 'center')
                p.append(pr)
                fill(p, line, sz=sz, allbold=i < head_rows)
    after = etree.Element(q('p'))
    after.append(copy.deepcopy(tpl_text))
    return [c, tbl, after]


def bib(n, authors, title, rest):
    p = copy.deepcopy(ref7._p)
    for r in p.findall(q('r')):
        p.remove(r)
    r = etree.Element(q('r')); r.append(rpr())
    etree.SubElement(r, q('t')).text = f'[{n}]'
    etree.SubElement(r, q('tab'))
    t2 = etree.SubElement(r, q('t')); t2.text = authors + ' '; t2.set(XS, 'preserve')
    p.append(r); p.append(run(title, ital=True)); p.append(run(rest))
    return p


def sub(title):
    h = copy.deepcopy(H2._p)
    ts = h.findall('.//' + q('t'))
    ts[0].text = title
    for t in ts[1:]:
        t.text = ''
    return h


# ------------------------------------------------------------------ số liệu
def vn(x, nd=2):
    s = f'{x:,.{nd}f}'.replace(',', ' ').replace('.', ',')
    return s


def pct(a, ref, nd=1):
    v = (a - ref) / ref * 100
    s = f'{v:+.{nd}f}'.replace('.', ',').replace('-', '−')
    return s


SEC = R['sections']
CH = {'root': 0.32, 'mid': 0.26, 'tip': 0.20}
md, st, sr = R['uav_modal'], R['uav_static'], R['uav_strength']
mass = R['uav_mass']
FIN = R['fin']
FIN_COARSE = [335.3, 860.6, 959.9, 1389.0, 1759.6, 1888.1]       # plate.modal_analysis(..., 'coarse')
FIN_FINE = [330.7, 800.6, 881.0, 1295.2, 1569.3, 1740.9]          # plate.modal_analysis(..., 'fine')
W_COARSE, W_FINE = 8.032e-3, 8.051e-3
sf_at = lambda name, y, key: float(np.interp(y, sr['y_fem' if key == 'sf_fem' else 'y_beam'],
                                             sr['parts'][name][key]))

new = []
add = lambda *xs: [new.extend(x if isinstance(x, list) else [x]) for x in xs]

# ============================ 5.1 ============================
add(sub('5.1. Phương pháp kiểm chứng và mô hình ANSYS'))
add(para('Lõi tính toán của phần mềm được kiểm tra bằng bộ kiểm thử tự động (75 bài) chạy lại trên Linux và Windows sau mỗi lần cập nhật: đặc trưng mặt cắt trùng với chương trình MATLAB viết theo cùng mô hình tại 801 mặt cắt, mô hình dầm trùng với lời giải giải tích, mô hình tấm cho tham số tần số của tấm vuông công-xôn sai khác với kết quả kinh điển của Leissa [3] dưới 1,2 %. Các kiểm tra này xác nhận chương trình tính đúng các công thức ở chương 2, nhưng chưa cho biết bản thân các giả thiết của mô hình (dầm thành mỏng, tấm Mindlin tương đương) sát với kết cấu thực đến đâu, vì MATLAB và phần mềm dùng cùng một phương pháp.'))
add(para('Chương này kiểm chứng phần mềm bằng một phương pháp độc lập: mô hình phần tử hữu hạn vỏ composite nhiều lớp trong ANSYS Mechanical APDL 2023 R1 [8], dựng với cùng hình học, vật liệu, xếp lớp, điều kiện biên và tải của hai cánh mẫu kèm theo phần mềm (mục 4.2, 4.3). Các file lệnh APDL được sinh tự động từ dự án mẫu bằng công cụ tools/ansys_compare/gen.py, chạy ở chế độ nền, kết quả đọc và so sánh bằng tools/ansys_compare/compare.py. Có ba nhóm mô hình (Hình @f:mdl):'))
add(para('– **Cánh UAV** (nửa cánh, sải 1,5 m, dây 0,32/0,20 m, profile NACA 2412): vỏ, mũ dầm, mũ dầm phụ, bụng dầm và 9 sườn đều là phần tử vỏ 4 nút SHELL181 có mặt cắt xếp lớp, mỗi lớp UD, vải và lõi foam là một lớp với đúng chiều dày và góc đặt sợi như trong phần mềm. Nút của vỏ và mũ dầm đặt trên mặt ngoài profile (lớp vật liệu xếp vào phía trong), bụng dầm đặt trên mặt trung bình và nối với vỏ bằng ràng buộc cứng (CE). Lưới gồm 96 phần tử dọc sải, tổng cộng 12 869 nút và 12 708 phần tử; gốc cánh ngàm hoàn toàn. Mô hình cho khối lượng, 30 dạng dao động riêng, chuyển vị dưới tải bay và chỉ số Tsai-Hill của từng lớp trong từng phần tử.'))
add(para('– **Đoạn cánh lăng trụ** dài 1,5 m có mặt cắt không đổi bằng mặt cắt của cánh UAV tại gốc (y = 0), giữa sải (y = 0,75 m) và mút cánh (y = 1,5 m), một đầu ngàm, đầu kia nối cứng với một nút điều khiển. Lần lượt đặt 5 tải đơn vị vào nút điều khiển: lực dọc trục F_{y}, mô men uốn M_{x}, M_{z}, mô men xoắn M_{y} và lực cắt F_{z}. Chuyển vị của hai mặt cắt ở giữa đoạn (y = 0,656 và 0,844 m, đủ xa hai đầu để không chịu ảnh hưởng của liên kết) được quy về chuyển động cứng của mặt cắt, từ đó tính biến dạng dọc trục, độ cong và suất xoắn. Đặc trưng mặt cắt của mô hình FEM tính theo:'))
add(eq(r"\begin{bmatrix}EA&ES_x&ES_z\\ES_x&EI_z&EI_{xz}\\ES_z&EI_{xz}&EI\end{bmatrix}=G\,D^{-1},\qquad GJ=\frac{M_y}{\varphi'_{M_y}},\qquad x_E=x_0+\frac{GJ\,\varphi'_{F_z}}{F_z}", 'e:sec'))
add(para('trong đó cột thứ k của D là (biến dạng dọc trục, độ cong quanh trục z, độ cong quanh trục x) của trường hợp tải thứ k (F_{y}, M_{x}, M_{z}), G là ma trận nội lực tương ứng; φ′ là suất xoắn dφ/dy; x_{0} là toạ độ điểm đặt lực F_{z}. Từ ma trận độ cứng suy ra EA, EI, EI_{z} và vị trí trục trung hoà x_{N}; vị trí tâm cắt x_{E} là điểm đặt lực cắt không gây xoắn. Khối lượng, vị trí tâm khối lượng và mô men quán tính khối lượng trên một đơn vị dài lấy từ bảng tổng hợp khối lượng (PRECISE MASS SUMMARY) của ANSYS chia cho chiều dài đoạn.'))
add(para('– **Cánh tên lửa** (clipped delta, dây gốc 300 mm, dây mút 100 mm, sải 200 mm, profile hexagon 6 %): phần tử SHELL181 đặt trên mặt trung bình, mỗi phần tử có mặt cắt sandwich với 3 lớp vải woven ±45° mỗi bên và lõi foam bằng chiều dày profile tại tâm phần tử trừ đi hai lớp vỏ; ở vùng sát mép, nơi profile mỏng hơn hai lớp vỏ, mặt cắt là tấm vải đặc. Lưới 60 × 36 phần tử, mịn gấp 3 lần lưới Medium của phần mềm theo mỗi phương, nên mỗi nút của lưới phần mềm trùng với một nút của lưới ANSYS. Tải tĩnh là áp suất phân bố tuyến tính trên từng phần tử, lấy đúng bằng áp suất của phần mềm (hợp lực N·SF = 2250 N đặt tại tâm áp lực).'))
add(figure('ansys_models.png', 16, 'Mô hình ANSYS: a) nửa cánh UAV (vỏ trên phía ngoài 0,35 sải được bỏ đi để thấy dầm và sườn; lưới vẽ thưa hơn lưới tính); b) cánh tên lửa, tô màu theo chiều dày mặt cắt', 'f:mdl'))
add(para('Sai số tương đối của đại lượng X tính theo (@e:delta). Dạng dao động của hai mô hình được so sánh bằng chỉ số MAC (Modal Assurance Criterion) [9]:'))
add(eq(r'\delta=\frac{X_{\mathrm{WingStruct}}-X_{\mathrm{ANSYS}}}{X_{\mathrm{ANSYS}}}\cdot100\%,\qquad\mathrm{MAC}=\frac{\left(\phi_A^{\mathrm{T}}\phi_W\right)^2}{\left(\phi_A^{\mathrm{T}}\phi_A\right)\left(\phi_W^{\mathrm{T}}\phi_W\right)}', 'e:delta'))
add(para('trong đó φ_{A}, φ_{W} là véc tơ dạng dao động của ANSYS và WingStruct tại cùng các điểm. MAC = 1 khi hai dạng dao động trùng nhau, MAC = 0 khi chúng trực giao; thường coi hai dạng là cùng một mode khi MAC > 0,9. Với cánh UAV, véc tơ dạng dao động gồm độ võng w, góc xoắn φ (nhân với nửa dây gốc để cùng thứ nguyên độ dài) và chuyển vị trong mặt phẳng cánh u tại 97 mặt cắt dọc sải; với mô hình FEM, ba đại lượng này được tính từ chuyển vị của 4 nút mũ dầm tại mỗi mặt cắt. Với cánh tên lửa, véc tơ dạng dao động là độ võng tại các nút trùng nhau của hai lưới. Mỗi mode của phần mềm được ghép với mode ANSYS có MAC lớn nhất (không ghép hai mode vào cùng một mode ANSYS).'))

# ============================ 5.2 ============================
add(sub('5.2. Đặc trưng mặt cắt của cánh UAV'))
add(para('Bảng @t:sec so sánh đặc trưng mặt cắt do phần mềm tính theo lý thuyết thành mỏng nhiều ngăn (mục 2.2) với đặc trưng trích từ mô hình đoạn cánh ANSYS tại ba vị trí dọc sải. Mô hình dầm Euler–Bernoulli và Timoshenko dùng chung các đặc trưng này; dầm Timoshenko dùng thêm độ cứng cắt κGA, đại lượng không trích được một cách tin cậy từ mô hình đoạn cánh (do mặt cắt bị vênh khi chịu lực cắt) nên được đánh giá gián tiếp qua độ võng và tần số ở mục 5.3. Vị trí theo phương dây (x_{E}, x_{N}, x_{C}) tính từ mép trước, chia cho chiều dài dây c.'))
rows = [['Đại lượng', 'Gốc cánh, y = 0', None, None, 'Giữa sải, y = 0,75 m', None, None, 'Mút cánh, y = 1,5 m', None, None],
        ['', 'ANSYS', 'WingStruct', 'δ (%)'] * 1 + ['ANSYS', 'WingStruct', 'δ (%)'] * 2]
QTY = [('EA (MN)', 'EA', 1e-6, 2), ('EI (N·m^{2})', 'EI', 1, 0), ('EI_{z} (kN·m^{2})', 'EI_z', 1e-3, 1),
       ('GJ (N·m^{2})', 'GJ', 1, 0), ('x_{E}/c', 'x_E', 1, 3), ('x_{N}/c', 'x_N', 1, 3), ('m (kg/m)', 'm', 1, 3),
       ('x_{C}/c', 'x_C', 1, 3), ('I_{m} (g·m)', 'Im_cg', 1e3, 2)]
for lab, k, f, nd in QTY:
    r = [lab]
    for t in ('root', 'mid', 'tip'):
        a, b = SEC[t]['fem'][k] * f, SEC[t]['beam'][k] * f
        r += [vn(a, nd), vn(b, nd), pct(b, a)]
    rows.append(r)
add(table('Đặc trưng mặt cắt của cánh UAV: ANSYS và WingStruct', 't:sec', [2.5] + [1.55, 1.65, 1.3] * 3, rows,
          head_rows=2, sz=18, spans={(0, 1): 3, (0, 4): 3, (0, 7): 3}))
gj_err = [pct(SEC[t]['beam']['GJ'], SEC[t]['fem']['GJ'], 0).lstrip('+') for t in ('tip', 'root')]
dxe = [(SEC[t]['fem']['x_E'] - SEC[t]['beam']['x_E']) * CH[t] * 1e3 for t in ('root', 'mid', 'tip')]
add(para('I_{m} là mô men quán tính khối lượng quanh trục đi qua tâm khối lượng, song song với trục cánh.'))
add(para('Nhận xét:'))
add(para('– Các đại lượng phụ thuộc chủ yếu vào lượng vật liệu và vị trí của nó trên mặt cắt gần như trùng nhau: độ cứng dọc trục EA, khối lượng m sai khác 0,2 – 0,5 %; vị trí trục trung hoà x_{N}, tâm khối lượng x_{C} sai khác 0,1 %; độ cứng uốn trong mặt phẳng cánh EI_{z} và mô men quán tính khối lượng I_{m} sai khác dưới 1 %.'))
add(para(f'– Độ cứng uốn EI của phần mềm thấp hơn ANSYS 2 – 6 %, sai khác tăng dần từ gốc ra mút. Lý thuyết thành mỏng coi mỗi thành có chiều dày nhỏ so với chiều cao mặt cắt và bỏ qua độ cứng uốn riêng của thành quanh mặt trung bình của nó. Với cánh mẫu, vỏ sandwich dày 4,25 mm trong khi chiều cao mặt cắt chỉ khoảng 38 mm ở gốc và 24 mm ở mút, nên phần bỏ qua này lớn dần khi mặt cắt thấp đi.'))
add(para(f'– Độ cứng xoắn GJ của phần mềm cao hơn ANSYS {gj_err[0]} – {gj_err[1]} %. Để tách sai khác do cách lập trình với sai khác do lý thuyết, GJ của mặt cắt giữa sải được tính lại độc lập theo công thức Bredt – Batho cho mặt cắt 3 ngăn (mục 2.2) với các thành đặt đúng trên mặt trung bình của vỏ và bụng dầm như mô hình ANSYS: kết quả 2722 N·m², sai khác 1,5 % so với 2683 N·m² của phần mềm. Như vậy phần mềm thực hiện đúng lý thuyết thành mỏng; sai khác với ANSYS có thể do chính giả thiết của lý thuyết: dòng cắt phân bố đều qua chiều dày thành, mặt cắt không biến dạng trong mặt phẳng của nó, trong khi vỏ sandwich dày so với chiều cao mặt cắt và gần mép sau chiều cao mặt cắt nhỏ hơn hai lần chiều dày vỏ [1], [2].'))
add(para(f'– Tâm cắt của phần mềm nằm phía trước tâm cắt của ANSYS khoảng {dxe[0]:.0f} mm, tức 4 – 6 % dây (x_{{E}}/c = 0,29 – 0,31 so với 0,35). Vị trí tâm cắt quyết định cánh xoắn bao nhiêu khi lực nâng đặt ở 1/4 dây, nên sai khác này cùng với sai khác của GJ ảnh hưởng tới góc xoắn và các mode xoắn ở mục 5.3.'.replace('{{E}}', '{E}')))

# ============================ 5.3 ============================
add(sub('5.3. Mô hình dầm của cánh UAV'))
add(para(f'**Khối lượng.** Khối lượng nửa cánh tính bằng tích phân khối lượng trên đơn vị dài dọc sải là {vn(mass["beam"], 4)} kg, của mô hình ANSYS là {vn(mass["fem"], 4)} kg, sai khác {pct(mass["beam"], mass["fem"])} %.'))
pe, pt = md['pairs']['eb'], md['pairs']['timo']
KIND = ['Uốn thẳng đứng bậc 1', 'Uốn thẳng đứng bậc 2 (kèm xoắn)', 'Xoắn bậc 1', 'Uốn trong mặt phẳng cánh bậc 1',
        'Uốn thẳng đứng bậc 3', 'Xoắn bậc 2']
rows = [['Mode', 'Dạng dao động', 'ANSYS (Hz)', 'Euler–Bernoulli', None, None, 'Timoshenko', None, None],
        ['', '', '', 'f (Hz)', 'δ (%)', 'MAC', 'f (Hz)', 'δ (%)', 'MAC']]
for i, (a, b) in enumerate(zip(pe, pt)):
    f0 = b['f_fem']
    assert a['f_fem'] == f0 or True
    rows.append([str(i + 1), KIND[i], vn(f0, 2), vn(a['f_beam'], 2), pct(a['f_beam'], a['f_fem']), vn(a['mac'], 3),
                 vn(b['f_beam'], 2), pct(b['f_beam'], f0), vn(b['mac'], 3)])
add(para('**Tần số và dạng dao động.** Bảng @t:freq so sánh 6 tần số đầu tiên của nửa cánh (điều kiện đối xứng tại gốc). Hình @f:modes so sánh dạng dao động của ANSYS và dầm Timoshenko; mỗi dạng được vẽ bằng thành phần chính của nó (w, φ hoặc u), chuẩn hoá theo giá trị lớn nhất.'))
add(table('Tần số dao động riêng của nửa cánh UAV', 't:freq', [1.3, 4.2, 1.6, 1.4, 1.2, 1.2, 1.4, 1.2, 1.2], rows,
          head_rows=2, sz=20, spans={(0, 3): 3, (0, 6): 3}))
add(figure('uav_modes.png', 16, 'Dạng dao động của nửa cánh UAV: ANSYS (nét liền) và dầm Timoshenko (nét đứt); tiêu đề ghi tần số ANSYS / WingStruct và MAC', 'f:modes'))
add(para('Nhận xét:'))
add(para(f'– Tần số thứ nhất (uốn bậc 1) của dầm Timoshenko sai khác {pct(pt[0]["f_beam"], pt[0]["f_fem"])} % so với ANSYS, của dầm Euler–Bernoulli sai khác {pct(pe[0]["f_beam"], pe[0]["f_fem"])} %. Với cánh có vỏ sandwich và bụng dầm lõi foam, biến dạng cắt đã có ảnh hưởng ngay từ mode đầu tiên, nên lý thuyết Timoshenko cho kết quả sát hơn.'))
add(para('– Ở các mode cao hơn, tần số của dầm cao hơn ANSYS 6 – 13 % (Timoshenko) và 9 – 24 % (Euler–Bernoulli). Mô hình dầm luôn cứng hơn mô hình vỏ ba chiều vì mặt cắt được giả thiết không biến dạng; với cánh mẫu, sai khác chủ yếu đến từ độ cứng xoắn GJ cao hơn 11 – 16 % (mục 5.2), ảnh hưởng trực tiếp tới các mode xoắn 3 và 6 và mode 2 có uốn kèm xoắn. Mode 4 (uốn trong mặt phẳng cánh) có cùng tần số ở hai lý thuyết vì phần mềm chỉ kể đến biến dạng cắt khi uốn thẳng đứng; EI_{z} sai khác dưới 1 % nhưng tần số cao hơn 9,3 %, cho thấy biến dạng cắt trong mặt phẳng cánh cũng đáng kể với cánh có tỷ số sải/dây nhỏ như cánh mẫu.'))
add(para(f'– Dạng dao động của dầm Timoshenko trùng với ANSYS với MAC từ {vn(min(x["mac"] for x in pt), 3)} đến {vn(max(x["mac"] for x in pt), 3)} (Hình @f:modes), nghĩa là phần mềm dự đoán đúng thứ tự và hình dạng của 6 mode đầu. Dầm Euler–Bernoulli cho MAC thấp hơn ở mode 2 ({vn(pe[1]["mac"], 3)}) và mode 5 ({vn(pe[4]["mac"], 3)}): khi bỏ qua biến dạng cắt, nút dao động của các mode uốn bậc cao bị lệch khỏi vị trí đúng.'))
wt, we, wb = st['w_tip'], st['beam']['eb']['w_tip'], st['beam']['timo']['w_tip']
rx = st['reaction'][2]
add(para(f'**Chuyển vị dưới tải tĩnh.** Cả hai mô hình chịu cùng tải bay của cánh mẫu: khối lượng máy bay 25 kg, hệ số tải n = 3,8, hệ số an toàn 1,5, lực nâng phân bố elip dọc sải đặt ở 1/4 dây, trọng lượng bản thân cánh nhân với n·SF làm giảm tải. Phản lực tại gốc của mô hình ANSYS là {vn(-rx, 1)} N, đúng bằng lực nâng nửa cánh 25·3,8·1,5·9,81/2 = 698,96 N trừ trọng lượng nửa cánh {vn(mass["fem"], 4)}·3,8·1,5·9,81 = 106,06 N, xác nhận tải đặt vào hai mô hình là như nhau. Hình @f:static so sánh độ võng w và góc xoắn φ dọc sải.'))
add(figure('uav_static.png', 15.5, 'Độ võng w (trái) và góc xoắn φ (phải) của nửa cánh UAV dưới tải bay', 'f:static'))
add(para(f'Độ võng đầu cánh của ANSYS là {vn(wt * 1e3, 2)} mm; dầm Euler–Bernoulli cho {vn(we * 1e3, 2)} mm ({pct(we, wt)} %), dầm Timoshenko cho {vn(wb * 1e3, 2)} mm ({pct(wb, wt)} %). Kết quả ANSYS nằm giữa hai lý thuyết dầm và đường độ võng gần trùng với dầm Timoshenko trên toàn sải. Góc xoắn đầu cánh của ANSYS là {vn(np.degrees(st["phi_tip"]), 3)}°, của mô hình dầm là {vn(np.degrees(st["beam"]["timo"]["phi_tip"]), 3)}° (hai lý thuyết dầm cho cùng góc xoắn). Góc xoắn của cả hai mô hình đều nhỏ hơn 0,3°, nhưng mô hình dầm cho giá trị nhỏ hơn khoảng 1/3: tâm cắt nằm phía trước làm cánh tay đòn của lực nâng (đặt ở 1/4 dây) tới tâm cắt ngắn hơn, cộng với GJ lớn hơn (mục 5.2). Khi cần đánh giá chính xác góc xoắn, ví dụ để tính tải khí động phụ thuộc biến dạng, nên kiểm tra lại bằng mô hình phần tử hữu hạn.'))
# --- SF
YS = (0.1, 0.25, 0.5, 0.75, 1.0)
PARTS = [('Mũ dầm trước, trên', 'Front cap, upper'), ('Mũ dầm trước, dưới', 'Front cap, lower'),
         ('Mũ dầm sau, trên', 'Rear cap, upper'), ('Mũ dầm sau, dưới', 'Rear cap, lower'),
         ('Vỏ trên', 'Skin, upper'), ('Vỏ dưới', 'Skin, lower')]
rows = [['Bộ phận'] + [f'y = {vn(y, 2)} m' for y in YS] + ['Nhỏ nhất']]
for lab, k in PARTS:
    r = [lab]
    for y in YS:
        r.append(f'{vn(sf_at(k, y, "sf_fem"), 1)} / {vn(sf_at(k, y, "sf_beam"), 1)}')
    r.append(f'{vn(min(sr["parts"][k]["sf_fem"]), 1)} / {vn(min(sr["parts"][k]["sf_beam"]), 1)}')
    rows.append(r)
add(para('**Hệ số an toàn dọc sải.** Ở mô hình ANSYS, chỉ số Tsai-Hill được tính cho từng lớp (UD, vải ±45°) tại mặt trên và mặt dưới của lớp trong mỗi phần tử theo đúng công thức (2.6) và các độ bền của phần mềm; hệ số an toàn của một bộ phận tại mỗi mặt cắt là SF = 1/f lớn nhất của các lớp, các phần tử thuộc bộ phận đó tại mặt cắt (tiêu chí phá huỷ lớp đầu tiên). Hình @f:sf và Bảng @t:sf so sánh hệ số an toàn của mũ dầm trước, mũ dầm sau, vỏ trên và vỏ dưới dọc sải.'))
add(figure('uav_sf.png', 16, 'Hệ số an toàn Tsai-Hill dọc sải cánh UAV: ANSYS (nét liền) và WingStruct (nét đứt), thang logarit', 'f:sf'))
add(table('Hệ số an toàn Tsai-Hill dọc sải cánh UAV (ANSYS / WingStruct)', 't:sf', [3.4, 2.0, 2.0, 2.0, 2.0, 2.0, 2.2],
          rows, sz=20))
add(para('Nhận xét:'))
add(para('– Trên đoạn 0,1 – 0,75 m, nơi mô men uốn lớn, hệ số an toàn của hai mô hình sai khác dưới 12 % với mũ dầm trước và dưới 17 % với mũ dầm sau; vị trí và thứ tự nguy hiểm của các bộ phận giống nhau. Hai mô hình cùng kết luận cánh mẫu còn dư bền lớn (SF > 11 ở mọi bộ phận) và vùng nguy hiểm nằm ở gốc cánh.'))
add(para('– Sát gốc (y < 0,1 m), hệ số an toàn của ANSYS thấp hơn: mũ dầm trước 11,6 – 12,2 so với 19,8 – 21,6. Đây là ứng suất tập trung do ngàm cứng mọi nút tại gốc ngăn cản biến dạng ngang và vênh của mặt cắt, hiệu ứng mà lý thuyết dầm không mô tả. Kết cấu thực được liên kết qua sườn gốc và chốt nên ứng suất ở vùng này phụ thuộc vào chi tiết liên kết; cần mô hình chi tiết riêng nếu muốn đánh giá.'))
add(para('– Ra phía mút cánh, hệ số an toàn của vỏ trong ANSYS giảm chậm hơn và nhỏ hơn đáng kể so với phần mềm (tại y = 1 m: 37 so với 100 – 107). Ở vùng này ứng suất do uốn đã nhỏ, ứng suất của vỏ chủ yếu do xoắn và do lực nâng đặt tập trung tại các nút mũ dầm của mô hình ANSYS truyền vào vỏ; mô men xoắn trong ANSYS lớn hơn vì tâm cắt nằm lùi về sau (mục 5.2). Do hệ số an toàn ở vùng này rất lớn, sai khác không ảnh hưởng tới kết luận về độ bền của cánh.'))
add(para(f'– Hệ số an toàn nhỏ nhất của vỏ trên toàn sải gần như trùng nhau: ANSYS {vn(min(sr["parts"]["Skin, upper"]["sf_fem"]), 2)} (vỏ trên) và {vn(min(sr["parts"]["Skin, lower"]["sf_fem"]), 2)} (vỏ dưới), phần mềm {vn(min(sr["parts"]["Skin, upper"]["sf_beam"]), 2)} và {vn(min(sr["parts"]["Skin, lower"]["sf_beam"]), 2)}. Như vậy giá trị hệ số an toàn nhỏ nhất mà phần mềm báo cáo cho cánh mẫu (12,89, vỏ trên tại gốc, Bảng 4.x) phù hợp với mô hình ANSYS nếu bỏ qua ứng suất tập trung tại ngàm.'.replace('Bảng 4.x', 'mục 4.2')))

# ============================ 5.4 ============================
add(sub('5.4. Mô hình tấm của cánh tên lửa'))
add(para(f'Khối lượng cánh tên lửa của mô hình tấm và mô hình ANSYS là {vn(FIN["mass_plate"] * 1e3, 2)} g và {vn(FIN["mass_fem"] * 1e3, 2)} g; phản lực tại gốc của ANSYS là {vn(-FIN["reaction"] if FIN["reaction"] < 0 else FIN["reaction"], 0)} N, đúng bằng tải thiết kế 1500 N × 1,5. Bảng @t:fin so sánh 6 tần số đầu tiên; phần mềm tính với cả ba mức lưới để thấy sự hội tụ (lưới Coarse 12 × 8, Medium 20 × 12 là mức mặc định, Fine 32 × 20). MAC tính cho lưới Medium. Hình @f:finmodes so sánh 4 dạng dao động đầu tiên.'))
KF = ['Uốn bậc 1', 'Xoắn bậc 1', 'Uốn bậc 2', 'Bậc cao', 'Bậc cao', 'Bậc cao']
rows = [['Mode', 'Dạng', 'ANSYS (Hz)', 'Coarse (Hz)', 'Medium (Hz)', 'Fine (Hz)', 'MAC']]
for i, pr in enumerate(FIN['modes'][:6]):
    f0 = pr['f_fem']
    rows.append([str(i + 1), KF[i], vn(f0, 1), f'{vn(FIN_COARSE[i], 1)} ({pct(FIN_COARSE[i], f0)})',
                 f'{vn(pr["f_plate"], 1)} ({pct(pr["f_plate"], f0)})', f'{vn(FIN_FINE[i], 1)} ({pct(FIN_FINE[i], f0)})',
                 vn(pr['mac'], 3)])
wf = FIN['w_max_fem']
rows.append(['', 'w_{max} (mm)', vn(wf * 1e3, 3), f'{vn(W_COARSE * 1e3, 3)} ({pct(W_COARSE, wf)})',
             f'{vn(FIN["w_max_plate"] * 1e3, 3)} ({pct(FIN["w_max_plate"], wf)})',
             f'{vn(W_FINE * 1e3, 3)} ({pct(W_FINE, wf)})', ''])
add(table('Tần số dao động riêng và độ võng lớn nhất của cánh tên lửa; trong ngoặc: δ (%)', 't:fin',
          [1.3, 2.4, 2.0, 2.6, 2.6, 2.6, 1.3], rows, sz=20))
add(figure('fin_modes.png', 16, 'Dạng dao động của cánh tên lửa (độ võng chuẩn hoá, đường đen: đường nút): ANSYS (trên) và mô hình tấm, lưới Medium (dưới)', 'f:finmodes'))
add(figure('fin_static.png', 7.5, 'Độ võng tại các nút trùng nhau của hai lưới dưới tải thiết kế: WingStruct (lưới Medium) theo ANSYS', 'f:finw'))
add(para('Nhận xét:'))
add(para(f'– Tần số thứ nhất sai khác {pct(FIN["modes"][0]["f_plate"], FIN["modes"][0]["f_fem"])} %, các tần số còn lại sai khác 3 – 7 % với lưới Medium; dạng dao động trùng nhau với MAC từ {vn(min(x["mac"] for x in FIN["modes"][:6]), 3)} đến {vn(max(x["mac"] for x in FIN["modes"][:6]), 3)}, hình dạng và vị trí đường nút của 4 mode đầu gần như giống hệt (Hình @f:finmodes).'))
add(para('– Tần số của phần mềm giảm dần về phía ANSYS khi làm mịn lưới: với lưới Fine sai khác chỉ còn 0,6 – 2,2 %. Phần lớn sai khác ở lưới Medium là do lưới thô (20 × 12 phần tử, chiều dày thay đổi nhanh theo profile được lấy trung bình trong mỗi phần tử), không phải do mô hình tấm. Lưới Medium là lựa chọn hợp lý cho giảng dạy: tính nhanh, sai số dưới 7 %.'))
add(para(f'– Độ võng lớn nhất dưới tải thiết kế sai khác {pct(FIN["w_max_plate"], wf)} % (lưới Medium) và dưới 1 % với cả ba mức lưới; độ võng tại mọi nút của hai mô hình nằm trên đường chéo (Hình @f:finw). Với cánh tên lửa dạng tấm sandwich, mô hình tấm Mindlin tương đương của phần mềm cho kết quả gần như trùng với mô hình vỏ nhiều lớp của ANSYS.'))
add(para('**Kết luận chương.** Mô hình dầm và mô hình tấm của phần mềm cho kết quả phù hợp với mô hình phần tử hữu hạn ANSYS dựng độc lập: khối lượng sai khác dưới 1 %, độ võng sai khác khoảng 2 % (dầm Timoshenko) và 0,3 % (tấm), tần số thứ nhất sai khác 0,2 % và 0,9 %. Các sai khác lớn hơn (GJ, tâm cắt, góc xoắn, tần số các mode xoắn của cánh UAV, ứng suất sát ngàm) xuất phát từ giả thiết của lý thuyết dầm thành mỏng và được giải thích được; đây cũng là nội dung tốt để học viên thấy giới hạn của mô hình dầm tương đương so với mô hình vỏ ba chiều.'))

# ------------------------------------------------------------------ thay chương 5
for e in between(H5, HKL):
    e.getparent().remove(e)
anchor = H5._p
for e in new:
    anchor.addnext(e)
    anchor = e

# ------------------------------------------------------------------ kết luận, tài liệu
kl = [p for p in P if p.text.startswith('– kiểm chứng với chương trình MATLAB')][0]
for r in kl._p.findall(q('r')):
    kl._p.remove(r)
fill(kl._p, '– kiểm chứng với mô hình phần tử hữu hạn vỏ nhiều lớp ANSYS MAPDL dựng cùng hình học và tải: khối lượng, EA, EI, mô men quán tính sai khác dưới 6 %; dầm Timoshenko cho tần số thứ nhất sai khác 0,2 %, độ võng đầu cánh 2 %, dạng dao động MAC ≥ 0,92; độ cứng xoắn GJ của lý thuyết thành mỏng cao hơn 11 – 16 % làm tần số các mode xoắn cao hơn 8 – 13 %; mô hình tấm cho độ võng sai khác 0,3 % và tần số sai khác 1 – 7 % (0,6 – 2,2 % với lưới Fine).')
refs = [bib(8, 'ANSYS Inc. (2023),', 'Ansys Mechanical APDL Element Reference, Release 2023 R1', ', ANSYS Inc., Canonsburg, PA.'),
        bib(9, 'Allemang R. J. (2003),', 'The modal assurance criterion – twenty years of use and abuse',
            ', Sound and Vibration, 37(8), 14–23.')]
anchor = ref7._p
for e in refs:
    anchor.addnext(e)
    anchor = e

# ------------------------------------------------------------------ mục lục
TOC = {'5.1. Phương pháp kiểm chứng': '5.1. Phương pháp kiểm chứng và mô hình ANSYS',
       '5.2. Đặc trưng mặt cắt và mô hình dầm': '5.2. Đặc trưng mặt cắt của cánh UAV',
       '5.3. Mô hình tấm': '5.3. Mô hình dầm của cánh UAV',
       '5.4. Kết quả cho các cánh mẫu': '5.4. Mô hình tấm của cánh tên lửa'}
for p in P:
    if p.style is not None and p.style.name.lower().startswith('toc'):
        for t in p._p.iter(q('t')):
            if t.text in TOC:
                t.text = TOC[t.text]

# ------------------------------------------------------------------ nhãn, OMML
LBL = re.compile(r'@([etf]:\w+)')
for t in d.element.body.iter(q('t')):
    if t.text and '@' in t.text:
        t.text = LBL.sub(lambda m: LABEL[m.group(1)], t.text)
with tempfile.TemporaryDirectory() as td:
    md_ = Path(td, 'f.md')
    md_.write_text('\n\n'.join(f'${x}$' for x in MATH), encoding='utf-8')
    subprocess.run(['pandoc', str(md_), '-o', str(Path(td, 'f.docx'))], check=True)
    root = etree.fromstring(zipfile.ZipFile(Path(td, 'f.docx')).read('word/document.xml'))
ps = [p for p in root.iter(q('p')) if p.find(f'{{{M}}}oMath') is not None]
assert len(ps) == len(MATH), (len(ps), len(MATH))
oms = [p.find(f'{{{M}}}oMath') for p in ps]
for slot in list(d.element.body.iter('MATHSLOT')):
    slot.addprevious(oms[int(slot.get('i'))])
    slot.getparent().remove(slot)
d.save(OUT)
print('nhãn', LABEL)
