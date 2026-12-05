# Audit toàn vẹn dữ liệu, leakage và shortcut — RBA (B9)

## 1. Phạm vi

Nguồn RBA: 31.269.264 lần đăng nhập, mapping `mappings/rba/login_log.yaml`, hợp đồng
`account_events`, quy tắc chia tập `research/holdout_rules.md` mục 3.1. Bằng chứng dẫn theo mã
hạng mục EDA A (A1–A9), mapping và datasheet.

## 2. Chia tập

| Tập | Bản ghi | Tài khoản | Bản ghi ATO dương | Tài khoản ATO dương |
|---|---|---|---|---|
| development | 14.279.635 | 2.657.144 | 99 | 97 |
| holdout | 16.989.629 | 2.716.183 | 42 | 42 |
| Tổng | 31.269.264 = N | — | 141 = N_r | — |

Mốc `T = 2020-08-20T15:45:00.832` là thời gian nguồn của bản ghi ATO dương thứ k = 99 (70%
của 141). Không có bản ghi ngoài phạm vi; hai tập rời nhau và cộng đủ N. Toàn nguồn có 138 tài
khoản ATO dương (A3.6), ít hơn 97 + 42 = 139: một tài khoản có bản ghi ATO ở cả hai tập.

## 3. Phát hiện và cách xử lý

| # | Loại | Phát hiện | Bằng chứng | Xử lý |
|---|---|---|---|---|
| 1 | Rò nhãn trực tiếp | `Is Account Takeover` và `Is Attack IP` nằm cùng dòng với sự kiện | Mapping: `category: label`, `action: drop`; chỉ vào `dataset_labels` (annotations 28.559.270 dev = 2 × 14.279.635; 33.979.258 holdout = 2 × 16.989.629) | Không có trong sự kiện chuẩn hóa. EDA 02/03 chỉ đọc artifact `standardized` của development. Phân tích theo nhãn thuộc tác vụ signal riêng |
| 2 | Rò nhãn gián tiếp | Attack IP là chỉ báo do cơ chế sinh gán, không phải ATO | Datasheet, mapping limitations | Bị loại khỏi sự kiện; không dùng làm feature hay thay thế nhãn ATO |
| 3 | Thông tin tương lai | Mỗi dòng mang kết quả của chính lần thử (`outcome`) | Mapping: `stage: attempted`, outcome lấy từ `Login Successful` | Protocol mục 5 cấm dùng outcome hiện tại. Feature chỉ dùng outcome lịch sử với `cutoff: strictly_earlier_source_time`; cùng timestamp không tính là lịch sử; EDA 03 đối chiếu trên mẫu với cài đặt tham chiếu độc lập (`validate_sample`) |
| 4 | Thông tin tương lai | RTT có thể phụ thuộc kết quả đăng nhập | Datasheet mục 5.2 | Không có feature nào dùng `round_trip_time_ms` |
| 5 | Thông tin tương lai | Không biết thời điểm khả dụng của sự kiện và nhãn | `event_time`, `observed_at`, `available_at` đều unknown (0 bản ghi có giá trị) | Replay giả định khả dụng tại thời gian nguồn; không purging/embargo (holdout rules 2.1 điều 5); giới hạn ghi trong mọi kết quả |
| 6 | Chồng lấn do chia tập | Cùng tài khoản xuất hiện ở cả hai tập | Chia theo thời gian, không theo tài khoản | Đúng thiết kế: sự kiện holdout được dùng lịch sử trước nó; nhãn holdout không dùng để huấn luyện. Báo cáo phụ trên tài khoản mới |
| 7 | Chồng lấn do chia tập | Một tài khoản có bản ghi ATO dương ở cả development và holdout | A3.6: 138 tài khoản ATO trên toàn nguồn, 97 ở development, 42 ở holdout | Ca này không độc lập giữa hai tập. Đánh giá holdout theo ca báo cả có và không có tài khoản này |
| 8 | Chồng lấn do chia tập | Mốc T chọn theo thứ hạng nhãn dương, nên số dương của holdout (42) đã biết | Holdout rules 3.1, ngoại lệ một lần do người dùng duyệt | Chỉ biết số đếm tổng hợp; không dịch mốc thêm; thiếu mẫu ghi Conditional |
| 9 | Shortcut do cơ chế sinh | Một User ID chiếm 14.025.899 bản ghi (44,86%) | A3.6 | Mọi chỉ số holdout báo cả có và không có tài khoản vượt `dominant_fraction` 0,05; không loại tài khoản chỉ vì số sự kiện |
| 10 | Shortcut do cơ chế sinh | Một IP gắn với nhiều Country hoặc ASN; một bản ghi ATO dương không có kết quả thành công | A5.3 (1/3.512.330 IP; 1/141 ATO) | Không diễn giải địa lý/ASN như vị trí hay uy tín thật; Region, City, User Agent bị loại ở mapping. Ba feature dựa trên thuộc tính sinh lại (`network_distinct_prev10`, `network_new_to_account`, `country_new_to_account`) chỉ có giá trị trong phạm vi bộ sinh: mọi đánh giá giai đoạn 2 chạy ablation có và không có nhóm này; nếu hiệu quả chủ yếu đến từ nhóm này thì kết luận giới hạn trong RBA, không suy rộng |
| 11 | Shortcut do cơ chế sinh | Phân bố `Device Type` đổi mạnh từ 2020-11 đến 2021-02; token ATO `True` vắng ở 2020-12 | A7.6 (PSI so với khối đầu 1,58 / 1,51 / 1,18 / 0,30) | Báo cáo trôi phân bố; CV theo khối thời gian, không trộn ngẫu nhiên |
| 12 | Sai lệch so với công bố | 141 bản ghi ATO dương so với 87 trong bài báo; quy mô dưới mức "hơn 33 triệu" của README | A1.4, A8 | Dùng số đo được; ghi sai lệch trong report EDA |
| 13 | Quy trình | Feature spec và protocol được viết sau khi đã có một lần EDA hành vi trên development | `research/feature_specs/rba.yaml` dẫn chiếu B1.3, B2 | Preregistration cố định tài liệu, không chứng minh "chưa nhìn dữ liệu development". Holdout chưa bao giờ được đọc cho phân tích hành vi. Không chỉnh feature theo kết quả EDA 02/03 |
| 14 | Giới hạn nhãn | Bản ghi không có nhãn ATO chưa được xác minh là bình thường; nhãn dương do nhà phát hành gán, không có mã ca độc lập | Mapping limitations ("ATO false is unverified"); datasheet mục nhãn | Không gọi phần không có nhãn là benign. Precision và tỷ lệ báo nhầm đo trên RBA là ước lượng có thể lệch (ca dương chưa gán nhãn bị đếm thành báo nhầm), không dùng làm ước lượng tỷ lệ báo nhầm vận hành. Recall theo ca chỉ tính trên 138 tài khoản đã gán nhãn |

