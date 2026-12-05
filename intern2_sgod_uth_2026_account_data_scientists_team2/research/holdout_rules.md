# Quy tắc holdout

Tài liệu này đăng ký trước cách chia dữ liệu của từng nguồn thành tập development và tập holdout, và cách chọn mô hình trong development. Holdout dùng để đo hiệu năng mô hình trên dữ liệu chưa từng được dùng để chọn feature, ngưỡng hay mô hình.

## 1. Nguyên tắc

| # | Nguyên tắc |
|---|---|
| 1 | Quy tắc chốt trước EDA hành vi. Thay đổi sau khi đã xem dữ liệu hành vi phải tăng hậu tố seed (`v1` → `v2`); commit message ghi lý do và dữ liệu đã xem |
| 2 | Không có thông tin của holdout trong development: chia theo thời gian thì development chỉ chứa sự kiện trước mốc cắt; chia theo đơn vị thì mỗi đơn vị nằm trọn ở một tập |
| 3 | Mỗi nguồn có holdout riêng |
| 4 | Holdout chỉ dùng để đo. Lựa chọn feature, ngưỡng và mô hình dựa trên cross-validation trong development (mục 2.3) |
| 5 | Holdout không đạt tiêu chí đủ mẫu thì kết quả ghi `Conditional` (báo cáo kèm giới hạn, không coi là kết luận đầy đủ); không đổi quy tắc hay mốc cắt để đạt tiêu chí |

## 2. Phương pháp

### 2.1. Chia theo thời gian

Dùng khi hệ thống chấm điểm thực thể đã có lịch sử, tại các thời điểm sau dữ liệu huấn luyện. Timestamp trong mục này là thời gian nguồn của sự kiện (`source_event_time`), so sánh theo thứ tự của nguồn, không cần quy đổi UTC.

1. Sắp mọi sự kiện của nguồn theo timestamp tăng dần; sự kiện cùng timestamp giữ thứ tự dòng trong file nguồn. Đánh số từ 1.
2. Với `N` sự kiện, `k = floor(0,7 × N + 0,5)`. Mốc cắt `T` là timestamp của sự kiện thứ `k`.
3. Sự kiện có timestamp ≤ `T` thuộc development; sự kiện có timestamp > `T` thuộc holdout. Mọi sự kiện cùng timestamp vì vậy luôn nằm cùng một tập.
4. Feature của một sự kiện chỉ dùng dữ liệu có timestamp nhỏ hơn timestamp của sự kiện đó. Khi `available_at` chưa biết, quy tắc này giả định mỗi sự kiện khả dụng ngay tại timestamp của nó; báo cáo đánh giá ghi giả định này. Sự kiện holdout được dùng lịch sử trước nó, kể cả lịch sử nằm trong development; nhãn của holdout không được dùng khi huấn luyện.
5. Không loại bỏ mẫu huấn luyện gần mốc cắt (purging) và không chừa khoảng trống (embargo), vì thời điểm biết nhãn không được công bố nên không xác định được độ dài cần loại. Hệ quả: nhãn của sự kiện ngay trước `T` có thể thực tế chỉ được biết sau `T`; giới hạn này được ghi trong báo cáo đánh giá.
6. Báo cáo phụ: chỉ số trên các thực thể không có sự kiện nào ≤ `T` (thực thể mới).

### 2.2. Chia theo đơn vị

Dùng khi nhãn gắn với một đơn vị trong một khoảng thời gian, nên chia theo thời gian sẽ cắt ngang ca.

1. Xác định đơn vị và tầng (nhóm đơn vị theo nhãn) theo mục 3.
2. Trong mỗi tầng, tính `h = sha256("absg-holdout-v1|<source_id>|<giá trị đơn vị>")` trên chuỗi UTF-8. Giá trị đơn vị là giá trị nguyên bản trong dữ liệu nguồn, để tập holdout không đổi khi đổi khóa HMAC.
3. Sắp các đơn vị trong tầng theo `h` (dạng hex) tăng dần.
4. `k = floor(0,3 × n + 0,5)` đơn vị đầu tiên vào holdout, với `n` là số đơn vị trong tầng. Tầng có `k = 0` không có đơn vị nào trong holdout.

