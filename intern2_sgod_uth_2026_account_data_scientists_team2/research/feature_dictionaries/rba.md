# Từ điển feature

Sinh từ `research/feature_specs/rba.yaml`, phiên bản 0.3.0. Sửa đặc tả rồi sinh lại, không sửa công thức trong tài liệu này.

| Feature | Định nghĩa | Phép tính | Cửa sổ | Warm-up | Căn cứ |
|---|---|---|---|---|---|
| `prior_event_count` | Số lần đăng nhập đã có trước lần chấm, không gồm thời điểm hiện tại. | `history_count` | toàn lịch sử trước cutoff | 0 | B1.3 |
| `failure_fraction_prev10` | Tỷ lệ thất bại trong 10 lần đăng nhập trước, khi mọi kết quả lịch sử đều được quan sát. | `ratio_previous` | 10 | 10 | B2 |
| `network_distinct_prev10` | Số mạng khác nhau trong 10 lần đăng nhập trước; không phải số thiết bị. | `distinct_previous` | 10 | 10 | B2 |
| `network_new_to_account` | Mạng của lần chấm chưa xuất hiện ở thời điểm nhỏ hơn trong lịch sử tài khoản. | `new_value` | toàn lịch sử trước cutoff | 10 | B2 |
| `country_new_to_account` | Token quốc gia synthetic của lần chấm chưa xuất hiện trong lịch sử; không suy vị trí thật. | `new_value` | toàn lịch sử trước cutoff | 100 | B2 |

Cutoff: thời gian nguồn nhỏ hơn thời gian lần chấm; timestamp hòa không là lịch sử. Missing/warm-up giữ null và trạng thái. Khả dụng thực chưa biết, replay theo giả định trong protocol.
