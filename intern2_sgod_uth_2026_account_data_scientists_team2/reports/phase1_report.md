# Báo cáo bàn giao giai đoạn 1 — CERT r4.2

## Trạng thái bàn giao

Các artifact nghiên cứu, pipeline, dashboard và sandbox smoke đã được tập hợp trong báo cáo
này và ma trận truy vết. Kết luận giai đoạn 1 là **Conditional**: dữ liệu CERT cho phép mô tả
và kiểm tra một số hành vi tổng hợp, nhưng chưa đủ nhãn development có lineage an toàn, thời
gian vận hành hoặc ca độc lập đã xác minh để đánh giá detector. Không có giả thuyết nào ở mức
`Ready`; chưa mở holdout và không tuyên bố hiệu quả detector.

Hai cổng nghiệm thu bên ngoài workspace còn chờ: mentor duyệt phạm vi/kết luận; một người ngoài
nhóm chạy độc lập lệnh trong README từ fixture tới dashboard. Lệnh đã được chạy nội bộ trong
workspace và pass; bằng chứng này không thay cho xác nhận của người ngoài nhóm.

## 1. Định khung

ABSG được nghiên cứu như gateway bảo vệ cổng báo cáo nội bộ. Nhân viên và tài khoản dịch vụ dùng
ứng dụng báo cáo; IdP cấp xác thực/MFA/phiên; gateway chuyển request; ứng dụng/IAM chịu trách
nhiệm phân quyền nghiệp vụ. Hệ thống nghiên cứu chỉ chấm rủi ro, không thay quyền nghiệp vụ.
Tác nhân trong phạm vi gồm người ngoài chưa xác thực, người chiếm phiên, người nội bộ lạm quyền,
người dùng hợp lệ và người thao tác sai.

Đơn vị chấm điểm dự kiến là thao tác vừa được yêu cầu; đơn vị cảnh báo là tài khoản trong cửa sổ
thời gian; đơn vị đánh giá phụ thuộc nhãn nguồn. Câu hỏi mục tiêu là liệu dữ liệu đã khả dụng
trước khi thao tác nhạy cảm hoàn tất có thể hỗ trợ phát hiện hành vi rủi ro với chi phí cảnh báo
thấp hơn baseline đơn giản hay không. Chi tiết hệ thống, tác nhân và đơn vị ở
[`system_context.md`](../research/system_context.md) và
[`research_question_spec.md`](../research/research_question_spec.md).

## 2. Danh mục nguồn

| Nguồn | Bản chất / giấy phép | Nhãn và vai trò | Phạm vi kết luận |
|---|---|---|---|
| CERT r4.2 | Synthetic công khai; CC BY 4.0 theo KiltHub, kèm End User Agreement của ExactData | Answer key mô phỏng do publisher sinh; không phải xác minh sự cố thật. Nguồn chính cho B–D và báo cáo này. | Mô tả dataset tổng hợp; không suy rộng sang doanh nghiệp thật. |
| LANL Cyber1 | Log công khai quan sát được; CC0-1.0 | Red-team event marker theo nguồn; chưa thuộc EDA/handoff này. | Không có kết luận trong báo cáo này. |
| RBA | Synthetic-derived công khai; CC BY 4.0 | Nhãn ATO theo nguồn; ngoài phạm vi kết quả CERT. | Không có kết luận trong báo cáo này. |
| AIT-LDS, CERT r5.2 | Có manifest template, metadata chưa hoàn tất | Chưa được dùng làm bằng chứng đánh giá. | Chưa đủ điều kiện kết luận. |
| Sandbox E | Event tổng hợp do ứng dụng local phát qua HTTP endpoint | Ground truth riêng mô tả outcome theo business policy của fixture. | Chỉ xác nhận luồng ứng dụng/pipeline trong smoke test. |

Manifest và khảo sát: [`data/sources/`](../data/sources/),
[`datasheet CERT r4.2`](../research/datasets/datasheets/cert_r4.2.md). CERT mô phỏng hành vi,
không có IP, MFA, đăng nhập thất bại hoặc telemetry vận hành thật; vai trò/psychometric và
answer key không được coi là feature.

## 3. Chất lượng, lineage và mapping

