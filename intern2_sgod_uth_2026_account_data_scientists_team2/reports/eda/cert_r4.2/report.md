---
source_id: cert_r4.2
document_type: eda_report
template_version: 1.3.1
run_date: 2026-12-06
notebooks: ../../../notebooks/eda/cert_r4.2/
datasheet: ../../../research/datasets/datasheets/cert_r4.2.md
source_manifest: ../../../data/sources/cert_r4.2.yaml
---

# Báo cáo EDA: CERT r4.2

## Phạm vi và kết luận

CERT r4.2 là dữ liệu synthetic. EDA B dùng năm resource standardized development (`logon`, `device`, `file`, `email`, `http`), run `cert_r4.2-B-20261205T174328Z-b65462e243cc`; EDA C dùng bốn resource (`logon`, `device`, `file`, `email`), run `cert_r4.2-C-20261205T090534Z-d981c30e2399`. Không dùng holdout hoặc answer-key membership trong B/C/D. Source time là thời gian mô phỏng; timezone, observed time và availability không được xác nhận.

## Phần A. Cấu trúc và chất lượng

Run A `cert_r4.2-A-20261205T164627Z-942472ded498` hoàn tất với 44 mục. Đã ghi nhận: device có 6 bản ghi trùng nội dung khi bỏ ID (405.380 dòng); trùng thời điểm cùng account trong một giây xuất hiện ở logon (2), device (361), file (6.467), email (17.526); timezone không được datasheet xác định; header email trong datasheet là `attachment_count` nhưng raw source dùng `attachments`. Các giới hạn thời gian không cho phép xem timestamp như event-time vận hành.

## Phần B. Khám phá hành vi theo sáu trục

Run B dùng 23.544.533 event standardized development và 700 account token, với 6 parquet parts thuộc năm resource. Audit và repair B6.4: [data integrity audit](data_integrity_audit.md), [repair log](runs/cert_r4.2-B-20261205T174328Z-b65462e243cc/b6_4_schema_repair.json).

1. **Nhịp hoạt động:** phân bố event tập trung vừa phải (Gini 0,3857); 365/700 account đạt 80% tổng event. Không có account nào vượt 1% tổng volume.
2. **Quan hệ thực thể:** device-new là 14.580 event (0,061925%). Email/HTTP bao phủ toàn bộ 700 account; overlap là coverage của nguồn, không phải bằng chứng rủi ro.
3. **Chuỗi thao tác:** đo được các tần suất/chuỗi hành động trên event stream. B3.4 không áp dụng vì dữ liệu không có vòng đời request `requested → decided → completed`.
4. **Nhóm đồng cấp:** chưa đo được; B4 thiếu trường account role/peer trên snapshot event đã chuẩn hóa dù LDAP có ngữ cảnh riêng.
5. **Ổn định hai cửa sổ:** PSI event_count 0,7068 và span_days 5,627 cho thấy dịch chuyển lớn giữa hai phân phối source-time. failure_fraction 0,0000053, source_devices 0,00382 và active_days 0,02429 ổn định. Cửa sổ đầu có 700 account, cửa sổ sau 659.
6. **Quan hệ đa biến/đa nguồn:** B6.2 event_class/action_type có Cramér V=1, nên gần như ánh xạ xác định và không được tính như hai bằng chứng độc lập. B6.4 overlap được đo; B6.6 chưa đo được do chưa có đủ quan hệ device/file/email/psychometric trong snapshot.

Đây là mô tả dữ liệu development. Hai cửa sổ source-time không đại diện cho hai giai đoạn vận hành có thứ tự đã xác minh.

## Phần C. Feature profiling

Feature spec và dictionary: [specification](../../../research/feature_specs/cert_r4.2.yaml), [dictionary](../../../research/feature_dictionaries/cert_r4.2.md). Candidates được định nghĩa với grain `standardized_event`, lịch sử cùng account, cutoff strictly-earlier source time, warm-up và missing status tường minh; chúng chưa được chọn theo nhãn. Spec 0.2.0 sửa metadata đầu ra của `file_copy_fraction_prev10` từ integer sang number, khớp với phép tính fraction và dictionary. C run được ghim vào spec 0.1.0 trước sửa metadata; công thức và giá trị không đổi, nhưng C không được chạy lại theo phiên bản tài liệu mới.

C bao phủ logon/device/file/email, không có HTTP. `prior_event_count` đủ lịch sử ở 100% record. Với các feature cửa sổ 10 event, warm-up thiếu trên 7.001/3.146.463 record (0,2225%); coverage 99,7775%. C4 PSI: prior_event_count 3,9568 (large shift), device_distinct_prev10 0,04236, device_new_to_account 0,04250, file_copy_fraction_prev10 0,04065 (ổn định theo ngưỡng đăng ký). C5 replay khớp 1.000/1.000 mẫu theo giả định source-time; không xác nhận availability. C6 target support chưa thể xác nhận khi chưa có sandbox application logs.

## Signal và pattern

Signal chưa đo vì chưa có development annotations được import/ghim an toàn; xem [signal exploration](../../signal_exploration.md). Không có chỉ số false positive, recall, precision, lead time hay detector performance.

Pattern bottom-up được ghi tại [activity distribution shift](../../../research/patterns/cert_r4.2-activity-shift.md): `observed_atypical` chỉ ở mức phân phối dataset. Một story ba event có event ID và lineage truy về manifest nằm trong [data stories](../../data_stories.md). Scenario SC-09 vẫn `hypothesized`, có đối chứng lịch công việc/sao lưu hợp lệ.

## Evaluability, C2 và dashboard

Protocol C2 v0.3.0 tại [research protocol](../../../research/protocols/cert_r4.2.md) đóng băng cách xử lý H1–H3 trước khi mở holdout. H1/H3 Conditional chỉ cho case study; H2 Not Evaluable; không giả thuyết nào Ready. Holdout còn niêm phong và chưa chạy CV/metric.

Ma trận H1–H3 có đủ sáu chiều tại [evaluability matrix](../../../research/evaluability_matrix.yaml). H1/H3 là Conditional; H2 Not Evaluable. Nhãn và số đơn vị scenario chưa được đo theo link development an toàn. Feature/evaluation không phải bằng chứng detector tốt.

Dashboard ghép panel chất lượng cấu trúc từ A với behavior/features development-only từ B/C; các mục A3.5/A3.6/A8/A9 phụ thuộc nhãn/holdout được ẩn. HTML được lưu cùng manifest/hash ở [dashboard HTML](../../data/runs/cert-r4.2-D-20261206-a49fddcd43ca/dashboard.html) và [manifest](../../data/runs/cert-r4.2-D-20261206-a49fddcd43ca/manifest.json); có panel chất lượng/lineage, behavior, feature profiling và evaluability/coverage.

## Giới hạn còn lại

- `split_rule.committed=false` trong lịch sử B7; ngoại lệ pre-run được ghi ở B9 audit. C1 được commit sau B, nên không tuyên bố đạt điều kiện commit trước run.
- EDA C chưa có HTTP; feature lineage trong run C tham chiếu một parent logon dù profile dùng bốn resource.
- Chưa có peer/role, ticket, sandbox log, verified benign operational sample hay development annotation.
- Holdout vẫn chưa mở; không dùng answer-key membership. Không có tuyên bố hiệu quả detector.
