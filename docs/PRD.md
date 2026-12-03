# PRD – Composite Wing Lab: phần mềm phân tích kết cấu cánh composite cho giảng dạy

| | |
|---|---|
| Tên phần mềm | **Composite Wing Lab** |
| Trạng thái | Bản nháp v0.4 – cây mô hình có icon, nhánh Solution kiểu ANSYS (góp ý lần 3) |
| Ngày | 01/12/2026 |
| Mã nguồn hiện có | `ply.f90`, `laminate.f90` (Fortran; hai giao diện cũ `composite_app.py`, `gui_ply.py` đã bỏ 12/2026); `main_CW.m`, `cross_section_analysis_CW.m`, `coupled_beam.m`, `BernoulliBeam.m`… (MATLAB) |

---

## 1. Bối cảnh và mục tiêu

### 1.1 Vấn đề
Học viên ngành kết cấu máy bay thường học riêng lẻ từng phần: cơ học vật liệu composite (vi cơ học lớp, lý thuyết tấm nhiều lớp – CLT), kết cấu thành mỏng (Megson), dầm và dao động. Rất khó thấy **một thay đổi nhỏ ở cấp vật liệu ảnh hưởng thế nào tới độ võng, tần số riêng và độ bền của cả cánh**. Code MATLAB hiện có làm được toàn bộ chuỗi này cho một cánh cụ thể, nhưng:
- cấu hình (vật liệu, xếp lớp, hình học, tải) viết cứng trong code, học viên phải sửa code mới thay đổi được;
- cần MATLAB bản quyền;
- không có giao diện, khó dùng trong buổi thí nghiệm.

### 1.2 Mục tiêu
Xây dựng một phần mềm máy tính để bàn, chạy trên máy phòng thí nghiệm, đi theo đúng chuỗi tính toán:

```
Sợi + keo ──► Lớp (ply) ──► Tấm (CLT) ──► Mặt cắt cánh ──► Dầm tương đương ──► Dao động + Phản ứng tĩnh ──► Ứng suất lớp & phá hủy
  (Bước 1)                  (Bước 2)       (Bước 3–4)          (Bước 5)              (Bước 6)                    (Bước 7)
```

Học viên đi qua từng bước, thấy được **công thức, giá trị trung gian và hình vẽ** ở mỗi bước.

### 1.3 Chỉ số thành công
- Với project mẫu (cánh hiện tại), kết quả khớp code MATLAB: đặc trưng mặt cắt và tần số riêng sai lệch < 0.5 %.
- Một học viên chưa biết lập trình hoàn thành bài "đổi profile NACA hoặc vị trí dầm trước → xem tần số uốn thứ nhất và độ võng đầu cánh thay đổi" trong ≤ 15 phút.
- Toàn bộ phân tích cánh (≈ 800 mặt cắt + bài toán trị riêng) chạy xong trong ≤ 10 s trên máy phòng thí nghiệm.

### 1.4 Ngoài phạm vi (phiên bản này)
- Nhập xếp lớp, vật liệu và kích thước kết cấu (vỏ, dầm, mũ dầm, gân…) của cánh. Phiên bản này **giữ nguyên kết cấu cánh như code MATLAB**; học viên chỉ xem được (không sửa). Mở rộng sau khi đã có phần mềm.
- Tổng quát hóa cấu trúc cánh (số dầm, số vùng theo sải khác 3).
- Tiêu chuẩn phá hủy khác Tsai-Hill (Tsai-Wu, ứng suất lớn nhất, Hashin).
- Khóa thông số để giảng viên giao bài.
- Mô hình nửa cánh conson (chỉ làm mô hình toàn cánh như MATLAB).
- Tải phân bố, tải từ file khí động XFLR5/AVL, tải động (gust, flutter).
- Xuất báo cáo PDF/Excel, xuất mô hình sang ANSYS, bài thí nghiệm mẫu có khóa/mở bước.
- Phân tích phi tuyến, mỏi, va đập.

---

## 2. Người dùng

| Vai trò | Nhu cầu chính |
|---|---|
| **Học viên** (đại học/cao học, ngành hàng không) | Nhập thông số, chạy từng bước, xem kết quả và công thức, so sánh các phương án. |
| **Giảng viên** | Chuẩn bị project mẫu, giao bài (thay đổi một vài thông số), kiểm tra kết quả học viên. |
| **Cán bộ phòng thí nghiệm** | Cài đặt trên nhiều máy Windows, không cần Internet, không cần MATLAB. |

