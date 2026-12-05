# Source mappings

Mapping và schema được nạp trong preflight; cấu hình không được hỗ trợ bị từ chối trước khi đọc dữ liệu.

## 1. Phạm vi

Source mapping khai báo cách chuyển một luồng dữ liệu nguồn thành sự kiện chuẩn hóa.
Mapping xác định trường đầu vào, phép chuyển đổi, định danh, thời gian và xử lý dữ liệu nhạy cảm.
Quy tắc chung nằm trong [mapping schema](../contracts/mapping.schema.json).
Mô hình dữ liệu và định danh nằm trong [contracts/README.md](../contracts/README.md).

Mapping là cấu hình khai báo, không chứa mã thực thi tùy ý.
Các transform ở mục 3 là giao diện đặc tả; adapter triển khai và kiểm thử từng transform.

## 2. Cấu trúc khai báo

| Thành phần | Yêu cầu |
|---|---|
| `mapping_spec_version` | Phiên bản cấu trúc mapping: `0.3.0` cho cấu hình cũ; `0.4.0` bổ sung JSONL và inventory |
| `mapping_id`, `mapping_version` | ID và phiên bản của bộ quy tắc nguồn; độc lập với phiên bản đặc tả |
| `source` | `source_id`, `identity_namespace`, `resource`, `reader`, `columns`, `null_values`; thêm `release` khi nguồn có release |
| `target` | Đường dẫn contract trong `contracts/`, object và phiên bản tương ứng |
| `privacy_policy_version` | Phiên bản policy được áp dụng |
| `identity` | `source_key` hoặc `file_record`, cùng `key_fields` và `scope_fields` |
| `time` | Khai báo `event_time`; thêm `observed_at` và `available_at` khi có bằng chứng |
| `constants` | Giá trị có căn cứ, đúng trường, kiểu và enum; không ghi đè output của rule |
| `rules` | Bao phủ mỗi cột nguồn đúng một lần, kể cả cột bị loại bỏ |
| `labels` | `null` nếu không có cột nhãn; khai báo `target` và `inline_fields` nếu có |
| `limitations` | Giới hạn và thông tin bị mất sau ánh xạ; dùng `[]` khi chưa ghi nhận |

Mapping theo nguồn nằm tại `mappings/<source_id>/<resource>.yaml`.
`source.resource` là tên luồng ổn định trong nguồn, không phải đường dẫn file.
Run manifest liên kết luồng với artifact và fingerprint đã đăng ký.
Adapter chịu trách nhiệm đọc các artifact này.

Reader hỗ trợ CSV và JSONL, không nén hoặc nén gzip.
CSV khai báo encoding, delimiter, quotechar, `header` và `compression`.
JSONL dùng mapping v0.4.0, chỉ khai báo `format: jsonl`, `encoding: utf-8` và
`compression`. Mỗi dòng là một object phẳng. Trường được cung cấp phải thuộc
`columns`; trường không xuất hiện trở thành NULL, xử lý theo `on_missing`.
JSON null giữ NULL; số giữ độ chính xác thập phân; boolean thành `true`/`false`
để mapping tra đúng token đã khai báo. JSON trùng khóa, giá trị lồng nhau,
NaN/Infinity và trường chưa phân loại là lỗi reader; không tự suy đoán schema.
File có header: `columns` phải khớp đúng header. File không có header: `columns` là tên trường
theo thứ tự tài liệu nguồn công bố, và mọi bản ghi phải có đúng số trường đó.
Tên cột phải duy nhất; cột thừa hoặc thiếu phải bị phát hiện trước khi xử lý.
`null_values` được xác định theo nguồn. Không mặc định coi `NA`, `0` hoặc `False` là giá trị thiếu.

`source.schema_version` chỉ có giá trị khi nguồn công bố phiên bản schema riêng.
Nếu không có, `columns`, `mapping_version` và fingerprint xác định cấu trúc đầu vào đã duyệt.
Định dạng nguồn mới cần được bổ sung vào schema và kiểm thử trước khi sử dụng.


