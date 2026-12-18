"""Báo cáo LamiCalc: viết lại mục 2.5 (theo Ersoy 2013, mục 3.1), 2.6, chương 5, kết luận, tài liệu tham khảo.
python build2.py DOCX_GOC DOCX_RA FIGDIR   (DOCX_GOC: bản trước khi sửa mục 2.5, commit c2cdb36)"""
import copy, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
import docx
from docx.shared import Cm
from lxml import etree
SRC, OUT, FIG = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
q = lambda t: f'{{{W}}}{t}'
XS = '{http://www.w3.org/XML/1998/namespace}space'
d = docx.Document(SRC)
P = d.paragraphs
def heading(prefix):
    r = [p for p in P if p.text.startswith(prefix) and p.style is not None and p.style.name.startswith('Heading')]
    assert len(r) == 1, (prefix, len(r)); return r[0]
H25, H26, H3 = heading('2.5. Lý thuyết tấm nhiều lớp cổ điển'), heading('2.6. Tiêu chuẩn phá huỷ'), heading('CHƯƠNG 3')
H5, HKL, HTL = heading('CHƯƠNG 5'), heading('KẾT LUẬN'), heading('TÀI LIỆU THAM KHẢO')
def between(a, b):
    out = []; e = a._p.getnext()
    while e is not b._p: out.append(e); e = e.getnext()
    return out
body25 = between(H25, H26)
tpl_text = copy.deepcopy(body25[0].find(q('pPr')))
tpl_eq = copy.deepcopy(body25[1].find(q('pPr')))
pic_p = [p for p in P if p._p.find('.//' + q('drawing')) is not None][0]
tpl_pic = copy.deepcopy(pic_p._p.find(q('pPr')))
cap_p = [p for p in P if p.text.startswith('Hình 4.1.')][0]
tpl_cap = copy.deepcopy(cap_p._p.find(q('pPr')))
cap_rpr_b, cap_rpr_i = [copy.deepcopy(r.find(q('rPr'))) for r in cap_p._p.findall(q('r'))]
tcap_p = [p for p in P if p.text.startswith('Bảng 5.1.')][0]
tpl_tcap = copy.deepcopy(tcap_p._p.find(q('pPr')))
tcap_b, tcap_i = [copy.deepcopy(r.find(q('rPr'))) for r in tcap_p._p.findall(q('r'))]
tbl0 = d.tables[[i for i, t in enumerate(d.tables) if t.cell(0, 0).text == 'Đại lượng'][0]]._tbl
tpl_tblpr = copy.deepcopy(tbl0.find(q('tblPr')))
tpl_cellp = copy.deepcopy(tbl0.find('.//' + q('p')).find(q('pPr')))
ref5 = [p for p in P if p.text.startswith('[5]')][0]
hang = [p for p in body25 if p.xpath('string(.)').startswith('Hằng số kỹ thuật')][0]

def rpr(bold=False, va=None, ital=False, sz=None):
    r = etree.Element(q('rPr'))
    f = etree.SubElement(r, q('rFonts'))
    for a in ('ascii', 'hAnsi', 'eastAsia'): f.set(q(a), 'Times New Roman')
    if bold: etree.SubElement(r, q('b'))
    if ital: etree.SubElement(r, q('i'))
    if sz: etree.SubElement(r, q('sz')).set(q('val'), str(sz))
    if va: etree.SubElement(r, q('vertAlign')).set(q('val'), va)
    return r
def run(text, rp=None, **kw):
    r = etree.Element(q('r')); r.append(copy.deepcopy(rp) if rp is not None else rpr(**kw))
    t = etree.SubElement(r, q('t')); t.text = text; t.set(XS, 'preserve')
    return r
MATH = []
def mathslot(latex):
    MATH.append(latex); e = etree.Element('MATHSLOT'); e.set('i', str(len(MATH) - 1)); return e
TOKEN = re.compile(r'(\$[^$]+\$|\*\*[^*]+\*\*|_\{[^}]*\}|\^\{[^}]*\}|//[^/]+//)')
def fill(p, text, base=None, sz=None, allbold=False):
    """markup: $latex$, **đậm**, //nghiêng//, _{chỉ số dưới}, ^{chỉ số trên}"""
    for tok in TOKEN.split(text):
        if not tok: continue
        if tok.startswith('$'): p.append(mathslot(tok[1:-1])); continue
        bold = tok.startswith('**'); ital = tok.startswith('//')
        va = 'subscript' if tok.startswith('_{') else 'superscript' if tok.startswith('^{') else None
        s = tok[2:-2] if (bold or ital) else tok[2:-1] if va else tok
        if base is not None:
            rp = copy.deepcopy(base)
            if bold and rp.find(q('b')) is None: rp.insert(1, etree.Element(q('b')))
            if va: etree.SubElement(rp, q('vertAlign')).set(q('val'), va)
            p.append(run(s, rp))
        else: p.append(run(s, bold=bold or allbold, ital=ital, va=va, sz=sz))
    return p
def para(text, ppr=None):
    p = etree.Element(q('p')); p.append(copy.deepcopy(ppr if ppr is not None else tpl_text))
    return fill(p, text)
LABEL = {}
NEQ = {2: 10, 5: 0}
def eq(latex, label=None, ch=2):
    NEQ[ch] += 1; num = f'{ch}.{NEQ[ch]}'
    if label: LABEL[label] = num
    p = etree.Element(q('p')); p.append(copy.deepcopy(tpl_eq))
    r = etree.SubElement(p, q('r')); r.append(rpr()); etree.SubElement(r, q('tab'))
    p.append(mathslot(latex))
    r = etree.SubElement(p, q('r')); r.append(rpr()); etree.SubElement(r, q('tab'))
    t = etree.SubElement(r, q('t')); t.text = f'({num})'
    return p
NFIG = {2: 0, 5: 0}
def figure(png, width_cm, caption, label, ch=2):
    NFIG[ch] += 1; LABEL[label] = f'{ch}.{NFIG[ch]}'
    tmp = d.add_paragraph(); tmp.add_run().add_picture(str(FIG / png), width=Cm(width_cm))
    pp = tmp._p; pp.getparent().remove(pp)
    old = pp.find(q('pPr'))
    if old is not None: pp.remove(old)
    pp.insert(0, copy.deepcopy(tpl_pic))
    c = etree.Element(q('p')); c.append(copy.deepcopy(tpl_cap))
    c.append(run(f'Hình {LABEL[label]}. ', cap_rpr_b))
    fill(c, caption, base=cap_rpr_i)
    return [pp, c]
