# AeroComp Studio (trước đây: Composite Wing Lab) — ghi chú bàn giao cho phiên làm việc tiếp theo

Phần mềm giảng dạy phân tích kết cấu cánh composite: lớp → tấm (CLT) → mặt cắt 3 ngăn →
dầm tương đương → dao động / tĩnh → hệ số an toàn Tsai-Hill. Giao diện Python (tkinter +
matplotlib, tiếng Anh), lõi tính toán Fortran. Chi tiết yêu cầu: `docs/PRD.md`. Cách chạy: `README.txt`.

## Trạng thái (02/12/2026)
- G1–G5 xong, trên nhánh `claude/tender-cannon-vx8vi3` (chưa gộp vào `main`, chưa có pull request).
- GitHub Actions `.github/workflows/build-windows.yml` build bộ cài Windows mỗi lần push
  (3 artifact `AeroCompStudio-windows`, `LamiCalc-windows`, `WingStruct-windows`); publish một Release trên GitHub → workflow gắn file zip vào Release. Phiên Claude không tạo được Release (bị chặn), người dùng tự tạo trên web.
- Kiểm thử: `python -m unittest discover tests` (75 test; `tests/test_ui.py` mở mọi trang, tự bỏ qua khi không có
  màn hình, chạy được với `xvfb-run` trên Linux và chạy trên Windows CI). Selftest: `python app.py --selftest`.
- 02/12/2026: đợt cải tiến giao diện theo phản hồi chạy thử (ẩn cửa sổ console khi gọi Fortran, Section Viewer
  vẽ đúng hình học + chọn vị trí trên hình chiếu bằng, cánh 3D có profile thật/đúng tỷ lệ, X/Y/Z Deformation,
  Safety Factor tick chọn đường) và tăng mũ dầm trước vùng 2. Đợt 2: X/Y/Z Deformation chỉ biến dạng theo phương đó,
  đồ thị chỉ vẽ khi khung có kích thước thật, dải thông báo cố định, profile NACA 5 số/reflex/Joukowski + nút
  Choose this airfoil, giải thích riêng A/B/D, tạo lớp trong cửa sổ PlyDialog (OK/Apply/Cancel).

- 14/12/2026 bước 1 WingStruct: hai loại project, hiện chỉ có **cánh UAV nhỏ** (layout "uav", `wing.evaluate_uav`,
  `uav_zone`, `cwl/ui/panels/uav.py`): sải 2–4 m, chữ nhật/taper, 1 xếp lớp cho cả cánh (vỏ có/không foam, số tổ hợp
  1W+4UD; Spar 1/2: cap số tổ hợp, web số lớp woven ±45° + lõi foam 4 mm cố định), lớp UD/woven 0.125 mm
  (ply cơ sở 0.0625 mm vì solver chỉ nhận 1 chiều dày ply), kiểm tra vừa profile ở đầu cánh (≤ 80 % chiều cao).
  Tải bay (`beam.FLIGHT_FIELDS`): m, n, SF, phân bố elip/đều, lực đặt ở 1/4 dây. Profile diamond/hexagon ẩn với UAV.
  `SectionView` (structure.py) vẽ mặt cắt đúng tỷ lệ, dùng chung cho Section Viewer và Structure Details UAV.
  Cánh tên lửa (mô hình tấm, lõi foam + vỏ woven ±45°, chỉ nhập số lớp woven, ngàm dọc dây gốc, tải nhập tay,
  flutter để sau). AeroComp Studio giữ nguyên cánh MATLAB.
- Bước 2 (cánh tên lửa): `cwl/fin.py` (Fin, evaluate_fin: delta / clipped delta / trapezoid, kích thước mm, vải
  woven 0.25 mm/lớp 1610 kg/m³, foam PVC 60 kg/m³, lõi = dày profile − 2 lớp vỏ, kiểm tra 2 vỏ ≤ 80 % dày gốc),
  layout "fin" (`Project.is_fin`, `fin()`, `model.new_project("fin")`, `sample_project("fin")`), cây FIN_NODES
  (Airfoil, Fin Geometry, Fin Layup, Plate Model, Solution), trang `cwl/ui/panels/fin.py`; Solution là
  PlannedPanel. Màn hình khởi động WingStruct chọn loại cánh bằng thẻ.
