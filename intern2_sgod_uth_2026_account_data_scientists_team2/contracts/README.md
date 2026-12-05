# Data contracts

## 1. Phạm vi và trách nhiệm

Tài liệu này giải thích mô hình dữ liệu chuẩn và các quy tắc nằm giữa nhiều file: định danh, tuần tự hóa, run manifest và ràng buộc giữa sự kiện với nhãn. Định nghĩa từng trường, miền giá trị và quality rule nằm trong chính các file dưới đây; tài liệu này không chép lại.

| Thành phần | Trách nhiệm |
|---|---|
| `data/sources/` | Đăng ký nguồn, xuất xứ, artifact và release |
| [account_events](account_events.odcs.yaml) | Định nghĩa sự kiện đã chuẩn hóa và bảo vệ; không chứa nhãn hoặc điểm rủi ro |
| [dataset_labels](dataset_labels.odcs.yaml) | Định nghĩa annotation nguồn, đối tượng được gán nhãn và liên kết ngữ cảnh |
| [label registry](label_registry.yaml) | Định nghĩa ý nghĩa, miền giá trị và quy tắc phát hành nhãn |
| [mapping schema](mapping.schema.json) | Định nghĩa cấu trúc ánh xạ; xem [hướng dẫn mapping](../mappings/README.md) |
| [privacy policy](privacy_policy.yaml) | Định nghĩa hành động bảo vệ dữ liệu, HMAC và kiểm soát phát hành |
| [eda_marts](eda_marts.odcs.yaml) | Định nghĩa bảng phục vụ dashboard/BI: kết quả EDA dạng dài và lineage, chỉ số tổng hợp |

Phiên bản của mỗi thành phần ghi trong chính file đó.

Chỉ mở rộng contract khi có khái niệm nghiệp vụ cần thiết chưa được biểu diễn đúng.
Mỗi trường đầu ra phải có mục đích sử dụng rõ ràng.

## 2. Sự kiện chuẩn hóa

`account_events` là một bảng với các trường có kiểu xác định, không có trường `metadata` tự do. Danh sách trường, ý nghĩa và quality rule nằm trong [account_events.odcs.yaml](account_events.odcs.yaml).

Bên ghi dữ liệu ghi phiên bản contract đã dùng vào `schema_version`. Bên đọc chỉ xử lý giá trị
mà contract hiện tại liệt kê; không mặc định các phiên bản tương thích ngược.

Mỗi nội dung contract có đúng một phiên bản, vì run manifest định danh contract bằng phiên bản.
Phiên bản theo SemVer:

| Thay đổi | Phiên bản | `schema_version` hợp lệ |
|---|---|---|
| Chỉ làm rõ mô tả; kiểu, miền giá trị, ràng buộc và dữ liệu đã ghi không đổi | PATCH | Giữ các giá trị cũ cùng cấu trúc, thêm giá trị mới |
| Thêm trường tùy chọn hoặc thêm giá trị vào miền | MINOR | Chỉ giá trị mới; snapshot cũ cần chạy lại |
| Đổi tên, kiểu, nghĩa hoặc bỏ trường, giá trị | MAJOR | Chỉ giá trị mới; snapshot cũ cần chạy lại |

## 3. Annotation và liên kết

`dataset_labels` lưu mỗi annotation với đúng một đối tượng được gán nhãn; `dataset_label_links` lưu đối tượng ngữ cảnh, không nhận nhãn. Định nghĩa trường nằm trong [dataset_labels.odcs.yaml](dataset_labels.odcs.yaml); ý nghĩa và miền giá trị của từng nhãn nằm trong [label registry](label_registry.yaml).

Ý nghĩa của `target_key` theo `target_type`:

| `target_type` | Ý nghĩa của `target_key` |
|---|---|
| `event` | `event_id` trong `target_source` |
| `account` | `account_key` đã bảo vệ trong namespace được duyệt |
| `session` | `session_key` có bằng chứng từ nguồn |
| `scenario` | Khóa đã bảo vệ của một instance kịch bản (mục 4.3); khác với mã loại kịch bản |

Ràng buộc giữa nhiều file khi phát hành snapshot:

- Đối tượng được gán nhãn và ngữ cảnh phải phân giải được trong snapshot đích hoặc tập thực thể tham chiếu đã khai báo.
- `label_id`, `label_value`, `verification_status`, `target_type`, `source_category` và ngữ cảnh phải khớp registry.
- Tài khoản thực hiện sự kiện và tài khoản được nêu trong kịch bản là hai quan hệ riêng.
- Liên kết xuyên nguồn phải có bằng chứng định danh hoặc tham chiếu phù hợp.
- Quy tắc nhãn riêng của từng nguồn không được đưa vào SQL kiểm tra dùng chung.