### Inventory nhiều artifact

Một resource có thể trỏ tới một file như trước, hoặc khai báo `artifacts` gồm
`path`, `sha256`, `size_bytes` cho từng file đã đóng. Inventory yêu cầu mapping v0.4.0;
không khai báo đồng thời đường dẫn file đơn. Mọi artifact dùng chung reader và schema.
Không tự glob thư mục hoặc thêm file vào một run đang chạy.

Fingerprint từng file được kiểm tra trước khi ghi output. File hoặc fingerprint
lặp trong inventory bị từ chối. Với `file_record`, ID dựa trên fingerprint và
ordinal trong chính artifact đó; đổi batch hoặc thứ tự inventory không đổi ID.
`raw_ref` vẫn dùng ordinal toàn inventory, phân giải qua các khoảng ordinal trong
run manifest. Đây là locator của một run, không phải định danh sự kiện.

`--purpose events` chuẩn hóa sự kiện độc lập; token nhãn không dùng để loại bỏ sự
kiện hợp lệ. `--purpose research` áp dụng thêm kiểm tra nhãn, chia tập và các cổng
nghiên cứu. Cả hai nhánh đều áp dụng privacy, canary, contract và đối soát số lượng.

Adapter từ chối output ngoài contract, output trùng giữa rule/constants, ghi đè
trường do pipeline sinh và định danh được bảo vệ không qua HMAC. Các tên nội bộ
`rn`, `_artifact_sha`, `_artifact_rn` không được dùng làm tên cột reader.

## 3. Quy tắc và phép chuyển đổi

Mỗi rule khai báo `inputs`, `category`, `action` và `outputs`.
`action` là `keep`, `derive`, `pseudonymize` hoặc `drop`, theo privacy policy.
Rule `drop` phải có lý do và không sinh trường event.
Trường bị loại khỏi event vẫn có thể được dùng cho định danh hoặc annotation nếu được khai báo hợp lệ.

| Transform | Options | Quy tắc |
|---|---|---|
| `copy` | Không có | Giữ chuỗi đã phân loại; không tự trim hoặc đổi chữ hoa/thường |
| `nonnegative_integer` | Không có | Đọc số nguyên không âm; không làm tròn hoặc chuyển qua float |
| `nonnegative_number` | Không có | Đọc số hữu hạn không âm; từ chối NaN và Infinity |
| `enum_lookup` | `cases` | Tra bảng khai báo; giá trị ngoài bảng là lỗi bản ghi |
| `identifier_hmac` | `normalization`: `preserve_exact` hoặc `ip_address` | Bảo vệ định danh theo ngữ nghĩa nguồn |
| `hostname_hmac` | Không có | Lấy hostname IDNA dạng chữ thường từ URL rồi HMAC; không gọi DNS hoặc HTTP |
| `email_address_hmac` | Không có | Giữ local part, chuẩn hóa domain rồi HMAC |
| `email_recipients_hmac` | `delimiter` | Tách, chuẩn hóa domain, khử trùng, HMAC, sắp xếp và đếm người nhận |
| `file_extension` | `allowed_extensions` | Phân loại theo allowlist; giá trị còn lại thành `other`; loại tên và đường dẫn file |

Loại định danh HMAC lấy từ `identifierType` của trường đích trong contract.
Mapping không khai báo lại `identifier_type`.
Quy tắc namespace và khóa theo [privacy spec](../contracts/privacy_spec.md) mục 4.1.
Hostname và email có chuẩn hóa cố định; chỉ `identifier_hmac` cần chọn `normalization`.