NTAB = [0]
def table(caption, label, widths_cm, rows, head_rows=1, sz=24):
    NTAB[0] += 1; LABEL[label] = f'5.{NTAB[0]}'
    c = etree.Element(q('p')); c.append(copy.deepcopy(tpl_tcap))
    c.append(run(f'Bảng {LABEL[label]}. ', tcap_b)); fill(c, caption, base=tcap_i)
    tbl = etree.Element(q('tbl')); tbl.append(copy.deepcopy(tpl_tblpr))
    g = etree.SubElement(tbl, q('tblGrid'))
    tw = [round(w * 567) for w in widths_cm]
    for w in tw: etree.SubElement(g, q('gridCol')).set(q('w'), str(w))
    for i, row in enumerate(rows):
        tr = etree.SubElement(tbl, q('tr'))
        if i < head_rows:
            trp = etree.SubElement(tr, q('trPr')); etree.SubElement(trp, q('tblHeader'))
        for j, (cell, w) in enumerate(zip(row, tw)):
            tc = etree.SubElement(tr, q('tc')); tcp = etree.SubElement(tc, q('tcPr'))
            x = etree.SubElement(tcp, q('tcW')); x.set(q('type'), 'dxa'); x.set(q('w'), str(w))
            etree.SubElement(tcp, q('vAlign')).set(q('val'), 'center')
            for line in str(cell).split('\n'):
                p = etree.SubElement(tc, q('p')); pr = copy.deepcopy(tpl_cellp)
                pr.find(q('jc')).set(q('val'), 'left' if (j == 0 and i >= head_rows) else 'center')
                p.append(pr)
                fill(p, line, sz=sz, allbold=i < head_rows)
    after = etree.Element(q('p')); after.append(copy.deepcopy(tpl_text))
    return [c, tbl, after]
def bib(n, authors, title, rest):
    p = copy.deepcopy(ref5._p)
    for r in p.findall(q('r')): p.remove(r)
    r = etree.Element(q('r')); r.append(rpr()); t = etree.SubElement(r, q('t')); t.text = f'[{n}]'
    etree.SubElement(r, q('tab')); t2 = etree.SubElement(r, q('t')); t2.text = authors + ' '; t2.set(XS, 'preserve')
    p.append(r); p.append(run(title, ital=True)); p.append(run(rest))
    return p

TB, TE = r'\begin{Bmatrix}', r'\end{Bmatrix}'
V = lambda *xs: TB + r'\\'.join(xs) + TE
MAT3 = lambda s, sym=True: r'\begin{bmatrix}%s_{11}&%s_{12}&%s_{16}\\%s_{12}&%s_{22}&%s_{26}\\%s_{16}&%s_{26}&%s_{66}\end{bmatrix}' % ((s,) * 9)
new = []
add = lambda *xs: [new.extend(x if isinstance(x, list) else [x]) for x in xs]