## 4. Định danh và bảo vệ dữ liệu

### 4.1. Tuần tự hóa

Mọi giá trị đưa vào hash hoặc HMAC trong contract và privacy policy dùng cùng một cách tuần tự hóa,
gọi là `compact_json_array_utf8`: một JSON array được mã hóa UTF-8 với
`ensure_ascii=False` và `separators=(',', ':')`. Không nối chuỗi bằng delimiter,
vì giá trị nguồn có thể chứa delimiter. Đổi cách tuần tự hóa làm thay đổi mọi khóa đã sinh.

### 4.2. Định danh sự kiện

Mapping khai báo phạm vi duy nhất và một trong hai phương pháp:

| Phương pháp | Thành phần khóa | Giới hạn |
|---|---|---|
| `source_key` | Khóa nguồn và phạm vi bổ sung có bằng chứng duy nhất | Không dùng trường chứa định danh cá nhân hoặc bí mật làm khóa nguồn |
| `file_record` | SHA-256 của artifact đúng như đăng ký trong manifest nguồn (file nén thì tính trên byte nén) và thứ tự bản ghi CSV logic sau khi giải nén, bắt đầu từ 1 | Chỉ ổn định với artifact cố định; không khử trùng cùng sự kiện giữa các bản xuất khác nhau |

Identity gồm `source_id`, `source_release` hoặc `null`, `resource`, `identity_namespace`
và thành phần khóa theo phương pháp đã chọn.
Với `source_key`, dùng `scope_values` và `key_values`.
Với `file_record`, dùng fingerprint và thứ tự bản ghi; không dùng số dòng văn bản hoặc số dòng trong chunk.
Các thành phần được tuần tự hóa bằng `compact_json_array_utf8` trước khi hash. `event_id` là 128 bit đầu
(32 ký tự hex) của SHA-256 trên chuỗi đó: với 10⁹ sự kiện, xác suất trùng vào khoảng 10⁻²¹,
trong khi lưu nửa số byte của SHA-256 đầy đủ.

`event_id` không phụ thuộc kích thước chunk, thời điểm chạy hoặc nhãn.
Cùng ID nhưng khác nội dung phải được xử lý như xung đột.
Không sao chép khóa nguồn thô ra output.
Nguồn cần định danh sự kiện từ dữ liệu cá nhân phải có phương pháp HMAC được duyệt trước khi xử lý.

`raw_ref` có dạng `<resource>:<thứ tự bản ghi>`, thứ tự bắt đầu từ 1 theo bản ghi CSV logic.
Cùng với fingerprint artifact trong run manifest, nó xác định đúng một bản ghi nguồn; tự nó không
chứa giá trị nguồn. `evidence_ref` của annotation dùng cùng quy ước khi bằng chứng là bản ghi nguồn.
Không dùng đường dẫn chứa định danh cá nhân làm tham chiếu công khai.

Với inventory nhiều artifact (mapping v0.4.0), `raw_ref` dùng ordinal toàn inventory.
Run manifest lưu fingerprint, số bản ghi và khoảng `first_record_ordinal`–
`last_record_ordinal` của từng artifact để xác định vị trí nguồn. `file_record` vẫn
hash fingerprint và ordinal trong từng artifact, không hash ordinal toàn inventory.
Quy ước `<resource>:<ordinal>` của event contract được giữ nguyên. Bản ghi JSONL
dùng ordinal logic như CSV; không dùng số dòng của một chunk làm định danh.

### 4.3. Định danh được bảo vệ

Loại định danh của mỗi trường lấy từ `identifierType` của trường đó trong contract.
Đầu vào HMAC, khóa và quy tắc namespace được định nghĩa trong
[privacy policy](privacy_policy.yaml) (`pseudonymization`) và giải thích trong
[privacy spec](privacy_spec.md) mục 4.1.

Với scenario instance, `normalized_value` là JSON array
`[source_id, source_release, key_values]`. `key_values` giữ token chuỗi nguồn,
theo thứ tự `source_record.key_fields` trong registry. Các trường khóa phải phân biệt được
từng instance trong phạm vi release; không dùng mã loại kịch bản thay cho identity của instance.
Giá trị này được bảo vệ bằng HMAC với loại `scenario`.
Kiểm thử phải xác nhận thay đổi thành phần khóa hoặc release tạo identity khác.

### 4.4. Định danh annotation