- Bước 3: bộ giải tấm Mindlin `plate.f90` + `plate_calc.f90` (phần tử MITC4, w/βx/βy mỗi nút, ma trận băng biến đổi,
  lặp không gian con như beam.f90; job 1 dao động, 2 tĩnh có áp suất từng phần tử, 3 cả hai; in thêm 5 biến dạng
  tại tâm phần tử). `cwl/plate.py`: lưới có cấu trúc theo dây × sải (Coarse 12×8, Medium 20×12, Fine 32×20,
  đầu delta gộp 1 nút), độ cứng D/S/ρh/ρI của từng phần tử lấy trung bình 3×3 điểm (vỏ woven = 2 lớp UD ±45°,
  lõi foam, cắt ngang d²/(c/Gc + 2s/Gw); chỗ mỏng hơn 2 vỏ là woven đặc), mức lưới ở `geometry["mesh"]`.
  Đối chiếu (`tests/test_plate.py`): tấm vuông công-xôn λ = 3.471, 8.506, 21.28, 27.20, 30.95 (sai < 1.2 %),
  dải dài = dầm (tần số, độ võng đầu < 0.2 %). Cánh mẫu Medium: 332, 823, 897, 1317 Hz, khối lượng lưới 114 g.
  Trang Plate Model: chọn lưới, hình lưới tô theo D11, nút ngàm, Quick check 4 tần số.
- Bước 4 (cánh tên lửa): `plate.LOAD_FIELDS` (N, x_cp, y_cp mm, SF; tick "At the area centroid" mặc định),
  áp suất tuyến tính trên phần tử có hợp lực N·SF đặt tại CP (`pressure_field`), `modal_analysis` (6 mode, tên
  1st/2nd bending/torsion), `static_analysis` (độ võng, SF từng phần tử). Bền: mỗi lớp woven = 2 lớp UD ±45°,
  ε = z·κ tại mặt ngoài từng lớp, Tsai-Hill f (như section.f90, SF = 1/f); lõi foam τ = Q/d so với 0.93 MPa, chỉ
  tính khi lõi ≥ 2 lớp vỏ (sát mép là tấm vải). Project.run_modal/run_static rẽ nhánh khi is_fin, kết quả ở
  `modal["fin"]`, `static["fin"]`. Cây fin: Solution › Loads, Modal Analysis › Mode Shapes, Static Analysis ›
  Total Deformation, Safety Factor; trang ở `cwl/ui/panels/fin_results.py` (Fin3D trong plots.py; ModeShapesPanel
  có hook _theories/_mode_count/_make_geom/_mode_setup). Cánh mẫu: 1500 N × 1.5, võng 8.07 mm, SF nhỏ nhất 1.27
  (lõi foam cắt gần gốc), f1 = 332 Hz. Flutter chưa làm.
- 14/12/2026 góp ý giao diện WingStruct: không có khung Explanation (`Edition.explanation=False`; Help › Quick guide
  mở cửa sổ riêng); Loads là mục cấp 1 trước Beam Model / Plate Model (`tree.tree_nodes`, chỉ WingStruct);
  tải UAV có 2 trường hợp (`loads["case"]` flight/point): lực tập trung F tại khoảng cách y từ gốc hoặc tick
  "At the wing tip" (`beam.point_case`, đặt ở 1/4 dây, không cộng trọng lượng cánh, không nhân SF);
  hệ trục 3D nằm dưới thang màu ở cột phải (Wing3D.fit không chừa góc nữa); Static Analysis / Deformation:
  dải thông báo nằm bên phải dòng tóm tắt/điều khiển để đồ thị chiếm hết chiều cao; icon mới plate, fingeo
  (clipped delta), finlayup (tools/make_icons.py).