Transform đơn giá trị nhận một input và sinh một output.
`enum_lookup` có thể sinh nhiều output từ một input.
`email_recipients_hmac` có thể gộp nhiều cột và luôn sinh `recipient_keys` cùng `recipient_count`.
Options chỉ được dùng với transform tương ứng.
Transform mới phải có định nghĩa và kiểm thử riêng.
Adapter hiện triển khai `copy`, `nonnegative_integer`, `nonnegative_number`, `enum_lookup` và
`identifier_hmac`; mapping dùng transform khác bị từ chối (`unsupported_transform`) trước khi đọc dữ liệu.

`on_missing` chỉ áp dụng khi đầu vào thực sự thiếu:

| Giá trị | Hành vi |
|---|---|
| `null` | Sinh `null` cho trường tùy chọn |
| `unknown` | Sinh `outcome=unknown` |
| `empty_set` | Sinh tập người nhận rỗng khi ngữ nghĩa nguồn xác nhận tập rỗng |
| `reject_record` | Từ chối bản ghi không đủ thông tin để tạo sự kiện hợp lệ |

Sai kiểu hoặc giá trị ngoài enum không được chuyển ngầm thành missing.
Thiếu trường tùy chọn không được làm mất sự kiện hợp lệ.
Không gán định danh được bảo vệ bằng constants.

## 4. Thời gian và trường tự sinh

Mỗi quy tắc thời gian có `input` và `status`.
Thời gian chưa xác định có thể khai báo `input: null` và `status: unknown`.
Khi biết thời gian tuyệt đối, phải khai báo `formats`, `timezone` và `evidence`.

Đặc tả hiện hỗ trợ timestamp dạng văn bản; ISO 8601 dùng token `iso8601`.
Timezone là `UTC`, tên IANA có bằng chứng hoặc `source_offset` nếu input chứa offset.
Trạng thái `reconstructed` phải có `method` xác định phương pháp, phiên bản và bằng chứng.
Không dùng trường secret hoặc label làm nguồn thời gian.
Adapter thực thi `unknown` và `native`. Với `native`, timestamp phải có format và
bằng chứng múi giờ; thời điểm được chuẩn hóa sang UTC. Giờ cục bộ mơ hồ do DST,
giờ không tồn tại, format không hợp lệ hoặc offset không khớp bị từ chối bằng
`invalid_timestamp`. Timestamp thiếu giữ NULL và trạng thái `unknown`.
`reconstructed` còn ở mức đặc tả và bị từ chối tới khi phương pháp tái dựng được
triển khai, kiểm thử; ghi tên phương pháp trong YAML chưa đủ để cho phép chạy.

`copy` có thể giữ giá trị nguồn trong `source_event_time`; quy tắc thời gian sinh mốc UTC riêng.
Nếu timezone chưa rõ, giữ giá trị nguồn khi có và đặt `event_time=null`, trạng thái `unknown`.
Không có bằng chứng về `observed_at` hoặc `available_at` thì giữ `null` với trạng thái `unknown`.
Không thay các mốc này bằng thời điểm nhập dữ liệu.
Input rỗng trên từng bản ghi phải được xử lý theo ngữ nghĩa missing;
không gán trạng thái `native` cho timestamp `null`.

Adapter sinh `source`, `schema_version`, `mapping_version`, `data_origin`, `event_id`
và `raw_ref` từ manifest và quy tắc định danh.
`source_release` chỉ được điền khi nguồn có release.
Các trường thời gian, trạng thái và phương pháp được sinh từ quy tắc thời gian.
Thiếu `account_key` phải có `account_key_missing_reason`; có khóa thì lý do phải là `null`.
Constants không được ghi đè các trường do metadata, định danh hoặc thời gian quản lý.

## 5. Nhãn và dữ liệu nhạy cảm

Nhãn trong log được khai báo qua `inline_fields`, gồm `input`, `label_id` và `values`.
`input` phải khớp `source_field` của nhãn trong registry.
Mỗi `label_id` chỉ khai báo một lần; `values` ánh xạ token nguồn sang token registry.
Trường nhãn phải có `category: label` và `action: drop` trong event rules.
Token thuộc `null_values` không được ánh xạ sang giá trị nhãn.