Tỷ lệ 30% vì số đơn vị dương nhỏ: CERT r4.2 có 10 ca ở kịch bản 3, tỷ lệ 30% cho 3 ca trong holdout, tỷ lệ 20% chỉ cho 2.

### 2.3. Chọn mô hình: cross-validation trong development

Dùng cross-validation 5 fold thay cho một tập validation đơn lẻ, vì số thực thể dương nhỏ khiến một tập validation đơn lẻ cho ước lượng nhiễu.

| Kiểu chia của nguồn | Cách tạo fold | Tính chất |
|---|---|---|
| Theo thời gian | Development có `M` sự kiện, sắp như mục 2.1. Với `j` từ 1 đến 5, ranh giới `B_j` là timestamp của sự kiện thứ `floor(j × M / 6 + 0,5)`. Khối 1 gồm sự kiện có timestamp ≤ `B_1`; khối `j` (2–5) gồm sự kiện có timestamp > `B_{j-1}` và ≤ `B_j`; khối 6 gồm sự kiện còn lại. Fold `i` (1–5) huấn luyện trên khối 1 đến `i`, đánh giá trên khối `i + 1`; điều 4 của mục 2.1 áp dụng cho phần đánh giá | Luôn huấn luyện trên quá khứ, đánh giá trên tương lai. Khối 1 chỉ dùng để huấn luyện |
| Theo đơn vị | Trong mỗi tầng của development, sắp đơn vị theo `sha256("absg-cv-v1\|<source_id>\|<giá trị đơn vị>")`; đơn vị ở vị trí `r` (bắt đầu từ 0) thuộc fold `(r mod 5) + 1` | Mỗi đơn vị được dùng để đánh giá đúng một lần |

Fold có phần đánh giá không chứa thực thể dương nào được báo cáo riêng và không tính vào trung bình các fold.

## 3. Quy tắc theo nguồn

### 3.1. `rba`

Quy tắc máy đọc được dưới đây là nguồn sự thật về tham số riêng của RBA.

```yaml
schema_version: 1.0.0
source_id: rba
method: positive_label_time
time_field: Login Timestamp
time_format: '%Y-%m-%d %H:%M:%S.%f'
order_field: index
account_field: User ID
label_field: Is Account Takeover
label_id: rba.account_takeover
positive_token: 'True'
fraction:
  numerator: 7
  denominator: 10
minimum_positive_accounts: 20
dominant_fraction: 0.05
```

Sắp các bản ghi ATO dương theo thời gian nguồn đã parse, hòa theo thứ tự bản ghi nguồn.
Chỉ số `index` tương đương thứ tự nguồn đã được kiểm tra trên toàn cache (không có sai khác).
Chọn timestamp T ở thứ hạng làm tròn half-up của tỷ lệ trong cấu hình; cách chọn mốc như
phần mốc cắt ở mục 3.3. Mọi sự kiện có thời gian ≤ T thuộc development, > T thuộc holdout;
không áp dụng T_end hoặc phạm vi chiến dịch riêng của LANL. Các ràng buộc lịch sử ở mục 2.1
và cách tạo CV trong development ở mục 2.3 vẫn áp dụng.

**Sửa đổi trước EDA hành vi, do người dùng quyết định:** A3.6 của lần chạy
`rba-A-20261129T212410Z-da0a6fcf9488` cho thấy mốc 70% toàn bộ sự kiện là
`2020-11-25T05:12:31.423`, có 0 tài khoản ATO dương trong holdout. Người dùng cho phép
đổi cách chọn mốc sau khi biết số liệu này, như ngoại lệ một lần đối với nguyên tắc 5.
Không tiếp tục dịch mốc để đạt tiêu chí. Thiếu mẫu vẫn ghi Conditional.

