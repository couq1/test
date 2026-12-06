# Audit integrity và leakage — CERT r4.2

## Kết luận và trạng thái

**B9 hoàn tất cho phạm vi EDA B/C hiện có.** Run B hợp lệ chỉ đọc các artifact
`standardized_development` của năm resource, gồm HTTP; EDA C cũng chỉ đọc development
nhưng hiện bao phủ bốn resource. Chưa có mart/dashboard nào được publish trong
workspace. Cổng publish giới hạn B/C vào role development.

Run B ban đầu đã tính xong B0–B9 nhưng `finish()` thất bại do hai cột tỷ lệ ở B6.4
thiếu metadata tử số/mẫu số. Mình lưu bản failed gốc, bổ sung mẫu số union tính từ
các số đếm đã có, xác nhận các tỷ lệ cũ không đổi, rồi chạy lại kiểm tra EDA và cổng
publish. Chi tiết ở [`b6_4_schema_repair.json`](runs/cert_r4.2-B-20261205T174328Z-b65462e243cc/b6_4_schema_repair.json).

Audit không đọc bảng membership/holdout, answer key, hay thống kê nhãn holdout. Kết
luận dựa trên run metadata, hash input, role, mã cổng publish và kiểm tra schema; đây
không phải xác nhận độc lập trên membership.

## Bằng chứng

- Run B `cert_r4.2-B-20261205T174328Z-b65462e243cc` ở `results_b.json` có trạng thái
  `completed`, 86 bảng, 24 mục, 6 file parquet input; tất cả đều có role
  `standardized_development`. Scope ghi rõ năm resource `logon`, `device`, `file`,
  `email`, `http`, không có answer key, landing hoặc holdout. Cổng `_load_result` chấp
  nhận run này.
- Bản failed trước sửa được lưu ở
  `runs/cert_r4.2-B-20261205T174328Z-b65462e243cc/results_b.failed.json`. Repair chỉ
  thêm `union_accounts` và `union_account_days` vào bảng overlap, ghi rõ công thức
  `left + right - shared` và liên kết tử số/mẫu số cho hai tỷ lệ. Không đọc lại event
  hoặc nhãn; mọi giá trị tỷ lệ được giữ nguyên và đối soát lại.
- EDA C `cert_r4.2-C-20261205T090534Z-d981c30e2399` hoàn tất trên bốn file development
  (`logon`, `device`, `file`, `email`) với hash khớp manifest; không có HTTP. Kết luận
  C/feature không được suy rộng sang HTTP.
- Một run B cũ từng khai báo `cache_parquet` trên full cache trước split (gồm cả
  `http`, `ldap`), snapshot null và trạng thái `running`. Run đó bị loại khỏi kết quả
  được chấp nhận; chỉ dùng run B development ở trên.
- Tại thời điểm audit B9 chưa có mart/dashboard. Mã `publish.py` giới hạn stage B/C
  vào role `standardized_development`; dashboard được publish sau đó trong D.

## Findings và cách xử lý

| Phát hiện | Phân loại | Bằng chứng / xử lý |
|---|---|---|
| B cũ đọc full cache trước split | Chồng lấn split / access leakage | Cách ly, không dùng kết quả cũ. Run B hiện hành đã thay thế bằng năm snapshot development ghim, có hash và role đã qua cổng publish. |
| Schema tỷ lệ overlap B6.4 thiếu mẫu số | Lỗi nhất quán đầu ra | Đã thêm hai cột union có công thức; giữ nguyên phần trăm gốc; lưu bản failed và repair log; validator chấp nhận 86 bảng. |
| C chưa có HTTP | Giới hạn phạm vi | Chỉ áp dụng C cho logon/device/file/email. B9 access audit vẫn bao gồm HTTP trong run B; chưa dùng C để khẳng định chất lượng feature HTTP. |
| Feature manifest ghi một parent cho nhiều input | Lineage feature chưa đầy đủ | Đã ghi nhận; không dùng parent đơn lẻ làm lineage tổng hợp. Cần sửa/re-run trước khi phát hành artifact feature như kết quả tái lập. |
| `split_rule.committed=false` trong manifest B7 | Ngoại lệ governance của B4 | Giữ nguyên và công khai; không xem membership để sửa. B9 chứng minh phạm vi EDA chỉ đọc development, nhưng không xác nhận quy tắc đã được commit trước khi tạo snapshot. |
| Rò nhãn trực tiếp | Không thấy trong B/C hiện hành | B scope không có answer key/landing/holdout; C ghi tương tự; contracts tách nhãn khỏi event. Không nối nhãn vào EDA. |
| Thông tin tương lai / thứ tự thời gian | Giới hạn diễn giải | Canonical `event_time`, `observed_at`, `available_at` unknown. B dùng `source_event_time` như giờ mô phỏng; không tuyên bố availability, thứ tự thời gian thực hoặc phát hiện sớm. |
| Shortcut do dữ liệu synthetic | Rủi ro còn khi chọn feature | CERT là dữ liệu synthetic; không dùng generator/provenance hoặc trường gần nhãn làm feature. B chỉ mô tả hành vi; protocol/ablation phải xử lý rủi ro này trước đánh giá. |
| Dashboard đọc holdout | Chưa có artifact tại thời điểm B9 | Dashboard được publish sau đó trong D; panel behavior/features chỉ hiển thị B/C development, kèm hash resource lineage và manifest dashboard. |

## Quyết định B9

B9 đạt điều kiện access/leakage cho EDA B/C hiện có: không có bằng chứng chúng đọc
holdout; run B hiện hành đã được kiểm tra với toàn bộ input development và cổng
publish chấp nhận. Dashboard được tạo sau audit; các giới hạn của consumer được ghi ở mục D bên dưới.

Ngoại lệ B4 về `split_rule.committed=false`, giới hạn C chưa có HTTP và lineage feature
chưa đầy đủ vẫn còn mở; các mục này được ghi rõ và giới hạn phạm vi sử dụng, không bị
coi là bằng chứng B9 đã chứng nhận quy tắc holdout hoặc tính tái lập của feature.
Không đánh giá detector và không mở holdout trong audit này.


## D dashboard publication

Dashboard D được publish sau audit B9 từ mart của EDA results đã validate. Panel A dùng kết quả
chất lượng intake; các mục A3.5, A3.6, A8 và A9 phụ thuộc nhãn/holdout bị ẩn. Panel behavior
và feature chỉ lấy B/C với role `standardized_development`; dashboard hiển thị trực tiếp đường
dẫn, role, SHA-256 và kích thước của năm resource B cùng bốn resource C, cùng hash manifest.
Artifact và manifest nằm tại `data/runs/cert-r4.2-D-20261206-a49fddcd43ca/`.

D không đọc answer-key membership hoặc holdout labels. Signal comparison vẫn chưa đo. Dashboard
không phải xác nhận độc lập split membership; ngoại lệ `split_rule.committed=false`, C chưa có
HTTP và lineage feature C chưa đầy đủ tiếp tục được giữ nguyên.