# ============================ 2.5 ============================
add(para('Lý thuyết tấm cổ điển (Classical Lamination Theory – CLT) áp dụng cho tấm gồm nhiều lớp composite xếp chồng lên nhau, mỗi lớp có chiều dày và góc đặt sợi θ riêng (Hình 2.1). Phần này trình bày các phương trình cơ bản của CLT theo trình tự trong [3], [9].'))
add(figure('fig_stack.png', 11.5, 'Các lớp của tấm; góc đặt sợi θ đo từ trục x của tấm tới phương sợi', 'f:stack'))
add(para('**Các giả thiết.** CLT dựa trên ba giả thiết:'))
add(para('– trạng thái ứng suất phẳng: không có lực tác dụng lên mặt trên và mặt dưới của các lớp, các ứng suất σ_{z}, τ_{zx}, τ_{zy} coi như bằng không trên toàn bộ chiều dày lớp; chỉ còn các ứng suất σ_{x}, σ_{y}, τ_{xy} trong mặt phẳng lớp;'))
add(para('– các lớp dính chặt tuyệt đối với nhau: chuyển vị liên tục qua mặt phân cách, các lớp không trượt tương đối với nhau;'))
add(para('– giả thiết Kirchhoff – Love: pháp tuyến của mặt trung bình vẫn thẳng, vuông góc với mặt trung bình và không đổi chiều dài sau biến dạng.'))
add(para('**Toạ độ z.** Hệ trục x, y của tấm nằm trên mặt trung bình, trục z vuông góc với mặt tấm. Toạ độ z đo từ mặt trung bình, nên tấm dày h chiếm khoảng −h/2 ≤ z ≤ h/2. Các lớp được đánh số từ dưới lên; lớp thứ k nằm giữa mặt dưới z_{k−1} và mặt trên z_{k}, chiều dày lớp t_{k} = z_{k} − z_{k−1} (Hình 2.2a). Ví dụ tấm [0/90]_{s} gồm 4 lớp, mỗi lớp dày 0,25 mm, có z_{0} = −0,50; z_{1} = −0,25; z_{2} = 0; z_{3} = 0,25 và z_{4} = 0,50 mm (Hình 2.2b). Phần mềm tự tính các toạ độ này từ bảng xếp lớp.'))
add(figure('fig_z.png', 16, 'Toạ độ z của các mặt phân cách lớp: a) tấm n lớp; b) tấm [0/90]_{s} dày 1 mm', 'f:z'))
add(para('**Ứng suất trong lớp.** Gọi ε^{0} là biến dạng màng của mặt trung bình và κ là độ cong của mặt trung bình. Theo giả thiết Kirchhoff – Love, biến dạng tại điểm có toạ độ z bằng ε^{0} + zκ, và ứng suất trong lớp thứ k là:'))
add(eq(r'\sigma^{(k)}=\bar{Q}^{(k)}\varepsilon=\bar{Q}^{(k)}\left(\varepsilon^0+z\,\kappa\right)', 'e:sk'))
add(para('trong đó:'))
add(eq(r'\sigma^{(k)}=' + V(r'\sigma_x', r'\sigma_y', r'\tau_{xy}') + r'^{(k)},\quad\varepsilon^0=' + V(r'\varepsilon_x^0', r'\varepsilon_y^0', r'\gamma_{xy}^0') + r',\quad\kappa=' + V(r'\kappa_x', r'\kappa_y', r'\kappa_{xy}') + '=' + V(r'-\dfrac{\partial^2w}{\partial x^2}', r'-\dfrac{\partial^2w}{\partial y^2}', r'-2\dfrac{\partial^2w}{\partial x\,\partial y}'), 'e:vec'))
add(para('với w là độ võng của mặt trung bình. Như vậy biến dạng thay đổi tuyến tính theo z trên toàn bộ chiều dày tấm, còn ứng suất chỉ tuyến tính trong từng lớp và nhảy bậc tại mặt phân cách giữa các lớp vì mỗi lớp có ma trận độ cứng Q̄ khác nhau (Hình 2.3). Lớp 0° có độ cứng theo phương x lớn nên chịu phần lớn ứng suất.'))
add(figure('fig_dist.png', 14, 'Biến dạng ε_{x} và ứng suất σ_{x} theo chiều dày tấm [0/90]_{s} carbon/epoxy chịu mô men uốn M_{x} = 10 N·m/m', 'f:dist'))
add(para('**Ma trận độ cứng của lớp.** Trong hệ trục vật liệu của lớp (trục 1 dọc sợi, trục 2 ngang sợi), quan hệ ứng suất – biến dạng được viết qua ma trận độ cứng Q của lớp:'))
add(eq(V(r'\sigma_1', r'\sigma_2', r'\tau_{12}') + r'=\begin{bmatrix}Q_{11}&Q_{12}&0\\Q_{12}&Q_{22}&0\\0&0&Q_{66}\end{bmatrix}' + V(r'\varepsilon_1', r'\varepsilon_2', r'\gamma_{12}'), 'e:Q'))
add(para('Các thành phần của ma trận Q tính từ hằng số kỹ thuật của lớp (mục 2.1):'))
FR = lambda a: r'\frac{%s}{1-\nu_{12}\nu_{21}}' % a
add(eq(r'Q_{11}=' + FR('E_1') + r',\quad Q_{22}=' + FR('E_2') + r',\quad Q_{12}=' + FR(r'\nu_{12}E_2') + '=' + FR(r'\nu_{21}E_1') + r',\quad Q_{66}=G_{12}', 'e:Qij'))
add(para('trong đó ν_{21} = ν_{12}E_{2}/E_{1}. Lớp đặt lệch góc θ so với trục x của tấm có ma trận độ cứng trong hệ trục x – y của tấm là ma trận Q̄ đầy đủ 3 × 3:'))
add(eq(r'\bar{Q}^{(k)}=\begin{bmatrix}\bar{Q}_{11}&\bar{Q}_{12}&\bar{Q}_{16}\\\bar{Q}_{12}&\bar{Q}_{22}&\bar{Q}_{26}\\\bar{Q}_{16}&\bar{Q}_{26}&\bar{Q}_{66}\end{bmatrix}', 'e:Qb'))
add(para('với các thành phần tính trực tiếp từ Q_{ij} và góc θ (m = cos θ, n = sin θ):'))
add(eq(r'\begin{array}{l}\bar{Q}_{11}=Q_{11}m^4+2\left(Q_{12}+2Q_{66}\right)m^2n^2+Q_{22}n^4\\'
       r'\bar{Q}_{12}=\left(Q_{11}+Q_{22}-4Q_{66}\right)m^2n^2+Q_{12}\left(m^4+n^4\right)\\'
       r'\bar{Q}_{22}=Q_{11}n^4+2\left(Q_{12}+2Q_{66}\right)m^2n^2+Q_{22}m^4\\'
       r'\bar{Q}_{16}=\left(Q_{11}-Q_{12}-2Q_{66}\right)m^3n+\left(Q_{12}-Q_{22}+2Q_{66}\right)mn^3\\'
       r'\bar{Q}_{26}=\left(Q_{11}-Q_{12}-2Q_{66}\right)mn^3+\left(Q_{12}-Q_{22}+2Q_{66}\right)m^3n\\'
       r'\bar{Q}_{66}=\left(Q_{11}+Q_{22}-2Q_{12}-2Q_{66}\right)m^2n^2+Q_{66}\left(m^4+n^4\right)\end{array}', 'e:Qbij'))