B8 đối soát năm resource. Số tài khoản là cardinality riêng mỗi resource, không cộng lại thành
số người duy nhất; CERT không cung cấp session ID nên không báo số session. Không có
development annotation an toàn để đếm ca độc lập đã xác minh.

| Resource | In-scope / accepted | DLQ | Development events | Holdout bị loại khỏi curated | Account keys |
|---|---:|---:|---:|---:|---:|
| device | 405,380 / 405,380 | 0 | 317,653 | 87,727 | 185 |
| email | 2,629,979 / 2,629,979 | 0 | 1,883,861 | 746,118 | 700 |
| file | 445,581 / 445,581 | 0 | 350,008 | 95,573 | 184 |
| http | 28,434,423 / 28,434,423 | 0 | 20,398,070 | 8,036,353 | 700 |
| logon | 854,859 / 854,859 | 0 | 594,941 | 259,918 | 700 |
| **Tổng** | **32,770,222 / 32,770,222** | **0** | **23,544,533** | **9,225,689** | Không cộng cardinality |

Tất cả parent events có account key và qua kiểm tra unique source event; không có record bị
loại. Curated chỉ giữ development. `event_time`, `observed_at` và `available_at` đều unknown
trên CERT; thời gian nguồn là mô phỏng, không chứng minh thứ tự vận hành. Duplicate nội dung
sau khi bỏ ID: device có 6 dòng; trùng timestamp/account trong cùng giây xuất hiện ở logon 2,
device 361, file 6.467 và email 17.526. Chi tiết ngoại lệ B7 và các gate nằm trong
[`B8 curated quality`](eda/cert_r4.2/curated_quality.md) và
[`B9 integrity/leakage audit`](eda/cert_r4.2/data_integrity_audit.md).

Lineage nghiên cứu dùng các manifest immutable của B7/B8; năm resource có cùng identity
namespace và key version trong các curated run. Ngoại lệ governance vẫn mở: manifest B7 ghi
`split_rule.committed=false`; các snapshot được publish bằng `--allow-uncommitted-rule`.
B9 xác nhận phạm vi truy cập development theo run metadata/code gate, nhưng không chứng minh
độc lập split membership và không hợp thức hóa ngoại lệ này. EDA C chưa có HTTP; feature run C
có lineage parent chưa đầy đủ. Những giới hạn này được giữ nguyên.

## 4. EDA, feature, pattern và Data Story

EDA A/B/C/D được tổng hợp ở [`EDA report CERT r4.2`](eda/cert_r4.2/report.md):

- B dùng 23,544,533 standardized development events từ năm resource và 700 account token.
  Không có account vượt 1% tổng volume; Gini event volume là 0.3857. Device-new chiếm
  14,580 event (0.061925%).