---

## 3. Chức năng chi tiết

### Bước 1 – Vật liệu và lớp (ply) — *đã có, cần mở rộng*
Hiện có (`composite_app.py`, `ply.f90`):
- Tạo lớp từ sợi + keo theo công thức Gibson: E1, E2, G12, ν12, các giới hạn bền, khối lượng riêng.
- Nhập trực tiếp thông số lớp; thư viện vật liệu (composite ANSYS + foam PVC).

Cần bổ sung:
- **F1.1** Lớp vải dệt (woven) tạo từ 2 lớp UD 0/90 như `material_2D.m`: tính E, G tương đương từ A/t và giới hạn bền của lớp vải bằng Tsai-Hill trên 5 trạng thái ứng suất đơn.
- **F1.2** Chiều dày lớp từ khối lượng sợi trên m² (g/m²) và tỉ lệ thể tích sợi, như `material_2D.m` (`t = m_f / (ρ_f · v_f)`).
- **F1.3** Vật liệu lõi foam đẳng hướng (E, G, ν, ρ, giới hạn bền) như `PVC_Foam.m`.
- **F1.4** Bộ vật liệu mẫu: sợi AS4 + epoxy 3501-6 (Daniel, bảng A.3), foam PVC.

### Bước 2 – Tấm (CLT) — *đã có, cần mở rộng*
Hiện có (`laminate.f90`): ma trận A, D.

Cần bổ sung:
- **F2.1** Sửa lỗi tọa độ z khi tính D (lớp i phải dày đúng t(i); đã sửa và kiểm chứng trên máy ảo, chưa commit; xem mục 7).
- **F2.2** Tính thêm ma trận **B** (ghép kéo–uốn).
- **F2.3** Hiển thị đầy đủ ba ma trận **A, B, D** trong cửa sổ kết quả.

Bước 1–2 là các module học độc lập: học viên tự tạo lớp và tấm để học CLT. Kết cấu cánh ở Bước 4 dùng bộ vật liệu và xếp lớp cố định của project mẫu, không lấy từ các tấm học viên tạo.

### Bước 3 – Hình học cánh — *mới*
Cánh gồm 2 phần: **phần trong có dây cung không đổi**, **phần ngoài vót (taper)**.

| Thông số | Đơn vị | Giá trị mẫu (từ `main_CW.m`) |
|---|---|---|
| Nửa sải cánh | m | 8.0 |
| Chiều dài phần trong (dây cung không đổi) | m | 1.75 |
| Dây cung gốc | m | 0.8 |
| Dây cung đầu cánh | m | 0.4 |
| Độ lùi mép trước ở đầu cánh so với gốc | m | 0.08 |
| Profile cánh | chọn từ danh sách | NACA 4 chữ số, hoặc "Sample wing airfoil" (`upper_point.dat`, `lower_point.dat`) |
| Vị trí dầm trước | % dây cung | 22.125 % |
| Vị trí dầm sau | % dây cung | 71.0625 % |
| Vị trí các gân (sườn) | mm theo sải | 0, 375, 880, …, 7950 |
| Vị trí ngàm với thân (fix_loc) | m | 0.265 |
| Bước chia theo sải (dy) | m | 0.02 |

Chức năng:
- **F3.1** Nhập các thông số trên.
- **F3.1a Chọn profile:** danh sách profile NACA 4 chữ số thông dụng (vd. NACA 0012, 2412, 4412, 4415, 2415, 0015…) và mục **"Sample wing airfoil"** (profile của project mẫu, để đối chiếu với MATLAB). Khi chọn một mục, **bên cạnh danh sách hiện ngay hình dáng profile** kèm độ dày lớn nhất và độ cong. Phần mềm tự sinh tọa độ NACA theo công thức chuẩn (độ dày, độ cong, vị trí độ cong lớn nhất).
- **F3.2** Vẽ hình chiếu bằng của cánh (mép trước, mép sau, dầm trước/sau, gân) và vẽ profile kèm vị trí 2 dầm.
- **F3.3** Kiểm tra dữ liệu: dầm trước < dầm sau, vị trí trong khoảng 0–100 %, gân nằm trong sải cánh, chiều cao profile tại vị trí dầm đủ chứa vỏ + mũ dầm.

