---
source_id: <source_id>
document_type: eda_report
template_version: 1.3.1
run_date: <YYYY-MM-DD>
notebooks: ../../../notebooks/eda/<source_id>/
datasheet: ../../../research/datasets/datasheets/<source_id>.md
source_manifest: ../../../data/sources/<source_id>.yaml
---

<!-- EDA_REQUIREMENTS
{
  "A2.3": {"figures_if_table": [{"table": "category_tokens", "role": "categorical_frequency"}]},
  "A2.6": {"figures_if_table": [{"table": "numeric_profile_*", "role": "numeric_distribution"}]},
  "A3.6": {"figures_if_table": [{"table": "records_per_account_frequency", "role": "account_volume"}]},
  "A4.1": {"figures_if_table": [{"table": "missing_by_field", "positive_column": "missing_count", "role": "missingness"}]},
  "A4.2": {"figures_if_table": [{"table": "missing_field_count_distribution", "role": "missing_patterns"}]},
  "A7.1": {"figures_if_table": [{"table": "daily_volume", "role": "daily_volume"}]},
  "A7.3": {"figures_if_table": [{"table": "monthly_missingness", "role": "monthly_missingness"}]},
  "A7.6": {"figures_if_table": [{"table": "token_psi", "role": "token_stability"}]},
  "B1.1": {"figure_roles": ["account_volume", "failure_distribution"]},
  "B1.2": {"figure_roles": ["lorenz"]},
  "B1.4": {"figure_roles": ["daily_volume"]},
  "B2": {"figure_roles": ["window_distribution", "novelty_rates"]},
  "B3.1": {"figure_roles": ["session_volume"]},
  "B3.2": {"figure_roles": ["transition_matrix"]},
  "B5.1": {"figure_roles": ["stability"]},
  "B5.2": {"figure_roles": ["cold_start"]},
  "B5.3": {"figure_roles": ["segment_stability"]},
  "B6.1": {"figure_roles": ["numeric_association"]},
  "B6.2": {"figure_roles": ["categorical_association"]},
  "B6.3": {"figure_roles": ["graph_degree"]},
  "B7": {"figure_roles": ["missingness"]},
  "C1": {"figure_roles": ["coverage"]},
  "C2": {
    "numeric_feature_columns": ["feature", "feature_type", "segment", "observed_count", "denominator", "p50", "p90", "p99", "maximum", "distinct_values", "zero_units", "zero_fraction_observed"],
    "categorical_feature_columns": ["feature", "feature_type", "segment", "observed_count", "denominator", "distinct_values", "largest_value_fraction_observed"]
  },
  "C3": {"figure_roles": ["feature_correlation"]},
  "C4": {"figure_roles": ["feature_stability"]}
}
-->

<!--
CÁCH DÙNG TEMPLATE

Mỗi nguồn có đúng một báo cáo EDA, kèm Data Quality Log. Mỗi notebook trong
notebooks/eda/<source_id>/ thực hiện một phần: 01 → A, 02 → B, 03 → C.
Notebook là bản gốc: mỗi phép đo hiển thị đầy đủ bảng số liệu và hình bắt buộc ngay tại ô đo,
và notebook được lưu kèm output sau khi chạy từ đầu. Cùng phép đo đó ghi tệp kết quả JSON và
PNG của hình (module absg_data.eda). report.md chỉ tóm tắt, dẫn số liệu và hình từ notebook,
và chứa phần diễn giải, giới hạn, quyết định do người làm EDA viết.
Copy template thành reports/eda/<source_id>/report.md; hình lưu tại reports/eda/<source_id>/figures/.

Template này quy định những gì EDA phải đo cho mọi nguồn: phần A ở bước B5, phần B và phần C
ở bước D của workflow.

Cấu trúc tệp kết quả JSON của notebook được quy định trong comment cuối template.

Quy ước hình, áp dụng cho mọi dòng "Hình" ở phần A, B, C:
- Hình chỉ có ở các dòng "Hình": nơi câu hỏi là hình dạng phân bố, mức tập trung, xu hướng theo
  thời gian hoặc ma trận nhiều chiều mà bảng khó đọc. Số đếm rời rạc, kết quả đạt/lệch và bảng
  ít dòng chỉ dùng bảng. Không thêm hình ngoài các dòng này nếu không trả lời câu hỏi của mục.
- Mỗi hình trả lời đúng câu hỏi của hạng mục. Tiêu đề nêu kết luận, không chỉ nêu tên biến
  (ví dụ "95,9% giá trị RTT bị thiếu", không phải "RTT"); phụ đề ghi population, mẫu số và
  run_id.
- Tổng hợp trong DuckDB trước khi vẽ (bin, phân vị, đếm); không đưa bản ghi thô vào thư viện
  vẽ. Hình chỉ chứa số liệu tổng hợp: không có định danh trong nhãn, chú thích hay hover,
  không vẽ điểm theo từng thực thể, không tách nhóm theo nhãn.
- Histogram chia bin theo Freedman–Diaconis trên thang hiển thị. Dùng trục log khi dữ liệu
  trải quá ba bậc độ lớn hoặc |skewness| > 2, và ghi "thang log" trên trục. Phân bố đuôi dài
  theo thực thể dùng CCDF trên trục log–log, không dùng boxplot.
  Nếu có giá trị 0 hoặc âm, dùng symlog: tuyến tính quanh 0, log ở hai đuôi. Chọn ngưỡng
  tuyến tính bằng trị tuyệt đối khác 0 nhỏ nhất, ghi rõ trên hình; không cộng một hằng số
  vào dữ liệu. Chia bin theo Freedman–Diaconis trên chính thang hiển thị này.
- Tỷ lệ hiển thị trên thang 0–100%. Ngưỡng của template (5%, 10% trung vị, PSI 0,10 và
  0,25, |ρ| 0,7, V 0,5) vẽ thành đường tham chiếu.
- Bảng màu phân biệt được với người mù màu; một biến dùng cùng một màu ở mọi hình.
- Hình tĩnh (matplotlib), hiển thị ngay dưới bảng của mục trong notebook, đồng thời lưu PNG tại
  reports/eda/<source_id>/figures/<run_id>/<mã mục>_<tên>.png và đăng ký là artifact `figure`
  của hạng mục trong JSON. Không dùng HTML tương tác: không hiển thị lại được khi mở notebook đã
  lưu và làm phình kho mã. Trong report.md, hình đặt ngay dưới bảng của hạng mục, kèm một câu
  đọc hình.
- Hạng mục "Không áp dụng" không vẽ hình. Hạng mục thiếu hình bắt buộc không được ghi Đạt
  hoặc Đã đo.

Đối chiếu với quy trình EDA chuẩn 10 stage. Template phủ đủ các stage, theo vị trí sau:

| Stage | Vị trí |
|---|---|
| 1. Bài toán, đơn vị, chi phí lỗi | Mục 0.2; research/research_question_spec.md |
| 2. Cấu trúc, từ điển, kiểu, vai trò, độ đủ mẫu | A1, A2, A3.6 |
| 3. Chất lượng và quản trị dữ liệu | A1–A5, A7, B7; phân loại dữ liệu ở contracts/privacy_spec.md |
| 4. Đơn biến | A2.3, A2.6; theo thực thể ở B1, B2; feature ở C2 |
| 5. Đa biến | B6, C3 |
| 6. Thời gian | A6, A7, B1.4, B5; phạm vi theo A6.9 |
| 7. Kiểm chứng nghiệp vụ | A5.3, A8, B6.6 |
| 8. Sẵn sàng cho mô hình | C1–C5; chia tập và leakage ở research/holdout_rules.md và reports/data_integrity_audit.md |
| 9. Module chuyên biệt | Dữ liệu tổng hợp: A5.5, A6.9; đa nguồn: A3.4, A6.10, A7.4, B6.4; đồ thị: B6.3 |
| 10. Báo cáo | Phát hiện, Kết luận, Data Quality Log |

Các bước chuẩn có dùng nhãn (phân bố có điều kiện theo nhãn, chất lượng theo nhãn, xếp hạng
feature theo nhãn) không thuộc EDA này. Chúng chạy trong tác vụ signal có phân quyền riêng
(reports/signal_exploration.md), để EDA và feature không học từ nhãn.

Phạm vi giai đoạn A: toàn bộ dữ liệu của nguồn trong landing/ và labels/. Đây là tác vụ intake
theo privacy_spec.md mục 3.

Ranh giới bắt buộc của giai đoạn A:
- Được xuất: số đếm, kiểu dữ liệu, tỷ lệ, token của cột phân loại, min/phân vị/max của trường
  số, độ dài chuỗi, tổng số bản ghi có nhãn dương và số đơn vị có nhãn dương, kể cả số đếm này
  ở mỗi phía mốc cắt holdout.
- Không được xuất: giá trị của cột định danh (tài khoản, IP, máy, email, URL, tên người,
  nội dung tự do), bất kỳ so sánh nào giữa nhóm có nhãn và nhóm không nhãn, thống kê hành vi
  theo thực thể (giờ hoạt động, quốc gia thường dùng, chuỗi sự kiện).

Quy ước kết quả:
- Mỗi hạng mục chỉ nhận một trong bốn trạng thái: Đạt / Lệch / Không áp dụng / Không đo được.
  "Không áp dụng" và "Không đo được" bắt buộc kèm lý do cụ thể.
- Mọi con số ghi kèm mẫu số. Tỷ lệ ghi đến 2 chữ số thập phân.
- Cột định danh là các cột có vai trò "định danh" theo datasheet mục 7 và các cột nội dung tự
  do (datasheet mục 7 hoặc privacy_spec.md mục 4).
- Mọi ngưỡng trong template là cố định. Muốn đổi ngưỡng thì sửa template, không sửa trong
  từng báo cáo.

Xóa mọi comment hướng dẫn trước khi commit.
-->

# Báo cáo EDA: <source_id>

> **Tóm tắt:** <Dữ liệu đọc được đầy đủ hay không; số điểm khớp và lệch với tài liệu; vấn đề chất lượng ảnh hưởng lớn nhất; đơn vị chia holdout có dùng được không. Bổ sung kết luận của phần B và C khi hoàn thành.>

