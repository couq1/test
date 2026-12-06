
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

## 2026-12-05 — CERT r4.2

Bổ sung mapping khai báo cho logon, device, file, email và HTTP. Dữ liệu landing/labels
không còn trong working tree tại lần cập nhật này, nên không chạy ingest, không đo
holdout và không chọn feature theo nhãn. Candidate feature và protocol được ghi theo
cùng boundary preregistration; answer key không được dùng làm feature.


## 2026-12-06 ? CERT r4.2: EDA D ho?n t?t tr?n development

Ngu?n b?ng ch?ng: EDA A `cert_r4.2-A-20261205T164627Z-942472ded498`, B `cert_r4.2-B-20261205T174328Z-b65462e243cc` (n?m resource development), C `cert_r4.2-C-20261205T090534Z-d981c30e2399` (b?n resource). B/C ch? d?ng `standardized_development`; kh?ng ??c holdout ho?c answer-key membership. C ?? c? feature candidate/profiling, nh?ng ch?a bao ph? HTTP.

Ghi nh?n s?u tr?c B trong b?o c?o EDA: nh?p ho?t ??ng, quan h? th?c th?, chu?i thao t?c, peer group ch?a ?o do thi?u role tr?n event, ?n ??nh source-time gi?a hai c?a s?, v? li?n h? ?a bi?n/?a ngu?n (B6.6 ch?a ?o do thi?u snapshot ?? ngu?n). Pattern activity distribution shift ???c g?n `observed_atypical` ? c?p ph?n ph?i dataset; scenario SC-09 l? gi? thuy?t c? counterpart c?ng vi?c h?p l?. Data Story DS-CERT-02 truy v? ba event ID c?ng B7 manifests.

Signal comparison v?n ch?a ?o: B7 manifests kh?ng c? development label import v? split rule ch?a commit. Kh?ng b?o metric detector. Tr?ng th?i `observed_atypical` kh?ng m? t? m?t account ho?c ca t?n c?ng. Th?i gian v?n l? source-time m? ph?ng; timezone/availability ch?a bi?t.

Ghi ch? n?y thay th? ph?n m? t? c? ng?y 2026-12-05 r?ng landing/labels kh?ng c?n trong working tree: c?c snapshot development ?? ???c kh?i ph?c v? ch?y sau ghi ch? ??.


## 2026-12-06 — CERT r4.2: EDA D hoàn tất trên development

Nguồn bằng chứng: EDA A `cert_r4.2-A-20261205T164627Z-942472ded498`, B `cert_r4.2-B-20261205T174328Z-b65462e243cc` (năm resource development), C `cert_r4.2-C-20261205T090534Z-d981c30e2399` (bốn resource). B/C chỉ dùng `standardized_development`; không đọc holdout hoặc answer-key membership. C đã có feature candidate/profiling, nhưng chưa bao phủ HTTP.

Ghi nhận sáu trục B trong báo cáo EDA: nhịp hoạt động, quan hệ thực thể, chuỗi thao tác, peer group chưa đo do thiếu role trên event, ổn định source-time giữa hai cửa sổ, và liên hệ đa biến/đa nguồn (B6.6 chưa đo do thiếu snapshot đủ nguồn). Pattern activity distribution shift được gắn `observed_atypical` ở cấp phân phối dataset; scenario SC-09 là giả thuyết có counterpart công việc hợp lệ. Data Story DS-CERT-02 truy về ba event ID cùng B7 manifests.

Signal comparison vẫn chưa đo: B7 manifests không có development label import và split rule chưa commit. Không báo metric detector. Trạng thái `observed_atypical` không mô tả một account hoặc ca tấn công. Thời gian vẫn là source-time mô phỏng; timezone/availability chưa biết.

Ghi chú này thay thế phần mô tả cũ ngày 2026-12-05 rằng landing/labels không còn trong working tree: các snapshot development đã được khôi phục và chạy sau ghi chú đó.