### Bước 4 – Kết cấu và phân tích mặt cắt — *chuyển từ `cross_section_analysis_CW.m`*
**Cấu trúc cố định** như MATLAB: mặt cắt thành mỏng **3 ngăn** (mũi – hộp cánh – đuôi) gồm vỏ, dải gia cường vỏ, bụng dầm trước/sau (sandwich foam), mũ dầm trên/dưới, mũ phụ (side cap) và gân.

**F4.1 Kết cấu cố định theo project mẫu.** Vật liệu (lớp UD AS4/3501-6, vải dệt ±45°, foam PVC), xếp lớp và kích thước của mọi chi tiết **giữ nguyên như `cross_section_analysis_CW.m` / `main_CW.m`**, chia thành **3 vùng cố định** theo sải: KV1 (y < 1.75 m), KV2 (1.75–3.75 m), cánh bên (> 3.75 m).
- Học viên **chỉ xem**, không sửa: một bảng chỉ đọc liệt kê từng chi tiết theo vùng (xếp lớp, số lớp, chiều dày lõi, bề rộng), để hiểu cánh được cấu tạo thế nào.
- Lý do: nhập xếp lớp cho hàng chục chi tiết rất dễ nhầm và gây bối rối cho học viên chưa có kinh nghiệm. Việc cho phép sửa kết cấu sẽ xem xét ở phiên bản sau.
- Các thông số hình học ở Bước 3 (sải, dây cung, profile, vị trí dầm, gân) vẫn sửa được; đặc trưng mặt cắt được tính lại theo hình học mới với kết cấu cố định.

**F4.2 Đặc trưng mặt cắt** tại từng vị trí y (như MATLAB):

| Ký hiệu | Ý nghĩa | Nguồn công thức |
|---|---|---|
| m, x_c, z_c | Khối lượng trên đơn vị dài, trọng tâm | — |
| EA | Độ cứng kéo-nén | Tổng E_x·A |
| z_E, x_N | Trục trung hòa (đứng, ngang) | Trọng tâm có trọng số E_x·A |
| EI, EI_z, EI_xz | Độ cứng uốn đứng, uốn ngang, uốn xiên | Chizhov 2.24; mũ dầm dùng D của tấm (Gibson 7.41) |
| x_E | Tâm cắt (trục đàn hồi) | Megson 20.3, 23.4, 23.5 (mặt cắt 3 ngăn) |
| GJ | Độ cứng xoắn | Megson 23.10, 23.12 |
| κGA | Độ cứng cắt ngang (cho Timoshenko) | Cân bằng năng lượng bù |
| I_m, ρI | Mômen quán tính khối lượng xoắn, quay | — |

- **F4.3** Hiệu chỉnh lực cắt và mômen xoắn do vót (Megson 23.6), như MATLAB.
- **F4.4** Hình vẽ mặt cắt tại vị trí y chọn được: profile, các chi tiết tô màu theo vật liệu, đánh dấu trọng tâm, trục trung hòa, tâm cắt, đường dòng cắt; hiển thị dòng cắt q1, q2, q3.
- **F4.5** Biểu đồ các đặc trưng theo sải cánh (EI, GJ, m, x_E…).
- **F4.6** Xuất bảng dầm tương đương `equivalent_beam_full_wing.txt` cùng định dạng MATLAB.

### Bước 5 – Mô hình dầm tương đương toàn cánh — *chuyển từ `coupled_beam.m`, `BernoulliBeam.m`, `TimoshenkoBeam.m`*
- **F5.1** Mô hình **toàn cánh đối xứng** qua y = 0, ngàm cả 5 bậc tự do tại y = ±fix_loc (giống ANSYS `D,ALL,ALL`).
- **F5.2** Phần tử dầm 5 bậc tự do/nút [w, θ, φ, u, ψ]: uốn đứng, xoắn, uốn ngang; ghép uốn đứng–uốn ngang qua EI_xz; ghép quán tính uốn–xoắn qua độ lệch tâm e, e_z.
- **F5.3** Hai loại phần tử, học viên chọn và **so sánh trên cùng biểu đồ**:
  - Euler-Bernoulli (`BernoulliBeam.m`);
  - Timoshenko, kể biến dạng cắt κGA và quán tính quay ρI (`TimoshenkoBeam.m`).