add(para('Các công thức (@e:Qbij) là dạng khai triển của phép quay ma trận $\\bar{Q}=T^{-1}QRTR^{-1}$ trong nhiều giáo trình [4], với T là ma trận quay ứng suất và R là ma trận Reuter (dùng để chuyển giữa biến dạng trượt kỹ thuật γ_{12} và biến dạng trượt tenxơ γ_{12}/2). Viết trực tiếp theo θ như (@e:Qbij) cho cùng kết quả nhưng gọn hơn, nên báo cáo không cần đưa ma trận Reuter vào. Khi θ = 0 thì Q̄ = Q; Q̄_{16}, Q̄_{26} khác không với mọi góc θ không phải 0° hay 90°.'))
add(para('**Nội lực và ma trận độ cứng tấm.** Lấy tích phân ứng suất theo chiều dày được lực màng N (N/m) và mô men M (N·m/m) trên một đơn vị chiều dài cạnh tấm:'))
add(eq(r'N=' + V('N_x', 'N_y', 'N_{xy}') + r'=\int_{-h/2}^{h/2}' + V(r'\sigma_x', r'\sigma_y', r'\tau_{xy}') + r'dz=A\,\varepsilon^0+B\,\kappa', 'e:N'))
add(eq(r'M=' + V('M_x', 'M_y', 'M_{xy}') + r'=\int_{-h/2}^{h/2}' + V(r'\sigma_x', r'\sigma_y', r'\tau_{xy}') + r'z\,dz=B\,\varepsilon^0+D\,\kappa', 'e:M'))
add(para('trong đó A, B, D là các ma trận đối xứng 3 × 3:'))
add(eq(r'A=' + MAT3('A') + r',\quad B=' + MAT3('B') + r',\quad D=' + MAT3('D'), 'e:ABDm'))
add(para('Với tấm n lớp, tích phân trở thành tổng theo các lớp:'))
add(eq(r'A_{ij}=\sum_{k=1}^{n}\left(\bar{Q}_{ij}\right)^{(k)}\left(z_k-z_{k-1}\right)', 'e:A'))
add(eq(r'B_{ij}=\frac{1}{2}\sum_{k=1}^{n}\left(\bar{Q}_{ij}\right)^{(k)}\left(z_k^2-z_{k-1}^2\right)', 'e:B'))
add(eq(r'D_{ij}=\frac{1}{3}\sum_{k=1}^{n}\left(\bar{Q}_{ij}\right)^{(k)}\left(z_k^3-z_{k-1}^3\right)', 'e:D'))
add(para('Mỗi lớp đóng góp vào A theo chiều dày z_{k} − z_{k−1}, không phụ thuộc vị trí của lớp. Đóng góp vào B tỷ lệ với z_{k}^{2} − z_{k−1}^{2}, dương với lớp nằm trên và âm với lớp nằm dưới mặt trung bình, nên hai lớp giống nhau đặt đối xứng qua mặt trung bình triệt tiêu nhau. Đóng góp vào D tỷ lệ với z_{k}^{3} − z_{k−1}^{3}, tăng rất nhanh theo khoảng cách tới mặt trung bình. Ghép (@e:N) và (@e:M) được quan hệ giữa nội lực và biến dạng của mặt trung bình:'))
add(eq(V('N', 'M') + r'=\begin{bmatrix}A&B\\B&D\end{bmatrix}' + V(r'\varepsilon^0', r'\kappa'), 'e:ABD'))
add(para('**Biến dạng và ứng suất khi biết nội lực.** Nghịch đảo (@e:ABD) được biến dạng màng và độ cong của mặt trung bình theo nội lực [9]:'))
add(eq(V(r'\varepsilon^0', r'\kappa') + r"=\begin{bmatrix}A'&B'\\C'&D'\end{bmatrix}" + V('N', 'M'), 'e:inv'))
add(para('với các ma trận trung gian:'))
add(eq(r"\begin{array}{ll}A^{*}=A^{-1},&A'=A^{*}-B^{*}D^{*-1}C^{*},\\B^{*}=-A^{-1}B,\quad&B'=B^{*}D^{*-1},\\C^{*}=BA^{-1},&C'=-D^{*-1}C^{*}=B'^{\mathrm{T}},\\D^{*}=D-BA^{-1}B,\quad&D'=D^{*-1}\end{array}", 'e:star'))
add(para('Thay vào (@e:sk) được ứng suất trong lớp thứ k theo nội lực tác dụng lên tấm, trong đó I là ma trận đơn vị 3 × 3:'))
add(eq(r"\sigma^{(k)}=\bar{Q}^{(k)}\begin{bmatrix}I&zI\end{bmatrix}\begin{bmatrix}A'&B'\\C'&D'\end{bmatrix}" + V('N', 'M'), 'e:sNM'))
add(para('Khi tấm đối xứng (B = 0), các công thức trên trở về A′ = A^{−1}, D′ = D^{−1}, B′ = C′ = 0: lực màng chỉ gây biến dạng màng và mô men chỉ gây độ cong. Ứng suất từ (@e:sNM) được đổi sang hệ trục vật liệu của lớp để kiểm tra bền theo mục 2.6.'))
# --- ý nghĩa A, B, D ---
add(para('**Ý nghĩa của các ma trận A, B, D.** Mỗi thành phần của ma trận độ cứng (@e:ABD) cho biết một thành phần nội lực gây ra dạng biến dạng nào. Hình 2.4 (vẽ lại theo ý tưởng của [8]) minh hoạ các thành phần trong hàng thứ nhất (lực kéo N_{x}) và hàng thứ tư (mô men uốn M_{x}) của ma trận: thành phần được khoanh tròn khác không thì tấm có dạng biến dạng vẽ ở đầu mũi tên.'))
add(figure('fig_ABDmap.png', 16, 'Ý nghĩa các thành phần của ma trận độ cứng tấm: hàng N_{x} (trên) và hàng M_{x} (dưới); vẽ lại theo [8]', 'f:map'))
add(para('– **A** (N/m) – độ cứng màng: quan hệ giữa lực màng và biến dạng màng. A_{11} cho biết lực kéo N_{x} làm tấm giãn dài theo phương x (N_{x} → ε_{x}); A_{12} gây co ngang theo phương y; A_{16} (và A_{26}) làm lực kéo gây thêm biến dạng trượt, tấm hình chữ nhật biến thành hình bình hành (N_{x} → γ_{xy}). A_{16} = A_{26} = 0 khi tấm cân bằng, tức là mỗi lớp +θ đều có một lớp −θ cùng vật liệu và chiều dày.'))
add(para('– **B** (N) – độ cứng tương tác màng – uốn: liên kết lực màng với độ cong và mô men với biến dạng màng. Đây là ma trận thể hiện rõ nhất tính dị hướng của tấm composite: tấm kim loại đồng nhất luôn có B = 0, còn với tấm composite chỉ cần đổi thứ tự xếp lớp là B khác không và lực kéo trong mặt phẳng làm tấm cong vênh, giống như tấm lưỡng kim bị uốn cong khi nung nóng. Ý nghĩa của từng thành phần:'))
add(para('+ B_{11}, B_{22}: lực kéo N_{x} (N_{y}) gây độ cong κ_{x} (κ_{y}), tức là kéo làm tấm uốn cong theo chính phương kéo; ngược lại, mô men M_{x} gây giãn dài ε_{x} (Hình 2.4, N_{x} → κ_{x} và M_{x} → ε_{x});'))
add(para('+ B_{12}: lực kéo N_{x} gây độ cong theo phương vuông góc κ_{y}, và N_{y} gây κ_{x};'))
add(para('+ B_{16}, B_{26}: lực màng N_{x}, N_{y} gây xoắn tấm (độ cong xoắn κ_{xy}); ngược lại, mô men uốn M_{x} gây biến dạng trượt γ_{xy} (Hình 2.4, N_{x} → κ_{xy} và M_{x} → γ_{xy});'))
add(para('+ B_{66}: lực trượt N_{xy} gây xoắn κ_{xy}, và mô men xoắn M_{xy} gây biến dạng trượt γ_{xy}.'))
add(para('Hình 2.5 là ví dụ tính bằng (@e:A) – (@e:ABD) cho ba tấm cùng gồm 4 lớp carbon/epoxy (E_{1} = 140 GPa, E_{2} = 10 GPa, G_{12} = 5 GPa, ν_{12} = 0,3, mỗi lớp dày 0,25 mm) cùng chịu kéo N_{x}, chỉ khác nhau thứ tự xếp lớp; biến dạng trên hình được phóng đại để dễ quan sát. Tấm đối xứng [0/90]_{s} có B = 0 nên chỉ giãn dài; tấm không đối xứng [0_{2}/90_{2}] chỉ có B_{11} = −B_{22} ≠ 0 nên vừa giãn vừa uốn cong; tấm phản đối xứng [−45_{2}/45_{2}] chỉ có B_{16} = B_{26} ≠ 0 nên vừa giãn vừa xoắn.'))
add(figure('fig_B.png', 14, 'Ảnh hưởng của ma trận B – ba tấm cùng 4 lớp, cùng chịu kéo N_{x}: a) [0/90]_{s} đối xứng, B = 0; b) [0_{2}/90_{2}] không đối xứng, B_{11} ≠ 0; c) [−45_{2}/45_{2}] phản đối xứng, B_{16} ≠ 0', 'f:B'))
add(para('Với N_{x} = 100 kN/m (ứng suất trung bình 100 MPa), tấm [0_{2}/90_{2}] dày 1 mm có độ cong κ_{x} ≈ 7,9 m^{−1}, trong khi tấm [0/90]_{s} có cùng vật liệu và cùng số lớp vẫn phẳng. Vì vậy khi thiết kế thường chọn xếp lớp đối xứng để B = 0, tránh cong vênh khi chịu tải cũng như khi đóng rắn (do co ngót nhiệt). Trang tấm nhiều lớp của phần mềm nhận xét trực tiếp tấm đang xét có đối xứng (B = 0) hay không.'))
add(para('– **D** (N·m) – độ cứng uốn: quan hệ giữa mô men uốn, xoắn và độ cong. D_{11} cho biết mô men M_{x} làm tấm uốn cong theo phương x (M_{x} → κ_{x}); D_{12} gây cong theo phương vuông góc (M_{x} → κ_{y}, hiệu ứng Poisson khi uốn, làm mặt tấm có dạng yên ngựa); D_{16}, D_{26} làm mô men uốn gây thêm xoắn (M_{x} → κ_{xy}). Khác với A_{16}, A_{26}, các thành phần D_{16}, D_{26} vẫn khác không ở tấm cân bằng đối xứng như [±45]_{s}, vì lớp +45° và −45° nằm ở khoảng cách khác nhau tới mặt trung bình. Các lớp xa mặt trung bình đóng góp nhiều nhất vào D; đây là cơ sở của kết cấu sandwich.'))
add(hang, eq(r'E_x=\frac{1}{ha_{11}},\quad E_y=\frac{1}{ha_{22}},\quad G_{xy}=\frac{1}{ha_{66}},\quad\nu_{xy}=-\frac{a_{12}}{a_{11}}', 'e:eng'))
add(para('Các hằng số này mô tả độ cứng màng trung bình của tấm. Với tấm không đối xứng (B ≠ 0), (@e:eng) bỏ qua tương tác màng – uốn nên tấm thực tế mềm hơn; khi đó có thể thay a bằng A′ trong (@e:star) (xem mục 5.3).'))
for e in body25:
    if e is not hang: e.getparent().remove(e)
