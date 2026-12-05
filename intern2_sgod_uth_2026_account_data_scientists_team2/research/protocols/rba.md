# Khung đánh giá nghiên cứu — C1

## 0. Phạm vi và trạng thái

Phiên bản 0.1.0, ngày 30/11/2026. Người dùng cho phép tác nhân tự chốt có căn cứ và tiếp tục
đến EDA 03; không yêu cầu commit/review thủ công giữa các bước trong lần chạy local này.
Nội dung này được snapshot/checksum trước EDA hành vi. Không tuyên bố có commit hoặc reviewer
hai team. C2, detector, mở holdout, signal theo nhãn và dashboard nằm ngoài nhiệm vụ.

Nguồn sự thật: [research question](../research_question_spec.md) mục 3–7,
[holdout](../holdout_rules.md), [registry](../../contracts/label_registry.yaml),
[RBA report](../../reports/eda/rba/report.md), [audit](../../reports/eda/rba/data_integrity_audit.md).

## 1. Đơn vị và giới hạn RBA

Đơn vị chấm: một lần thử đăng nhập trước kết quả của chính lần đó. Đơn vị cảnh báo theo
research spec là nghi vấn gộp theo tài khoản; khoảng 2 giờ là đề xuất toàn dự án, không
được thực thi trên timestamp RBA đã tổng hợp. Với RBA, chỉ mô tả thứ tự và số lượng;
không có phiên, tác vụ sau đăng nhập, mã ca độc lập hoặc vai trò/nhóm đồng cấp được xác minh.
Nhãn ATO là source_reported, nhãn false chưa được xác minh hợp lệ; Attack IP là chỉ báo,
không thay cho ATO. Tài khoản chỉ là đơn vị thay thế của ca, không phải số người/ca độc lập.
H1 thiếu chuỗi sau đăng nhập; H3 thiếu hoạt động nội bộ và nhóm. H2 quan sát được một phần
đăng nhập/mạng nhưng chưa có đối chứng đủ cho mọi metric. Không tuyên bố kiểm chứng đầy đủ.

## 2. Metric và điều kiện áp dụng

| Metric | Đơn vị và phép tính | Nguồn xác minh cần có | RBA hiện tại |
|---|---|---|---|
| Cảnh báo sai/ngày/1.000 tài khoản | FP xác minh / account-days hợp lệ × 1.000 | Nhãn hợp lệ, thời gian thực, exposure của cùng tổng thể | Không tính: false chưa xác minh, thời gian synthetic |
| precision@k | Cảnh báo đúng đã xác minh trong k cảnh báo đứng đầu / k có verdict | Verdict độc lập và quy tắc chọn k theo ngân sách | Chưa đủ điều kiện; không đổi k theo kết quả |
| Recall theo ca | Ca dương độc lập được cảnh báo đúng / mọi ca dương có quan sát | Ca có identity/evidence và điều kiện khớp cảnh báo | RBA chỉ có tài khoản thay thế; cần báo giới hạn, không tính trong phiên này |
| Thời gian phát hiện | Thời điểm cảnh báo − mốc bắt đầu ca, kèm mốc cuối hữu ích | Timeline thực và thao tác mục tiêu | Không tính trên khoảng cách timestamp RBA |
| Tỷ lệ step-up sai | Người/phiên hợp lệ bị step-up / người/phiên hợp lệ có exposure | Đối chứng được xác minh và kết quả can thiệp | Không có trên RBA |
| PR-AUC | Tích phân precision-recall trên cùng đơn vị/grain | Nhãn dương/âm hợp lệ và đơn vị độc lập | Không tính từ việc coi false là benign |

Toàn dự án ưu tiên ngân sách báo nhầm và recall theo ca ở cùng ngân sách. Với RBA hiện tại,
mục tiêu giai đoạn này là khả năng tính/độ phủ/ổn định/cutoff, không dùng các metric hiệu quả
detector làm mục tiêu chọn feature. Khi đủ dữ liệu, khoảng bất định lấy theo ca/tài khoản
độc lập phù hợp, không bootstrap các dòng như ca độc lập. Không có detector được chạy ở đây.

## 3. Split, CV và baseline

Dùng quy tắc RBA đã chốt trong holdout_rules, không thay T sau EDA hành vi. Chọn feature,
ngưỡng và mô hình bằng CV development theo mục 2.3, không mở holdout. Fold không có dương
được báo riêng theo quy tắc nguồn, không dịch ranh giới để tạo ca dương.
Thang baseline: luật → thống kê theo tài khoản/nhóm đồng cấp có căn cứ → Isolation Forest
hoặc mô hình cây → phức tạp hơn chỉ nếu vượt trên cùng split/ngân sách. Đây là kế hoạch,
không triển khai mô hình trong nhiệm vụ. Không tự tạo nhóm đồng cấp từ ID hoặc nhãn.