- 18/12/2026 báo cáo LamiCalc (docs/*.docx): mục 2.5 viết theo Ersoy 2013 §3.1 (Q, Q̄ khai triển theo θ, không dùng
  ma trận Reuter, nghịch đảo ABD), Hình 2.4 bản đồ ABD vẽ lại theo Helali 2016 Hình 5; chương 5 so với thực nghiệm
  AS4/3501-6 (Al-Hadidi 2026, Soden 2004) và Helali 2016. Script: tools/report_figures/ (build_lamicalc_report.py
  dựng từ bản docx ở commit c2cdb36, clt_figures*.py, ch5_figures.py vẽ hình).

- 18/12/2026 kiểm chứng WingStruct bằng ANSYS MAPDL 2023 R1 (chương 5 báo cáo): `tools/ansys_compare/` — gen.py sinh
  uav.inp (vỏ SHELL181 xếp lớp, bụng dầm nối cứng bằng CE, sườn giữa 2 dầm; 30 mode, tải bay, Tsai-Hill từng lớp),
  sec_root/mid/tip.inp (đoạn thẳng 1.5 m, 5 tải đơn vị → EA, EI, EI_z, GJ, tâm cắt, trục trung hoà, khối lượng),
  fin.inp (lưới 3× Medium), run_all.bat; compare.py đọc *.txt/*.out → bảng, hình, MAC; selftest.py kiểm tra đường
  đọc bằng kết quả giả (lấy từ chính lời giải dầm/tấm). Phiên Claude không chạy được ANSYS: người dùng chạy .bat rồi gửi file.
  Kết quả thật (người dùng chạy 18/12/2026) ở tools/ansys_compare/results/raw; chương 5 báo cáo WingStruct dựng bằng
  tools/report_figures/build_wingstruct_ch5.py (hình: compare.py ... --vi, ch5_wingstruct_figures.py). Kết quả chính:
  Timoshenko f1 −0.2 %, võng đầu cánh +2.1 % (EB −2.0 %), GJ của thành mỏng cao hơn FEM 11–16 %, tâm cắt lệch
  trước ~12 mm, các mode xoắn cao hơn 8–13 %; cánh tên lửa w −0.3 %, f1 +0.9 % (Medium).

## Quyết định đã chốt (chi tiết: docs/PRD.md mục 9)
- Kết cấu cánh cố định theo `cross_section_analysis_CW.m` / `main_CW.m` (3 vùng, chỉ xem).
- Giao diện 2 cột cố định: cây mô hình có icon + vùng nội dung; khung Explanation không ghi trích dẫn nguồn.
- Cây (không đánh số, vẽ kiểu ANSYS trên Canvas, `cwl/ui/tree.py`): Create Ply, Create Laminate, Wing Geometry
  (Airfoil, Ribs), Structure Details (Section Analysis, Section Viewer), Beam Model, Solution (Loads, Modal:
  Frequencies/Mode Shapes, Static: Total, X, Y, Z Deformation, Safety Factor › Ply Detail).
  Dấu trạng thái: ✓ xanh = xong, ⚡ vàng = cần tính lại, ? đỏ = thiếu/sai đầu vào.
- Giao diện: font Roboto (TTF hinted) + JetBrains Mono đóng gói trong `cwl/ui/fonts` (nạp riêng cho tiến trình;
  Inter OTF đã bỏ vì hiển thị mảnh trên Windows/GDI), bảng màu nền xám xanh + thẻ trắng (`theme.py`), AutoScrollbar tự ẩn nhưng giữ chỗ, nút Calculate/Run/Solve ẩn khi đã tính xong.
- Hình 3D kiểu ANSYS: nền xanh nhạt dần, thang màu cột phải (Max/Min đậm), hệ trục `plots.Triad` bấm được;
  `Wing3D.fit` dùng chiếu vuông góc + tự tính zoom theo góc nhìn (không cắt cánh, chừa góc hệ trục).
  Mode Shapes dựng trước 13 khung hình rồi mới chạy hoạt hình.
- Ba chương trình từ một bộ code (`cwl.EDITIONS`, `cwl.edition()`): AeroComp Studio (app.py, đầy đủ, icon xanh
  dương: cánh + huy hiệu chồng lớp), LamiCalc (composite_lab.py, chỉ ply + laminate, icon cam: chồng lớp sợi),
  WingStruct (wing_structure_lab.py, từ Airfoil, icon xanh ngọc: profile với 2 dầm chữ C). Icon vẽ bằng
  `tools/app_icons.py`. Cây lọc theo `Edition.has`; gói PyInstaller: 3 thư mục độc lập
  (dist/AeroCompStudio, dist/LamiCalc, dist/WingStruct), 3 file zip; file project vẫn ghi
  "Composite Wing Lab project" để mở được file cũ; bootloader biên dịch trên CI; version_info.txt là mẫu cho từng .exe.
- Đã bỏ hai chương trình cũ composite_app.py, gui_ply.py. Gói PyInstaller lọc bớt dữ liệu matplotlib không dùng.
- Chỉ Tsai-Hill; profile NACA 4 chữ số + profile cánh mẫu; phần mềm không dùng Octave.
- Vùng 2 (1.75–3.75 m): mũ dầm trước trên 16(woven/4UD)+woven, dưới 13(woven/4UD)+woven (đã sửa cả file .m).
- Không cần LAPACK: trị riêng bằng lặp không gian con tự viết (`beam.f90`).
- Đã sửa so với MATLAB: z-coordinate khi tính D (`laminate.f90`); dòng cắt trong `shear_flow`
  chia 2A (`section.f90`, PRD mục 7 dòng 6) → ứng suất cắt khác MATLAB gốc; độ dốc mũ dầm trong hiệu chỉnh
  do vót chỉ lấy theo hình học (PRD mục 7 dòng 7, sửa cả Fortran và cross_section_analysis_CW.m).

## Kiểm chứng
- Đặc trưng mặt cắt khớp `equivalent_beam_full_wing.txt` (MATLAB) ở 801 mặt cắt × 15 cột.
- Dầm: khớp lời giải giải tích; mô hình nửa cánh đối xứng/phản đối xứng = mô hình toàn cánh.
- Octave chạy code MATLAB: `python tools/octave_reference.py DIR [--fix-shear-flow]` (cài `apt-get install octave`,
  ~3 phút/lần). Với code gốc cho ra equivalent_beam_full_wing.txt giống hệt từng byte file MATLAB của người dùng.
  File tham chiếu trong repo đã tạo lại bằng cách này cho xếp lớp vùng 2 mới.
- Đã khớp MATLAB (`tests/test_matlab.py`): tần số EB 3.885, 12.093, 17.423, 42.810, 54.517, 71.281 Hz (từng cặp);
  đầu cánh w = 1.340075 m, φ = −0.198958°, u = −0.013493 m; 18 chỉ số Tsai-Hill (sai khác ~1e-8, khi áp cùng
  chỗ sửa shear_flow cho MATLAB); buckling. Chưa đối chiếu: lớp vải woven.
- Khối lượng: MATLAB in Σm·dy = 117.125 kg; phần mềm in tích phân hình thang 117.041 kg (khớp ma trận khối lượng dầm).
- SF nhỏ nhất 0.964 (vỏ dưới/trên, y = 1.76–1.92 m, đầu vùng 2): mũ dầm đã đủ bền, vỏ vùng 2 vẫn < 1.

## Việc còn mở
- Vỏ vùng 2 gần y = 1.76 m còn SF < 1: chờ người dùng quyết định có gia cường vỏ không.
- Release v1.0: người dùng tự tạo trên GitHub (đã hướng dẫn). Pull request gộp vào `main`: chưa hỏi lại.
- Thử bộ cài với học viên ở phòng thí nghiệm.
- Chuyển trang: MainWindow giữ tối đa 30 trang đã dựng (khoá = node, + selected_mode / detail_target), dùng lại khi
  `revision` chưa đổi (tăng ở mark_dirty, refresh_tree, mở project). Trang nặng vẽ đồ thị qua `Panel.after_shown`.
  Panel có `on_shown` (mỗi lần hiện) và `on_hidden` (Mode Shapes dừng hoạt hình). Nếu chưa đủ mượt: cân nhắc Qt.
- Người dùng từ chối mở host m-selig.ae.illinois.edu: profile chỉ gồm các họ tính bằng công thức.

## Lưu ý kỹ thuật
- Fortran không phân biệt hoa thường: tránh trùng tên biến (đã gặp REINF/reinf, A/a, q/Q, S/s).
- Biên dịch: `./build_fortran.sh` (Linux), `./build_fortran.sh windows` (MinGW, tạo .exe);
  sau khi build windows, chỉ commit .exe có mã nguồn thay đổi.
- Người dùng muốn commit sau mỗi phần, trả lời bằng tiếng Việt.
