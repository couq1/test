
## 2026-11-30T04:24:08.363299+00:00 ? Engineering errata before accepted EDA B

Two incomplete notebook attempts were preserved: initial canonical-column mismatch and mixed numeric metadata/units. The latter attempt measured B0/B1 only before interruption. New execution separates quantities into stable tables and infers numeric types from all rows; no numeric results were patched. Cold-start handles a zero observed reference rate exactly as the existing template and reports numerator/denominator per concentration group. No split, preregistered PSI threshold, labels or feature formulas were changed from behavior findings. C1 remains frozen; no external reviewer or commit is claimed.

## 2026-11-30T04:55:33+00:00 — RBA sau EDA B

Nguồn bằng chứng: `rba-B-20261130T042205Z`, development `rba-full-01`. Năm ứng viên nhỏ được giữ cho profiling vì quan sát được account/network/country/outcome history, không vì nhãn hoặc metric detector. Feature spec 0.1.0 → 0.2.0 bổ sung quyết định và lineage sau EDA B. Warm-up 0/1/10 là định nghĩa cửa sổ/lịch sử đã khai báo trước; k mô tả ở B5.2 được báo riêng, không gọi warm-up này là k tối ưu. PSI/missing/cutoff sẽ quyết định giới hạn diễn giải ở C; không đổi C1 hoặc holdout.

## 2026-11-30T04:59:11+00:00 — RBA: áp dụng cold-start sau EDA B

Nguồn bằng chứng: `rba-B-20261130T042205Z`, development `rba-full-01`. Spec 0.3.0 giữ năm ứng viên để profiling, áp dụng k của B5.2 vào novelty: mạng 10, quốc gia 100 sự kiện lịch sử. Các phép đo số đếm lịch sử và cửa sổ đủ 10 giữ nguyên. Đây là áp dụng phương pháp template đã đăng ký vào kết quả B; không chọn theo nhãn, metric detector hoặc đổi C1/holdout. Bản 0.2.0 mới chỉ được dùng trong khởi tạo C, chưa tạo phép đo feature được chấp nhận; run đó được giữ với trạng thái failed. Độ phủ thấp do k sẽ được ghi rõ ở C1/C7.

## 2026-11-30T05:18:32+00:00 — Hoàn tất profiling feature

EDA C `rba-C-20261130T045946Z`; C5 1000 hàng, 0 lệch theo giả định source-time replay. Quyết định độ phủ/trùng lặp/ổn định nằm ở C1–C7 và báo cáo; giữ đủ cột profiling, chưa đổi detector hoặc chấm holdout. Các lần khởi tạo/thực thi lỗi được giữ riêng, không dùng làm kết quả chính thức.

## 2026-12-01 — Sắp xếp tài liệu nghiên cứu theo nguồn

Không có thay đổi về phương pháp. `research/research_protocol.md` chuyển thành
`research/protocols/rba.md`, `research/feature_spec.yaml` thành `research/feature_specs/rba.yaml`,
`research/feature_dictionary.md` thành `research/feature_dictionaries/rba.md`, cùng quy ước với LANL.
Feature spec giữ nguyên byte (SHA-256 `9ad7934d…`). Protocol chỉ sửa đường dẫn tương đối của các
liên kết, nên SHA-256 khác bản đóng băng `rba-prereg-01` (`5a43c7e8…`). Kết quả `rba-B-20261201T023044Z`
và `rba-C-20261201T043244Z` tham chiếu bản lưu kèm lần chạy, không bị ảnh hưởng; lần chạy lại B/C
của RBA phải freeze một preregistration mới.