## 0. Thông tin lần chạy và phạm vi

**0.1. Lần chạy.**

| Thuộc tính | Giá trị |
|---|---|
| Ngày chạy | <YYYY-MM-DD> |
| Tệp kết quả và `run_id` | <`results_a.json`, `results_b.json`, `results_c.json` và `run_id` của từng tệp; mọi số liệu trong báo cáo lấy từ các tệp này> |
| Git commit của notebook | <hash> |
| Phiên bản Python và thư viện chính | <python, polars, duckdb> |
| Seed | Không áp dụng: giai đoạn A tính trên toàn bộ dữ liệu, không lấy mẫu |

**0.2. Phạm vi phân tích.** Điền trước khi chạy notebook đầu tiên; ô markdown đầu tiên của mỗi notebook dẫn tới bảng này.

| Thuộc tính | Giá trị |
|---|---|
| Câu hỏi nghiên cứu | <mã câu hỏi và giả thuyết trong `research/research_question_spec.md` mà nguồn này phục vụ> |
| Kịch bản liên quan | <mã kịch bản trong `research/scenarios/catalog.yaml`> |
| Thực thể chính | <tài khoản / máy / cặp tài khoản–máy / ...> |
| Đơn vị phân tích | <một câu: "Một hàng = một [thực thể] trong [sự kiện / khoảng thời gian]"> |
| Dữ liệu đưa vào | <file và khoảng thời gian; toàn bộ hay mẫu, kèm quy tắc lấy mẫu> |
| Phân tích không làm | <phân tích và lý do, dẫn datasheet mục 11 và A6.9> |
| Chi phí hai loại lỗi | <báo nhầm và bỏ sót ảnh hưởng tới ai, dẫn `research/research_question_spec.md`> |

# Phần A. Cấu trúc và chất lượng

## A1. Kiểm kê và toàn vẹn file

**A1.1. Danh mục file.** Liệt kê mọi file trong các đường dẫn `resources` của manifest.

| Đường dẫn | Vai trò (theo manifest) | Kích thước (byte) | Loại (dữ liệu / nhãn / tài liệu / khác) |
|---|---|---|---|

**A1.2. Checksum.** Tính sha256 của mọi resource có `sha256` trong manifest.

| Resource | sha256 trong manifest | sha256 đo được | Trạng thái |
|---|---|---|---|

Resource không có `sha256` trong manifest: trạng thái "Không đo được", lý do "manifest không có giá trị đối chiếu".

**A1.3. Định dạng và kết quả đọc.** Với mỗi file dữ liệu và file nhãn:

| File | Encoding (giải mã UTF-8 nghiêm ngặt: được / lỗi) | Có BOM | Có header | Dấu phân cách | Số cột | Số bản ghi (không tính header) | Số dòng lỗi |
|---|---|---|---|---|---|---|---|

Dòng lỗi là dòng có số trường khác số cột của header; file không có header thì so với số trường datasheet mục 7 công bố. Ghi số thứ tự của tối đa 5 dòng lỗi đầu tiên, không ghi nội dung.

**A1.4. Đối chiếu số bản ghi với tài liệu.** Liệt kê mọi con số quy mô có trong datasheet mục 7.

| Con số trong datasheet | Nguồn `[S#]` | Giá trị đo được | Chênh lệch (%) | Trạng thái |
|---|---|---|---|---|

Đạt khi chênh lệch tuyệt đối ≤ 0,5%, hoặc khi tài liệu ghi "hơn N" và giá trị đo được ≥ N, hoặc khi tài liệu ghi con số đã làm tròn (ví dụ "7,2 GB") và giá trị đo được, làm tròn về cùng đơn vị và cùng số chữ số, bằng con số đó. Còn lại là Lệch.

**A1.5. Bản cache.** Đường dẫn file Parquet trong `data/cache/<source_id>/`; số bản ghi sau khi chuyển đổi phải bằng số ở A1.3.

| File nguồn | Đường dẫn Parquet | Số bản ghi Parquet | Trạng thái |
|---|---|---|---|

## A2. Schema và ý nghĩa trường

**A2.1. Đối chiếu tên trường.** File không có header: tên trường lấy theo thứ tự trường trong datasheet mục 7.

| Trường trong file | Trường tương ứng trong datasheet mục 7 | Trạng thái |
|---|---|---|

Ghi thêm các trường datasheet nêu nhưng file không có, trạng thái Lệch.

**A2.2. Kiểu thực tế.** Với mỗi trường, xác định kiểu theo thứ tự: số nguyên → số thực → boolean (toàn bộ giá trị khác rỗng thuộc {`True`, `False`, `true`, `false`, `TRUE`, `FALSE`}) → chuỗi. Trường thời gian xử lý ở A6.

| Trường | Kiểu thực tế | Kiểu theo datasheet | Vai trò theo datasheet (định danh / thời gian / thuộc tính / nhãn / metadata) | Trạng thái |
|---|---|---|---|---|

**A2.3. Token của trường không phải định danh.**
- Trường có ≤ 50 giá trị khác nhau: liệt kê toàn bộ token và số lần xuất hiện.
- Trường có > 50 giá trị khác nhau: ghi số giá trị khác nhau; với trường số ghi min, p50, max; với trường chuỗi ghi độ dài min, p50, max.

Hình: với mỗi trường có ≤ 50 giá trị, biểu đồ cột ngang sắp giảm dần theo số lần, giá trị thiếu là một cột riêng khác màu. Trường có > 50 giá trị không vẽ token.

**A2.4. Hồ sơ trường định danh.** Không ghi giá trị.

| Trường | Số giá trị khác nhau | Độ dài min / p50 / max | Dạng ký tự (tỷ lệ chỉ chữ số / chữ và số / có `@` / dạng IPv4 / dạng IPv6 / khác) |
|---|---|---|---|

**A2.5. Token rỗng theo quy ước.** Đếm, cho từng trường, số giá trị đúng bằng một token trong danh sách cố định: `""`, chuỗi chỉ có khoảng trắng, `?`, `-`, `NA`, `N/A`, `NaN`, `nan`, `null`, `NULL`, `None`. Cộng thêm các token datasheet ghi là "thiếu". Các token khác (ví dụ `unknown`, `0`, `-1`) là giá trị, không phải rỗng, trừ khi datasheet ghi rõ.

| Trường | Token | Số lần | Nguồn quy ước (danh sách cố định / datasheet mục X) |
|---|---|---|---|

**A2.6. Hồ sơ phân phối của trường số.** Với mỗi trường có kiểu số nguyên hoặc số thực ở A2.2, trừ trường định danh, trường thời gian và khóa bản ghi, tính trên giá trị không thiếu:

| Trường | n | min | p1 | p5 | p25 | p50 | p75 | p95 | p99 | max | Trung bình | Độ lệch chuẩn | Skewness | Tỷ lệ bằng 0 | Tỷ lệ của giá trị nhiều nhất |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

Ghi "đuôi nặng" khi |skewness| > 2; "dồn" khi một giá trị chiếm ≥ 50%; "gần hằng" khi một giá trị chiếm ≥ 99%. Không xóa hay biến đổi giá trị ở đây; ngoại lai được phân loại ở B1.5.

Hình: histogram kèm ECDF cho mỗi trường; vùng artifact của A5.5 tô màu riêng nếu có.

## A3. Thực thể và khóa

**A3.1. Thực thể.** Mỗi trường định danh ở A2.4 là một loại thực thể.

| Loại thực thể | Trường | Số giá trị khác nhau | Con số trong datasheet | Trạng thái |
|---|---|---|---|---|

**A3.2. Loại tài khoản.** Áp dụng đúng quy tắc phân loại mà datasheet nêu (ví dụ vai trò `ITAdmin`). Nếu datasheet không nêu quy tắc: "Không áp dụng", lý do "tài liệu không định nghĩa loại tài khoản".

**A3.3. Khóa bản ghi.** Khóa là khóa datasheet nêu. Nếu datasheet không nêu, kiểm tra theo thứ tự: trường `id` hoặc `index` của file → tổ hợp (tên file, `id`) cho nguồn nhiều file. File không có trường khóa: ghi "Không áp dụng, nguồn không có khóa bản ghi"; định danh sự kiện dùng `file_record` (`contracts/README.md` mục 4.2) và trùng lặp được đo ở A5.4.

| File | Khóa kiểm tra | Số bản ghi | Số giá trị khóa khác nhau | Số bản ghi trùng khóa | Trạng thái (Đạt khi không trùng) |
|---|---|---|---|---|---|

**A3.4. Liên kết giữa các file.** Chỉ áp dụng cho nguồn có từ 2 file dữ liệu trở lên; nguồn một file ghi "Không áp dụng, nguồn chỉ có một file". Với mỗi cặp file có trường định danh cùng ý nghĩa theo datasheet:

| File con | File cha | Trường | Số giá trị ở file con | Tỷ lệ có trong file cha | Trạng thái (Đạt khi 100%) |
|---|---|---|---|---|---|

**A3.5. Liên kết nhãn với dữ liệu.** Chỉ áp dụng cho nguồn có nhãn nằm ngoài file dữ liệu; nhãn là một cột của file dữ liệu thì ghi "Không áp dụng, nhãn là cột trong file dữ liệu".

| File nhãn | Số bản ghi nhãn | Số bản ghi tìm thấy trong dữ liệu | Số bản ghi không tìm thấy | Số bản ghi tìm thấy nhưng nội dung lệch | Trạng thái (Đạt khi không thiếu, không lệch) |
|---|---|---|---|---|---|

**A3.6. Kiểm tra quy tắc holdout.** Đơn vị hoặc thực thể theo `research/holdout_rules.md` mục 3 của nguồn.

| Thuộc tính | Giá trị |
|---|---|
| Đơn vị | <trường> |
| Số đơn vị | |
| Số bản ghi mỗi đơn vị: p50 / p90 / p99 / max | |
| Tỷ lệ bản ghi thuộc đơn vị lớn nhất | |
| Số bản ghi có nhãn dương (tổng) | |
| Số đơn vị có ít nhất một bản ghi nhãn dương | |
| Chỉ với nguồn chia theo thời gian: `N`, `k`, `T` theo quy tắc đã đăng ký của nguồn (holdout_rules mục 3; không có quy tắc riêng thì mục 2.1), tính bằng cùng mã của pipeline | |
| Chỉ với nguồn chia theo thời gian: số đơn vị có bản ghi nhãn dương ở mỗi phía của `T` | |
| Độ đủ mẫu: nửa độ rộng khoảng tin cậy Wilson 95% của recall tại 0,5 với số đơn vị dương ở holdout | |

