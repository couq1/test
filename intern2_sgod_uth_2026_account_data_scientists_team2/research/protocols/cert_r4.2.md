# Khung đánh giá nghiên cứu — CERT r4.2

## 0. Phạm vi

Phiên bản C2 0.3.0 (2026-12-06), bổ sung sau EDA D và trước khi mở holdout. CERT r4.2
là dữ liệu hoàn toàn synthetic; kết quả chỉ mô tả dataset này, không suy rộng sang doanh
nghiệp thật. C1 v0.1.0 được ghim trong metadata run B (`git_dirty=true`); C1 v0.2.0 được
commit sau EDA B. C2 không sửa hồi tố ngoại lệ đó và không coi kết quả B/C/D là
preregistration.
Holdout vẫn niêm phong. Hiện không có giả thuyết nào ở mức Ready: H1/H3 chỉ là Conditional
case study, H2 là Not Evaluable. Vì vậy protocol này chưa cấp căn cứ chạy detector,
CV hoặc metric hiệu quả trên CERT.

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
- Số dòng scenario trong answer key không được coi là số ca độc lập đã xác minh.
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

## 8. Dữ liệu đã xem tại C2

- EDA A `cert_r4.2-A-20261205T164627Z-942472ded498` gồm structural checks và các kiểm tra
  answer-key linkage/split theo phạm vi A. Các kết quả đó không xác minh maliciousness từng event.
- EDA B `cert_r4.2-B-20261205T174328Z-b65462e243cc` chạy trên standardized development của
  năm resource; EDA C `cert_r4.2-C-20261205T090534Z-d981c30e2399` chạy trên bốn resource.
- EDA D đã xem pattern source-time, SC-09, matrix H1–H3 và DS-CERT-02. Toàn bộ phát hiện sau
  C1 được xem là exploratory; amendment C2 ghi rõ chúng không phải giả thuyết preregistered
  trước B/C/D và không dùng để chọn threshold.
- C2 không đọc holdout membership/labels; không chạy signal comparison hoặc sensitivity.
  Người không có scenario record tiếp tục là `unlabeled`, không phải negative.

## 9. Lịch sử freeze và ngoại lệ

| Phiên bản | Thời điểm / trạng thái | Ý nghĩa |
|---|---|---|
| 0.1.0 | Hash `38efae1b48c07306e0868486253c90f0ed54c22ca71c975ec6646c0fbc5f3210` được pin trong run B; `git_dirty=true` | Nội dung chính đã có trong metadata B nhưng không đạt yêu cầu commit trước EDA B. |
| 0.2.0 | Sửa sau run B; được commit cùng mục holdout CERT trong `holdout_rules.md` | Bổ sung quy tắc tích lũy và sensitivity plan; freeze cho các bước C2/đánh giá tiếp theo. Không thay đổi kết quả B hoặc tuyên bố đã preregister trước B. |


## 10. C2 — trạng thái giả thuyết và phạm vi kiểm chứng được phép

Đây là amendment sau EDA D, đóng băng cách xử lý những gì đã biết trước mọi lần dùng holdout.
Các dòng dưới là quyết định protocol; mục 12 ghi riêng những gì đã khám phá sau đó.
Không giả thuyết CERT nào hiện đủ điều kiện `Ready` theo `research/evaluability_matrix.yaml`.

| ID / readiness hiện tại | Giả thuyết cần kiểm chứng | Quyết định C2 |
|---|---|---|
| H1 / Conditional | Chuỗi xác thực, phiên, thiết bị và dữ liệu xuất có thể phân biệt scenario được gắn nhãn với benign counterfactual hay không | Chỉ case study mô tả khi có quyền dùng development annotation. Chưa có failure/MFA/IP đầy đủ, request/export lifecycle, independent benign sample hoặc label linkage an toàn. Không huấn luyện, chọn feature/ngưỡng, tính recall/FP, hoặc mở holdout cho H1. |
| H2 / Not Evaluable | Password spray hoặc failure pattern | Không kiểm chứng trên CERT: logon không ghi outcome failure/IP source và không có label hỗ trợ. Không tạo proxy label, không thay bằng login volume, không chạy mô hình/metric. |
| H3 / Conditional | Role, nhiệm vụ và lịch sử peer giúp giải thích lệch hành vi nội bộ hay không | Chỉ case study sau khi role/task/peer được ghép có thời điểm hiệu lực và được xác minh. Snapshot event hiện thiếu account_role/peer; psychometric không được dùng làm feature. Không huấn luyện hoặc tuyên bố đánh giá peer-based detection. |