anchor = H25._p
for e in new: anchor.addnext(e); anchor = e

# ============================ 2.6 ============================
th_eq = H26._p.getnext().getnext()
assert th_eq.find('.//' + f'{{{M}}}oMath') is not None
th_new = eq(r'f=\sqrt{\frac{\sigma_1^2}{X^2}-\frac{\sigma_1\sigma_2}{X^2}+\frac{\sigma_2^2}{Y^2}+\frac{\tau_{12}^2}{S^2}}', 'e:th')
th_eq.addprevious(th_new); th_eq.getparent().remove(th_eq)
after = th_new.getnext()
assert after.xpath('string(.)').startswith('trong đó X = XT')
seq = [para('trong đó X = X_{T} hoặc X_{C}, Y = Y_{T} hoặc Y_{C} tuỳ theo dấu của ứng suất; σ_{1}, σ_{2}, τ_{12} là ứng suất trong hệ trục vật liệu của lớp, nhận được từ (@e:sNM). Lớp bị phá huỷ khi f ≥ 1. Khi viết dưới dạng căn bậc hai như (@e:th), f tỷ lệ bậc nhất với tải, nên hệ số an toàn của lớp là SF = 1/f: tải tăng lên SF lần thì lớp bắt đầu bị phá huỷ.'),
       para('Phần mềm dùng tiêu chí phá huỷ lớp đầu tiên (First Ply Failure – FPF): tấm được coi là bị phá huỷ ngay khi có một lớp bất kỳ trong tấm đạt f ≥ 1. Hệ số an toàn của tấm là hệ số an toàn nhỏ nhất trong các lớp:'),
       eq(r'SF=\min_{k=1\ldots n}\frac{1}{f_k}', 'e:sf'),
       para('Đây là tiêu chí thận trọng: trong thực tế, sau khi lớp đầu tiên bị nứt nền, các lớp còn lại vẫn có thể chịu thêm tải cho đến khi lớp cuối cùng bị phá huỷ (Last Ply Failure – LPF); phần mềm không tính giai đoạn này. Tiêu chí FPF cũng được dùng để xác định độ bền của lớp vải đan (mục 2.3): với mỗi trạng thái ứng suất đơn vị, độ bền của lớp vải là tải nhỏ nhất làm một trong hai lớp UD [0/90] đạt f = 1.')]
for e in seq: after.addprevious(e)
after.getparent().remove(after)

# ============================ CHƯƠNG 5 ============================
for e in between(H5, HKL): e.getparent().remove(e)
H2 = [p for p in P if p.text.startswith('5.') and p.style is not None and p.style.name.startswith('Heading')]
def sub(title):
    h = copy.deepcopy(H2[0]._p)
    ts = h.findall('.//' + q('t')); ts[0].text = title
    for t in ts[1:]: t.text = ''
    return h