Mốc dựa trên nhãn không mô phỏng thời điểm biết nhãn trong vận hành. Timestamp đã tổng hợp,
không có mã ca độc lập và nhãn âm chưa xác minh; đủ tài khoản không tự làm nguồn thành Ready.
Ngưỡng đủ mẫu được dùng như kiểm tra tính khả thi, không chứng minh độc lập thống kê.
Mọi chỉ số holdout sau này phải báo cả có/không có tài khoản vượt ngưỡng tập trung trong cấu hình.
Không loại bỏ tài khoản hoặc gán loại tài khoản chỉ từ số sự kiện.

**Ngoại lệ mốc duyệt/commit cho tác vụ tự chủ:** người dùng ngày 30/11/2026 cho phép tác nhân
tự chốt theo bằng chứng và tiếp tục đến EDA 03, không chờ duyệt và không thao tác Git.
Trước EDA hành vi phải lưu snapshot nguyên bản và SHA-256 của quy tắc cùng protocol C1.
Đây là cơ chế cố định nội dung thay cho commit trong lần chạy local này; không tuyên bố
đã có commit hoặc review của người chưa thực hiện. Quy trình cộng tác mặc định vẫn giữ.

### 3.2. `cert_r4.2`

| Trường | Giá trị |
|---|---|
| Kiểu chia | Theo đơn vị (mục 2.2) |
| Đơn vị | `user` |
| Tầng | Người dùng có ca thuộc kịch bản 1, 2, 3 theo `answers/insiders.csv` (dòng có `dataset` là `4.2`); và người dùng không có ca |
| Tiêu chí đủ mẫu | Holdout có ít nhất 3 người dùng ở mỗi tầng kịch bản |

Lý do (dẫn [datasheet cert_r4.2](datasets/datasheets/cert_r4.2.md)): nhãn ở mức người dùng trong một khoảng thời gian, mỗi ca một người dùng (mục 9). Chia theo thời gian sẽ cắt ngang ca.

```yaml
schema_version: 1.2.0
source_id: cert_r4.2
method: unit
resource: null
account_field: user
labels:
  label_id: cert_r4.2.insider_scenario
  resource: answer_key
  account_column: user
  release_column: dataset
  scenario_column: scenario
  release_token: "4.2"
  reader:
    format: csv
    encoding: utf-8
    delimiter: ','
    quotechar: '"'
    header: true
    compression: none
  columns: [dataset, scenario, details, user, start, end]
fraction:
  numerator: 3
  denominator: 10
strata: ["1", "2", "3", "none"]
minimum_positive_accounts: 3
dominant_fraction: 0.05
```

Giới hạn: không đánh giá được kịch bản chưa từng xuất hiện; không đáp ứng ràng buộc huấn luyện trước đánh giá của TESSERACT, vì development chứa hoạt động ở mọi thời điểm. Thời gian của CERT là thời gian mô phỏng, nên rủi ro mô hình học từ "tương lai" thấp hơn với log thật.

### 3.3. `lanl_cyber1`

| Trường | Giá trị |
|---|---|
| Kiểu chia | Theo thời gian (mục 2.1), mốc cắt đặt theo sự kiện có nhãn |
| Dữ liệu | Sự kiện của `auth` |
| Thực thể | `source user@domain` |
| Phạm vi | Sự kiện có timestamp ≤ `T_end`, với `T_end` là cuối ngày tương đối (bội số của 86.400 giây) chứa sự kiện cuối cùng trong `redteam` |
| Mốc cắt | Sắp các sự kiện của `redteam` theo timestamp tăng dần, giữ thứ tự dòng khi trùng; với `N_r` sự kiện, `k = floor(0,7 × N_r + 0,5)`; `T` là timestamp của sự kiện thứ `k` |
| Development | Sự kiện có timestamp ≤ `T` |
| Holdout | Sự kiện có `T` < timestamp ≤ `T_end` |
| Ngoài phạm vi | Sự kiện có timestamp > `T_end`: không có nhãn để đánh giá và nằm sau holdout, nên không dùng cho huấn luyện hay đánh giá |
| Tiêu chí đủ mẫu | Không có: mọi nhãn thuộc một chiến dịch red team, nên kết quả trên holdout luôn ghi `Conditional`, như một case study của chiến dịch đó |