**Đơn vị, cutoff và nhãn.** Đơn vị mục tiêu mà C1 đã đăng ký cho vận hành là account-day,
`R(u,d)=min(1, Σ s(u,t))`; đơn vị ground-truth hiện có chỉ là user/scenario, không phải event.
Nếu một nghiên cứu case study được phép sau này, đơn vị mô tả là user-scenario; event nằm trong
khoảng scenario không tự trở thành positive. Mọi feature tại event `t` chỉ dùng event của cùng
account có `source_event_time < t` theo spec hiện hành `research/feature_specs/cert_r4.2.yaml`
v0.2.0. Timestamp bằng nhau bị loại khỏi history tại cutoff; không diễn giải physical row order
là thứ tự availability. `available_at`, timezone và độ trễ nhãn chưa biết; vì vậy không đo
lead time vận hành. Nhãn duy nhất có thể được xem xét trong một tác vụ được cho phép riêng là
`cert.r4.2.insider_scenario` ở mức user/scenario; đó là ground truth của scenario synthetic,
không xác nhận từng event là độc hại. Không có nhãn record đồng nghĩa `unlabeled`, không phải
negative/benign.

**Features và phiên bản.** Candidate set giữ nguyên theo spec 0.2.0: `prior_event_count`,
`device_distinct_prev10`, `device_new_to_account`, `file_copy_fraction_prev10`. Không thêm
psychometric, URL/email keyword, filename/free text, raw user/host, answer-key membership,
generator/provenance hoặc trường sinh từ nhãn. Run C hiện có được ghim spec 0.1.0; v0.2.0
chỉ sửa kiểu khai báo của ratio thành number. Trước mọi phép đo có gắn feature, phải tái lập
profiling/validation với spec 0.2.0 và lineage đầy đủ cả bốn resource C; không dùng run hiện tại
làm bằng chứng đã xác nhận phiên bản 0.2.0. CERT C chưa có HTTP.

**Baseline, metric và đủ mẫu.** Không chạy baseline nào trong C2. Nếu một giả thuyết được
nâng lên Ready bằng bằng chứng mới và amendment trước đánh giá, thứ tự so sánh bắt buộc là:
(1) rule minh bạch gắn đúng observable của scenario; (2) baseline thống kê theo account; (3)
Isolation Forest hoặc cây nhỏ; mô hình phức tạp chỉ được xét nếu vượt các baseline trên cùng
fold, feature và ngân sách. Mọi fold/đánh giá chia theo user theo holdout rule mục 3.2; cùng
user không được xuất hiện ở train và validation. Chỉ dùng 5-fold development sau khi có label
linkage development được phép và đạt điều kiện tối thiểu của từng tầng; fold thiếu positive
user-scenario ghi riêng, không gộp hoặc đổi split để làm đủ mẫu. Điều kiện khả thi tối thiểu
cho metric theo scenario là mỗi fold validation phải có ít nhất một positive user-scenario;
nếu thiếu, không tính trung bình scenario đó qua folds. Điều kiện này chỉ tránh fold rỗng,
không chứng minh đủ lực thống kê. Hiện sample sufficiency chưa được xác lập, nên không chạy CV.

Với dữ liệu hiện có không có negative ground truth độc lập hoặc exposure account-day đã xác
minh. Do đó TP/FP không thể được định nghĩa trên event; FP vận hành chỉ có nghĩa là cảnh báo
account-day trên account-day benign đã được xác minh. Hiện không tính precision, scenario
recall, false alerts per 1,000 account-days, PR-AUC hay lead time. C1 chỉ cho phép đặt ngân sách
`B` và ngưỡng `τ` khi có owner-set budget cùng verified benign exposure; `B`/`τ` chưa được
cung cấp và không được ước lượng từ CERT. Nếu một future amendment cho phép descriptive
scenario coverage, báo tử số/mẫu số ở user-scenario level và gọi rõ là coverage của synthetic
case study, không gọi là detector recall.

**Độ bất định và sensitivity.** Trong trạng thái Conditional chỉ trình bày số đếm mô tả và
phạm vi quan sát; không đưa confidence interval như thể các scenario là sự cố độc lập. Nếu sau
này đạt Ready và metric được phép, dùng bootstrap theo cụm user, giữ tầng scenario, 10.000 lần
lặp với seed cố định `20261206`, báo 95% percentile interval; giữ nguyên kết quả từng fold và
không bootstrap event như đơn vị độc lập. Sensitivity đã đăng ký ở C1 là hai nhánh history
(all earlier events / loại event trong interval positive development); chỉ chạy nếu có tác vụ
được cấp quyền đọc development annotation, giữ nguyên fold/cutoff/scored rows, và không dùng
kết quả để chọn feature, threshold hay thay split. Phân tích thời gian chỉ sensitivity mô tả
source-time cutoff và ablation bỏ temporal features; không gọi là đánh giá lead-time. Chưa chạy
bất kỳ sensitivity nào.