Đơn vị lớn nhất chiếm > 5% tổng số bản ghi: ghi Lệch, và ghi vào Data Quality Log để quy tắc holdout xử lý.

Hình: CCDF số bản ghi mỗi đơn vị trên trục log–log, có đường 5% tổng số bản ghi. Số bản ghi và số đơn vị dương ở mỗi phía của `T` chỉ dùng bảng.

## A4. Dữ liệu thiếu

**A4.1. Tỷ lệ thiếu theo trường.** Thiếu = rỗng hoặc token rỗng theo quy ước (A2.5). Mẫu số = số bản ghi của file chứa trường đó.

| File | Trường | Số thiếu | Mẫu số | Tỷ lệ (%) | Con số trong datasheet | Trạng thái |
|---|---|---|---|---|---|---|

Trường không có con số trong datasheet: trạng thái "Không áp dụng, tài liệu không công bố".

Hình: cột ngang tỷ lệ thiếu theo trường, sắp giảm dần, chỉ gồm trường có tỷ lệ > 0.

**A4.2. Mẫu thiếu đồng thời.** Với mỗi file: phân bố số trường thiếu trên một bản ghi (0, 1, 2, …), và 5 tổ hợp trường thiếu cùng nhau xuất hiện nhiều nhất, kèm số bản ghi.

Hình: cột số bản ghi theo số trường thiếu; cột 5 tổ hợp thiếu nhiều nhất.

**A4.3. Cơ chế thiếu.** Không xác định ở giai đoạn A, vì cần so sánh theo nhóm. Ghi: "Đánh giá ở giai đoạn B (mục B7)".

## A5. Hợp lệ, nhất quán và trùng lặp

**A5.1. Miền giá trị.** Mỗi miền giá trị datasheet công bố là một quy tắc (khoảng số, tập giá trị, định dạng). Trường không có miền công bố chỉ kiểm tra theo kiểu ở A2.2.

| Trường | Quy tắc (theo datasheet mục X) | Số vi phạm | Mẫu số | Trạng thái (Đạt khi 0 vi phạm) |
|---|---|---|---|---|

**A5.2. Định dạng định danh.** Trường IP: số giá trị không phải IPv4 hay IPv6 hợp lệ. Trường email: số giá trị không có đúng một `@` với phần trước và sau khác rỗng. Trường không thuộc hai loại này: "Không áp dụng".

**A5.3. Quy tắc nhất quán.** Kiểm tra đúng các quy tắc giữa các trường hoặc giữa các bản ghi mà datasheet nêu (ví dụ "Logoff phải có Logon trước đó").

| Quy tắc (theo datasheet mục X) | Số vi phạm | Mẫu số | Trạng thái |
|---|---|---|---|

Datasheet không nêu quy tắc nào: "Không áp dụng, tài liệu không công bố quy tắc nhất quán".

**A5.4. Trùng lặp.**

| File | Trùng hoàn toàn (mọi trường) | Trùng mọi trường trừ khóa bản ghi | Mẫu số |
|---|---|---|---|

**A5.5. Artifact tổng hợp đã công bố.** Đếm từng loại giá trị phi thực tế mà datasheet mục 8.4 ghi là artifact (ví dụ dải IP, ngưỡng ASN). Các giá trị này ghi vào Data Quality Log với quyết định "giữ nguyên", không tính là vi phạm ở A5.1.

| Artifact (theo datasheet mục 8.4) | Số bản ghi | Mẫu số |
|---|---|---|

**A5.6. Trùng ngữ nghĩa.** Áp dụng khi datasheet nêu cùng một sự việc được ghi ở nhiều điểm thu (ví dụ một lần xác thực ghi ở cả máy nguồn và máy chủ xác thực). Đếm số nhóm bản ghi trùng nhau trên tổ hợp trường datasheet xác định là cùng một sự việc (ví dụ tài khoản, máy nguồn, máy đích, timestamp) nhưng khác điểm thu. Datasheet không nêu: "Không áp dụng, tài liệu không mô tả việc ghi ở nhiều điểm".

| File | Tổ hợp trường | Số nhóm trùng | Số bản ghi trong các nhóm | Mẫu số |
|---|---|---|---|---|

## A6. Toàn vẹn thời gian

**A6.1. Đọc timestamp.** Trường thời gian là trường có vai trò "thời gian" theo datasheet. Định dạng thử theo thứ tự: định dạng datasheet nêu → ISO 8601 → `%m/%d/%Y %H:%M:%S` → `%Y-%m-%d %H:%M:%S.%f` → số nguyên. Định dạng được chọn là định dạng đầu tiên đọc được 100% giá trị khác rỗng; không định dạng nào đạt 100% thì chọn định dạng đọc được nhiều nhất và ghi số giá trị lỗi.

| Trường | Định dạng được chọn | Số đọc được | Số lỗi | Mẫu số |
|---|---|---|---|---|

**A6.2. Đơn vị của timestamp dạng số.** Xác định theo giá trị lớn nhất: < 10¹¹ là giây; < 10¹⁴ là mili giây; < 10¹⁷ là micro giây; còn lại là nano giây. Giá trị nhỏ nhất < 10⁶ là thời gian tương đối. Timestamp dạng chuỗi: "Không áp dụng".

**A6.3. Múi giờ.** Ghi "Có" nếu giá trị chứa offset hoặc ký hiệu múi giờ; còn lại ghi "Không có thông tin múi giờ trong dữ liệu".

**A6.4. Độ phân giải.** Đơn vị nhỏ nhất có phần khác 0 ở ít nhất 1% giá trị (mili giây → giây → phút).

**A6.5. Phạm vi.**

| Thuộc tính | Giá trị |
|---|---|
| Min / max | |
| Khoảng thu thập theo datasheet mục 6 | |
| Số bản ghi ngoài khoảng thu thập | |
| Số bản ghi trước 1990-01-01 hoặc sau năm công bố dataset | |

Datasheet ghi Time Representation là "Giờ đã được tổng hợp lại" hoặc "Giờ mô phỏng": so sánh min/max với khoảng thu thập vẫn thực hiện, kết quả lệch ghi là đặc điểm đã biết, không phải lỗi.

**A6.6. Thứ tự.** Số cặp bản ghi liền kề trong file có timestamp giảm, trên tổng số cặp.

**A6.7. Trùng thời điểm.** Số bản ghi có cùng timestamp và cùng đơn vị (A3.6) với ít nhất một bản ghi khác.

**A6.8. Các mốc thời gian có trong dữ liệu.**

| Mốc | Có trường tương ứng |
|---|---|
| Thời điểm xảy ra (`event_time`) | |
| Thời điểm ghi nhận (`observed_at`) | |
| Thời điểm khả dụng (`available_at`) | |
| Thời điểm biết nhãn (`label_available_at`) | |

**A6.9. Phân tích thời gian được phép ở giai đoạn B.** Xác định theo bảng cố định, dựa trên Time Representation trong datasheet và kết quả A6.3:

| Time Representation | Múi giờ | Được phép |
|---|---|---|
| Ngày giờ thực | Có | Mọi phân tích thời gian |
| Ngày giờ thực | Không | Thứ tự, khoảng cách, xu hướng, chu kỳ theo giờ địa phương của dữ liệu; không căn chỉnh giữa các nguồn |
| Giờ mô phỏng | Bất kỳ | Mọi phân tích thời gian, diễn giải là hành vi mô phỏng |
| Giờ tương đối | Bất kỳ | Thứ tự, khoảng cách, chu kỳ 24 giờ tương đối; không phân tích theo lịch |
| Giờ đã được tổng hợp lại | Bất kỳ | Chỉ thứ tự và số lượng sự kiện |

Kết quả của nguồn này: <dòng tương ứng>.

**A6.10. Nhất quán thời gian giữa các file.** Chỉ áp dụng cho nguồn nhiều file; nguồn một file ghi "Không áp dụng, nguồn chỉ có một file". Với mỗi cặp file có quan hệ thứ tự mà datasheet nêu (ví dụ sao chép file chỉ xảy ra khi thiết bị đang cắm), đếm số bản ghi vi phạm thứ tự đó trên cùng tài khoản và cùng máy. Khoảng thời gian của từng file so sánh ở A7.2.

| Quan hệ thứ tự (theo datasheet mục X) | Số vi phạm | Mẫu số | Trạng thái (Đạt khi 0 vi phạm) |
|---|---|---|---|

## A7. Độ bao phủ

**A7.1. Khối lượng theo ngày.** Với mỗi file dữ liệu (role `source_log`; file nhãn thưa theo bản chất nên không đo độ bao phủ ở đây, thời gian của nhãn thuộc A3.6): số bản ghi theo ngày trong khoảng [min, max] của A6.5; với thời gian tương đối, một ngày là 86.400 giây tính từ giá trị nhỏ nhất. Đếm:
- Số ngày không có bản ghi.
- Số ngày có số bản ghi < 10% trung vị số bản ghi theo ngày.

Liệt kê các khoảng liên tiếp của hai loại ngày trên.

Hình: đường số bản ghi theo ngày của mỗi file (thang log khi các file chênh nhau quá ba bậc), có đường trung vị, tô vùng ngày trống và ngày dưới 10% trung vị.

**A7.2. Khoảng thời gian của từng file.**

| File | Ngày đầu | Ngày cuối | Số ngày có dữ liệu |
|---|---|---|---|

**A7.3. Tỷ lệ thiếu theo tháng.** Với mỗi trường có tỷ lệ thiếu > 0 ở A4.1: tỷ lệ thiếu theo từng tháng; với thời gian tương đối, theo khối 7 ngày tính từ giá trị nhỏ nhất của file, như A7.6.

Hình: heatmap trường × tháng của tỷ lệ thiếu.