Quy tắc máy đọc được dưới đây là nguồn sự thật về tham số của LANL; bảng trên giải thích ý nghĩa.
`time` là số giây tương đối, nên mốc cắt và `T_end` là số nguyên giây. `minimum_positive_accounts`
để trống vì nguồn không có tiêu chí đủ mẫu.

```yaml
schema_version: 1.1.0
source_id: lanl_cyber1
method: positive_label_time
resource: auth
time:
  field: time
  format: relative_seconds
account_field: source_user
labels:
  label_id: lanl_cyber1.redteam_compromise
  resource: redteam
  time_column: time
  account_column: user
fraction:
  numerator: 7
  denominator: 10
scope_end: day_end_of_last_positive
minimum_positive_accounts: null
dominant_fraction: 0.05
```

Lý do (dẫn [datasheet lanl_cyber1](datasets/datasheets/lanl_cyber1.md)):
- Chia theo thời gian giữ ràng buộc huấn luyện trước đánh giá của TESSERACT. Sự kiện red team kết thúc vào khoảng ngày 30 trên 58; nếu khối lượng sự kiện không dồn mạnh về nửa đầu kỳ, mốc cắt 70/30 trên toàn bộ sự kiện nằm sau sự kiện red team cuối cùng và holdout không có nhãn dương nào.
- Mốc cắt chỉ dùng timestamp của `redteam`, là số liệu được phép ở EDA giai đoạn A, và được chốt trước EDA giai đoạn B.

Giới hạn: development và holdout chứa cùng một chiến dịch, cùng kỹ thuật và phần lớn cùng host nguồn, nên kết quả không ước lượng được khả năng phát hiện chiến dịch khác. Mốc cắt phụ thuộc nhãn, nên không mô phỏng được thời điểm nhãn thực sự có trong vận hành. Báo cáo số sự kiện có nhãn, số user và số host đích có nhãn ở mỗi tập.

Nếu EDA giai đoạn A (mục A3.6) cho thấy có thực thể chiếm > 5% tổng số sự kiện trong phạm vi: mọi chỉ số trên holdout báo cáo hai lần, có và không có các thực thể này.

## 4. Thực thi

| Hạng mục | Quy định |
|---|---|
| Đầu ra | Chia theo thời gian: `data/holdout/<source_id>/split.json` ghi `N`, `k`, `T` và ranh giới 6 khối. Chia theo đơn vị: `data/holdout/<source_id>/membership.parquet` ghi giá trị đơn vị, tầng, tập (`development` / `holdout`) và fold |
| Kiểm tra | Chia theo thời gian: không sự kiện nào có timestamp > `T` trong development. Chia theo đơn vị: không đơn vị nào ở cả hai tập; số đơn vị mỗi tầng khớp công thức. Cả hai: chạy lại cho cùng kết quả |
| Báo cáo | Số sự kiện, số thực thể và số thực thể dương ở development, holdout và từng fold |
| Sử dụng | EDA giai đoạn B, tính feature và huấn luyện loại bỏ phần holdout trước khi đọc dữ liệu |

Pipeline snapshot local mới lưu split trong
`data/holdout/<source_id>/snapshots/<run_id>/split.json`, tham chiếu từ manifest
cùng run cho cả hai vùng. Đường dẫn không có `snapshots/<run_id>` trong bảng là
quy ước cũ; không xuất thêm một bản split song song hoặc tự di chuyển output nguồn
khác. Consumer cố định một manifest qua `data/runs/current/<source_id>.json`.
