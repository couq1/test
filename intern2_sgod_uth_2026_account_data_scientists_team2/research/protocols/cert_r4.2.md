# Khung đánh giá nghiên cứu — CERT r4.2

## 0. Phạm vi

Phiên bản 0.2.0. CERT r4.2 là dữ liệu công khai hoàn toàn synthetic; kết quả chỉ mô tả
dataset này và không được suy rộng sang doanh nghiệp thật. Phiên bản 0.1.0 được ghim
trong metadata run B nhưng repo còn dirty, nên chưa được commit trước EDA B. Phiên bản
này hoàn tất cách tích lũy rủi ro và sensitivity plan cho các bước tiếp theo; không thể
làm cho điều kiện commit-trước-EDA-B đúng hồi tố. Holdout chưa được mở.

Nguồn sự thật:
[datasheet](../datasets/datasheets/cert_r4.2.md),
[holdout rules](../holdout_rules.md),
[label registry](../../contracts/label_registry.yaml),
[EDA report](../../reports/eda/cert_r4.2/report.md),
[data integrity audit](../../reports/eda/cert_r4.2/data_integrity_audit.md).

## 1. Đơn vị và nhãn

- Đơn vị holdout: người dùng thuộc kịch bản 1, 2, 3 hoặc không có ca.
- Đơn vị scenario: một dòng trong `answers/insiders.csv`, xác định dataset, scenario,
  details, user, start và end.
- 70 ca r4.2 không được coi là 70 ca độc lập đã xác minh ngoài bản answer key synthetic.
- `synthetic_ground_truth` chỉ xác nhận ca đã được bộ sinh chèn. Nó không xác nhận
  từng sự kiện trong khoảng ca là độc hại.
- Người dùng không xuất hiện trong answer key không được coi là người dùng bình thường
  đã xác minh.

## 2. Metric

Metric chính ở giai đoạn 2:

| Metric | Điều kiện CERT |
|---|---|
| Precision theo cảnh báo | Chưa tính; cần verdict của analyst hoặc bằng chứng độc lập |
| Recall theo scenario | Chỉ tính theo scenario synthetic, không gọi là recall trong thực tế |
| Cảnh báo sai mỗi 1.000 tài khoản/ngày | Không tính; không có exposure và thời gian vận hành thật |
| Thời gian phát hiện | Không tính chính thức; timestamp synthetic không chuyển thành lead-time thực |
| PR-AUC | Chỉ có thể là phép đo mô tả có điều kiện, không dùng absence làm negative ground truth |

Giai đoạn 1 chỉ kết luận observability, mapping, chất lượng và feature profiling.
Không chạy detector và không tính metric hiệu quả.

## 3. Split và cross-validation

- Dùng split theo người dùng trong `holdout_rules.md` mục 3.2.
- Tầng: người dùng thuộc kịch bản 1, 2 và 3; người dùng không có ca.
- Mỗi người dùng nằm trọn trong development hoặc holdout.
- CV 5 fold được tạo trong development.
- Holdout không được đọc trong EDA B/C, feature selection hoặc freeze protocol.
- Chỉ answer key synthetic được dùng để xác định membership sau khi freeze rule.

## 4. Baseline bắt buộc

Thang mô hình:
1. Luật theo behavior observable của từng kịch bản.
2. Baseline thống kê theo tài khoản.
3. Isolation Forest hoặc mô hình cây trên cùng split.
4. Mô hình phức tạp hơn chỉ khi vượt baseline cùng ngân sách.

Luật và baseline phải dùng event/feature có trong CERT và không dùng psychometric
hay provenance shortcut. Không dùng `insiders.csv` làm feature.

## 5. Ablation và độ nhạy

- Bỏ URL/email keyword/filename context nếu dữ liệu không giữ đúng semantics.
- Bỏ file/device detail nghi synthetic shortcut.
- Phân tích riêng kịch bản 1, 2, 3.
- Báo cáo kết quả có và không có người dùng chiếm hơn 5% số event.
- Không loại người dùng hoặc đổi tầng để đạt tiêu chí đủ mẫu.

## 6. Điểm rủi ro tích lũy

Tầng quyết định giai đoạn 2 chỉ dùng score ứng viên `s(u,t) ∈ [0,1]`, không mặc định
là xác suất. Với đơn vị cảnh báo là tài khoản-ngày, điểm tích lũy là:

`R(u,d) = min(1, Σ s(u,t))` với tổng lấy trên các sự kiện của tài khoản `u` trong ngày `d`.

Ngưỡng `τ` tạo cảnh báo khi `R(u,d) ≥ τ`. Với ngân sách `B` cảnh báo sai trên 1.000
tài khoản-ngày, đo trên cross-validation development:

`F(τ) = 1000 × số tài khoản-ngày đối chứng đã xác minh bị cảnh báo / số tài khoản-ngày đối chứng đã xác minh có quan sát`.

Chọn ngưỡng nhỏ nhất `τ` sao cho `F(τ) ≤ B`, để giữ độ bao phủ cao nhất trong ngân sách;
đóng băng `B` từ chủ sở hữu rủi ro trước khi đánh giá. Chỉ tính đối chứng có xác minh,
không xem người không có answer-key record là benign. CERT không có negative ground truth
độc lập, exposure vận hành hoặc ngân sách cảnh báo, nên không ước lượng `F`, `B` hay `τ`
trên CERT và không phát hành cảnh báo.

## 7. Độ nhạy khi lịch sử baseline có tài khoản dương tính

Đăng ký hai nhánh trên cùng development folds, feature spec và cutoff: (a) lịch sử gồm
mọi sự kiện trước thời điểm chấm; (b) loại khỏi phần lịch sử các sự kiện thuộc khoảng ca
dương tính đã biết trong development. Giữ nguyên sự kiện được chấm và đơn vị/fold; không
dùng nhãn holdout. Nếu tác vụ signal có quyền đọc nhãn development, báo paired chênh lệch
coverage, score/rank theo tài khoản và scenario; nếu không có quyền hoặc thiếu thời gian,
ghi not measured. Đây là sensitivity analysis, không dùng để chọn feature/threshold hay
đổi split.

## 8. Dữ liệu đã xem

- Datasheet và quy tắc A đã được xem trước freeze.
- EDA B `cert_r4.2-B-20261205T174328Z-b65462e243cc` chỉ chạy trên standardized development.
- Không xem holdout membership để chọn feature hoặc threshold.
- Mọi phát hiện bottom-up được ghi trong exploration log hoặc pattern record,
  không sửa phần preregistration này sau khi xem kết quả.

## 9. Lịch sử freeze và ngoại lệ

| Phiên bản | Thời điểm / trạng thái | Ý nghĩa |
|---|---|---|
| 0.1.0 | Hash `38efae1b48c07306e0868486253c90f0ed54c22ca71c975ec6646c0fbc5f3210` được pin trong run B; `git_dirty=true` | Nội dung chính đã có trong metadata B nhưng không đạt yêu cầu commit trước EDA B. |
| 0.2.0 | Sửa sau run B; được commit cùng mục holdout CERT trong `holdout_rules.md` | Bổ sung quy tắc tích lũy và sensitivity plan; freeze cho các bước C2/đánh giá tiếp theo. Không thay đổi kết quả B hoặc tuyên bố đã preregister trước B. |
