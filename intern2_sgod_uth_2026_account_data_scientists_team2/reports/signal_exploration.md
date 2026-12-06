# Signal exploration — CERT r4.2

## Trạng thái: chưa đo

EDA D hiện không có artifact nhãn development được nhập và ghim an toàn. Các manifest của năm resource đều khai báo `label_imports: []`, và `split_rule.committed: false`; do đó không thể phân tách đáng tin cậy ca có nhãn khỏi phần chưa xác minh. Không đọc answer key hoặc kiểm tra membership trong bước này.

Vì thiếu nhãn development có lineage hợp lệ, chưa thực hiện so sánh ca có nhãn với phần chưa xác minh, chưa chạy sensitivity analysis và không báo false positive, recall, precision, lead time hay hiệu quả detector. Protocol C1 có kế hoạch sensitivity theo positive-history baseline; kế hoạch đó vẫn chưa được thực thi.

Muốn đo signal cần hoàn tất split rule trước, tạo artifact annotation chỉ chứa development với lineage/hash và kiểm tra leakage độc lập, rồi chạy một tác vụ signal được cấp phép riêng theo protocol đã freeze.