ch5 = []
add5 = lambda *xs: [ch5.extend(x if isinstance(x, list) else [x]) for x in xs]
add5(sub('5.1. Phương pháp kiểm chứng'))
add5(para('Kết quả của phần mềm được kiểm chứng ở hai mức. Mức thứ nhất là bộ kiểm thử tự động gồm 75 bài kiểm tra, chạy lại sau mỗi lần cập nhật mã nguồn trên cả Linux và Windows: đặc trưng lớp được so với kết quả tính bằng MATLAB theo cùng công thức (sai khác nhỏ hơn 0,1 %); ma trận A, B, D của 150 cách xếp lớp ngẫu nhiên (gồm cả tấm không đối xứng, không cân bằng và tấm có lõi foam dày) được so với lời giải CLT độc lập (sai khác tương đối không quá 10^{−6}); các tính chất lý thuyết như tấm đối xứng có B = 0, tấm cân bằng có A_{16} = A_{26} = 0 cũng được kiểm tra. Mức này khẳng định phần mềm tính đúng các công thức ở chương 2, nhưng chưa cho biết các công thức đó sát với vật liệu thực đến đâu.'))
add5(para('Mức thứ hai, trình bày trong chương này, so sánh kết quả của phần mềm với số liệu thực nghiệm và kết quả tính toán đã công bố: dùng đúng thông số đầu vào của tài liệu, tính lại bằng LamiCalc rồi so sánh từng đại lượng. Sai số tương đối của đại lượng X được tính theo:'))
add5(eq(r'\delta=\frac{X_{\mathrm{LamiCalc}}-X_{\mathrm{ref}}}{X_{\mathrm{ref}}}\cdot100\%', 'e:delta', ch=5))
add5(para('trong đó X_{ref} là giá trị thực nghiệm hoặc giá trị đã công bố. Hai bộ số liệu được dùng: đặc trưng lớp UD AS4/3501-6 đo thực nghiệm trong chương trình World-Wide Failure Exercise [7] và được Al-Hadidi cùng cộng sự [6] dùng để đánh giá các mô hình vi cơ học (mục 5.2); kết quả tính ma trận độ cứng, hằng số kỹ thuật, biến dạng và độ cong của tấm carbon/epoxy bằng CLT (phần mềm eLamX²) và bằng phần tử hữu hạn (CATIA, ANSYS) của Tafaghodi Helali và Grafinger [8] (mục 5.3).'))
# --- 5.2
add5(sub('5.2. Kiểm chứng đặc trưng lớp với thực nghiệm'))
add5(para('Lớp UD gồm sợi carbon AS4 trên nền epoxy 3501-6. Thông số của sợi và nền theo [6], [7] cho ở Bảng 5.1. Tài liệu không cho mô đun trượt của nền, nên G_{m} được tính từ E_{m}, ν_{m} với giả thiết nền đẳng hướng.'))
add5(table('Thông số đầu vào của sợi AS4 và nền 3501-6 [6], [7]', 't:in', [5.6, 2.0, 3.2, 3.2], [
    ['Đại lượng', 'Đơn vị', 'Sợi AS4', 'Nền 3501-6'],
    ['Mô đun đàn hồi dọc E_{1}', 'GPa', '225', '4,2'],
    ['Mô đun đàn hồi ngang E_{2}', 'GPa', '15', '4,2'],
    ['Mô đun trượt G_{12}', 'GPa', '15', '1,567 (*)'],
    ['Hệ số Poisson ν_{12}', '–', '0,20', '0,34'],
    ['Tỷ lệ thể tích sợi v_{f}', '%', '40 – 60', '–']]))
add5(para('(*) G_{m} = E_{m}/[2(1 + ν_{m})] = 4,2/2,68 = 1,567 GPa.'))
add5(para('Bảng 5.2 so sánh đặc trưng đàn hồi tính bằng LamiCalc với thực nghiệm tại v_{f} = 60 %, cùng với kết quả của các mô hình vi cơ học khác do [6] tính trên cùng bộ số liệu. Hình 5.1 cho thấy sự thay đổi của các đặc trưng theo tỷ lệ sợi trong khoảng 40 – 60 %.'))
add5(table('Đặc trưng đàn hồi của lớp AS4/3501-6 tại v_{f} = 60 %', 't:ply', [2.4, 2.9, 2.2, 1.7, 6.0], [
    ['Đại lượng', 'Thực nghiệm [7]', 'LamiCalc', 'δ (%)', 'Mô hình khác [6]: giá trị (δ, %)'],
    ['E_{1} (GPa)', '126', '136,68', '+8,5', 'Quy tắc hỗn hợp: 136,2 (+8,1)'],
    ['E_{2} (GPa)', '11,0', '8,30', '−24,5', 'Halpin–Tsai: 9,12 (−17,1)\nChamis: 9,50 (−13,6)\nNielsen: 6,72 (−38,9)'],
    ['G_{12} (GPa)', '6,6', '4,32', '−34,6', 'Halpin–Tsai: 4,75 (−28,0)\nChamis: 5,12 (−22,4)\nNielsen: 3,70 (−43,9)'],
    ['ν_{12}', '0,28', '0,256', '−8,6', 'Quy tắc hỗn hợp: 0,26 (−7,1)']]))