Inline labels hiện chỉ gán cho event.
Annotation ở mức account, session hoặc scenario được xử lý qua label importer riêng.
Artifact nhãn ngoài log đăng ký trong manifest nguồn, định nghĩa nhãn trong label registry; event mapping dùng `labels: null`
nếu không có cột nhãn. Không nhúng phép ghép dữ liệu hoặc luồng nhập nhãn ngoài vào event mapping.

Nhãn ngoài log gắn cho event được khai báo ở `derivation` của nhãn trong registry: `label_resource`,
`event_resource` (khớp `source.resource` của mapping), `reader`, `columns`, `match` (cột nhãn → cột
event) và `value`. Tác vụ intake ghép trên giá trị nguồn trước khi bảo vệ định danh. Chỉ dòng nhãn khớp
đúng một event mới thành annotation; số dòng không khớp, khớp nhiều event và event đích nằm ngoài
phạm vi đánh giá được ghi ở `label_imports` của run manifest, không đoán.

Label writer phải kiểm tra `source_release` với manifest và miền giá trị trong registry.
`verification_status` phải phù hợp với giá trị nhãn và bằng chứng.
Không tự nâng annotation nguồn thành `independently_verified`.
Ngữ cảnh phải đúng loại và số lượng trong `required_contexts`; liên kết không truyền nhãn.

Không ghi input thô vào log, DLQ hoặc output nghiên cứu.
Sự kiện chỉ được phát hành sau kiểm tra privacy và contract.
Labels và links được lưu riêng; các tham chiếu phải phân giải được trong snapshot đích
hoặc tập thực thể tham chiếu đã khai báo.

## 6. Yêu cầu kiểm chứng

Mỗi mapping cần có:

- Bằng chứng về cấu trúc nguồn, tính duy nhất của khóa, hành vi và thời gian.
- Quy tắc bao phủ đầy đủ cột, tuân thủ policy và chỉ sinh trường hợp lệ trong contract.
- Giải thích việc giữ hoặc loại ngữ cảnh, đơn vị đo và thông tin bị mất.
- Fixture tổng hợp cùng kết quả mong đợi được xác định độc lập với adapter.
- Trường hợp thiếu dữ liệu, giá trị ngoài miền, xung đột định danh và nguy cơ lộ dữ liệu liên quan.
- Kiểm thử offset sang UTC, timezone chưa biết và thời điểm khả dụng của dữ liệu lịch sử.

Ngữ nghĩa riêng của nguồn phải được đối chiếu với tài liệu nguồn và datasheet.
Contract chung không thay thế việc xác minh các đặc điểm này.
Fixture mô tả kết quả mong đợi; kiểm thử chuyển đổi chỉ có ý nghĩa khi adapter đã được triển khai.

## 7. Kiểm tra đặc tả

Chạy từ thư mục gốc repository. Thay đường dẫn mẫu bằng mapping cần kiểm tra;
có thể truyền nhiều đường dẫn, tính từ thư mục dự án team2:

```powershell
uv run --directory intern2_sgod_uth_2026_account_data_scientists_team2 --locked --only-group dev python -m tests.spec_support "mappings/<source_id>/<resource>.yaml"
```

Bộ kiểm tra chỉ chấp nhận `mapping_spec_version` mà schema khai báo; phiên bản khác bị từ chối.
Kiểm tra này xác minh khai báo; không đọc hoặc chuyển đổi dữ liệu nguồn.

Chạy toàn bộ kiểm thử theo [README của team2](../README.md). Pytest kiểm tra các file `mappings/*/*.yaml` như một tập.
Mapping ID phải duy nhất. Cùng namespace và loại định danh phải dùng quy tắc chuẩn hóa nhất quán.
Khi chưa có mapping nguồn, kiểm tra tập mapping báo `skipped`; các kiểm tra đặc tả khác vẫn chạy.
Kết quả này không thay thế kiểm thử adapter hoặc privacy.
