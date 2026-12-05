# Data Privacy Specification

## 1. Mục đích và phạm vi

Tài liệu này quy định cách bảo vệ dữ liệu khi tiếp nhận, xử lý, lưu trữ và sử dụng log hoạt động tài khoản. Mục tiêu là **giữ lại tín hiệu hành vi cần cho nghiên cứu, nhưng không đưa bí mật xác thực hoặc định danh gốc không cần thiết vào vùng nghiên cứu**.

Giá trị thực thi (hành động, loại trường, HMAC, khóa, mã kiểm tra) nằm trong [`privacy_policy.yaml`](privacy_policy.yaml); tài liệu này dẫn tên khóa thay vì chép giá trị. Phiên bản áp dụng là `policy_version` trong file đó.

## 2. Nguyên tắc bắt buộc

1. **Data minimization:** Chỉ xuất trường có mục đích nghiên cứu xác định. Trường chưa được phân loại không tự động được sao chép.
2. **Protect before research write:** Mật khẩu, token, cookie phiên, mã MFA và bí mật khác phải bị loại bỏ **trước lần ghi đầu tiên vào vùng nghiên cứu**, kể cả staging, standardized, annotations, DLQ, log và manifest.
3. **Stable pseudonymization:** Định danh cần để nối lịch sử được giả danh hóa ổn định trong namespace đã duyệt. Không liên kết danh tính giữa các dataset độc lập.
4. **Least privilege:** Dữ liệu nguồn, nhãn và holdout được tách quyền truy cập. Dữ liệu đã giả danh hóa vẫn phải được bảo vệ.
5. **Fail closed:** Nếu không áp dụng hoặc không xác minh được một kiểm soát bắt buộc, không phát hành bản ghi vào vùng nghiên cứu. Chỉ ghi mã lỗi và số lượng, không ghi giá trị nhạy cảm.
6. **Traceability:** Mỗi lần xử lý ghi một run manifest ([contracts/README.md mục 4.5](README.md#45-run-manifest)) để tái lập được kết quả.

## 3. Ranh giới dữ liệu và lưu trữ

Cấu trúc thư mục theo `data/README.md`; các vùng nằm dưới gốc input hoặc gốc output đã cấu hình, mặc định `data/`.

| Vùng dữ liệu | Dữ liệu được phép tồn tại | Quy tắc |
|---|---|---|
| `landing/<source_id>/` | File nguồn chưa xử lý; **có thể chứa dữ liệu nhạy cảm** | Chỉ tác vụ intake được đọc. Kiểm kê cấu trúc (EDA giai đoạn A) là tác vụ intake: chỉ xuất số đếm, kiểu dữ liệu, tỷ lệ, thống kê phân phối tổng hợp (min, phân vị, max, độ dài chuỗi), token của trường phân loại và số đếm nhãn dương phục vụ kiểm tra quy tắc chia tập; không xuất giá trị định danh, không so sánh nhóm có nhãn với nhóm không nhãn, không thống kê hành vi theo thực thể. EDA hành vi chỉ chạy trên tập development đã chuẩn hóa. Không dùng trực tiếp cho dashboard hoặc feature. |
| `cache/<source_id>/` | Bản chuyển định dạng (ví dụ Parquet) của `landing/` để đọc nhanh; cùng mức nhạy cảm | Xử lý như `landing/`. |
| `sandbox_runs/<run_id>/` | Log do ứng dụng sandbox tạo ra, chưa qua privacy gate | Xử lý như `landing/`. |
| `development/<source_id>/snapshots/<run_id>/standardized/`, `development/<source_id>/curated/<run_id>/`, `development/<source_id>/features/<run_id>/` | Trường đã được phê duyệt theo contract và mapping | Không chứa payload thô, định danh gốc hoặc trường nhãn. |
| `development/<source_id>/snapshots/<run_id>/annotations/`, `holdout/<source_id>/snapshots/<run_id>/annotations/` | Annotation chuẩn hóa của sự kiện đã nhận | Quyền như `labels/`; không là đầu vào feature. |
| `development/<source_id>/snapshots/<run_id>/dlq/` | Bản ghi lỗi **đã làm sạch** hoặc mã tham chiếu an toàn | Không dùng DLQ để lưu payload thô khi lọc thất bại. |
| `labels/<source_id>/` | Ground truth và bằng chứng gắn nhãn | Quyền riêng; job tạo feature không đọc. Ngoại lệ: `labels/cert/` chứa answer key dùng chung cho mọi bản CERT. |
| `holdout/` | Dữ liệu đánh giá độc lập | Quyền riêng; không dùng cho EDA, tuning hay dashboard development. |
| `runs/<run_id>/` | Manifest, số đếm, phiên bản, kết quả kiểm thử | Không chứa secret, định danh gốc hoặc bản ghi holdout. |

Nằm trên máy nội bộ không có nghĩa `landing/` đã an toàn. Nếu nguồn có dấu hiệu chứa credentials, **cách ly tại intake và dừng xuất dữ liệu**.

## 4. Quy tắc xử lý theo loại trường

Áp dụng **allowlist**: contract `account_events.odcs.yaml` xác định trường event đầu ra hợp lệ; `dataset_labels.odcs.yaml` xác định bản ghi trong vùng labels; source mapping có phiên bản của từng nguồn quyết định mỗi trường nguồn là `keep`, `derive`, `pseudonymize` hay `drop`. Trường mới chưa đánh giá mặc định không được xuất.

| Loại dữ liệu | Ví dụ | Xử lý |
|---|---|---|
| Bí mật xác thực | Password, API key, access/refresh token, session cookie, mã OTP/MFA, private key, authorization header | **Drop.** Không lưu giá trị gốc ở vùng nghiên cứu, DLQ, log lỗi, manifest hoặc báo cáo. |
| Định danh tài khoản | User ID, username, email dùng làm khóa | `pseudonymize` thành `account_key` nếu cần nối lịch sử; bỏ giá trị gốc. |
| Định danh phiên, yêu cầu, tài nguyên, thiết bị | Session ID, request ID, ID báo cáo hoặc dataset, device ID | Giữ dưới dạng khóa được bảo vệ nếu nguồn có và cần cho phân tích. Không tạo giá trị giả. Không giữ token dùng để xác thực. |
| Địa chỉ mạng | IP | `pseudonymize` thành `network_key` nếu cần; không xuất IP gốc. |
| Máy khách và vị trí | User-Agent, browser, OS, device type, country, region | Ưu tiên thuộc tính đã phân loại. Không mặc định lưu User-Agent đầy đủ hoặc vị trí chính xác. |
| Nội dung không cấu trúc | URL query, request/response body, nội dung email hoặc file, free text | Mặc định **drop**. Chỉ giữ trường dẫn xuất đã chứng minh không chứa payload hoặc ID nhạy cảm. |
| Tên người | Họ tên nhân viên, tên hiển thị | **Drop.** Định danh tài khoản đã đủ để nối lịch sử. |
| Thuộc tính cá nhân nhạy cảm | Điểm tâm lý, đánh giá tính cách | **Drop.** Không dùng làm feature. |
| Thời gian và ngữ cảnh hành vi | Timestamp, outcome, action | Giữ khi cần cho giả thuyết. Không tự gán múi giờ hoặc `available_at`. |
| Nhãn và bằng chứng | `Is Account Takeover`, `Is Attack IP`, answer key CERT, ground truth sandbox | `drop` khỏi event output; giá trị vẫn được ghi vào `labels/<source_id>/` qua luồng nhãn riêng. Không đưa vào `account_events` hoặc feature. |
| Provenance của nguồn | Khóa bản ghi, số dòng, tên file nguồn | `drop` khỏi output; chỉ dùng để sinh `event_id` và `raw_ref`, vì tên file hoặc khóa nguồn có thể chứa định danh. |
| Provenance của output | `source`, `event_id`, `raw_ref`, `mapping_version` | Adapter sinh và giữ; không chứa giá trị nhạy cảm. Chỉ người hoặc tác vụ có quyền mới phân giải `raw_ref` về dữ liệu nguồn. |

### 4.1. Pseudonymization

- Dùng **HMAC-SHA-256 với khóa bí mật**. Không dùng SHA-256 không khóa cho User ID hoặc giá trị dễ đoán.
- Đầu vào HMAC gồm **`identity_namespace`, loại định danh và giá trị đã chuẩn hóa** (domain separation), để cùng một giá trị ở hai namespace hoặc hai loại định danh không tạo ra cùng một khóa. Mặc định namespace là nguồn độc lập; chỉ dùng chung namespace giữa nhiều nguồn khi có bằng chứng cùng authority/tenant và quy tắc nối đã duyệt. Một thực thể dùng cùng loại định danh dù ở vai trò actor hay target; email không tự đồng nhất với user ID. Namespace, chuẩn hóa và phiên bản khóa phải nhất quán giữa event, nhãn và các loại log liên quan của cùng nguồn.
- Quy tắc chuẩn hóa (khoảng trắng, chữ hoa/thường, định dạng) được khai báo và kiểm thử theo nguồn. Không tự đổi chữ hoa/thường khi chưa xác minh ngữ nghĩa ID.
- Đầu vào được tuần tự hóa theo `pseudonymization.input` và `input_encoding` trong policy; định nghĩa cách tuần tự hóa ở [contracts/README.md mục 4.1](README.md#41-tuần-tự-hóa).
- Khóa là giá trị ngẫu nhiên, pipeline đọc từ biến môi trường lúc chạy. Định dạng, độ dài tối thiểu và tên biến nằm ở `pseudonymization.key` trong policy.
- Khóa không nằm trong Git, YAML, notebook, log hoặc run manifest. Manifest chỉ ghi **mã phiên bản khóa**. Khóa được chia sẻ trong nhóm qua kênh bảo mật, không qua chat hay email thường.
- Chạy lại một kết quả cũ: đặt biến chọn phiên bản khóa (`pseudonymization.key.version_env`) bằng `key_version` ghi trong run manifest cũ. Vì vậy giữ khóa cũ chừng nào còn dữ liệu sinh từ khóa đó.
- Khi đổi khóa, namespace, quy tắc chuẩn hóa hoặc cách tuần tự hóa, tăng phiên bản và xử lý lại dữ liệu. Không join khóa sinh từ các phiên bản khác nhau.

Pseudonymization giữ được khả năng nối sự kiện nhưng **không phải ẩn danh hóa**. Tổ hợp timestamp, vị trí và mẫu hành vi vẫn có thể dẫn tới tái nhận dạng.

### 4.2. Không làm sai dữ liệu

Bước xử lý privacy không được âm thầm làm mất sự kiện hợp lệ, đổi `outcome`, tạo phiên hoặc suy diễn timestamp. Nếu phải bỏ một trường cần cho giả thuyết, ghi rõ giới hạn của phép đánh giá. Mọi giá trị dẫn xuất phải có quy tắc trong source mapping và có test.

## 5. Áp dụng cho từng nguồn

Không viết privacy spec riêng cho từng dataset. Mỗi trường của một nguồn được gán một loại ở mục 4 trong source mapping; loại trường quyết định hành động được phép. Datasheet của nguồn ghi các trường nhạy cảm cần chú ý khi viết mapping.

## 6. Quy trình thực thi

Các kiểm tra chạy theo giai đoạn. Mã kiểm tra và hành vi cụ thể nằm trong `privacy_policy.yaml` (mục `checks`).

| Giai đoạn | Kiểm tra | Khi không đạt |
|---|---|---|
| **Preflight** (trước khi đọc dữ liệu) | Có khóa HMAC; mọi trường nguồn đã được phân loại; hành động hợp lệ với loại trường; trường có tên giống secret được khai báo `drop` | Chặn batch |
| **Record processing** | Trường secret đã khai báo `drop` | Loại trường, ghi số lượng |
| | Bản ghi sai schema (thiếu trường bắt buộc, sai kiểu, timestamp không đọc được) | Loại bản ghi, ghi số lượng; batch tiếp tục |
| **Pre-publish** (trước khi công bố output) | Output chỉ có trường trong contract; không còn giá trị khớp mẫu secret; các bước kiểm tra chạy được | Chặn phát hành batch |

**Phân biệt hai loại lỗi:**
- **Lỗi schema:** dữ liệu sai cấu trúc. Loại bản ghi đó, batch vẫn tiếp tục.
- **Lỗi privacy:** có nguy cơ lộ dữ liệu hoặc không xác minh được việc lọc. Chặn batch (fail closed).

Run manifest ghi các số đếm khai báo ở mục `reporting` của policy. Tỷ lệ bị loại cao làm giảm độ bao phủ dữ liệu, nên phải được nêu trong kết quả phân tích. Log lỗi chỉ ghi mã kiểm tra, số lượng, nguồn và phiên bản policy; không ghi giá trị của bản ghi hoặc trường lỗi.

Pipeline batch ghi ra vùng tạm và **chỉ công bố output khi mọi kiểm tra đạt**. Batch thất bại không được để lại output dùng được. Nhãn và holdout được tách trước khi phát hành dữ liệu development.

Phân loại trường theo schema và allowlist là lớp kiểm soát chính. Mẫu regex chỉ là lớp phát hiện bổ sung, không chứng minh đã lọc hết bí mật.

## 7. Quyền truy cập và lưu giữ

### 7.1. Quyền theo vai trò

Mỗi vai trò chỉ có quyền tối thiểu cho việc của mình. "Đọc" và "Ghi" là quyền trên vùng; ô trống là không có quyền.

| Vai trò | `landing/`, `cache/`, `sandbox_runs/` | `labels/` | `holdout/` | `development/` | `runs/` | Dashboard, màn hình cảnh báo |
|---|---|---|---|---|---|---|
| Intake (tải dữ liệu, EDA giai đoạn A) | Đọc, ghi | Đọc (chỉ đếm) | | | Ghi | |
| Pipeline sự kiện | Đọc | Đọc (resource nhãn khai báo trong registry, ghép trên khóa nguồn trước khi bảo vệ định danh) | Ghi | Ghi | Ghi | |
| Label importer | Đọc | Đọc, ghi | | | Ghi | |
| Phân tích (EDA giai đoạn B, feature, dashboard) | | | | Đọc | Đọc | Ghi |
| Phân tích signal | | Đọc | | Đọc | Đọc | |
| Đánh giá cuối (một lần, theo protocol) | | Đọc | Đọc | Đọc | Đọc | |
| Người xem dashboard và analyst cảnh báo | | | | | | Đọc |

- Màn hình cảnh báo chỉ hiển thị khóa đã giả danh hóa. Phân giải `raw_ref` về bản ghi nguồn cần vai trò Intake và phải có lý do được ghi lại.
- Khóa HMAC chỉ cấp cho tác vụ Pipeline sự kiện và Label importer.
- Quyền phải được cấu hình thật trên storage; tên thư mục hay tài liệu này **không thay thế ACL**. Khi có storage dùng chung, cấu hình quyền và thêm test kiểm tra quyền. Bản local hiện chỉ có API đọc có allowlist (`development_files` từ chối annotation và đường dẫn ngoài snapshot), chưa có ACL hệ điều hành.
- Không đưa dữ liệu thật, secret hoặc holdout vào Git, CI artifact, notebook chia sẻ hoặc dashboard công khai.

### 7.2. Lưu giữ

Chỉ giữ dữ liệu khi còn mục đích sử dụng; dữ liệu tái tạo được thì không giữ lâu hơn bản gốc của nó.

| Dữ liệu | Thời hạn | Lý do |
|---|---|---|
| `landing/`, `sandbox_runs/` | Tới khi không còn cần xử lý lại; nguồn công khai tải lại được theo checksum trong manifest | Bản gốc để tái lập |
| `cache/` | Xóa được bất cứ lúc nào | Tái tạo từ `landing/` |
| `development/` | Snapshot không còn run hoặc báo cáo nào tham chiếu thì xóa | Tái tạo từ `landing/`, code, mapping và phiên bản khóa |
| `labels/`, `holdout/` | Tới khi báo cáo đánh giá cuối hoàn tất | Cần cho đánh giá độc lập |
| Khóa HMAC | Tới khi xóa hết dữ liệu sinh từ khóa đó, sau đó hủy khóa | Hủy khóa làm các khóa giả danh còn sót không còn nối được với nhau |
| `runs/`, báo cáo tổng hợp | Giữ lâu dài | Không chứa định danh hay dữ liệu bản ghi |

Khi kết thúc dự án: xóa mọi vùng dữ liệu và hủy khóa; chỉ giữ code, đặc tả, manifest và báo cáo tổng hợp.

## 8. Kiểm thử và tiêu chí nghiệm thu

Privacy gate chỉ được coi là đạt cho **nguồn và phiên bản đã kiểm thử** khi có các bằng chứng sau:

| Kiểm thử | Kết quả yêu cầu |
|---|---|
| **Secret canary** | Fixture chứa password, token, cookie, mã MFA **giả**, cả ở trường có cấu trúc và trường ngoài dự kiến. Không còn giá trị canary trong `standardized/`, `annotations/`, DLQ, log hoặc run artifact. |
| **Output allowlist** | Trường chưa được phê duyệt không xuất hiện trong output; trường nguồn mới làm test thất bại hoặc bị chặn. |
| **Pseudonym** | Cùng ID đã chuẩn hóa, namespace, loại và phiên bản khóa cho cùng pseudonym; khác namespace hoặc loại cho pseudonym khác. Output không chứa ID gốc. |
| **Tách nhãn và holdout** | Không có trường nhãn trong event hoặc feature input; không có bản ghi holdout trong development. |
| **Lỗi an toàn** | Lỗi lọc hoặc mapping không phát hành dữ liệu không an toàn; log và DLQ không chứa payload nhạy cảm. |
| **Tái lập** | Run manifest có đủ nội dung ở [contracts/README.md mục 4.5](README.md#45-run-manifest); chỉ ghi mã phiên bản khóa, không ghi khóa. |

Đo cả **bỏ sót** trên bộ canary và **lọc nhầm** làm mất dữ liệu hữu ích. Test canary đạt không có nghĩa bộ lọc đạt 100% trên dữ liệu chưa biết. Test trong CI chỉ dùng fixture tổng hợp, không truy cập dữ liệu nguồn hoặc khóa thật.

## 9. Nguồn tham khảo

1. [OWASP - Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu không nên ghi log, bảo vệ và vòng đời log.
2. [OWASP - Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): vòng đời và quyền truy cập secret.
3. [NIST SP 800-122](https://csrc.nist.gov/pubs/sp/800/122/final): xác định PII, giảm thu thập, bảo vệ theo rủi ro.
4. [OpenTelemetry - Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/): data minimization và giới hạn của việc hash định danh.
5. [ICO - Pseudonymisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/pseudonymisation/): phân biệt pseudonymization với anonymization.