add5(figure('fig_ply.png', 15, 'Đặc trưng đàn hồi của lớp AS4/3501-6 theo tỷ lệ thể tích sợi: LamiCalc, các mô hình vi cơ học [6] và thực nghiệm [6], [7]', 'f:ply', ch=5))
add5(para('Nhận xét:'))
add5(para('– E_{1} và ν_{12} sai khác với thực nghiệm dưới 10 %. LamiCalc tính hai đại lượng này theo quy tắc hỗn hợp nên gần trùng với cột quy tắc hỗn hợp của [6] (chênh dưới 1 %). Giá trị tính cao hơn thực nghiệm vì trong vật liệu thực sợi không thẳng tuyệt đối, phân bố không đều và có lỗ rỗng.'))
add5(para('– E_{2} và G_{12} thấp hơn thực nghiệm 25 – 35 %. Đây là đặc điểm chung của các mô hình vi cơ học giải tích: các mô hình khác trong [6] cũng thấp hơn thực nghiệm 14 – 44 %, và kết quả của LamiCalc nằm giữa mô hình Halpin–Tsai, Chamis và mô hình Nielsen (Hình 5.1b, c). Hai đại lượng này phụ thuộc chủ yếu vào nền và cách sắp xếp sợi, trong khi đặc trưng của nền thường được đo trên mẫu nhựa đóng rắn riêng, có thể khác với nền nằm giữa các sợi trong lớp.'))
add5(para('– Độ bền của lớp chưa được so sánh vì [6] không công bố độ bền và các thông số độ bền của sợi, nền cần cho công thức ở mục 2.2. Có thể bổ sung khi có đủ số liệu đầu vào từ [7].'))
add5(para('Như vậy các công thức vi cơ học trong phần mềm phù hợp để học viên hiểu ảnh hưởng của sợi, nền và tỷ lệ sợi tới đặc trưng của lớp, và để ước lượng sơ bộ khi chưa có số liệu thí nghiệm. Khi tính toán thiết kế nên dùng đặc trưng lớp đo thực nghiệm, nhập trực tiếp vào phần mềm (mục 4.2).'))
# --- 5.3
add5(sub('5.3. Kiểm chứng tấm nhiều lớp với kết quả đã công bố'))
add5(para('Tài liệu [8] tính tấm carbon/epoxy có E_{1} = 135 GPa, E_{2} = 9,5 GPa, G_{12} = 5,27 GPa, ν_{12} = 0,326, mỗi lớp dày 0,25 mm, với hai cách xếp lớp: tấm 9 lớp đối xứng [0/45/−45/90/0/90/−45/45/0] dày 2,25 mm và tấm 8 lớp [0/45/−45/90]_{2} dày 2 mm. Có hai bài toán: ống trụ bán kính 10 mm chịu áp suất trong 5 MPa, tức là lực màng N_{x} = 50 N/mm, N_{y} = 25 N/mm; tấm vuông 100 × 100 mm chịu mô men uốn trên hai cạnh, tức là M_{y} = 100 N·mm/mm (chỉ tính cho tấm 9 lớp). Tài liệu tính bằng CLT trong phần mềm eLamX² và mô phỏng bằng phần tử hữu hạn trong CATIA (mô hình vật liệu trung bình và mô hình đủ các lớp) và ANSYS (mô hình đủ các lớp). Các tấm được nhập vào LamiCalc với cùng vật liệu và xếp lớp; biến dạng và độ cong được tính từ ma trận ABD của phần mềm theo (@e:inv) – (@e:star).'))
add5(table('Ma trận A, D của tấm 9 lớp [0/45/−45/90/0/90/−45/45/0]', 't:AD', [3.4, 3.4, 3.4, 2.6], [
    ['Thành phần', 'eLamX² [8]', 'LamiCalc', 'δ (%)'],
    ['A_{11} (N/mm)', '150026,1', '150026,1', '0,00'],
    ['A_{12} (N/mm)', '36587,8', '36587,8', '0,00'],
    ['A_{22} (N/mm)', '118414,7', '118414,7', '0,00'],
    ['A_{66} (N/mm)', '41424,5', '41424,5', '0,00'],
    ['D_{11} (N·mm)', '8650,2 (*)', '86650,2', '–'],
    ['D_{12} (N·mm)', '15127,5', '15127,5', '0,00'],
    ['D_{16} = D_{26} (N·mm)', '4939,3', '4939,3', '0,00'],
    ['D_{22} (N·mm)', '27214,2', '27214,2', '0,00'],
    ['D_{66} (N·mm)', '17168', '17168,0', '0,00']]))
add5(para('Các thành phần A_{16}, A_{26} và toàn bộ ma trận B của tấm 9 lớp bằng không trong cả hai phần mềm vì tấm cân bằng và đối xứng. Các thành phần còn lại trùng nhau đến chữ số cuối cùng được in trong [8]. (*) Giá trị D_{11} = 8650,2 N·mm in trong [8] nhiều khả năng thiếu một chữ số: với giá trị này ma trận D không xác định dương (có trị riêng âm), điều không thể xảy ra với vật liệu đàn hồi; trong khi dùng D_{11} = 86650,2 N·mm của LamiCalc tính được độ cong trùng với kết quả của [8] (Bảng 5.5).'))
add5(table('Hằng số kỹ thuật tương đương của tấm', 't:eng', [3.4, 2.6, 2.6, 2.6, 2.6], [
    ['Đại lượng', '9 lớp, [8]', '9 lớp, LamiCalc', '8 lớp, [8]', '8 lớp, LamiCalc'],
    ['E_{x} (MPa)', '61652', '61654', '52493', '52485'],
    ['E_{y} (MPa)', '48660', '48663', '52493', '52485'],
    ['G_{xy} (MPa)', '18409', '18411', '20052', '20054'],
    ['ν_{xy}', '0,309', '0,309', '0,309', '0,309']]))
add5(para('Hằng số kỹ thuật tính theo (@e:eng) sai khác với [8] không quá 0,02 % (Bảng 5.4), là sai số làm tròn của các bước trung gian.'))
add5(table('Biến dạng ε và độ cong κ của tấm theo các phương pháp', 't:def', [4.6, 2.75, 2.75, 2.75, 2.75], [
    ['Phương pháp', 'Ống trụ 9 lớp\nε (10^{−4})', 'Ống trụ 8 lớp\nε (10^{−4})', 'Tấm uốn 9 lớp\nκ_{x} (10^{−4}/mm)', 'Tấm uốn 9 lớp\n|κ_{y}| (10^{−3}/mm)'],
    ['CLT – eLamX² [8]', '3,267', '4,131', '6,82', '4,239'],
    ['CLT – LamiCalc', '3,264', '4,130 (*)\n4,801 (**)', '6,818', '4,239'],
    ['CATIA, vật liệu trung bình [8]', '3,32', '4,44', '4,5', '1,33'],
    ['CATIA, đủ các lớp [8]', '3,52', '4,46', '4,69', '3,4'],
    ['ANSYS, đủ các lớp [8]', '3,70', '4,54', '5,75', '3,51']], sz=22))