### Bước 6 – Dao động và phản ứng tĩnh — *chuyển từ `coupled_beam.m`, `main_CW.m`*
**Dao động riêng**
- **F6.1** N tần số riêng đầu tiên (mặc định 20).
- **F6.2** Tách mode **đối xứng / phản đối xứng**, kể cả khi tần số trùng nhau.
- **F6.3** Phân loại dạng dao động (uốn đứng / xoắn / uốn ngang) theo tỉ lệ động năng từng nhóm bậc tự do.
- **F6.4** Bảng tần số giống bản in của MATLAB.
- **F6.5** Hình 3D và **hoạt hình** từng dạng dao động; tô màu theo chuyển vị toàn phần (thang 9 màu kiểu ANSYS).

**Phản ứng tĩnh**
- **F6.6** Tải **tập trung**: bảng (y, F) như `aerodynamic_load.txt`, hệ số nhân tải (mẫu: ½ × 1.3 × 3.8), tỉ lệ phân lực lên dầm trước/sau (mẫu: 80 % / 20 %).
- **F6.7** Trọng lượng bản thân với hệ số tải n (giảm tải quán tính).
- **F6.8** Kết quả tĩnh hiển thị theo kiểu ANSYS:
  - **Total Deformation**: chuyển vị toàn phần |u| trên hình cánh 3D tô màu, giá trị lớn nhất và vị trí, đồ thị theo sải;
  - **Directional Deformation**: chọn phương **X** (dọc dây cung), **Y** (dọc sải, ≈ 0 vì mô hình dầm không có tải dọc trục) hoặc **Z** (thẳng đứng);
  - **Safety Factor**: hệ số an toàn SF = 1/f (f = chỉ số Tsai-Hill) và hệ số an toàn ổn định, xem mục Bước 7.
- **F6.9** So sánh Euler-Bernoulli và Timoshenko trên cùng biểu đồ.

### Bước 7 – Ứng suất từng lớp và hệ số an toàn — *chuyển từ `cross_section_analysis_CW.m`*
Trên cây, phần này nằm trong **6 Solution › Static Analysis › Safety Factor** (không còn là bước 7 riêng).
- **F7.1** Ứng suất trung bình trong từng chi tiết: pháp tuyến do uốn, tiếp tuyến do dòng cắt, nén gân/bụng dầm.
- **F7.2** Biến dạng tấm → ứng suất trong hệ trục vật liệu của **từng lớp**.
- **F7.3** Chỉ số phá hủy **Tsai-Hill** từng lớp cho mọi chi tiết; biểu đồ chỉ số lớn nhất theo sải; chỉ ra lớp và vị trí nguy hiểm nhất.
- **F7.4** Ổn định: mất ổn định cục bộ của tấm vỏ giữa 2 gân và của gân (Gibson 7.147).
- **F7.5** Ứng suất von Mises và biến dạng tương đương, như MATLAB (để đối chiếu).
- **F7.6** Bấm vào một điểm trên biểu đồ → mở mặt cắt tại đó, xem phân bố chỉ số phá hủy theo từng lớp.

### Tính năng hỗ trợ giảng dạy (áp dụng cho mọi bước)
- **T1 Công thức và bước trung gian.** Mỗi kết quả có nút "ⓘ" mở khung giải thích: công thức (LaTeX hoặc ảnh) và các giá trị trung gian với đơn vị để học viên kiểm tra tay. **Không hiển thị trích dẫn nguồn** (tên sách, số phương trình) trên giao diện; nguồn công thức ghi trong tài liệu hướng dẫn kèm phần mềm.
- **T2 Hình vẽ.** Mặt cắt (F4.4), hình chiếu cánh (F3.2), hoạt hình dạng dao động (F6.5), biểu đồ theo sải.
- **T3 Lưu/mở project** dạng file JSON: toàn bộ dữ liệu đầu vào và bước đã chạy. Kèm **project mẫu** chính là cánh trong code MATLAB.

## 3a. Bố cục giao diện

### Bố cục 2 cột cố định
Tham khảo cách tổ chức của các phần mềm như COMSOL, Fibersim, ANSYS ACP (chỉ lấy ý tưởng bố cục, không sao chép giao diện):