## 4. Chứng minh EDA và dashboard không đọc holdout

- EDA 02/03 chọn artifact theo `partition == "development"` và `role == "standardized"` từ
  manifest ingest; kiểm tra SHA-256 của quy tắc chia tập và protocol với bản đóng băng trong
  preregistration, khác thì dừng.
- Curated chỉ dựng từ development: 14.279.635 sự kiện, đúng bằng số bản ghi development.
- EDA A đọc toàn bộ file nguồn, kể cả giai đoạn sau T, như template giai đoạn A cho phép:
  chỉ đo cấu trúc, chất lượng và số đếm token nhãn (A5.3, A8), không so sánh hành vi theo nhãn.
- Dashboard chỉ đọc mart; hợp đồng mart từ chối tài nguyên holdout và số nhãn dương của holdout.

## 5. Kết luận

Không phát hiện rò nhãn trực tiếp vào dữ liệu phân tích. Các rủi ro còn lại là giới hạn của
dữ liệu tổng hợp (thời gian, khả dụng, tập trung tài khoản, trôi phân bố, thuộc tính mạng sinh
lại), của nhãn (phần không có nhãn chưa xác minh; một ca vắt qua mốc chia) và của quy trình
(mục 13); đều có cách xử lý ở trên. Các yêu cầu cho giai đoạn 2 (báo cáo có và không có tài
khoản áp đảo, có và không có ca vắt qua mốc, ablation nhóm feature mạng, giới hạn của precision)
phải được đưa vào protocol đánh giá trước khi mở holdout. RBA đủ điều kiện chạy EDA 02/03 trên
development với các giới hạn này, không đủ để coi là kiểm chứng đầy đủ; mức sẵn sàng tối đa là
Conditional.