add5(para('ε = (ε_{x}^{2} + ε_{y}^{2})^{1/2} là biến dạng tổng hợp như trong [8]. (*) Chỉ dùng ma trận A như [8]. (**) Dùng đủ ma trận ABD theo (@e:inv).'))
add5(para('Nhận xét:'))
add5(para('– Với cùng lý thuyết CLT, kết quả của LamiCalc trùng với eLamX²: biến dạng của ống trụ sai khác 0,1 %, độ cong κ_{x}, κ_{y} của tấm uốn sai khác dưới 0,05 %. LamiCalc cũng tính được độ cong xoắn κ_{xy} = 1,024·10^{−3} mm^{−1} do D_{16}, D_{26} ≠ 0, đúng như [8].'))
add5(para('– Kết quả phần tử hữu hạn của [8] khác CLT 2 – 13 % với ống trụ. Với tấm uốn, các mô hình đủ các lớp khác CLT 16 – 31 %, còn mô hình vật liệu trung bình khác tới 34 % (κ_{x}) và 69 % (κ_{y}) vì không kể đến vị trí của từng lớp nên không mô tả đúng độ cứng uốn D. Sai khác này thuộc về mô hình phần tử hữu hạn (chia lưới, điều kiện biên, cách mô hình hoá vật liệu); chính [8] dùng lời giải CLT làm chuẩn để đánh giá các mô hình phần tử hữu hạn.'))
add5(para('– Tấm 8 lớp [0/45/−45/90]_{2} được [8] coi là tựa đẳng hướng và chỉ tính với ma trận A. Thực ra tấm này không đối xứng qua mặt trung bình nên B ≠ 0: LamiCalc cho B_{11} = −B_{22} = −23708,6 N, B_{16} = B_{26} = −3951,4 N. Khi chỉ dùng A, LamiCalc cho ε = 4,130·10^{−4}, trùng với [8]; khi dùng đủ ma trận ABD, lực màng còn gây cong và xoắn tấm, biến dạng tăng thêm 16 % lên 4,801·10^{−4}. Ví dụ này cho thấy ý nghĩa thực tế của ma trận B đã trình bày ở mục 2.5: bỏ qua B có thể đánh giá thấp biến dạng của tấm không đối xứng.'))
# --- 5.4
add5(sub('5.4. Kiểm chứng lớp vải đan'))
add5(para('Lớp vải đan AS4 0/90 tạo từ lớp UD AS4/3501-6 (E_{1} = 149,64 GPa, E_{2} = 8,7545 GPa) có E_{1} = E_{2} = 79,44 GPa và G_{12} = 5,34 GPa, nằm giữa mô đun dọc và ngang của lớp UD và gần bằng trung bình cộng của chúng như dự đoán của lý thuyết. Mô đun trượt của vải bằng mô đun trượt của lớp UD do hai lớp [0/90] có cùng G_{12}. Các bài kiểm tra cũng xác nhận tính đối xứng E_{1} = E_{2} và độ bền kéo của vải nhỏ hơn độ bền kéo dọc sợi của lớp UD.'))
add5(para('Chưa có số liệu thực nghiệm của lớp vải đan làm từ cùng loại sợi và nền để so sánh. Do mô hình hai lớp UD [0/90] bỏ qua độ uốn lượn của sợi trong vải, mô đun tính được thường cao hơn thực nghiệm; đây là nội dung cần kiểm chứng tiếp khi có số liệu thí nghiệm.'))
anchor = H5._p
for e in ch5: anchor.addnext(e); anchor = e

# ============================ KẾT LUẬN, TÀI LIỆU ============================
kl = [p for p in P if p.text.startswith('– kiểm chứng kết quả với MATLAB')][0]
for r in kl._p.findall(q('r')): kl._p.remove(r)
fill(kl._p, '– kiểm chứng kết quả với MATLAB và lời giải CLT độc lập; so sánh với thực nghiệm và kết quả đã công bố: E_{1}, ν_{12} sai khác thực nghiệm dưới 10 %, E_{2}, G_{12} thấp hơn thực nghiệm 25 – 35 % như các mô hình vi cơ học khác; ma trận độ cứng, hằng số kỹ thuật và độ cong của tấm trùng với phần mềm eLamX²;')
refs = [bib(6, 'Al-Hadidi H., Abuzayed I. H., Zhang C., Curiel-Sosa J. L. (2026),', 'Micromechanical modelling and machine learning approaches for predicting effective properties of composite materials', ', Composite Structures, 375, 119767.'),
        bib(7, 'Soden P. D., Hinton M. J., Kaddour A. S. (2004),', 'Lamina properties, lay-up configurations and loading conditions for a range of fibre reinforced composite laminates', ', in: Failure Criteria in Fibre-Reinforced-Polymer Composites, Elsevier, pp. 30–51.'),
        bib(8, 'Tafaghodi Helali H., Grafinger M. (2016),', 'The precision of FEM simulation results compared with theoretical composite layup calculation', ', Composites Part B, 95, 282–292.'),
        bib(9, 'Ersoy H. (2013),', 'Optimum laminate design by using singular value decomposition', ', Composites Part B, 52, 144–154.')]
anchor = ref5._p
for e in refs: anchor.addnext(e); anchor = e

# ============================ mục lục, nhãn, OMML ============================
for t in d.element.body.iter(q('t')):
    if t.text and 'Lý thuyết tấm nhiều lớp cổ điển' in t.text:
        t.text = t.text.replace('Lý thuyết tấm nhiều lớp cổ điển', 'Lý thuyết tấm cổ điển')
    if t.text and t.text.startswith('5.2. Kiểm chứng đặc trưng lớp') and 'thực nghiệm' not in t.text:
        t.text = t.text.replace('5.2. Kiểm chứng đặc trưng lớp', '5.2. Kiểm chứng đặc trưng lớp với thực nghiệm')
    if t.text and t.text.startswith('5.3. Kiểm chứng ma trận độ cứng tấm'):
        t.text = t.text.replace('5.3. Kiểm chứng ma trận độ cứng tấm', '5.3. Kiểm chứng tấm nhiều lớp với kết quả đã công bố')
LBL = re.compile(r'@([etf]:\w+)')
for t in d.element.body.iter(q('t')):
    if t.text and '@' in t.text: t.text = LBL.sub(lambda m: LABEL[m.group(1)], t.text)
MATH[:] = [LBL.sub(lambda m: LABEL[m.group(1)], x) for x in MATH]
with tempfile.TemporaryDirectory() as td:
    md = Path(td, 'f.md'); md.write_text('\n\n'.join(f'${x}$' for x in MATH), encoding='utf-8')
    subprocess.run(['pandoc', str(md), '-o', str(Path(td, 'f.docx'))], check=True)
    root = etree.fromstring(zipfile.ZipFile(Path(td, 'f.docx')).read('word/document.xml'))
ps = [p for p in root.iter(q('p')) if p.find(f'{{{M}}}oMath') is not None]
assert len(ps) == len(MATH), (len(ps), len(MATH))
oms = []
for p, x in zip(ps, MATH):
    assert len(p.findall(q('r'))) == 0, x
    om = p.find(f'{{{M}}}oMath')
    for t in om.iter(f'{{{M}}}t'):
        if t.text and '*' in t.text: t.text = t.text.replace('*', '∗')
    oms.append(om)
for slot in list(d.element.body.iter('MATHSLOT')):
    slot.addprevious(oms[int(slot.get('i'))]); slot.getparent().remove(slot)
d.save(OUT)
print('nhãn', LABEL)