**A7.4. Thực thể theo file.** Chỉ áp dụng cho nguồn nhiều file: với mỗi loại thực thể, số giá trị có mặt ở từng file, và số giá trị chỉ có mặt ở đúng một file.

**A7.5. Đối chiếu phạm vi dữ liệu với datasheet mục 8.2.** Mỗi dòng "Phần bị loại bỏ" có kiểm tra được bằng dữ liệu là một phép kiểm tra (ví dụ "không có đăng nhập thất bại": đếm số bản ghi thất bại).

| Phần bị loại bỏ theo datasheet | Phép kiểm tra | Số bản ghi | Trạng thái (Đạt khi bằng 0) |
|---|---|---|---|

Dòng không kiểm tra được bằng dữ liệu: "Không đo được", kèm lý do.

**A7.6. Ổn định cấu trúc theo thời gian.** Chia dữ liệu mỗi file dữ liệu (như A7.1) thành khối theo tháng (thời gian tương đối: khối 7 ngày tính từ giá trị nhỏ nhất). Đo:
- Trường không có giá trị không thiếu nào trong một khối: ghi khối và trường.
- Với mỗi trường phân loại ≤ 50 giá trị ở A2.3: token xuất hiện lần đầu sau khối đầu tiên hoặc biến mất trước khối cuối; PSI của phân bố token giữa khối đầu và từng khối sau, chia bin và ngưỡng như B5.1.
- Với mỗi trường ở A2.6: p50 và p99 theo khối.

Trường biến mất trong một khối hoặc PSI > 0,25: ghi Lệch và ghi vào Data Quality Log. Đây là dấu hiệu thay đổi cách thu thập hay hệ thống nguồn, chưa phải thay đổi hành vi.

| File | Trường | Khối | Loại thay đổi (biến mất / token mới / token mất / PSI) | Giá trị | Trạng thái |
|---|---|---|---|---|---|

Hình: heatmap trường × khối của PSI so với khối đầu.

## A8. Đối chiếu với datasheet

Mỗi điểm trong mục "Điểm cần kiểm chứng khi làm EDA" của datasheet là một dòng.

| Điểm cần kiểm chứng | Hạng mục đo | Kết quả | Trạng thái |
|---|---|---|---|

Trạng thái Lệch: ghi vào Data Quality Log, và cập nhật datasheet bằng một dòng dẫn tới báo cáo này. Không sửa nội dung datasheet lấy từ tài liệu.

## A9. Đầu ra cho các bước sau

| Bước nhận | Thông tin |
|---|---|
| Hợp đồng dữ liệu | Trường có trong dữ liệu; kiểu và đơn vị thực tế (A2.2, A6.2); trường datasheet nêu nhưng file không có (A2.1) |
| Mapping | Token thô của trường phân loại và trường nhãn (A2.3); token rỗng (A2.5); định dạng timestamp (A6.1); encoding và dấu phân cách (A1.3); khóa bản ghi (A3.3) |
| Quy tắc holdout | Đơn vị chia, phân bố số bản ghi mỗi đơn vị, số bản ghi và số đơn vị có nhãn dương (A3.6); phân tích thời gian được phép (A6.9) |

# Phần B. Hành vi

Phạm vi: snapshot development đã publish, sau khi khung đánh giá (bước C1 của workflow) đã commit. Không đọc `labels/` hay `holdout/`; mọi so sánh theo nhãn thuộc `reports/signal_exploration.md`. Phân tích thời gian chỉ trong giới hạn của A6.9.

Quy ước kết quả của phần B:
- Mỗi hạng mục nhận một trong ba trạng thái: Đã đo / Không áp dụng / Không đo được; hai trạng thái sau kèm lý do.
- Kết quả theo tài khoản báo cáo dưới dạng phân phối (p50 / p90 / p99 / max) kèm mẫu số. Ví dụ minh họa chỉ dùng khóa đã giả danh hóa.
- Mọi kết luận ghi snapshot, truy vấn và hình tham chiếu. Phân biệt thường gặp, hiếm và chưa xác minh; không gọi hành vi hiếm là tấn công.
- Với số bản ghi lớn, mọi kiểm định đều có ý nghĩa thống kê. Phần B báo độ lớn hiệu ứng (ρ, V, PSI, chênh lệch tỷ lệ) theo ngưỡng của template, không dùng p-value để kết luận. Nếu có kiểm định, khai báo trước, ghi số kiểm định và hiệu chỉnh Benjamini–Hochberg.
- Dùng thống kê bền: trung vị, phân vị, IQR; trung bình chỉ ghi kèm trung vị. Kết luận dùng ngôn ngữ liên hệ ("đi cùng", "tập trung ở"), không dùng ngôn ngữ nhân quả.

## B0. Thông tin đầu vào

| Thuộc tính | Giá trị |
|---|---|
| Snapshot và run | <snapshot_id, run_id> |
| Commit của khung đánh giá (C1) | <hash> |
| Population | <số tài khoản, số sự kiện; loại tài khoản được tách riêng theo A3.2> |
| Phân tích thời gian được phép | <dòng tương ứng của A6.9> |

## B1. Nhịp hoạt động

**B1.1. Khối lượng.** Theo tài khoản: số sự kiện; tỷ lệ kết quả theo `outcome`. Khi A6.9 cho phép phân tích theo lịch hoặc thời gian tương đối: số sự kiện theo ngày. Khi A6.9 cho phép khoảng cách: phân bố khoảng cách giữa hai sự kiện liên tiếp. Khi A6.9 cho phép chu kỳ: phân bố theo giờ trong ngày và ngày trong tuần.

Hình: CCDF số sự kiện mỗi tài khoản trên trục log–log; histogram tỷ lệ kết quả thất bại theo tài khoản, chỉ gồm tài khoản có ≥ 10 sự kiện, ghi số tài khoản bị loại khỏi hình. Khi A6.9 cho phép: histogram khoảng cách giữa hai sự kiện (thang log); heatmap giờ × ngày trong tuần.

**B1.2. Mức tập trung.** Tỷ lệ tài khoản tạo ra 80% số sự kiện; tỷ lệ sự kiện thuộc 1% tài khoản lớn nhất; số tài khoản chiếm hơn 1% tổng số sự kiện (chỉ ghi số lượng, không ghi định danh). Tài khoản chiếm hơn 1% tổng số sự kiện được báo cáo riêng ở mọi đại lượng của phần B.

Hình: đường Lorenz của số sự kiện theo tài khoản, ghi hệ số Gini và điểm 80% sự kiện.

**B1.3. Độ dài lịch sử.** Theo tài khoản: số sự kiện; khi A6.9 cho phép phân tích theo lịch hoặc thời gian tương đối: số ngày từ sự kiện đầu tới sự kiện cuối và số ngày có hoạt động.

**B1.4. Đột biến và điểm thay đổi.** Chỉ khi A6.9 cho phép phân tích theo lịch hoặc thời gian tương đối; còn lại ghi "Không áp dụng". Trên số sự kiện theo ngày của toàn nguồn:
- Đột biến: ngày có số sự kiện lớn hơn trung vị của 7 ngày trước đó cộng 5 × 1,4826 × MAD của 7 ngày đó.
- Điểm thay đổi: ngày mà trung vị của 7 ngày sau khác trung vị của 7 ngày trước hơn 2 lần (tăng hoặc giảm), và ngày đó không phải đột biến.

Mỗi đột biến và điểm thay đổi ghi ngày, độ lớn và giải thích có căn cứ (ví dụ trùng khoảng trống ở A7.1, trùng sự kiện tài liệu nêu); không có căn cứ thì ghi "chưa giải thích".

Hình: chuỗi số sự kiện theo ngày, đánh dấu đột biến và điểm thay đổi.

**B1.5. Ngoại lai.** Với mỗi đại lượng số của B1.1 và mỗi trường số của nguồn: giá trị ngoại lai là giá trị lớn hơn Q3 + 3 × IQR hoặc nhỏ hơn Q1 − 3 × IQR. Không xóa. Mỗi nhóm ngoại lai xếp vào đúng một loại:

| Loại | Điều kiện xếp loại | Xử lý |
|---|---|---|
| Không thể xảy ra | Vi phạm A5.1 hoặc A5.3 | Đã ghi ở phần A; dẫn mã Data Quality Log |
| Artifact tổng hợp | Thuộc artifact ở A5.5 | Giữ, không diễn giải như hành vi thật |
| Hợp lệ nhưng hiếm | Có căn cứ trong datasheet hoặc phần A rằng giá trị hợp lệ | Giữ; ứng viên cho B8 |
| Nghi ngờ | Không thuộc ba loại trên | Giữ; ghi vào Data Quality Log với quyết định `danh_dau` |

| Đại lượng / trường | Ngưỡng | Số giá trị ngoại lai | Mẫu số | Loại | Căn cứ |
|---|---|---|---|---|---|

## B2. Quan hệ thực thể

Theo tài khoản, trong cửa sổ 1 ngày và 7 ngày (khi A6.9 chỉ cho phép thứ tự: cửa sổ 10 và 50 sự kiện trước đó của tài khoản): số thiết bị, mạng, thiết bị đích và tài nguyên khác nhau; tỷ lệ sự kiện có giá trị chưa từng xuất hiện trong lịch sử trước đó của tài khoản; fan-out tới thiết bị đích. Chỉ đo các trường nguồn thực sự có.

Hình: histogram số giá trị khác nhau trong cửa sổ cho mỗi thuộc tính; cột tỷ lệ sự kiện có giá trị mới theo thuộc tính.

## B3. Chuỗi thao tác

Quy tắc thứ tự: theo timestamp, trùng timestamp thì theo thứ tự bản ghi nguồn.

**B3.1. Dựng phiên.** Dùng phương pháp đầu tiên áp dụng được:
1. Khóa phiên do nguồn cung cấp (`session_key`).
2. Ghép cặp sự kiện mở và đóng mà nguồn có (ví dụ Logon–Logoff): sự kiện đóng ghép với sự kiện mở gần nhất chưa đóng của cùng tài khoản trên cùng máy.
3. Ngưỡng không hoạt động: phiên kết thúc khi khoảng cách giữa hai sự kiện liên tiếp của tài khoản vượt ngưỡng; thử 15, 30 và 60 phút. Chỉ khi A6.9 cho phép khoảng cách.

