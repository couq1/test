# Từ điển feature

Sinh từ `research/feature_specs/lanl_cyber1.yaml`, phiên bản 0.1.0. Sửa đặc tả rồi sinh lại, không sửa công thức trong tài liệu này.

| Feature | Định nghĩa | Phép tính | Cửa sổ | Warm-up | Căn cứ |
|---|---|---|---|---|---|
| `prior_auth_record_count` | Số bản ghi auth của tài khoản có thời gian nguồn nhỏ hơn bản ghi hiện tại. | `history_count` | toàn lịch sử trước cutoff | 0 | B1.3 |
| `failure_fraction_prev10` | Tỷ lệ kết quả thất bại trong 10 bản ghi auth trước; không phải tỷ lệ đăng nhập thất bại riêng. | `ratio_previous` | 10 | 10 | B1.1/B8 |
| `target_device_distinct_prev10` | Số máy đích khác nhau trong 10 bản ghi auth trước của tài khoản. | `distinct_previous` | 10 | 10 | B2/B8 |
| `target_device_new_to_account` | Máy đích hiện tại chưa từng có trong lịch sử auth trước thời điểm hiện tại. | `new_value` | toàn lịch sử trước cutoff | 10 | B2/B5.2 |
| `source_device_new_to_account` | Máy nguồn hiện tại chưa từng có trong lịch sử auth trước thời điểm hiện tại. | `new_value` | toàn lịch sử trước cutoff | 10 | B2/B5.2 |

Cutoff: thời gian nguồn nhỏ hơn thời gian lần chấm; timestamp hòa không là lịch sử. Missing/warm-up giữ null và trạng thái. Khả dụng thực chưa biết, replay theo giả định trong protocol.