`label_record_id` là 128 bit đầu (32 ký tự hex) của SHA-256 trên `compact_json_array_utf8` gồm `source`, `source_release` hoặc `null`,
`label_id`, `evidence_ref`, `target_type`, `target_source` và `target_key`.
Không đưa `label_value` hoặc kết quả detector vào identity.
Thay đổi bằng chứng phải tạo artifact hoặc reference mới; không ghi đè assertion cũ giữa các snapshot.

### 4.5. Run manifest

Mỗi lần chạy pipeline ghi một manifest tại `runs/<run_id>/manifest.json` dưới gốc output (mục 6).
Đây là danh sách đầy đủ duy nhất của nội dung manifest; tài liệu khác tham chiếu mục này.
Nhóm trường theo mô hình Job, Run, Dataset của [OpenLineage](https://openlineage.io/docs/spec/facets/).

| Nhóm | Nội dung |
|---|---|
| Job: cái được chạy | Git commit của code; ID và phiên bản mapping, `mapping_spec_version`; phiên bản contract event và contract nhãn; `label_registry_version`; `policy_version` |
| Run: lần chạy | `run_id`; thời điểm chạy; `key_version` (mã phiên bản khóa, không phải khóa); `identity_namespace` và quy tắc chuẩn hóa đã dùng; tham chiếu split |
| Input | Fingerprint của từng artifact đầu vào đã đăng ký trong manifest nguồn; phiên bản schema nguồn nếu có |
| Output | Fingerprint đầu ra; các số đếm khai báo ở `reporting` trong privacy policy; kết quả từng kiểm tra |

Những gì manifest không được chứa nằm trong quy tắc của vùng `runs/` tại privacy spec mục 3.
Cấu trúc file thực thi của batch pipeline local nằm ở mục 6.

## 5. Kiểm chứng và giới hạn triển khai

Lệnh chạy kiểm thử nằm trong [README của team2](../README.md).
Bộ kiểm tra hiện có xác minh ODCS, cấu trúc mapping và tính nhất quán với registry và policy.
Quality SQL được kiểm tra trên DuckDB theo `qualitySqlDialect` khai báo trong contract; không tự chuyển query sang engine khác.
Annotation và liên kết được kiểm tra bằng dữ liệu tổng hợp.

Các kiểm tra đặc tả không chứng minh adapter, HMAC, parsing CSV, chuyển đổi thời gian từ dữ liệu nguồn,
kiểm tra canary, ACL, holdout hoặc cơ chế phát hành batch đã được triển khai.
Các thành phần này cần kiểm thử thực thi trước khi xử lý dữ liệu thật.

Batch local trong `src/absg_data/` có test thực thi cho reader CSV/gzip (kể cả giữ thứ tự
bản ghi), HMAC, transform, canary, DLQ, split, nhãn ngoài log, chia batch, resume và điểm
publish. Mapping thực có cho RBA (`login_log`, nhãn trong cột) và LANL (`auth`, nhãn từ
resource `redteam`); fixture nguồn có tên/cột/token khác kiểm tra khả năng dùng chung lõi.

Mỗi lần ingest xử lý đúng một resource do mapping nêu tên trong manifest nguồn; resource nhãn
khai báo ở registry được ghép trong cùng tác vụ. Transform và quy tắc thời gian được hỗ trợ
liệt kê ở [hướng dẫn mapping](../mappings/README.md); mapping dùng cái chưa hỗ trợ bị từ chối
trước khi đọc dữ liệu. Điều này không chứng minh adapter của mọi nguồn, timestamp
reconstructed, ACL hệ điều hành hoặc dashboard đã hoàn tất. Kết quả của lần chạy
thực được dẫn từ manifest và audit, không suy ra chỉ từ kiểm tra đặc tả.

Contract dùng ODCS v3.2.0. Schema chính thức và license được lưu trong `tests/vendor/` để kiểm tra ngoại tuyến.

## 6. Giao thức snapshot thực thi local

Manifest có `schema_version`, `job`, `run_id`, `source_id`, trạng thái thực thi, thời gian, phiên bản/khóa, mapping/code/input references, quy tắc split, counts, checks và artifacts (path, SHA-256, size, role, partition, records). Nội dung mở rộng này hiện thực hóa nhóm trường mục 4.5; không chứa payload hoặc khóa. `raw_ref` theo mục 4.2; manifest lưu fingerprint artifact để intake phân giải lại, không xuất khóa nguồn thô. Đường dẫn artifact trong manifest tính từ gốc output (`ABSG_OUTPUT_ROOT`, mặc định `data/`), đường dẫn input tính từ gốc input (`ABSG_INPUT_ROOT`).

Quy ước gốc input/output dùng cho manifest và con trỏ mới `schema_version: 2.0.0`.
Tệp lịch sử `1.0.0` được đọc với đường dẫn tính từ gốc dự án; consumer chọn quy ước
theo phiên bản, không sửa manifest cũ hoặc thử nhiều đường dẫn. Đường dẫn đặc tả
trong repo vẫn tính từ gốc dự án. Phiên bản JSON EDA và check record độc lập với
phiên bản tài liệu lưu trữ này.

Mỗi vùng có snapshot bất biến, annotation nằm riêng trong annotations/. `data/runs/current/<source_id>.json` là một điểm commit duy nhất cho development và holdout, gồm source_id, run_id, manifest path/hash. Consumer xác minh một lần và pin run. Dẫn xuất curated/feature dùng manifest riêng với input parent manifest/hash; manifest hoàn tất là cổng chấp nhận dẫn xuất, không cập nhật current B7. Mọi output phải qua contract/privacy/split trước publish.

Cổng của ingest, kiểm tra trước khi ghi output và ghi lại trong `gates`, `split_rule`, `counts` của manifest:

| Cổng | Quy tắc |
|---|---|
| Quy tắc chia tập | Khi publish, `research/holdout_rules.md` phải được git track và trùng HEAD (mốc chốt của workflow B5). Bỏ qua cổng này chỉ bằng tùy chọn tường minh, và manifest ghi trạng thái commit thực tế |
| Tỷ lệ bản ghi bị từ chối | Không vượt `max_rejected_fraction`, mặc định 1%. DLQ dành cho bản ghi lỗi hiếm; tỷ lệ cao hơn là dấu hiệu mapping sai |
| Nhãn của bản ghi bị từ chối | Annotation không được trỏ tới sự kiện bị từ chối, nên số nhãn mất được đếm theo `label_id` và giá trị. Mất một giá trị mà registry coi là bằng chứng (có trạng thái xác minh khác `unverified`) thì không publish |
| Dung lượng | Ước lượng từ một mẫu ghi bằng đúng thiết lập Parquet của output, nhân hệ số dự phòng; không đủ chỗ thì dừng trước khi ghi |
| Snapshot mẫu | Run có `mode: sample` không được publish và không được consumer đọc, trừ khi consumer cho phép tường minh |

## 7. Chuẩn hóa sự kiện hệ thống

`--purpose events` dùng `SourceSpec` gồm mapping, source manifest, event contract và
privacy policy. Tác vụ không cần label registry, contract nhãn hay quy tắc holdout;
các cổng chất lượng và privacy vẫn được áp dụng. `--purpose research` giữ giao thức
mục 6 và dùng thêm `ResearchSpec`. Không tự chuyển snapshot giữa hai phạm vi.

Reader bổ sung JSONL phẳng và inventory hữu hạn. Thời gian native được thực thi theo
[mappings/README.md](../mappings/README.md) mục 4. Mapping RBA/LANL hiện có vẫn giữ
thời gian `unknown`; không tự gán timezone cho dữ liệu lịch sử.

Manifest mới ghi thêm mục đích, resource, runtime, coverage thời gian và bản sao các
đặc tả đã dùng. `identity_key_check` là HMAC trên thông điệp kiểm tra có domain riêng,
cùng quy tắc với resume; đây không phải khóa hoặc hash của khóa thô. Trường này phát
hiện resource dùng khác khóa dù vô tình giữ cùng `key_version`.

Resume yêu cầu runtime và lockfile tương thích bên cạnh các điều kiện mục 6.
Code archive bao gồm cả module trong thư mục con, giữ đường dẫn package. Run cũ
không bị sửa; đọc lịch sử theo manifest v1/v2 vẫn được hỗ trợ. Checkpoint cũ không
được trộn với batch tạo bằng code mới.

Fingerprint input, cache và nhãn được kiểm tra lại trước phát hành. Nếu input thay
đổi trong lúc xử lý, run thất bại và checkpoint đó không được resume, kể cả sau khi
khôi phục file nguồn. Cần tạo run mới để tránh dùng lại batch chưa đủ bằng chứng
về tính toàn vẹn.

Writer lock do hệ điều hành giữ suốt run; lỗi hoặc dừng process giải phóng quyền
sở hữu. File lock còn lại là metadata phối hợp, không phải bằng chứng job đang chạy.
JSON được ghi hoàn chỉnh vào file tạm riêng rồi thay thế. Các bảo đảm này áp dụng
cho filesystem local, không suy rộng thành giao dịch trên object storage.