Không áp dụng được phương pháp nào: "Không áp dụng", kèm lý do. Phiên dựng được là phiên suy ra, không phải phiên do nguồn ghi nhận.

| Phương pháp, ngưỡng | Tỷ lệ sự kiện thuộc một phiên | Phiên mở không đóng | Sự kiện đóng không có mở | Số sự kiện mỗi phiên (p50 / p90 / p99) | Thời lượng phiên (p50 / p90 / p99) |
|---|---|---|---|---|---|

Với ngưỡng không hoạt động, ghi số phiên thay đổi bao nhiêu phần trăm giữa các ngưỡng.

Hình: CCDF số sự kiện mỗi phiên cho từng phương pháp và ngưỡng.

**B3.2. Chuyển tiếp.** Nguồn có từ hai `action_type` trở lên: ma trận chuyển tiếp giữa `action_type` liên tiếp của cùng tài khoản, và một timeline ví dụ.

Hình: heatmap ma trận chuyển tiếp, tỷ lệ chuẩn hóa theo hàng.

**B3.3. Chuyển tiếp hiếm.** Các cặp `action_type` liên tiếp chiếm dưới 0,01% số cặp: số cặp và số tài khoản có cặp đó. Chuyển tiếp hiếm không được gọi là hành vi độc hại.

**B3.4. Yêu cầu, quyết định, kết quả.** Nguồn có từ hai giá trị `stage` trở lên: tỷ lệ chuỗi `requested` → `decided` → `completed` / `denied` hoàn chỉnh, và tỷ lệ yêu cầu không có kết quả. Nguồn chỉ có một giá trị `stage`: "Không áp dụng".

## B4. Nhóm đồng cấp

Nguồn có thuộc tính vai trò hoặc phòng ban: so sánh một đại lượng của B1 hoặc B2 giữa tài khoản và nhóm của nó. Nguồn không có: "Không áp dụng, nguồn không có thuộc tính nhóm".

## B5. Độ ổn định

**B5.1. Ổn định giữa hai cửa sổ.** Với mỗi đại lượng của B1 và B2: so sánh phân phối giữa hai cửa sổ liên tiếp cùng độ dài (theo thời gian; khi A6.9 chỉ cho phép thứ tự thì theo số sự kiện) bằng Population Stability Index, chia bin theo phân vị của cửa sổ đầu. Ghi PSI kèm phân loại theo ngưỡng quy ước: < 0,10 ổn định; 0,10–0,25 thay đổi vừa; > 0,25 thay đổi lớn.

Hình: cột PSI theo đại lượng, có đường 0,10 và 0,25.

**B5.2. Khởi động lạnh.** Với mỗi thuộc tính đo tỷ lệ giá trị mới ở B2: tỷ lệ sự kiện có giá trị mới theo số sự kiện đã có trong lịch sử của tài khoản (1, 2, 5, 10, 20, 50, 100). Ngưỡng khởi động `k` là số sự kiện nhỏ nhất mà tỷ lệ mới không vượt quá 2 lần tỷ lệ tại 100 sự kiện. Ghi `k` và tỷ lệ tài khoản có ít hơn `k` sự kiện; các tài khoản này là `insufficient_history`.

Hình: đường tỷ lệ giá trị mới theo số sự kiện lịch sử (trục hoành thang log), đánh dấu `k`.

**B5.3. Ổn định giữa các phân đoạn.** Phân đoạn gồm các loại tài khoản ở A3.2 và mỗi trường phân loại có từ 2 đến 10 giá trị chiếm ≥ 1% sự kiện (ví dụ loại thiết bị). Với mỗi đại lượng của B1 và B2: PSI giữa từng phân đoạn và phần còn lại, chia bin và ngưỡng như B5.1. Đại lượng có PSI > 0,25 ở một phân đoạn không được báo cáo chỉ bằng số gộp; phần B và C báo riêng phân đoạn đó. Phân đoạn lệch lớn cũng là phân đoạn có thể chịu tỷ lệ báo nhầm khác; ghi vào C7.

Hình: heatmap đại lượng × phân đoạn của PSI.

## B6. Quan hệ đa biến và đa nguồn

Không dùng nhãn. Ghi số cặp đã kiểm tra ở mỗi mục; mọi quan hệ là giả thuyết, không phải kết luận nhân quả.

**B6.1. Số – số.** Hệ số Spearman giữa các đại lượng số của B1, B2 và các trường số của nguồn. Ghi các cặp có |ρ| ≥ 0,7.

**B6.2. Phân loại – phân loại.** Hệ số Cramér's V giữa các trường phân loại có ≤ 50 giá trị khác nhau. Ghi các cặp có V ≥ 0,5. Với mỗi cặp đó ghi thêm Theil's U theo hai chiều; U ≥ 0,9 ở một chiều là phụ thuộc gần như hàm (một trường gần xác định trường kia): ghi cặp vào B8 như ứng viên trùng lặp, không dùng cả hai làm feature độc lập.

Hình: heatmap Spearman của B6.1 và heatmap Cramér's V của B6.2, sắp theo phân cụm thứ bậc.

**B6.3. Đồ thị thực thể.** Nguồn có sự kiện nối hai loại thực thể (ví dụ tài khoản và máy đích): số nút mỗi loại, số cạnh, bậc của nút mỗi loại (p50 / p90 / p99 / max), số thành phần liên thông và tỷ lệ nút thuộc thành phần lớn nhất. Khi A6.9 cho phép phân tích theo lịch hoặc thời gian tương đối: bậc theo ngày. Nguồn không có sự kiện nối hai thực thể: "Không áp dụng".

Hình: CCDF bậc của nút mỗi loại trên trục log–log.

**B6.4. Ghép đa nguồn.** Chỉ áp dụng cho nguồn nhiều file. Với mỗi cặp file: tỷ lệ tài khoản có mặt ở cả hai file; khi A6.9 cho phép phân tích theo lịch hoặc thời gian tương đối, tỷ lệ cặp (tài khoản, ngày) có mặt ở cả hai file.

**B6.5. Độ bền của quan hệ.** Với mỗi cặp ghi ở B6.1 và B6.2: tính lại trong từng loại tài khoản (A3.2) và từng cửa sổ của B5.1. Ghi "đảo chiều" khi dấu của ρ đổi, hoặc khi V giảm xuống dưới một nửa giá trị toàn nguồn.

| Mục | Cặp hoặc đại lượng | Giá trị | Mẫu số | Độ bền (B6.5) |
|---|---|---|---|---|

**B6.6. Quan hệ phải có theo tài liệu.** Mỗi quan hệ giữa hai trường mà datasheet hoặc `research/system_context.md` nêu (ví dụ ASN được chọn theo quốc gia, nên ASN gần xác định Country) là một kiểm tra. Đo bằng thước của B6.1, B6.2 hoặc Theil's U, ghi kết luận "khớp", "đáng ngờ" (yếu hơn tài liệu mô tả) hoặc "ngược" (không có hoặc sai chiều). Quan hệ "ngược" là lỗi dữ liệu hoặc hiểu sai tài liệu: ghi Data Quality Log và xem lại A8 trước khi dùng các trường đó. Datasheet không nêu quan hệ nào: "Không áp dụng".

| Quan hệ (theo tài liệu) | Thước đo | Giá trị | Mẫu số | Kết luận |
|---|---|---|---|---|

## B7. Cơ chế thiếu

Với mỗi trường có tỷ lệ thiếu > 0 ở A4.1: tỷ lệ thiếu theo loại tài khoản, theo file và theo tháng. Ghi "phân bố đều" khi mọi nhóm nằm trong ± 20% tương đối quanh tỷ lệ chung; còn lại ghi nhóm lệch.

Hình: heatmap trường × nhóm của tỷ lệ thiếu.

## B8. Ứng viên pattern và feature

| Ứng viên | Trục (B1–B6) | Định nghĩa chạy lại được | Tần suất | Độ ổn định (B5) | Cách giải thích vô hại |
|---|---|---|---|---|---|

## B9. Đầu ra cho các bước sau

| Bước nhận | Thông tin |
|---|---|
| Feature | Đại lượng và cửa sổ ở B1–B3 và B6; ngưỡng khởi động `k` (B5.2); trường đủ dữ liệu để tính (A4.1, B7) |
| Pattern và scenario | Ứng viên ở B8 |
| Evaluability | Trục không đo được và lý do; giới hạn thời gian (A6.9); tỷ lệ tài khoản `insufficient_history` (B5.2) |

# Phần C. Feature

Phạm vi: như phần B. Feature được tính bằng code trong `src/` theo đặc tả feature được khai báo trong metadata lần chạy, cùng code dùng cho chấm điểm; notebook chỉ gọi code đó và đo kết quả, không định nghĩa feature. Đặc tả có thể là `research/feature_spec.yaml` hoặc một tệp riêng trong `research/feature_specs/`; phải nêu phạm vi nguồn và lưu checksum. Không so sánh theo nhãn; việc đó thuộc `reports/signal_exploration.md`.

Quy ước kết quả: như phần B. Mẫu số là số đơn vị chấm điểm (thao tác được chấm) của snapshot.

## C0. Thông tin đầu vào

| Thuộc tính | Giá trị |
|---|---|
| Snapshot và run | <snapshot_id, run_id> |
| Phiên bản feature spec và commit của code feature | <version, hash> |
| Số đơn vị chấm điểm | <n> |

## C1. Khả năng tính

Mỗi feature: tỷ lệ đơn vị tính được giá trị, tỷ lệ `insufficient_history` (chưa qua warm-up) và tỷ lệ thiếu trường đầu vào. Feature tính được ở dưới 50% đơn vị được đưa vào dòng Evaluability của C7.

Hình: cột chồng theo feature gồm tính được, `insufficient_history` và thiếu đầu vào, trên cùng mẫu số.

## C2. Phân phối

Mỗi feature số: p50 / p90 / p99 / max, tỷ lệ bằng 0, số giá trị khác nhau. Feature phân loại: số hạng mục và tỷ lệ của hạng mục lớn nhất. Feature có một giá trị chiếm từ 99% đơn vị trở lên được ghi là gần hằng.