```
┌──────────────────────────────────────────────────────────────────────────┐
│ File  Help                                    Composite Wing Lab          │
├────────────────────────┬─────────────────────────────────────────────────┤
│ Model tree             │ Content area                                     │
│  ├─ 1 Materials        │  = form / bảng của nút đang chọn                 │
│  ├─ 2 Laminates        │    HOẶC đồ họa (biểu đồ, mặt cắt, hoạt hình)     │
│  ├─ 3 Wing Geometry    │    HOẶC cả hai (form bên trái + hình xem trước)  │
│  ├─ 4 Structure Details│                                                  │
│  ├─ 5 Beam Model       │                                                  │
│  └─ 6 Solution         ├─────────────────────────────────────────────────┤
│                        │ ⓘ Explanation (thu gọn được)                     │
├────────────────────────┴─────────────────────────────────────────────────┤
│ Status bar                                                                │
└──────────────────────────────────────────────────────────────────────────┘
```
- **UI1** Hai cột **cố định**: cây mô hình bên trái, vùng nội dung bên phải. Không có bảng nổi/tách cửa sổ (undock).
- **UI2** Bấm một nút trên cây → vùng nội dung đổi theo nút đó. Thay cho phần lớn hộp thoại bật lên.
- **UI3** Cây **cố định theo 7 bước**. Học viên chỉ thêm/xóa được vật liệu, tấm và tải; không thêm/bớt bước.
- **UI3a** Mỗi mục cấp 1 trên cây có **icon** riêng (Materials, Laminates, Wing Geometry, Structure Details, Beam Model, Solution); các mục con quan trọng có icon nhỏ.
- **UI4** Biểu tượng trạng thái trên cây: ✓ đã chạy, ⟳ cần chạy lại (do đầu vào đã đổi), ! lỗi nhập liệu.
- **UI4a** Màn hình Wing Geometry **vẽ lại hình chiếu bằng ngay khi đổi thông số** (sải, dây cung, độ lùi mép trước, vị trí dầm, vị trí ngàm) và hiện diện tích cánh, độ giãn dài, tỉ số vót.
- **UI5** Nút **Run** nằm trong vùng nội dung của nút cần chạy (Section analysis, Modal, Static, Strength).
- **UI6** Khung **Explanation (ⓘ)** nằm dưới vùng nội dung, thu gọn được (T1).
- **UI7** Cột cây kéo rộng/hẹp và thu gọn được, để dùng được trên màn hình 1366×768.
- **UI8** Công nghệ: tkinter (`ttk.Treeview` + khung nội dung đổi theo nút), matplotlib nhúng trong tkinter. Không cần Qt vì không có bảng nổi.

### Cây mô hình và nội dung từng nút
| Nút trên cây | Vùng nội dung | Loại | PRD |
|---|---|---|---|
| (Cửa sổ Start, trước khi mở project) | Open sample wing / New / Open / Recent | Cửa sổ riêng | T3 |
| **1 Materials** | Bảng các lớp; nút New ply (from fiber & matrix / woven / manual / core / from library) | Bảng | F1.x |
| └ *tên lớp* | Form thông số lớp + kết quả | Form + bảng | F1.1–F1.4 |
| **2 Laminates** | Danh sách tấm; nút New laminate | Bảng | — |
| └ *tên tấm* | Bảng xếp lớp (lớp, góc) + ma trận A, B, D | Bảng | F2.1–F2.3 |
| **3 Wing Geometry** | Form hình học + hình chiếu bằng **vẽ lại ngay khi đổi số**; diện tích, độ giãn dài, tỉ số vót | Form + đồ họa | F3.1–F3.3, UI4a |
| └ Airfoil | Danh sách NACA 4 chữ số + hình xem trước profile | Danh sách + đồ họa | F3.1a |
| └ Ribs | Bảng vị trí gân | Bảng | F3.1 |
| **4 Structure Details** | Bảng xếp lớp cố định 3 vùng (chỉ xem) | Bảng | F4.1 |
| └ Section Analysis | Nút Run; biểu đồ đặc trưng theo sải; bảng số; xuất file dầm tương đương | Đồ họa + bảng | F4.2, F4.3, F4.5, F4.6 |
| └ Section Viewer | Mặt cắt tại y (thanh trượt y), dòng cắt, tâm cắt | Đồ họa | F4.4 |
| **5 Beam Model** | Chọn Euler-Bernoulli / Timoshenko / cả hai; số mode | Form | F5.1–F5.3 |
| **6 Solution** › Loads | Bảng tải tập trung, hệ số nhân tải, tỉ lệ chia dầm, hệ số tải n | Bảng + form | F6.6, F6.7 |
| └ Modal Analysis › Frequencies | Nút Run; bảng tần số (đối xứng, dạng dao động, % động năng) | Bảng | F6.1–F6.4 |
| └ Modal Analysis › Mode Shapes | Hoạt hình 3D dạng dao động, chọn mode | Đồ họa | F6.5 |
| └ Static Analysis › Total Deformation | Nút Solve; cánh 3D tô màu theo |u|; max và vị trí; đồ thị theo sải; EB vs Timoshenko | Đồ họa | F6.8, F6.9 |
| └ Static Analysis › X / Y / Z Deformation | Mỗi phương một mục; cánh 3D có profile thật, đúng tỷ lệ, tô màu | Đồ họa | F6.8 |
| └ Static Analysis › Safety Factor | SF = 1/f nhỏ nhất theo sải cho từng chi tiết; SF ổn định vỏ/gân; điểm nguy hiểm nhất | Đồ họa + bảng | F7.1, F7.3–F7.5 |
| └ Safety Factor › Ply Detail | Ứng suất, chỉ số Tsai-Hill và SF từng lớp tại mặt cắt chọn | Bảng + đồ họa | F7.2, F7.6 |

