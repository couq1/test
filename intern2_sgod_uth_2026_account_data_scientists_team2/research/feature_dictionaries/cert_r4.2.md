# Từ điển feature — CERT r4.2

Sinh từ `research/feature_specs/cert_r4.2.yaml`, phiên bản 0.2.0.
Đây là feature candidates trước profiling; không có candidate nào được chọn theo nhãn.

| Feature | Định nghĩa | Đầu ra | Cửa sổ | Warm-up | Cutoff |
|---|---|---|---|---|---|
| `prior_event_count` | Số event CERT có timestamp nguồn nhỏ hơn lần chấm | integer | toàn lịch sử | 0 | strictly earlier |
| `device_distinct_prev10` | Số máy khác nhau trong 10 event trước | integer | 10 event | 10 | strictly earlier |
| `device_new_to_account` | Máy hiện tại chưa từng xuất hiện trong lịch sử tài khoản | integer | toàn lịch sử | 10 | strictly earlier |
| `file_copy_fraction_prev10` | Tỉ lệ event `file_copy` trong 10 event có action_type nhận biết trước | number | 10 event | 10 | strictly earlier |

Tất cả feature giữ trạng thái missing rõ ràng. Không dùng answer-key, psychometric,
nội dung email/HTTP hoặc tên user/host dưới dạng thô.