Hình: histogram kèm ECDF cho mỗi feature số, mỗi feature một ô; cột tần suất cho feature phân loại.

## C3. Trùng lặp

Các cặp feature có |hệ số Spearman| ≥ 0,95 trên snapshot; với mỗi cặp ghi feature nào giữ lại và lý do.

Hình: heatmap Spearman giữa các feature.

## C4. Độ ổn định

PSI của mỗi feature giữa hai cửa sổ liên tiếp, cách chia bin và ngưỡng như B5.

Hình: cột PSI theo feature, có đường 0,10 và 0,25.

## C5. Kiểm tra point-in-time

Trên mẫu ngẫu nhiên có seed cố định gồm ít nhất 1.000 đơn vị chấm điểm: tính lại feature chỉ từ các sự kiện có thời điểm khả dụng trước thời điểm chấm, rồi so với giá trị của pipeline. Đạt khi khớp 100%; mọi chênh lệch là rò thông tin tương lai và ghi vào Data Quality Log.

## C6. Giải thích được và chuyển được

Mỗi feature: một câu mô tả mà analyst hiểu và hành động được, dẫn hành vi tương ứng ở phần B; và log của hệ thống mục tiêu (theo `research/system_context.md` và signal inventory trong `research/scenarios/catalog.yaml`) có trường đầu vào tương ứng hay không.

| Feature | Mô tả cho analyst | Hành vi tương ứng (phần B) | Hệ thống mục tiêu có trường đầu vào (Có / Không / Không rõ) |
|---|---|---|---|

## C7. Đầu ra cho các bước sau

| Bước nhận | Thông tin |
|---|---|
| Signal | Feature tính được, không gần hằng, không trùng lặp (C1–C3) |
| Evaluability | Feature không tính được và lý do (C1); feature không ổn định (C4); feature không chuyển được sang hệ thống mục tiêu (C6) |
| Dashboard | Bảng của C1, C2 và C4 cho panel Feature Profiling |

# Phát hiện

Gom kết quả của phần A, B và C thành phát hiện. Mỗi phát hiện là một dòng; bằng chứng dẫn hạng mục kèm mẫu số và phạm vi.

| id | Phát hiện | Bằng chứng (hạng mục, mẫu số, phạm vi) | Loại (Đo được / Diễn giải / Giả định) | Diễn giải | Hạn chế | Hệ quả | Hành động đề xuất |
|---|---|---|---|---|---|---|---|

**Chưa đo được:** liệt kê các hạng mục có trạng thái "Không đo được" và kết luận nào vì thế chưa thể đưa ra.

# Kết luận

| Bước nhận | Quyết định (go / conditional-go / no-go) | Căn cứ (hạng mục, phát hiện) | Điều kiện phải đáp ứng trước |
|---|---|---|---|
| Hợp đồng dữ liệu và mapping (sau phần A) | | | |
| Quy tắc holdout (sau phần A) | | | |
| Feature và signal (sau phần B và C) | | | |

**Hạn chế.** Hạn chế của nguồn và của cách đo, không lặp lại từng phát hiện.

| Hạn chế | Hạng mục | Hướng ảnh hưởng tới kết luận (làm lạc quan / làm bi quan / chưa rõ) | Cách làm giảm |
|---|---|---|---|

# Data Quality Log

Ghi mọi vấn đề có trạng thái Lệch và mọi quyết định xử lý dữ liệu của cả ba phần. Cột `id` là `flag_id` trong tệp kết quả JSON khi vấn đề do notebook phát hiện, hoặc `M1`, `M2`, ... khi do người phát hiện; số lượng và mẫu số lấy từ flag. Quyết định thuộc một trong: `giu_nguyen`, `danh_dau`, `loai_bo`, `chuyen_giai_doan_B`.

| id | Hạng mục | Vấn đề | Số lượng | Mẫu số | Quyết định | Lý do | Số dòng bị ảnh hưởng |
|---|---|---|---|---|---|---|---|

<!--
QUY ĐỊNH TỆP KẾT QUẢ JSON

Quy định triển khai đi kèm template. Phần này là comment hướng dẫn nên bị xóa cùng các comment
khác khi tạo report.md.

JSON lưu bằng chứng do notebook tính được để lập báo cáo và kiểm tra lại kết quả. Các phép
đo, ngưỡng và giới hạn phân tích vẫn lấy từ các mục A, B, C ở trên.

## 1. Phạm vi, phiên bản và tên tệp

- `schema_version` là `"1.1.0"`. Cấu trúc này dùng chung cho các nguồn dữ liệu
  thực hiện EDA theo template.
- Tệp kết quả dùng cấu trúc cũ không tự trở thành phiên bản mới khi template thay đổi.
  Khi chuyển đổi, tạo tệp riêng, giữ bản gốc và chỉ gán phiên bản mới sau khi đã
  kiểm tra đủ các yêu cầu của phiên bản đó.
- Mỗi notebook ghi một tệp: `reports/eda/<source_id>/results_a.json`, `results_b.json`
  hoặc `results_c.json`, tương ứng với `stage` là `"A"`, `"B"`, `"C"`.
- Chạy mẫu để kiểm tra mã dùng `results_a.sample.json` (tương tự cho B, C). Tệp mẫu
  ghi `run.mode = "sample"`; luôn giữ riêng tệp và hình của lần chạy đầy đủ.
- Đổi nghĩa hoặc cấu trúc trường bắt buộc phải tăng phiên bản. Thêm phép đo riêng của
  nguồn trong cấu trúc bảng đã quy định không cần đổi phiên bản.

## 2. Cấu trúc cấp cao nhất

Các khóa dưới đây bắt buộc có. Dùng đối tượng hoặc mảng rỗng khi chưa có kết quả;
không tạo thêm một cấu trúc `RESULTS`, `tables` hay `holdout` song song ở cấp gốc.

| Khóa | Kiểu | Nội dung |
|---|---|---|
| `schema_version` | string | Phiên bản cấu trúc JSON |
| `source_id` | string | Mã nguồn dữ liệu, khớp `source_id` trong manifest |
| `stage` | string | `A`, `B` hoặc `C` |
| `run` | object | Cách chạy, phiên bản mã và trạng thái thực thi |
| `scope` | object | Phạm vi dữ liệu thực sự được phân tích |
| `references` | object | Tài liệu, cấu hình và mã làm căn cứ; khóa là mã tham chiếu ổn định |
| `resources` | array of objects | Các file đầu vào thực sự được đọc trong phạm vi cho phép |
| `items` | object | Kết quả theo mã mục của template, ví dụ `A1.3`, `A3.6` |
| `artifacts` | array of objects | Cache, biểu đồ hoặc tệp phụ do lần chạy tạo ra |
| `flags` | array of objects | Vấn đề chất lượng do code phát hiện (mục 6) |

**`run` gồm:**

- `run_id`: mã duy nhất cho một lần thực thi; các lần chạy lại có mã khác nhau.
- `mode`: `"full"` hoặc `"sample"`. Với A, `full` nghĩa là đọc toàn bộ đầu vào đã đăng ký;
  với B, C, `full` nghĩa là toàn bộ snapshot development trong `scope`.
  Phép kiểm tra được template yêu cầu lấy mẫu, như C5, vẫn giữ quy tắc lấy mẫu đó;
  không vì riêng phép kiểm tra này mà đổi toàn bộ lần chạy thành `sample`.
- `execution_status`: `"running"`, `"completed"` hoặc `"failed"`.
- `started_at`, `finished_at`: thời điểm UTC theo ISO 8601 có hậu tố `Z`;
  `finished_at` là `null` khi đang chạy.
- `git_commit`, `git_dirty`: commit và trạng thái có thay đổi chưa commit tại lúc bắt đầu.
  Không lấy được thì ghi `null` và giải thích bằng `provenance_reason`.
- `environment`: đối tượng có `python` và `libraries`; có thể thêm `plotting` để ghi tham số xuất hình như dpi. `libraries` ánh xạ tên thư viện
  được dùng sang chuỗi phiên bản thực tế.
- `sample`: `null` khi chạy đầy đủ; khi chạy mẫu là đối tượng có `method`,
  `requested_rows`, `seed`. Mô tả rõ lấy N dòng đầu, lấy ngẫu nhiên hoặc quy tắc khác;
  `seed` là `null` nếu phương pháp không dùng ngẫu nhiên. Nguồn nhiều file phải ghi
  rõ N áp dụng cho từng resource hay toàn bộ nguồn trong `method` và phạm vi bảng.
- `requested_items`: mảng mã mục dự định chạy. Lần chạy đầy đủ phải liệt kê mọi mục
  của giai đoạn; lần chạy mẫu có thể chỉ kiểm tra một số mục.
- `error`: `null` khi không có lỗi thực thi; nếu `failed`, ghi đối tượng có `item_id`
  (có thể `null` nếu lỗi trước khi đo), `code`, `message`. Chỉ ghi thông báo đã bỏ
  dữ liệu nhạy cảm; không chép traceback hoặc dòng dữ liệu nguồn vào JSON.

`scope` có `population` (mô tả tổng thể được đo), `resource_ids` (mã các resource),
`snapshot_id` và `evaluation_protocol_ref`. Hai trường cuối là `null` ở A; B và C
phải ghi snapshot development cùng mã tham chiếu tới khung đánh giá đã commit.
Nếu một bảng đo trên phần con, bảng đó phải khai báo phạm vi riêng.

Mỗi phần tử của `references` có `path` tính từ thư mục gốc dự án và `sha256`. Phải có
template, datasheet, manifest và các tệp mã thực sự chạy, kể cả module được notebook gọi.
A bổ sung holdout rules; B, C bổ sung khung đánh giá và đặc tả được dùng. Khi
`git_dirty = false`, `git_commit` đã định danh nội dung nên `sha256` là `null`; khi
`git_dirty = true` hoặc `git_commit = null`, `sha256` bắt buộc là hash của đúng tệp đã dùng.
Tệp metadata hoặc code được sao lưu riêng cho run và không được commit phải có hash
kể cả khi cây Git sạch. Metadata nằm ngoài dự án được sao lưu vào thư mục run trước
khi dẫn chiếu, không đưa đường dẫn tuyệt đối vào kết quả.

