# B8 — Curated và chất lượng CERT r4.2

## Phạm vi và lineage

B8 đã chạy cho cả năm resource nghiên cứu: `device`, `email`, `file`, `http`, `logon`.
Mỗi curated run ghim một B7 manifest bất biến, chỉ đọc development và không resolve
lại pointer trong lúc xử lý. Các snapshot dùng cùng release, identity namespace,
key version K2 và identity-key check.

| Resource | B7 parent run | B8 curated run |
|---|---|---|
| device | `cert-r4.2-device-k2-01` | `cert-r4.2-curated-device-k2-01` |
| email | `cert-r4.2-email-k2-01` | `cert-r4.2-curated-email-k2-04` |
| file | `cert-r4.2-file-k2-01` | `cert-r4.2-curated-file-k2-01` |
| http | `cert-r4.2-http-k2-01` | `cert-r4.2-curated-http-k2-01` |
| logon | `cert-r4.2-logon-k2-01` | `cert-r4.2-curated-logon-k2-01` |

Mỗi run có `manifest.json`, `quality.json`, `timeline.json` và
`account_summary.parquet` tại `data/runs/<curated_run>/` và
`data/development/cert_r4.2/curated/<curated_run>/`. Timeline là view ghim, không
materialize/copy event. Pointer B7 hiện trỏ HTTP; các curated resource khác vẫn
ghim parent run riêng nên không phụ thuộc pointer hiện tại.

## Đối soát ingest → curated

| Resource | In-scope / accepted | DLQ | Development events | Holdout, loại khỏi curated | Accounts / summary rows | Events trong summary |
|---|---:|---:|---:|---:|---:|---:|
| device | 405.380 / 405.380 | 0 | 317.653 | 87.727 | 185 / 185 | 317.653 |
| email | 2.629.979 / 2.629.979 | 0 | 1.883.861 | 746.118 | 700 / 700 | 1.883.861 |
| file | 445.581 / 445.581 | 0 | 350.008 | 95.573 | 184 / 184 | 350.008 |
| http | 28.434.423 / 28.434.423 | 0 | 20.398.070 | 8.036.353 | 700 / 700 | 20.398.070 |
| logon | 854.859 / 854.859 | 0 | 594.941 | 259.918 | 700 / 700 | 594.941 |
| **Tổng** | **32.770.222 / 32.770.222** | **0** | **23.544.533** | **9.225.689** | — | **23.544.533** |

Ở từng resource, các cổng curated đều đạt: event count khớp manifest parent; summary
row count khớp account count; tổng `event_count` bằng số event có `account_key`;
không thiếu account key; summary chỉ chứa `account_key,event_count`; không có trường
nhãn trong event hoặc summary; không tạo session/phiên giả. Kiểm tra duplicate
`q_unique_source_event` của cả năm parent đều có 0 vi phạm.

## Thời gian, định danh và nhãn

- Cả 23.544.533 development events đều có `event_time_status=unknown` và không có
  `event_time` parse được. `observed_at` và `availability` cũng unknown trên toàn bộ
  các resource. Vì vậy timeline artifacts giữ lineage và event inventory, nhưng
  không tạo được thứ tự thời gian hợp lệ; không dùng chúng cho phân tích chuỗi thời
  gian hoặc sessionization.
- `account_key` không thiếu. Số account trong từng resource là cardinality của
  summary tương ứng. Cùng key version/namespace/check cho phép giữ nguyên khóa định
  danh giữa resource, nhưng số đo này không chứng minh không có HMAC collision.
- Không resource nào có annotation development hoặc label link trong snapshot. Ghi
  label linkage là `N/A`, không diễn giải thành 0% link thành công. Không có label
  nào mất cùng record bị từ chối vì cả năm resource có DLQ bằng 0; answer key vẫn
  tách riêng và không được dùng làm feature.
- Mọi bản ghi trong scope đều được adapter chấp nhận; tuy nhiên timestamp null/unknown
  là thiếu khả năng quan sát, không phải bằng chứng parse coverage tốt. Các trường
  đặc thù resource khác để null không được coi là lỗi thiếu của resource không phát
  ra chúng.

## Ngoại lệ B7 cần giữ trong lineage

Các run K2 được publish bằng cổng `--allow-uncommitted-rule`; manifest ghi
`split_rule.committed=false` và SHA của quy tắc đã dùng. Đây là trạng thái minh bạch
của snapshot hiện hành, không phải xác nhận rằng điều kiện commit trong workflow B7
đã đạt. B9 cần dẫn đúng ngoại lệ này; không đổi membership hoặc diễn giải holdout như
đã được chấp thuận độc lập.
