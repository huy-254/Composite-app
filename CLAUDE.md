# Composite Wing Lab — ghi chú bàn giao cho phiên làm việc tiếp theo

Phần mềm giảng dạy phân tích kết cấu cánh composite: lớp → tấm (CLT) → mặt cắt 3 ngăn →
dầm tương đương → dao động / tĩnh → hệ số an toàn Tsai-Hill. Giao diện Python (tkinter +
matplotlib, tiếng Anh), lõi tính toán Fortran. Chi tiết yêu cầu: `docs/PRD.md`. Cách chạy: `README.txt`.

## Trạng thái (02/12/2026)
- G1–G5 xong, trên nhánh `claude/tender-cannon-vx8vi3` (chưa gộp vào `main`, chưa có pull request).
- GitHub Actions `.github/workflows/build-windows.yml` build bộ cài Windows mỗi lần push
  (artifact `CompositeWingLab-windows`); publish một Release trên GitHub → workflow gắn file zip vào Release. Phiên Claude không tạo được Release (bị chặn), người dùng tự tạo trên web.
- Kiểm thử: `python -m unittest discover tests` (36 test). Selftest: `python app.py --selftest`.

## Quyết định đã chốt (chi tiết: docs/PRD.md mục 9)
- Kết cấu cánh cố định theo `cross_section_analysis_CW.m` / `main_CW.m` (3 vùng, chỉ xem).
- Giao diện 2 cột cố định: cây mô hình có icon + vùng nội dung; khung Explanation không ghi trích dẫn nguồn.
- Cây: 1 Materials, 2 Laminates, 3 Wing Geometry (Airfoil, Ribs), 4 Structure Details (Section
  Analysis, Section Viewer), 5 Beam Model, 6 Solution (Loads, Modal: Frequencies/Mode Shapes,
  Static: Total/Directional Deformation, Safety Factor › Ply Detail).
- Chỉ Tsai-Hill; profile NACA 4 chữ số + profile cánh mẫu; không dùng Octave.
- Không cần LAPACK: trị riêng bằng lặp không gian con tự viết (`beam.f90`).
- Đã sửa so với MATLAB: z-coordinate khi tính D (`laminate.f90`); dòng cắt trong `shear_flow`
  chia 2A (`section.f90`, PRD mục 7 dòng 6) → ứng suất cắt khác MATLAB gốc.

## Kiểm chứng
- Đặc trưng mặt cắt khớp `equivalent_beam_full_wing.txt` (MATLAB) ở 801 mặt cắt × 15 cột.
- Dầm: khớp lời giải giải tích; mô hình nửa cánh đối xứng/phản đối xứng = mô hình toàn cánh.
- CHƯA đối chiếu với MATLAB: tần số / độ võng (G3), chỉ số Tsai-Hill f_* (G4), lớp vải woven.
  Giá trị phần mềm (cánh mẫu, EB): f = 3.8209, 12.030, 17.461, 42.705, 54.717, 71.435 Hz (từng cặp);
  khối lượng 115.907 kg; đầu cánh w = 1.3858 m, φ = −0.192°; SF nhỏ nhất 0.888 (vỏ dưới, y = 1.76 m).

## Việc còn mở
- Người dùng gửi kết quả MATLAB để đối chiếu G3/G4.
- Release v1.0: người dùng tự tạo trên GitHub (đã hướng dẫn). Pull request gộp vào `main`: chưa hỏi lại.
- Thử bộ cài với học viên ở phòng thí nghiệm.

## Lưu ý kỹ thuật
- Fortran không phân biệt hoa thường: tránh trùng tên biến (đã gặp REINF/reinf, A/a, q/Q, S/s).
- Biên dịch: `./build_fortran.sh` (Linux), `./build_fortran.sh windows` (MinGW, tạo .exe);
  sau khi build windows, chỉ commit .exe có mã nguồn thay đổi.
- Người dùng muốn commit sau mỗi phần, trả lời bằng tiếng Việt.
