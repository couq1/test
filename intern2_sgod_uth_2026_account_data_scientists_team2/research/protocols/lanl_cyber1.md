# Khung EDA và profiling feature — LANL Cyber1

## Phạm vi

Phiên bản 0.1.0. Đây là đặc tả để cố định bằng snapshot/checksum trước khi chạy
EDA B; sự hiện diện của tài liệu không chứng minh bước C1 đã được thực hiện.
Phần A đọc bốn log và redteam ở vùng intake. Phần B/C chỉ đọc standardized
development của resource `auth`, sau B7, B8 và audit của chính snapshot đó.
Các log `proc`, `dns`, `flows` chưa có mapping: phép đo hành vi kết hợp nhiều log
được ghi `not_measured`, không mở lại landing/cache để bù dữ liệu.

## Đơn vị, thời gian và nhãn

- Một đơn vị profiling là một bản ghi auth đã chuẩn hóa, không mặc định là một
  yêu cầu đăng nhập hoặc một phiên. TGT, TGS, LogOn, LogOff, AuthMap và khóa/mở màn
  hình được phân biệt bằng mapping, không gộp thành login.
- Account key là principal theo nguồn, không khẳng định là con người. Chưa có
  phân loại tài khoản người/máy/hệ thống đáng tin trong snapshot.
- `time` là giây tương đối. Dùng được thứ tự, khoảng cách, ngày 86.400 giây và pha
  24 giờ; không gán thứ trong tuần, ngày lịch, múi giờ hay thời điểm khả dụng thật.
- Feature chỉ dùng thời gian nguồn nhỏ hơn thời gian hiện tại. Mọi bản ghi cùng
  giây bị loại khỏi lịch sử của nhau. Kết quả hiện tại không là feature hiện tại.
- Availability thực không được công bố. Replay theo thời gian nguồn là giả định,
  không chứng minh tính đúng tại thời điểm vận hành thực.
- Không đọc annotation, redteam hoặc holdout trong B/C. Không dùng absence của
  nhãn như benign. Một chiến dịch red team không phải nhiều ca độc lập.

## Giới hạn đánh giá trước khám phá

Áp dụng đơn vị, cutoff và điều kiện xác minh của
[research spec](../research_question_spec.md) mục 4–7. LANL chỉ có một chiến dịch
red team; không coi các dòng nhãn hoặc các principal là các ca độc lập. Hiệu quả
trên chiến dịch này chỉ có thể được mô tả như case study, không ước lượng khả năng
khái quát hoặc bootstrap các dòng thành ca. Sự kiện không được gắn nhãn là chưa
xác minh, nên chưa tính được precision, PR-AUC, cảnh báo sai/ngày/1.000 tài khoản
hoặc tỷ lệ step-up sai. Chênh lệch giây tương đối có thể mô tả độ trễ từ một mốc
nguồn đã xác định; không chứng minh cảnh báo đến trước thiệt hại khi thiếu mốc đó.

Split và CV theo [holdout rules](../holdout_rules.md) mục 2.3 và 3.3; không đổi
mốc để cải thiện kết quả. Việc chọn feature trong phiên này dựa trên khả năng
quan sát, độ phủ, trùng lặp và ổn định, không theo nhãn. Giai đoạn detector sau này
phải dùng cùng split và đi theo thang luật → thống kê tài khoản/nhóm đã xác minh
→ Isolation Forest hoặc mô hình cây → mô hình phức tạp hơn khi có bằng chứng.
Độ nhạy gồm bỏ context nghi shortcut và tách nhóm principal tập trung; không lấy
định danh hoặc provenance làm feature.

Theo research spec, cảnh báo gộp theo tài khoản; giá trị lớn nhất của score trong
cửa sổ 2 giờ là ứng viên kế thừa của khung dự án, không cộng các xác suất lặp lại.
Score, ngân sách báo nhầm và ngưỡng vận hành chưa được hiệu chỉnh vì thiếu đối
chứng hợp lệ. Không triển khai hoặc tối ưu chúng trong EDA 01–03, không gọi phiên
suy ra là đơn vị cảnh báo đã được xác minh. Metric, baseline, ngưỡng và kế hoạch
ablation phải được cố định trước tác vụ detector có phân quyền riêng.

## Phép đo và ứng viên

Tuân theo ngưỡng, biểu đồ và JSON của template EDA hiện hành. B1/B2 đo toàn
development và riêng nhóm principal chiếm hơn 1% số bản ghi cùng phần còn lại.
Không đưa token định danh vào bảng hoặc hình. B2 dùng cửa sổ 1 và 7 ngày tương đối;
không thay bằng cửa sổ số sự kiện của RBA. Khi dựng phiên, mỗi LogOff thành công
được ghép với LogOn thành công gần nhất trước đó chưa ghép trên cùng principal
và máy đích (LIFO); đây là phiên
suy ra, không tạo session key trong dữ liệu chuẩn hóa. Thứ tự trong cùng giây chỉ
là thứ tự file. Timeline ví dụ chỉ là minh họa tổng hợp, không công bố lịch sử
của một principal cụ thể.

Feature ứng viên nằm trong `research/feature_specs/lanl_cyber1.yaml`. Cửa sổ 10
bản ghi và warmup 10 là định nghĩa ứng viên đặt trước, không phải ngưỡng tối ưu
đã đo. B5.2 đo đường khởi động lạnh tại 1, 2, 5, 10, 20, 50, 100 bản ghi trước;
nếu thiếu mốc 100 thì ghi chưa đủ căn cứ, không tự chọn ngưỡng thay thế.
Không thay feature spec theo nhãn hoặc tự tuyên bố feature đã được chọn.

PSI so hai khoảng thời gian liên tiếp bằng nhau; bỏ giây giữa khi độ dài lẻ.
Bin phân vị chọn trên khoảng đầu, missing là bin riêng, cộng 0,5 vào mỗi bin.
Phân phối theo tài khoản dùng các principal có hoạt động ở mỗi phạm vi; principal
không có hoạt động không bị điền 0. Bảng ghi riêng số đơn vị mỗi phía. Khoảng cách
sự kiện được so thêm ở đơn vị bản ghi có tài khoản; quan hệ giữa các đại lượng
theo tài khoản dùng khoảng cách trung bình, không trộn hai đơn vị trong một hệ số.
Phân đoạn quan sát có PSI > 0,25 phải được báo riêng trong C. Spearman dùng
average ranks và số cặp quan sát đầy đủ; biến hằng cho hệ số không xác định.
Cramér V đo trên bảng tần suất, Theil U hai chiều khi V >= 0,5. Các quan hệ
không được diễn giải là nhân quả hay kết luận bảo mật.

C5 kiểm tra độc lập ít nhất 1.000 đơn vị bằng mẫu hash có seed cố định và mã
replay Python riêng. Thiếu 1.000 đơn vị thì `not_measured`; lệch giá trị thì
ghi flag và không phát hành manifest feature ở trạng thái completed.

## Điểm dừng

Chỉ hoàn thành việc đo cấu trúc, hành vi không nhãn và profiling feature. Không
triển khai detector, không chọn ngưỡng cảnh báo, không đánh giá holdout hoặc tạo
dashboard trong các notebook này. Audit, Data Quality Log và diễn giải do người
làm nghiên cứu cập nhật sau khi đối chiếu kết quả thực.