## 4. Điểm rủi ro và cảnh báo

Đề xuất toàn dự án: một score đơn điệu trong [0,1] không mặc định là xác suất đã hiệu chỉnh.
Khi có thời gian thực và score đã định nghĩa, gộp bằng giá trị lớn nhất của score trong
cửa sổ cảnh báo cùng tài khoản để các lần lặp không cộng trực tiếp xác suất; cơ chế decay,
ngân sách FP và ngưỡng cần chốt/hiệu chỉnh bằng development có đối chứng ở C2. Không tự đặt
trọng số/ngưỡng vận hành. Với RBA synthetic, phép gộp theo giờ và ngân sách theo ngày không
đủ điều kiện; chỉ lưu định hướng này, không chạy score, cảnh báo hoặc chọn threshold.

## 5. Point-in-time và tiêu chí chọn feature

Chỉ dùng ngữ cảnh được phép tại lần chấm và sự kiện cùng tài khoản có source time nhỏ hơn
source time hiện tại. Cùng timestamp không coi là lịch sử, dù thứ tự dòng đứng trước.
Do available_at không được công bố, replay giả định sự kiện khả dụng tại thời gian nguồn;
giữ trạng thái unknown trong dữ liệu và ghi giới hạn ở mọi kết quả. Outcome hiện tại, RTT
phụ thuộc kết quả, nhãn, provenance và tổng số sự kiện toàn kỳ không được dùng làm feature
của chính lần chấm. Các kết quả lịch sử chỉ dùng theo giả định replay này.

Chọn tập nhỏ có liên hệ rõ với phép đo phần B, đủ trường và cutoff, không theo nhãn hay
metric detector. Warm-up/missing phải có trạng thái, không điền 0 cho feature không tính
được. Các feature hiện tại chỉ dùng cửa sổ số sự kiện; không triển khai rate/giờ, impossible
travel hoặc session suy ra trên thời gian synthetic.

## 6. Quy ước đo trước khám phá

Phân vị empirical nearest-rank. Hai cửa sổ ổn định là đầu và cuối development theo thứ tự
sự kiện, mỗi cửa sổ floor(N/2); nếu N lẻ bỏ đúng một sự kiện giữa và ghi số đó. Các thống kê
tài khoản dùng cùng population tài khoản development, count=0 trong cửa sổ không có sự kiện
là số đếm quan sát, không phải nhãn hợp lệ. Feature đo trên các lần chấm thuộc từng cửa sổ,
lịch sử không reset tại ranh giới cửa sổ. PSI dùng các phân vị 0,1..0,9 cửa sổ đầu, gộp biên
trùng, bin thiếu riêng, smoothing 0,5 số đếm mỗi bin rồi chuẩn hóa lại. Giá trị ngoài biên
được chứa ở hai bin đầu/cuối. Công thức và ngưỡng phân loại theo template, không thay bin
sau khi xem dữ liệu để làm giảm PSI. Biến hằng/nhóm rỗng có trạng thái và lý do.
Quan hệ số dùng Spearman với average ranks khi hòa; không coi ID/ASN là số liên tục.
Quan hệ phân loại dùng Cramér V trên contingency có đầy đủ mẫu số, nêu đây là mô tả.

## 7. Ablation và độ nhạy đã đăng ký

Không dùng ID/provenance làm biến số; sau này so sánh bỏ các nhóm context nghi shortcut;
baseline có/không có lịch sử tài khoản dương chỉ là phân tích độ nhạy development được
phân quyền, chưa thực hiện. Tài khoản tập trung lớn giữ nguyên Q2; phần B báo riêng theo
ngưỡng 1% của template, đánh giá holdout sau này có/không có các tài khoản >5% như quy tắc.
Không đổi dataset hoặc split để cải thiện metric. Phát hiện mới phải vào exploration log,
không viết lại nội dung preregistration rồi gọi là quy tắc đã chốt trước.

## 8. Trạng thái quyết định

| Nội dung | Trạng thái | Căn cứ |
|---|---|---|
| Đơn vị chấm, tách event/nhãn, không dùng outcome hiện tại | Đã có trong đặc tả | research spec/contract |
| Split RBA theo ATO và giữ tài khoản lớn | Người dùng đã chốt | Q1/Q2, kết quả kiểm tra lại |
| Quy ước PSI/cửa sổ/số học, chọn feature theo observability | Tự chốt theo quyền tự chủ trước EDA | Quy ước mục 6, template |
| Công thức score/threshold/budget/metric hiệu quả trên RBA | Chưa đủ điều kiện; không thực thi | Thiếu verdict/time/ca độc lập |
| Nội dung exploration/feature được chọn sau EDA | Khám phá, sẽ có nhật ký | Phần B/C và feature spec có phiên bản |