- Không đo peer comparison do thiếu role/peer trên snapshot chuẩn hóa. B6.6 chưa đủ quan hệ
  đa nguồn. Event class/action type gần như xác định lẫn nhau (Cramér's V = 1), nên không xem
  như hai bằng chứng độc lập.
- Hai cửa sổ source-time khác phân phối (PSI event_count 0.7068), nhưng không đại diện hai
  giai đoạn vận hành đã xác minh. Không có sessionization/time ordering hợp lệ từ timestamp.
- Candidate features có grain, strictly-earlier cutoff, warm-up và missing semantics trong
  [`feature spec`](../research/feature_specs/cert_r4.2.yaml) và
  [`feature dictionary`](../research/feature_dictionaries/cert_r4.2.md); chưa lựa chọn theo nhãn.
- Pattern phân phối `observed_atypical` và scenario SC-09 vẫn là giả thuyết, có giải thích
  hợp lệ thay thế. [`Data Story DS-CERT-02`](data_stories.md) truy về event IDs và manifest,
  nhưng không khẳng định quan hệ nhân quả hay ý đồ.
- So sánh signal chưa đo vì chưa có development label import an toàn; không báo false positive,
  recall, precision, lead time hoặc detector performance.

## 5. Scenario Catalog và Evaluability

Catalog chứa các kịch bản ban đầu và SC-09 bottom-up với đối chứng hợp lệ. Ma trận H1–H3 có đủ
sáu chiều chất lượng/khả năng đánh giá:

| Giả thuyết | Trạng thái | Có thể kết luận | Chưa thể kết luận |
|---|---|---|---|
| H1 — dấu hiệu xác thực/phiên/thiết bị/xuất | `Conditional` | Một số telemetry thiết bị/file/email/web mô phỏng có thể mô tả; sandbox kiểm tra riêng export lifecycle. | CERT thiếu login failure, MFA, IP và stage export/session đầy đủ; chưa có nhãn development xác minh. |
| H2 — password spray | `Not Evaluable` | Không có telemetry phù hợp. | Thiếu login failures, network source và nhãn theo lần login/network. |
| H3 — vai trò, nhiệm vụ và peer | `Conditional` | Có thể mô tả một phần ngữ cảnh mô phỏng. | Chưa xác nhận role hiệu lực, peer, ticket hay benign operational exposure; chưa có linked development labels. |

Nguồn sự thật: [`scenario catalog`](../research/scenarios/catalog.yaml),
[`evaluability matrix`](../research/evaluability_matrix.yaml). Không dùng absence khỏi answer
key làm nhãn âm.

## 6. Leakage, holdout và protocol

B9 chỉ đọc artifacts role `standardized_development`, không đọc holdout membership hoặc answer
key. Audit ghi các phát hiện/ngoại lệ: run cũ dùng full cache bị loại; schema repair B6.4 được
ghi lineage; split rule chưa commit; C thiếu HTTP; feature lineage C chưa đủ. D dashboard được
publish sau audit, chỉ dùng intake và development panels, ẩn các panel phụ thuộc nhãn/holdout.
Holdout vẫn niêm phong; chưa chạy CV hoặc metric hiệu quả.

[`C2 protocol`](../research/protocols/cert_r4.2.md) v0.3.0 có SHA-256
`74d1244211832d033117b96ec1f58e1db68b5ad7852a2bb251c1a0eff90a26bb`. Nó ghi metric, baseline,
ablation, sensitivity, giới hạn nhãn và dữ liệu đã xem. Không có giả thuyết `Ready`, vì vậy C2
không cấp phép chạy detector/CV trên CERT. C1 có ngoại lệ thời điểm: bản v0.2.0 được commit
sau EDA B, không đạt điều kiện “commit trước EDA B”; báo cáo không gọi đó là preregistration.

## 7. Sandbox smoke test E

E đã chạy thành công theo [`sandbox smoke report`](sandbox_smoke.md), với fixture hành động
[`scenarios.json`](../sandbox/scenarios.json). Ứng dụng loopback xử lý login, MFA giả lập và
export; business authorization nằm trong app, độc lập với research gateway. Ca 500 bản ghi bị
từ chối, đối chứng 20 bản ghi hoàn tất. Pipeline chuẩn hóa 11 event, 0 DLQ; timestamp native
được kiểm tra theo `event_time ≤ observed_at ≤ available_at`; lifecycle và prior-stage
availability được kiểm trên standardized output. Canary bị chặn tại ingress và không xuất
hiện trong artifacts đã quét. Ground truth nằm riêng khỏi nguồn input/dashboard.

Đây là hành vi tổng hợp theo fixture, không phải ca tấn công thật, nhãn độc lập hay kiểm định
detector. [Dashboard E](../data/runs/sandbox-20261205T194106Z-9066e099-dashboard/dashboard.html)
đọc output chuẩn hóa. Dashboard D của nghiên cứu CERT ở
[`data/runs/cert-r4.2-D-20261206-a49fddcd43ca/`](../data/runs/cert-r4.2-D-20261206-a49fddcd43ca/).

## 8. Hướng nghiên cứu giai đoạn 2 và điều kiện đóng F

Nếu tiếp tục, chỉ thực hiện phép đánh giá sau khi split governance được xử lý, phát hành
development annotations có lineage/kiểm tra leakage an toàn, và giả thuyết có đủ observability
và cỡ mẫu. Dùng C2 làm protocol; so sánh luật → baseline thống kê → Isolation Forest/cây trong
cùng split và ngân sách cảnh báo. Holdout chỉ mở ở cổng cuối theo quy trình đã duyệt.

F chưa thể ghi **formal sign-off**: chờ mentor phê duyệt và người ngoài nhóm xác nhận chạy lại
thành công từ README/fixture tới dashboard. Ma trận truy vết chỉ rõ trạng thái từng yêu cầu và
ngoại lệ; không có ngoại lệ governance nào được tự coi là đã duyệt.