Hộp thoại còn lại: Save/Open project (hộp thoại hệ thống), xác nhận xóa, Rib/Load import.

---

## 4. Yêu cầu phi chức năng
| Mã | Yêu cầu |
|---|---|
| N1 | Chạy trên Windows 10/11, không cần Internet, không cần MATLAB, **không cần cài thêm thư viện nào** (Python, LAPACK… đều đóng gói sẵn, xem mục 5). |
| N2 | Giao diện **tiếng Anh** (thuật ngữ chuyên ngành quen thuộc hơn bản dịch); ký hiệu và đơn vị theo giáo trình. Giao diện Python hiện có (đang tiếng Việt) sẽ chuyển sang tiếng Anh. |
| N3 | Đơn vị nhập: GPa, MPa, mm, m, kg/m³; bên trong tính bằng SI. |
| N4 | Phân tích toàn cánh với project mẫu (dy = 0.02 m) chạy ≤ 10 s. |
| N5 | Thông báo lỗi nhập liệu rõ ràng, chỉ ra ô sai, không để chương trình treo. |
| N6 | Mỗi module tính toán có kiểm thử tự động so với kết quả MATLAB hoặc lời giải giải tích. |

---

## 5. Kiến trúc đề xuất
Giữ hướng hiện tại: **giao diện Python, lõi tính toán Fortran**.

```
┌──────────── Python GUI: model tree + content (tkinter + matplotlib) ───────────┐
│ 1 Ply │ 2 Laminate │ 3 Wing Geometry │ 4 Structure │ 5 Beam │ 6 Solution       │
└───┬──────────┬──────────────┬─────────────────┬──────────────┬─────────────────┘
    │  text-file input/output (same as ply_calc / laminate_calc today)
┌───▼──────┐ ┌─▼────────────┐ ┌▼──────────────┐ ┌▼─────────────┐ ┌▼────────────┐
│ ply_calc │ │laminate_calc │ │ section_calc  │ │  beam_calc   │ │ failure     │
│ (exists) │ │ (exists)     │ │ (new, from    │ │ (new, from   │ │ (Tsai-Hill, │
│          │ │ + B matrix   │ │ cross_section)│ │ coupled_beam,│ │  buckling;  │
│          │ │              │ │               │ │ LAPACK static│ │  shared)    │
└──────────┘ └──────────────┘ └───────────────┘ └──────────────┘ └─────────────┘
```

- **Fortran** (biên dịch tĩnh ra `.exe`):
  - các module `ply`, `laminate`, `section` (mặt cắt 3 ngăn, Megson), `beam` (ráp ma trận K, M), `failure` (Tsai-Hill, ổn định);
  - giải trị riêng tổng quát K·φ = ω²·M bằng phương pháp lặp không gian con (subspace iteration, Bathe) trên ma trận băng, có kiểm tra dãy Sturm; tự viết trong Fortran nên không cần LAPACK (thay đổi so với dự kiến ban đầu, vì không có bản LAPACK liên kết tĩnh cho Windows).
  - **Máy chưa cài LAPACK vẫn chạy được:** LAPACK được **liên kết tĩnh** (`-static`) vào file `beam_calc.exe`, tức là mã LAPACK nằm sẵn bên trong file `.exe`, giống cách `ply_calc.exe` và `laminate_calc.exe` hiện nay đã gói sẵn thư viện Fortran. File `.exe` chỉ cần các DLL có sẵn của Windows (`KERNEL32.dll`, `msvcrt.dll`).