**Ca không rõ nhãn / ablation.** Scenario label retrospective, event-level malice không được
xác minh, và người không có scenario row không phải negative. Ghi các event không nối được vào
label là `unlabeled`; event của user khác trong detail file không tự gán nhãn. Không suy diễn
từ text/URL/filename. Nếu sau này có phép đo được cấp quyền, so sánh feature set đầy đủ với
ablation bỏ device/file detail và text-derived fields; công bố như sensitivity/shortcut check,
không dùng ablation để tìm ngưỡng trên holdout.

## 11. Gating trước mọi đánh giá tiếp theo

Không mở holdout trong C2. Trước CV development hoặc bất kỳ lần mở holdout nào, phải có một
amendment mới với version/hash, được hoàn tất trước khi chạy đánh giá và giải quyết các điều
kiện sau cho giả thuyết tương ứng:

1. Tình trạng `Ready` được chứng minh trong evaluability matrix: observable fields, safe
   development label linkage, thời gian hợp lệ cho mục tiêu, và đủ user-level units theo tầng.
2. Feature spec, code, cutoff, data/resource manifest và toàn bộ parent lineage được ghim;
   không dùng phiên bản feature khác phiên bản đã xác nhận.
3. Có định nghĩa và nguồn của verified benign exposure; risk owner cung cấp ngân sách `B`;
   metric/TP/FP unit và cách xử lý nhãn không rõ được freeze.
4. Quy tắc CV chỉ dùng development; detector/baseline và ablation được chốt; sau CV không sửa
   protocol rồi dùng cùng holdout.
5. Holdout execution là cổng cuối dùng một lần, chỉ sau review leakage; không inspect
   membership/labels, không tuning hoặc rerun theo kết quả.

Nếu một gate không đạt, giả thuyết giữ `Conditional` hoặc `Not Evaluable`, và holdout vẫn
niêm phong. C2 không tự cấp phép truy cập answer key hay membership.

## 12. Phân tách đăng ký trước và khám phá đã xem

### Đăng ký trước / cố định từ C1

- Quy tắc split theo user và 5-fold development ở `research/holdout_rules.md` mục 3.2;
  cùng các giới hạn synthetic của nhãn user/scenario.
- Candidate feature identities/cutoff/warm-up, không chọn theo label; thang baseline,
  account-day risk accumulation, điều kiện ngân sách và sensitivity history ở C1.
- Các metric bị cấm khi thiếu verified negatives/exposure; không coi unmatched/absent là benign.

### Khám phá đã xem trước C2 (không phải preregistration)

- EDA A `cert_r4.2-A-20261205T164627Z-942472ded498`, gồm kiểm tra cấu trúc và chất lượng
  answer-key linkage/split theo quy tắc A; kết quả này không được xem là xác minh maliciousness
  ở event-level.
- EDA B `cert_r4.2-B-20261205T174328Z-b65462e243cc` trên năm standardized development
  resources; EDA C `cert_r4.2-C-20261205T090534Z-d981c30e2399` trên bốn resources.
- EDA D: pattern phân phối source-time, SC-09 hypothesized, evaluability H1–H3, cùng Data
  Story DS-CERT-02. Các event/story và thống kê B/C đã được xem. Trạng thái H1–H3 tại mục 10
  là quyết định eligibility post-exploration, không phải kết quả kiểm chứng hay preregistration
  trước EDA.
- Không đọc holdout membership/labels trong C2. Signal comparison và sensitivity C1 chưa chạy.

## 13. Lịch sử phiên bản protocol

| Phiên bản | Trạng thái | Ý nghĩa |
|---|---|---|
| 0.1.0 | Hash `38efae1b48c07306e0868486253c90f0ed54c22ca71c975ec6646c0fbc5f3210` được pin trong run B; `git_dirty=true` | Nội dung C1 ban đầu; không đạt điều kiện commit trước EDA B. |
| 0.2.0 | Commit `26ee387`, sau run B | C1 bổ sung tích lũy rủi ro và sensitivity plan; không khắc phục hồi tố lệch thời điểm. |
| 0.3.0 | C2 amendment, 2026-12-06, sau EDA D và trước holdout | Chốt status/readiness, metric gates, uncertainty, feature version, data-seen split và điều kiện trước đánh giá. Không phải preregistration trước B/C/D; holdout vẫn sealed. |