Mỗi resource có `resource_id`, `role` theo manifest, `path`, `size_bytes`,
`sha256_expected`, `sha256_measured`. Hash chưa có là `null` kèm `hash_reason`.
Resource là thư mục thì liệt kê các file được đọc, thay vì gán một hash mơ hồ cho
cả thư mục. Việc tính và đối chiếu hash của giai đoạn A vẫn theo A1.2.
Mặc định `path` tính từ gốc dự án. Với resource nguồn nằm trong gốc input được cấu hình
riêng, ghi `path_base: input_root` và đường dẫn tính từ `ABSG_INPUT_ROOT`.
Khi artifact nằm trong gốc output được cấu hình
riêng, ghi `path_base: output_root` và đường dẫn tính từ `ABSG_OUTPUT_ROOT`; snapshot
được pin trong `references` xác định artifact và hash cần đối chiếu.
Đường dẫn phải là đường dẫn được phép công bố; nếu tên file chứa định danh,
dùng bí danh resource và giữ bảng đối chiếu trong vùng intake.

## 3. Mã mục, bảng và bản ghi kết quả

`items` dùng mã template làm khóa cố định. Không dùng tiêu đề tiếng Việt hoặc tên
dataset làm khóa. Từ template 1.1.0, phần A có **44 mục**. Kết quả chạy theo template trước đó
có 42 mục (không có A2.6, A7.6); giữ nguyên các tệp đó, ghi phiên bản template đã dùng qua
`references.template`, không chuyển đổi ngược.

| Nhóm | Mã bắt buộc |
|---|---|
| A1 | `A1.1` đến `A1.5` |
| A2 | `A2.1` đến `A2.6` |
| A3 | `A3.1` đến `A3.6` |
| A4 | `A4.1` đến `A4.3` |
| A5 | `A5.1` đến `A5.6` |
| A6 | `A6.1` đến `A6.10` |
| A7 | `A7.1` đến `A7.6` |
| A8, A9 | `A8`, `A9` |

B và C dùng đúng các mã mục và tiểu mục tương ứng ở template; B0, C0 lưu thông tin
đầu vào trong bảng của mục đó. Thông tin lần chạy ở mục 0 lấy từ `run` và `scope`.

Mỗi mục có `title`, `status`, `reason`, `basis`, `tables`, `artifact_ids`:

- `title`: tiêu đề để người đọc hiểu nội dung; được viết bằng tiếng Việt.
- `status`, `reason`: theo mục 5 bên dưới.
- `basis`: mảng đối tượng có `ref_id` trỏ vào `references` và `section` chỉ mục hoặc
  tên hàm liên quan. Ghi căn cứ từ template, datasheet/quy tắc nếu có, và vị trí mã đo.
  Ví dụ nguồn `[S1]` phải đi kèm datasheet cùng mục chứa trích dẫn đó.
- `tables`: mảng bảng kết quả. Một mục có thể có nhiều bảng; ví dụ A3.6 có bảng phân bố
  theo đơn vị và bảng kiểm tra điều kiện holdout. Nguồn một file và nhiều file dùng
  cùng cấu trúc, khác số bản ghi và `resource_ids`.
- `artifact_ids`: mảng mã trỏ vào `artifacts`; không có thì dùng `[]`.

Mỗi bảng có `table_id`, `title`, `scope`, `columns`, `rows`:

- `table_id`: tên ổn định dạng `snake_case`, duy nhất trong mục; không chứa mã lần chạy.
- `scope`: đối tượng có `resource_ids`, `population`, `filter`. `filter = null` nghĩa
  là không lọc thêm; nếu có lọc, ghi biểu thức hoặc quy tắc xác định được tập đã đo.
- `columns`: mảng khai báo cột; mỗi cột có `key`, `label`, `type`.
  `key` dùng `snake_case`; `label` phục vụ trình bày; `type` là `string`, `integer`,
  `number` hoặc `boolean`. Giá trị `null` được phép khi có lý do.
- Cột số phải có `unit`, ví dụ `record`, `account`, `byte`, `ms`, `character`,
  `percent`, `fraction` hoặc `dimensionless`. Tỷ lệ và số đếm trên một tổng thể
  có `denominator_key` trỏ tới cột mẫu số trong cùng bản ghi. Số tuyệt đối hoặc
  phân vị không có mẫu số ghi `denominator_key = null` và `denominator_reason`
  nêu rõ tổng thể, đơn vị quan sát hoặc lý do không có mẫu số. Cột chênh lệch khai báo
  `formula` (mục 4).
- `rows`: mảng đối tượng ánh xạ `key` sang giá trị. Không dùng mảng theo vị trí cột;
  không ghép nhiều con số thành chuỗi như `"10/20/30"` hay `"min=1; max=100"`.
  Các phân vị phải có cột riêng, ví dụ `p50`, `p90`, `p99`, `max`.
- Mỗi bản ghi có các cột `status`, `reason`; thêm `resource_id`, `field`, `rule_id`
  hoặc `label_id` khi cần xác định đối tượng đo. `rule_id` dùng tên ổn định và phải
  giải thích được từ `basis`; nhãn dùng mã trong label registry.
- Bản ghi chỉ dẫn chiếu kết quả dùng `source_item_id`, `source_table_id`, không chép
  lại số đo hoặc tạo `rule_id` mới; trạng thái lấy từ các dòng của bảng nguồn theo
  quy tắc tổng hợp ở mục 5. Nếu mục nguồn không có bảng vì không áp dụng hoặc chưa
  đo, `source_table_id = null` và ghi lý do. Tham chiếu phải tồn tại và không tạo vòng.
- Cột dùng để nhận biết đối tượng, quy tắc và mẫu số của cùng một phép đo phải giữ
  cùng tên và ý nghĩa giữa các nguồn. Có thể thêm cột riêng khi datasheet yêu cầu;
  không đổi đơn vị hoặc ý nghĩa của cột đã có để chứa một phép đo khác.

Ví dụ **giả lập để minh họa cấu trúc**: một mục A5.1
phát hiện hai token boolean ngoài miền trên 1.000 giá trị không thiếu. Đây là giá trị
đặt tại `items["A5.1"]`; các mã `template`, `datasheet`, `code` phải tồn tại trong
`references`, còn `event_log` phải có trong `resources` của tệp hoàn chỉnh.

```json
{
  "title": "Miền giá trị",
  "status": "deviation",
  "reason": "Có giá trị không thuộc miền boolean được công bố.",
  "basis": [
    {"ref_id": "template", "section": "A5.1"},
    {"ref_id": "datasheet", "section": "7, result_flag, [S1]"},
    {"ref_id": "code", "section": "check_value_domains"}
  ],
  "tables": [
    {
      "table_id": "domain_checks",
      "title": "Kiểm tra miền giá trị theo trường",
      "scope": {
        "resource_ids": ["event_log"],
        "population": "Các giá trị result_flag không thiếu trong mẫu",
        "filter": "Loại giá trị thiếu theo A2.5"
      },
      "columns": [
        {"key": "resource_id", "label": "File", "type": "string"},
        {"key": "field", "label": "Trường", "type": "string"},
        {"key": "rule_id", "label": "Quy tắc", "type": "string"},
        {"key": "violation_count", "label": "Số vi phạm", "type": "integer", "unit": "record", "denominator_key": "evaluated_count"},
        {"key": "evaluated_count", "label": "Mẫu số", "type": "integer", "unit": "record", "denominator_key": null, "denominator_reason": "Tổng số giá trị không thiếu đã kiểm tra"},
        {"key": "violation_percent", "label": "Tỷ lệ vi phạm", "type": "number", "unit": "percent", "numerator_key": "violation_count", "denominator_key": "evaluated_count"},
        {"key": "status", "label": "Trạng thái", "type": "string"},
        {"key": "reason", "label": "Lý do", "type": "string"}
      ],
      "rows": [
        {
          "resource_id": "event_log",
          "field": "result_flag",
          "rule_id": "boolean_tokens",
          "violation_count": 2,
          "evaluated_count": 1000,
          "violation_percent": 0.2,
          "status": "deviation",
          "reason": "Hai giá trị không thuộc tập token boolean tại A2.2."
        }
      ]
    }
  ],
  "artifact_ids": []
}
```

## 4. Kiểu dữ liệu và ý nghĩa con số

- Ghi UTF-8, JSON chuẩn; không có comment, khóa trùng, `NaN` hoặc `Infinity`.
  Khi ghi bằng Python, dùng `allow_nan=False` để phát hiện giá trị không hợp lệ.
- Số đếm là integer không âm; boolean là `true`/`false`; số không có dấu phân cách
  hàng nghìn. Giữ số âm ở đại lượng cho phép âm, ví dụ chênh lệch hoặc tương quan.
- Tỷ lệ `percent` nằm trên thang 0–100; `fraction` trên thang 0–1. Cột tỷ lệ có cả
  `numerator_key` và `denominator_key`, và lưu giá trị chưa làm tròn tính từ hai cột này.
  Làm tròn hai chữ số thập phân chỉ áp dụng khi trình bày trong report.md.
- Chênh lệch, ví dụ chênh lệch giữa số đo và số tài liệu công bố ở A1.4, không phải tỷ lệ
  của một tập con: cột khai báo `formula`, ví dụ `(measured - documented) / documented × 100`,
  thay cho `numerator_key` và `denominator_key`; giá trị có thể âm hoặc vượt 100.
