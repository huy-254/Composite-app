Composite Wing Lab - phần mềm phân tích kết cấu cánh composite (giảng dạy)
=========================================================================

Chạy chương trình:
   python app.py            (hoặc bấm đúp run_gui.bat trên Windows)

Yêu cầu: Python 3.10+ có tkinter, và matplotlib + numpy cho các biểu đồ:
   pip install -r requirements.txt

Bố cục: cây mô hình bên trái, vùng nội dung bên phải, khung Explanation ở dưới.
Đã làm (G1):
- 1 Materials: tạo lớp từ sợi + keo, lớp vải dệt (woven 0/90), nhập tay, lõi foam,
  lấy từ thư viện. Nút ⓘ cạnh mỗi kết quả hiện công thức và giá trị trung gian.
- 2 Laminates: xếp lớp, hình vẽ chồng lớp, ma trận A, B, D.
- Lưu/mở project (*.cwl), mở cánh mẫu (Open sample wing).
Đã làm (G2):
- 3 Wing Geometry: hình học cánh (vẽ lại ngay khi đổi số), Airfoil (NACA 4 chữ số
  + profile cánh mẫu, có hình xem trước), Ribs (vị trí gân).
- 4 Structure Details: bảng xếp lớp cố định của cánh mẫu; Section Analysis
  (EA, EI, EI_z, EI_xz, GJ, κGA, m, Im, tâm cắt, trọng tâm theo sải, biểu đồ + bảng,
  xuất equivalent_beam_full_wing.txt, so sánh với file MATLAB); Section Viewer
  (mặt cắt vẽ đúng tỷ lệ, phóng to bằng con lăn chuột, chọn vị trí trên hình chiếu bằng).
- Airfoil: NACA 4 chữ số, NACA 5 chữ số (thường và reflex), Joukowski; bấm để xem trước,
  nút Choose this airfoil để chọn.
- Materials: tạo lớp mới trong cửa sổ riêng (Apply = tính và thêm, OK = thêm và đóng, Cancel).
  Kết quả khớp file equivalent_beam_full_wing.txt của MATLAB (801 mặt cắt, 15 cột).
Đã làm (G3):
- 5 Beam Model: dầm Euler-Bernoulli / Timoshenko / cả hai, số mode.
- 6 Solution: Loads (tải tập trung, hệ số nhân, tỉ lệ chia dầm, hệ số tải, nhập
  từ file), Modal Analysis (bảng tần số, đối xứng/phản đối xứng, dạng dao động,
  hoạt hình 3D), Static Analysis (độ võng, góc xoắn, nội lực; Total, X, Y, Z
  Deformation: cánh 3D có profile thật, đúng tỷ lệ).
  Bộ giải trị riêng viết bằng Fortran (lặp không gian con), không cần LAPACK.
Đã làm (G4):
- Safety Factor: hệ số an toàn Tsai-Hill (SF = 1/f) của vỏ, dầm, mũ dầm, mũ phụ,
  gân theo sải; điểm nguy hiểm nhất; hệ số an toàn mất ổn định của vỏ và gân;
  ứng suất von Mises; bảng tổng hợp.
- Ply Detail: ứng suất σ1, σ2, τ12 và chỉ số Tsai-Hill của từng lớp tại mặt cắt
  bất kỳ (bấm chọn điểm trên biểu đồ Safety Factor rồi bấm Open Ply Detail).
  Tính theo phần ứng suất của cross_section_analysis_CW.m (kể cả hiệu chỉnh do vót).
  Khác MATLAB gốc ở một chỗ: shear_flow.m đã được sửa (số hạng dòng cắt hở chia cho
  2A của ngăn, Megson eq. 23.10), nên ứng suất cắt trong vỏ lớn hơn bản MATLAB.

Giao diện (12/2026): cây mô hình kiểu ANSYS với dấu trạng thái (✓ xong, ⚡ cần tính lại,
? thiếu đầu vào); hình 3D có thang màu và hệ trục kiểu ANSYS (bấm trục để nhìn dọc trục,
bấm quả cầu để về góc nhìn nghiêng); font Inter đóng gói kèm.

Ba chương trình (cùng một bộ code, cùng thư mục cài):
- CompositeWingLab.exe (python app.py)           - đầy đủ: ply, laminate, cánh, dầm, dao động, tĩnh, bền
- CompositeLab.exe     (python composite_lab.py)  - chỉ tính ply và laminate (biểu tượng cam)
- WingStructureLab.exe (python wing_structure_lab.py) - phần cánh: hình học đến hệ số an toàn (biểu tượng
  xanh ngọc)
Ba chương trình mở cùng loại file project (.cwl); mỗi chương trình chỉ hiện phần của mình.

Bộ cài Windows (không cần cài Python) - G5:
- Mỗi lần đẩy code lên GitHub, workflow "Build Windows package" (.github/workflows)
  chạy kiểm thử trên Windows, đóng gói và tạo 3 file zip độc lập: CompositeWingLab-windows.zip,
  CompositeLab-windows.zip, WingStructureLab-windows.zip (tải ở trang Actions › lần chạy ›
  Artifacts). Tạo Release trên GitHub thì workflow tự gắn 3 file zip vào Release.
- Tự đóng gói trên máy Windows: packaging\build_windows.bat -> dist\CompositeWingLab,
  dist\CompositeLab, dist\WingStructureLab: mỗi thư mục chạy riêng được (sao chép cả thư mục).
- Kiểm tra một máy đã cài: CompositeWingLab.exe --selftest report.txt
  (hoặc python app.py --selftest) - chạy toàn bộ chuỗi tính với cánh mẫu, so với MATLAB.
- Lỗi bất ngờ được ghi vào %USERPROFILE%\.composite_wing_lab\error.log, chương trình không tắt.

Biên dịch lại phần Fortran:
   Windows:      build_fortran.bat
   Linux/macOS:  ./build_fortran.sh            (tạo ply_calc, laminate_calc)
   Tạo .exe cho Windows từ Linux:  ./build_fortran.sh windows

Kiểm thử:
   python -m unittest discover tests
   (tests/test_matlab.py so tần số, độ võng đầu cánh, chỉ số Tsai-Hill với code MATLAB)

Chạy code MATLAB bằng Octave để tạo kết quả đối chiếu (chỉ khi phát triển):
   python tools/octave_reference.py thu_muc_ket_qua [--fix-shear-flow]

Cấu trúc mã nguồn:
- app.py              - điểm khởi động
- cwl/model.py        - dữ liệu project (lớp, tấm), lưu/mở file
- cwl/solvers.py      - gọi các chương trình Fortran
- cwl/mech.py         - đại số 3x3, Tsai-Hill, lớp vải dệt
- cwl/wing.py         - hình học cánh, profile, kết cấu cánh mẫu, phân tích mặt cắt
- section.f90         - Fortran: đặc trưng mặt cắt 3 ngăn (chuyển từ cross_section_analysis_CW.m)
- beam.f90            - Fortran: phần tử dầm EB/Timoshenko, bộ giải trị riêng và tĩnh
- cwl/beam.py         - tải, phân tích dao động và tĩnh của toàn cánh
- cwl/explanations.py - nội dung khung Explanation
- cwl/ui/             - giao diện (tkinter)
- tools/make_icons.py - tạo icon cho cây mô hình (cần Pillow, chỉ dùng khi phát triển)