- **Python:** giao diện 2 cột cây + nội dung (mục 3a), kiểm tra nhập liệu, đọc/ghi project JSON, vẽ (matplotlib, kể cả hoạt hình 3D), hiển thị công thức.
- **Trao đổi dữ liệu:** file văn bản có tiêu đề cột (giống `equivalent_beam_full_wing.txt`), để học viên mở xem được bằng Notepad.
- **Đóng gói:** một thư mục cài đặt (PyInstaller) gồm Python, matplotlib, các `.exe` Fortran và project mẫu. Máy phòng thí nghiệm không cần cài Python hay thư viện nào.

---

## 6. Kiểm chứng
1. **So với MATLAB** (project mẫu, profile "Sample wing airfoil"): đặc trưng mặt cắt tại mọi y, 20 tần số riêng, độ võng/góc xoắn đầu cánh, chỉ số Tsai-Hill lớn nhất của từng chi tiết. Đặc trưng mặt cắt: file MATLAB do chủ dự án cung cấp. Tần số, độ võng, Tsai-Hill: chạy code MATLAB bằng Octave (`tools/octave_reference.py`, chỉ dùng khi phát triển; với code gốc Octave cho ra `equivalent_beam_full_wing.txt` giống hệt từng byte file MATLAB). Tất cả đều khớp (kiểm thử `tests/test_matlab.py`).
2. **Lời giải giải tích:** dầm conson đồng nhất (tần số Euler-Bernoulli, độ võng PL³/3EI); hộp chữ nhật 1 ngăn (GJ theo Bredt); tấm CLT so với bản Python độc lập (đã có, 200 trường hợp ngẫu nhiên).
3. **Hội tụ lưới:** tần số và độ võng khi giảm dy.
4. **Timoshenko → Euler-Bernoulli** khi κGA → ∞.

---

## 7. Vấn đề đã phát hiện trong code hiện có
| # | Vấn đề | Ảnh hưởng | Đề xuất |
|---|---|---|---|
| 1 | `laminate.f90` / `laminate.m`: lớp i được gán khoảng z có chiều dày t(n−i+1) thay vì t(i) | D sai khi chiều dày lớp không đối xứng. Project mẫu **không bị ảnh hưởng** (các xếp lớp đều đối xứng về chiều dày hoặc cùng chiều dày) | Đã sửa bản Fortran trên máy ảo; sửa cả bản MATLAB khi đối chiếu |
| 2 | Vị trí dầm viết cứng (`x_spar_1 = 0.22125`, `x_spar_2 = 0.710625`), hình học cánh viết trong vòng lặp | Không sửa được từ ngoài | Đưa vào thông số Bước 3 |
| 3 | Hệ số tải `/2*1.3*3.8` và tỉ lệ 80/20 viết cứng trong code | Như trên | Đưa vào thông số F6.6 |
| 4 | Các giá trị chặn `F_shear = 0.01`, `M_t = 0.1` để tránh chia cho 0 | Kết quả nhỏ vô nghĩa khi tải bằng 0 | Xử lý riêng trường hợp tải bằng 0 |
| 5 | Khối "Skin bending deflection" luôn cho 0 (q0 = 0), code ghi "đề xuất bỏ" | Không | Bỏ khỏi phần mềm |
| 6 | `shear_flow.m`: trong 3 phương trình góc xoắn, số hạng dòng cắt hở q_b ở vế phải không chia cho 2A của ngăn (vế trái có chia), trái với Megson eq. 23.10 | Dòng cắt và ứng suất cắt trong vỏ khi chịu lực cắt bị tính nhỏ đi (cánh mẫu: ~10 lần); GJ và tâm cắt không bị ảnh hưởng | **Đã sửa trong phần mềm** (chia cho 2A). Cánh mẫu: SF nhỏ nhất 0.890 → 0.888. Phần ứng suất cắt vì vậy sẽ khác MATLAB gốc |
| 7 | `cross_section_analysis_CW.m`, hiệu chỉnh do vót (Megson 23.6): độ dốc mũ dầm dz/dy lấy hiệu vị trí mũ dầm của hai mặt cắt liền nhau | Tại chỗ đổi xếp lớp giữa các vùng, vị trí mũ dầm nhảy một bậc bằng thay đổi chiều dày vỏ (9 mm tại y = 3,75 m) → độ dốc giả, lực cắt sai (−191 kN thay vì 14,5 kN) tại mặt cắt cuối vùng, SF bụng dầm tụt nhọn 2,1 → 1,05 | **Đã sửa cả Fortran và file .m**: dz/dy = z_profile·(c_i − c_i+1)/dy (chỉ do vót; trong một vùng hai cách như nhau) |