- Mẫu số bằng 0: tỷ lệ là `null`, kèm `reason`; số đếm bằng 0 vẫn giữ là 0.
  Thiếu kết quả không được thay bằng 0, chuỗi rỗng, `"—"` hoặc `"Không đo được".
- Phân vị ghi rõ phương pháp và tổng thể trong `scope` hoặc `basis` của bảng;
  cùng phép đo dùng cùng phương pháp giữa các nguồn. Với phân vị thực nghiệm,
  dùng nearest rank: sắp N giá trị không thiếu, lấy vị trí `ceil(p × N)`, đánh số từ 1;
  min/max lấy hai đầu, N = 0 trả `null`. Đây là quy ước tính cho các phép đo phân vị
  trong JSON phiên bản này; các công thức được template quy định riêng vẫn giữ nguyên.
- Thời gian nguồn giữ biểu diễn và độ chính xác thực tế; chỉ thêm offset/`Z` khi
  có căn cứ. Mốc cắt `T` không mặc định là UTC. Thời gian tương đối lưu dạng số kèm
  đơn vị; thời gian chạy trong `run` luôn là UTC.

## 5. Trạng thái phép đo và trạng thái lần chạy

`status` là mã ASCII ổn định; nhãn tiếng Việt chỉ dùng khi trình bày trong report.md.

| Mã | Nhãn | Giai đoạn |
|---|---|---|
| `pass` | Đạt | A |
| `deviation` | Lệch | A |
| `measured` | Đã đo | B, C |
| `not_applicable` | Không áp dụng | A, B, C |
| `not_measured` | Không đo được | A, B, C |

`reason` luôn có mặt; có thể là `null` ở `pass` và `measured`, các mã còn lại phải có
giải thích cụ thể. `not_applicable` vẫn có thể có số liệu đã đo, ví dụ A4.1 không có tỷ lệ
công bố để đối chiếu; việc thiếu số đối chiếu không biến thành `deviation`. Với mục mô tả
không có quy tắc đối chiếu, `pass` chỉ xác nhận đã đo đủ nội dung được yêu cầu, không khẳng
định dữ liệu phù hợp nghiệp vụ hoặc nhãn đã được xác minh.

Trạng thái mục A tổng hợp từ các bản ghi: có `deviation` thì là `deviation`; nếu không có
`deviation` nhưng còn phép đo bắt buộc `not_measured` thì là `not_measured`; nếu mọi bản
ghi đều `not_applicable` thì là `not_applicable`; còn lại là `pass`. Mục không có bảng, như
một kiểm tra không áp dụng cho nguồn một file, ghi trực tiếp `status`, `reason` và
`tables = []`. Không được xem mảng rỗng là bằng chứng `pass`.

Ở B, C, kết quả lệch hoặc giới hạn được ghi trong số liệu và trong `flags`. Mục là
`measured` khi mọi phép đo áp dụng đều đã có kết quả; nếu còn phép đo bắt buộc không đo
được thì dùng `not_measured` và giải thích.

Khi bắt đầu, tạo đủ các mục trong `requested_items` với `not_measured`, lý do
`Chưa thực hiện`. Sau mỗi mục, lưu lại kết quả. `execution_status = completed`
khi tất cả mục được yêu cầu đã được xử lý, kể cả kết luận không áp dụng hoặc không
đo được có lý do. Lỗi làm ngừng chương trình thì ghi `failed`, giữ kết quả đã có
và các mục chưa chạy. Tệp đang chạy không được có mục mang trạng thái `pass`
hoặc `measured` khi các phép đo của mục đó còn dở dang.

Một lần chạy `completed` vẫn có thể chứa kết quả `deviation`. Một lần chạy mẫu hoàn tất
vẫn là mẫu. Hoàn thành B5 còn cần báo cáo, Data Quality Log và các điều kiện của
workflow; không suy ra điều đó chỉ từ trạng thái thực thi JSON.

Ghi bản cập nhật qua tệp tạm rồi thay thế tệp đích sau khi ghi thành công, để lỗi
giữa chừng không làm hỏng JSON đang có. `run_id` giữ nguyên trong các bản cập nhật
của cùng lần chạy; bắt đầu thực thi lại thì tạo `run_id` mới. Nếu cần giữ kết quả
cũ để đối chiếu, lưu bản riêng theo `run_id` và giữ nguyên metadata của bản đó.

## 6. Cờ chất lượng và tệp phụ

JSON chỉ chứa kết quả do code đo. Diễn giải, giả định và quyết định xử lý do người làm EDA
viết trong report.md, ở phần nhận xét của từng mục và ở Data Quality Log. Nhờ vậy chạy lại
notebook không ghi đè nội dung do người viết, và mỗi loại thông tin chỉ có một nơi lưu.

Mỗi phần tử `flags` là một vấn đề code phát hiện: `flag_id`, `item_id`, `table_refs`,
`problem`, `count`, `denominator`, `unit`, `reason`. `table_refs` gồm cặp `item_id`,
`table_id`. `flag_id` có dạng `<item_id>.<rule_id>`, ví dụ `A5.1.boolean_tokens`, để giữ
nguyên giữa các lần chạy. `count`, `denominator` chưa xác định thì dùng `null` và giải thích
trong `reason`; số lượng ở mức tài khoản không tự đổi thành số dòng. Mọi bản ghi `deviation`
thuộc một flag; nhiều dòng cùng một vấn đề có thể chung một flag nếu dẫn đủ bảng và phạm vi.
Một bản ghi `deviation` chỉ dẫn chiếu kết quả được dùng lại flag của phép đo nguồn;
giữ nguyên `flag_id`, mục sở hữu, số lượng và mẫu số, đồng thời bổ sung bảng dẫn chiếu
vào `table_refs`, không tạo flag mới cho cùng vấn đề.

Data Quality Log của report.md có đúng một dòng cho mỗi flag, cột `id` ghi `flag_id`; vấn đề
do người phát hiện, không có flag, dùng mã `M1`, `M2`, ... Số lượng và mẫu số của dòng lấy
từ flag, không tính lại. Quyết định trong log là đề xuất hoặc quyết định được ghi nhận; tự
nó không thực hiện việc xóa hay sửa dữ liệu.

Mỗi artifact có `artifact_id`, `kind` (`cache`, `figure`, `table`, `other`), `path`,
`item_ids`, `contains_source_data`. Đường dẫn tương đối từ gốc dự án; cache phải ở
`data/cache/<source_id>/`, hình ở `reports/eda/<source_id>/figures/`. Chạy mẫu dùng
vị trí riêng, ví dụ `figures_sample/`. Cache đặt `contains_source_data = true` và
không nhúng dữ liệu của cache vào JSON tổng hợp.

Mỗi hình bắt buộc theo dòng "Hình" của hạng mục là một artifact `figure` có `item_ids`
chứa mã mục và `artifact_id` dạng `fig_<mã mục>_<tên>` (dấu chấm thay bằng gạch dưới).
Hình chỉ được vẽ từ số liệu đã có trong `tables` của hạng mục hoặc từ tổng hợp được lưu
thành bảng của hạng mục đó, để mọi điểm trên hình truy được về JSON. Hạng mục thiếu hình
bắt buộc không được ghi `pass` hoặc `measured`.

Từ JSON 1.1.0, `run.requirements` lưu bản quy định từ khối `EDA_REQUIREMENTS` của
template tại thời điểm chạy. Khối này khai báo vai trò hình bắt buộc và các cột của bảng
feature số; validator và test dùng cùng khai báo này. Phần mô tả từng mục vẫn quy định
phép đo, điều kiện áp dụng và cách diễn giải. Không tự nâng phiên bản kết quả cũ.

Hình có thêm `role`, `table_refs`, `scope` và `series`. `table_refs` dẫn tới
bảng tổng hợp thực sự dùng để vẽ; `scope` khớp population và bộ lọc của các bảng đó.
Hình so sánh nhiều tổng thể lưu `scope.table_scopes` theo từng bảng; histogram và ECDF
của cùng một phân phối phải dùng cùng một scope. `figures_if_table` chỉ yêu cầu hình
khi có bảng đo tương ứng; `positive_column` dùng cho số đếm dương như trường bị thiếu.
Với C2, `series` gồm `feature` và `segment`; mỗi cặp đã đo phải có hình phân phối tương ứng.
Mỗi dòng hồ sơ C2 khai báo `feature_type` là `numeric` hoặc `categorical`; các cột và vai trò
hình được kiểm tra theo loại này, không suy kiểu từ một giá trị mẫu.
PNG nhúng trong output notebook là cùng nội dung với PNG được đăng ký. Kiểm tra notebook
đã lưu phải xác nhận mọi cell đã thực thi và đủ hình của lần chạy hoàn tất.

Quy tắc bảo vệ dữ liệu áp dụng cho **mọi trường** JSON, kể cả lý do, đường dẫn,
bằng chứng và thông báo lỗi. A3.6 chỉ xuất số đếm và phân bố tổng hợp theo quy định;
không xuất danh sách thành viên holdout, định danh gốc hoặc bảng hành vi từng tài khoản.
Điều kiện holdout lưu thành các bản ghi có `rule_id` và `status` trong A3.6;
`Conditional` là giới hạn diễn giải đánh giá, không phải trạng thái phép đo mới.

## 7. Kiểm tra trước khi dùng kết quả lập báo cáo

1. Đọc được bằng bộ đọc JSON chuẩn; đúng phiên bản, nguồn, giai đoạn và kiểu dữ liệu.
2. Tập mã `items` khớp `requested_items`; chế độ đầy đủ có đủ mục của giai đoạn,
   kể cả mục không áp dụng. Mỗi mục dẫn được tới căn cứ và mã thực hiện.
3. Mã resource, bảng, artifact và tham chiếu đều tồn tại, không trùng trong phạm vi
   quy định. Mỗi dòng có đúng các khóa cột đã khai báo, không thiếu hoặc thừa.
4. Mẫu số, đơn vị, cách lọc và cách tính phân vị rõ ràng. Tỷ lệ khớp tử/mẫu số;
   `null` có lý do; tổng chỉ được đối chiếu khi các nhóm thực sự rời nhau và phủ hết
   cùng tổng thể. Ví dụ số tài khoản dương hai phía mốc T có thể trùng nhau,
   nên không cộng hai số này thành số tài khoản dương toàn nguồn.
5. Mọi bản ghi `deviation` thuộc một flag, và mỗi flag có đúng một dòng trong Data Quality
   Log của report.md; trạng thái mục khớp kết quả chi tiết; `completed` không còn mục
   `Chưa thực hiện`. Tệp mẫu không được dùng thay kết quả
   toàn bộ; kết quả thực thi chưa hoàn tất không dùng để chốt báo cáo.
6. Số liệu trong báo cáo lấy từ đúng tệp, ghi `run_id`, phạm vi và giới hạn.
   Không ghép bảng của nhiều lần chạy thành một kết quả mà không chỉ rõ nguồn.
-->