---

## 8. Lộ trình
| Giai đoạn | Nội dung | Kết quả bàn giao |
|---|---|---|
| **G0** | Nhận đủ file MATLAB còn thiếu và kết quả MATLAB của project mẫu | Bộ dữ liệu đối chiếu |
| **G1** ✓ | Khung giao diện 2 cột (cây + nội dung, mục 3a), Bước 1–2 hoàn thiện (F1.x, F2.x), tiếng Anh, project JSON | App lớp/tấm tiếng Anh, hiển thị A, B, D |
| **G2** ✓ | Bước 3–4: hình học, danh sách NACA + xem trước profile, `section_calc` với kết cấu cố định | Đặc trưng mặt cắt khớp MATLAB, hình vẽ mặt cắt |
| **G3** ✓ | Bước 5–6: `beam_calc` (EB + Timoshenko), tần số, mode, tĩnh | Tần số và độ võng khớp MATLAB, hoạt hình mode |
| **G4** ✓ | Bước 7: ứng suất lớp, Tsai-Hill, ổn định | Biểu đồ chỉ số phá hủy |
| **G5** ✓ (trừ thử với học viên) | Khung công thức (T1), đóng gói Windows, thử nghiệm với nhóm học viên | Bản cài đặt phòng thí nghiệm |

---

## 9. Các quyết định đã chốt
| # | Nội dung | Quyết định |
|---|---|---|
| D1 | Tiêu chuẩn phá hủy | Chỉ Tsai-Hill |
| D2 | Nhập profile | Danh sách NACA 4 chữ số + profile mẫu, có hình xem trước (F3.1a) |
| D3 | Chạy Octave để đối chiếu | Phần mềm không dùng Octave; khi phát triển dùng Octave chạy code MATLAB để tạo kết quả đối chiếu (`tools/octave_reference.py`) |
| D4 | Số vùng theo sải | Cố định 3 vùng (KV1, KV2, cánh bên) |
| D5 | Khóa thông số để giao bài | Không cần |
| D6 | Tên phần mềm | Composite Wing Lab |
| D7 | Kết cấu cánh (xếp lớp, vật liệu, kích thước chi tiết) | Giữ nguyên như MATLAB, chỉ xem; mở rộng sau |
| D8 | Ngôn ngữ giao diện | Tiếng Anh |
| D9 | LAPACK | Liên kết tĩnh vào `.exe`, máy dùng không cần cài |
| D10 | Bố cục giao diện | 2 cột cố định: cây mô hình + vùng nội dung (bảng/form hoặc đồ họa); không có bảng nổi; giữ tkinter |
| D12 | `shear_flow.m` | Sửa lỗi chia 2A trong phần mềm (mục 7, dòng 6) |
| D14 | Độ dốc mũ dầm trong hiệu chỉnh do vót | Chỉ lấy theo hình học vót, bỏ bậc nhảy do đổi xếp lớp (mục 7, dòng 7) |
| D13 | Xếp lớp mũ dầm trước vùng 2 (12/2026) | Trên 16(woven/4UD)+woven, dưới 13(woven/4UD)+woven (trước: 14 và 11); sửa cả `cross_section_analysis_CW.m` |
| D11 | Cây mô hình | Icon cho từng mục; mục 4 đổi tên **Structure Details**; mục 6 **Solution** gồm Loads, Modal Analysis (Frequencies, Mode Shapes), Static Analysis (Total Deformation, X / Y / Z Deformation, Safety Factor); bước 7 Strength gộp vào Safety Factor; Explanation không ghi trích dẫn nguồn |

**Cần chủ dự án cung cấp:**
- `TimoshenkoBeam.m`, `eq_strain.m`, `aerodynamic_load.txt` (đã xác nhận sẽ upload).
- Kết quả MATLAB của project mẫu: `equivalent_beam_full_wing.txt`, bảng 20 tần số riêng, độ võng và góc xoắn theo sải, chỉ số Tsai-Hill lớn nhất của từng chi tiết.
