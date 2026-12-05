# Quy trình phát triển dự án

Tài liệu này mô tả quy trình phát triển của Account Behavior Security Gateway. Mỗi bước có điều kiện hoàn thành; chỉ chuyển bước khi điều kiện đạt. Đường dẫn tính từ thư mục team2, trừ khi ghi rõ là root.

## Tổng quan

```mermaid
flowchart TD
    A[A. Chuẩn bị: bài toán, repo, privacy] --> B
    subgraph B[B. Nền dữ liệu: lặp cho từng nguồn]
        B1[B1. Tải] --> B2[B2. Đăng ký] --> B3[B3. Survey] --> B4[B4. Quy tắc holdout] --> B5[B5. EDA giai đoạn A] --> B6[B6. Đặc tả dữ liệu và mapping] --> B7[B7. Ingest, split, publish] --> B8[B8. Curated và chất lượng] --> B9[B9. Audit leakage]
    end
    B3 -->|không phù hợp| X[Dừng nguồn này, giữ datasheet làm hồ sơ]
    B9 --> C1[C1. Khung đánh giá]
    C1 --> D[D. Khám phá hành vi và evaluability]
    D --> C2[C2. Research protocol]
    B7 --> E[E. Sandbox smoke test]
    C2 --> F[F. Bàn giao giai đoạn 1]
    E --> F
    D -.->|giả thuyết cần dữ liệu khác| B1
    E -.->|contract không khớp log ứng dụng| B6
```

Nguồn đầu tiên qua B9 là bắt đầu được C1 và D; không chờ mọi nguồn. E chạy song song khi contract và pipeline đã ổn định.

## A. Chuẩn bị

### A1. Xác định bài toán

**Đầu ra:**
- `research/research_question_spec.md`: câu hỏi nghiên cứu, giả thuyết, đơn vị chấm điểm, cảnh báo và đánh giá, metric.
- `research/system_context.md`: hệ thống giả định, vai trò và quyền, thao tác cần quan sát, tác nhân và nhóm đối chứng.
- `research/scenarios/catalog.yaml`: kịch bản theo mối đe dọa có thật, mỗi kịch bản có đối chứng hợp lệ, thao tác mục tiêu và mã MITRE ATT&CK kèm phiên bản; phần `signals` là signal inventory, ở bước này mô tả tín hiệu cần quan sát ở mức khái niệm. Liên kết tín hiệu với trường của contract được thêm ở B6, khi contract được tạo.
- Mục 1–2 của [`research/holdout_rules.md`](../../research/holdout_rules.md): nguyên tắc, cách chia, cross-validation.

**Điều kiện hoàn thành:** câu hỏi trả lời được ở cuối giai đoạn 1; đơn vị, mốc thời gian và nguồn xác minh đã được định nghĩa; mentor duyệt phạm vi.

### A2. Nền tảng repo

**Mục đích:** chặn lỗi không đảo ngược được (commit dữ liệu thật hoặc secret lên git) và bảo đảm mọi người chạy cùng một môi trường. Bước này phải xong trước khi tải dữ liệu.

| Nhóm | File | Chức năng |
|---|---|---|
| Chặn rò rỉ | `.gitignore` (root) | Không track `/*/data/*` (trừ `data/README.md` và `data/sources/`), file dữ liệu (`*.csv`, `*.parquet`, ...), model (`*.pkl`, `*.pt`, ...) và secret (`.env`, `*.key`, ...) |
| | `.pre-commit-config.yaml` (root) | Chạy trước mỗi commit: chặn file lớn hơn 10 MB, phát hiện private key, quét secret bằng gitleaks, lint và format bằng ruff, kiểm tra cú pháp YAML/JSON/TOML |
| Nhất quán | `.gitattributes` (root) | Lưu file với xuống dòng LF, tránh diff giả giữa Windows và Linux |
| | `ruff.toml` (root) | Quy tắc lint và format Python dùng chung cho mọi thư mục |
| Tái lập môi trường | `.python-version` (root) | Phiên bản Python (3.12) |
| | `pyproject.toml` | Khai báo dependency của team2, chia nhóm `dev` (test, lint) và `analysis` (notebook, biểu đồ) |
| | `uv.lock` | Khóa phiên bản chính xác của mọi package; sửa `pyproject.toml` thì chạy lại `uv lock` |
| Kiểm tra tự động | `.github/workflows/ci.yml` (root) | Trên mỗi PR và mỗi push vào `master`: chạy pre-commit, chạy `pytest` với `--locked` và quét secret toàn bộ repo |
| Quy trình cộng tác | `CONTRIBUTING.md`, `.github/pull_request_template.md` (root) | Cách đặt tên nhánh, viết commit và mở PR |
| Quy ước lưu trữ | `data/README.md` | Bố cục thư mục `data/` và ranh giới truy cập (`labels/`, `holdout/` bị hạn chế) |
| Hướng dẫn chạy | `README.md` | Lệnh cài môi trường và chạy kiểm thử |

**Điều kiện hoàn thành:**
- Đã cài môi trường theo [README của team2](../../README.md).
- Đã bật hook và `.gitignore` đang chặn dữ liệu. Chạy trong thư mục team2:

```bash
uv tool install "pre-commit>=4,<5"         # cùng khoảng phiên bản với CI
pre-commit install                         # bật hook cho repo trên máy
git check-ignore -v data/landing/x.txt     # phải in ra quy tắc /*/data/*
git check-ignore -v data/sources/rba.yaml  # không được in gì: manifest vẫn được track
```

### A3. Quy tắc privacy

**Mục đích:** xác định cách bảo vệ dữ liệu trước khi thu thập (privacy by design). Quy tắc áp dụng ngay từ lúc tải dữ liệu, ví dụ `landing/` là vùng hạn chế và nguồn có dấu hiệu chứa credentials phải được cách ly. Bước này không phụ thuộc dataset cụ thể nên không cần chờ survey.

| File | Chức năng |
|---|---|
| `contracts/privacy_spec.md` | Nguyên tắc bảo vệ dữ liệu, quy tắc cho từng vùng lưu trữ, danh mục loại trường, quyền theo vai trò, thời hạn lưu giữ |
| `contracts/privacy_policy.yaml` | Giá trị thực thi của các quy tắc: hành động, loại trường, HMAC, mã kiểm tra |

Việc gán loại cho từng cột của một nguồn diễn ra ở bước mapping (B6).

**Điều kiện hoàn thành:**
- Danh mục loại trường bao phủ được các loại dữ liệu dự kiến xử lý; sau mỗi datasheet, kiểm tra lại có trường nào không xếp được vào loại nào không.
- Kiểm thử theo [README của team2](../../README.md) pass; test đối chiếu policy với contract.


## B. Nền dữ liệu (lặp cho từng nguồn)

### B1. Tải dữ liệu nguồn

**Mục đích:** có bản dữ liệu gốc đúng như nhà phát hành công bố, đặt ở vị trí cố định và không bị sửa.

**Trước khi tải:** chỉ tải từ nơi phân phối chính thức (DOI, Zenodo, trang của nhà phát hành). Không tải từ bản mirror hay bản người khác đã sửa, vì không kiểm chứng được nội dung.

**Vị trí lưu:**

| Loại file | Vị trí | Ghi chú |
|---|---|---|
| Log nguồn | `data/landing/<source_id>/` | Chỉ đọc. Giải nén archive; file nén mà công cụ đọc trực tiếp được (ví dụ `.gz`) thì giữ nguyên |
| Nhãn, answer key | `data/labels/<source_id>/` | Tách khỏi log ngay từ đầu để nhãn không lọt vào phân tích hoặc feature. Answer key CERT dùng chung cho mọi release nằm ở `data/labels/cert/` |
| Archive tải về | Không giữ trong repo | Chỉ cần ghi tên, kích thước và checksum vào manifest ở B2 |

`source_id` viết thường, không dấu cách, có phiên bản nếu nguồn có nhiều phiên bản (ví dụ `rba`, `cert_r4.2`). Đây là khóa dùng chung ở mọi bước sau.

Thư mục `data/` nằm trong working tree nhưng git không track (xem A2). Mỗi người tự tải dữ liệu về máy mình.

**Các bước:**

```bash
# 1. So checksum của archive với giá trị nhà phát hành công bố
md5sum rba-dataset.zip            # Zenodo công bố MD5

# 2. Giải nén vào landing
unzip rba-dataset.zip -d data/landing/rba/

# 3. Tính checksum file sau giải nén để ghi vào manifest
sha256sum data/landing/rba/rba-dataset/rba-dataset.csv
```

**Điều kiện hoàn thành:**
- Checksum của archive khớp với giá trị nhà phát hành công bố. Không khớp thì tải lại, không dùng bản đó. Nhà phát hành không công bố checksum thì kiểm tra toàn vẹn định dạng (ví dụ `gzip -t`) và ghi điều này vào manifest.
- `git status` không hiện file nào trong `data/landing/` hoặc `data/labels/`.

### B2. Đăng ký nguồn

**Mục đích:** khai báo nguồn dữ liệu dạng máy đọc được. Mọi bước sau tham chiếu nguồn qua `source_id` đã đăng ký. Checksum cho phép bất kỳ ai tải lại cũng kiểm tra được mình có đúng bản dữ liệu nhóm đang dùng hay không.

**Đầu ra:** `data/sources/<source_id>.yaml`. Xem mẫu đầy đủ ở [rba.yaml](../../data/sources/rba.yaml).

| Trường | Nội dung | Lấy từ đâu |
|---|---|---|
| `source_id`, `name`, `release` | Định danh và phiên bản | Trang công bố |
| `provenance.dataset_url`, `dataset_doi` | Nơi phân phối chính thức | Trang công bố |
| `provenance.license`, `license_notes` | Mã SPDX của giấy phép, ví dụ `CC-BY-4.0`; `license_notes` ghi điều khoản bổ sung nếu có | Trang công bố, file LICENSE |
| `provenance.data_origin` | Bản chất dữ liệu, ví dụ `public_synthetic_derived` | Tài liệu nhà phát hành |
| `upstream_archives` | Tên file, `size_bytes`, checksum của archive | B1 |
| `resources` | `resource` (tên luồng ổn định, duy nhất trong nguồn; mapping tham chiếu tên này), đường dẫn trong `data/`, `role` (`source_log`, `ground_truth`), `format`; resource là file thì ghi `size_bytes` và `sha256` | B1 |
| `assessment` | Đường dẫn tới datasheet | B3 |

**Điều kiện hoàn thành:** manifest có đủ các trường ở bảng trên, không còn giá trị mẫu; kiểm thử theo [README của team2](../../README.md) pass. Test kiểm tra manifest và datasheet trỏ đúng tới nhau, `data_origin` ghi trong datasheet khớp manifest, và mọi nguồn trong label registry có manifest; nội dung từng trường được rà khi review.

### B3. Dataset survey

**Mục đích:** hiểu dataset qua tài liệu (bài báo gốc, README, trang công bố, các nghiên cứu đã dùng nó), rồi kết luận dataset có phù hợp với bài toán ở A1 hay không.

Survey và EDA khác nhau ở đối tượng đọc:
- **Survey** đọc tài liệu *về* dữ liệu, nên không cần mở dữ liệu.
- **EDA** đọc *chính* dữ liệu.

Survey đi trước. Đầu ra của survey cho biết EDA phải kiểm chứng điều gì và không được tin vào điều gì.

**Đầu ra:** `research/datasets/datasheets/<source_id>.md`, tạo bằng cách copy [_template.md](../../research/datasets/datasheets/_template.md).

**Các bước:**
1. Thu thập tài liệu của nhà phát hành và đánh số `[S1]`, `[S2]`, ...
2. Điền mục 1–10 của template, chỉ dùng thông tin có trong tài liệu. Tài liệu không nêu thì ghi "Không rõ".
3. Điền mục 11: đánh giá mức phù hợp so với bài toán ở A1.
4. Viết phần tóm tắt ở đầu file.
5. Cập nhật trường `assessment` trong manifest để trỏ tới datasheet.

**Điều kiện hoàn thành:**
- Mọi khẳng định ở mục 1–10 đều có `[S#]`.
- `data_origin` và `license` trong datasheet khớp với manifest.
- Kết luận rõ một trong ba mức: phù hợp, có điều kiện, không phù hợp.
- Nếu kết luận "không phù hợp": dừng với nguồn này, nhưng vẫn commit datasheet để ghi lại lý do loại.

### B4. Quy tắc holdout của nguồn

**Mục đích:** đăng ký trước cách chia development/holdout của nguồn, dựa trên đơn vị nhãn và cách hệ thống sẽ chấm điểm, trước khi xem dữ liệu hành vi.

**Đầu ra:** mục 3 của [`research/holdout_rules.md`](../../research/holdout_rules.md) cho nguồn phù hợp hoặc phù hợp có điều kiện: kiểu chia, đơn vị hoặc thực thể, tiêu chí đủ mẫu, lý do và giới hạn.

**Điều kiện hoàn thành:** quy tắc dẫn được về datasheet; tiêu chí đủ mẫu kiểm tra được bằng số liệu của EDA giai đoạn A (mục A3.6 của template).

### B5. EDA giai đoạn A: cấu trúc và chất lượng

**Mục đích:** kiểm tra dữ liệu thật có đúng như tài liệu mô tả không, ở mức cấu trúc và chất lượng, để có đầu vào cho hợp đồng dữ liệu, mapping và quy tắc holdout. Bước này đọc toàn bộ dữ liệu của nguồn trong `landing/` và `labels/`. Không phân tích hành vi; với nhãn chỉ đếm số bản ghi và số đơn vị có nhãn dương để kiểm tra quy tắc chia tập, không so sánh nhóm có nhãn với nhóm không nhãn. Vì vậy bước này không làm hỏng holdout (xem quy tắc vùng `landing/` trong [privacy_spec.md](../../contracts/privacy_spec.md)).

**Đầu vào:** manifest (B2), datasheet (B3) và quy tắc holdout (B4) của nguồn.

**Các bước:** quy định đầy đủ từng phép đo, ngưỡng và khung báo cáo nằm trong [template báo cáo EDA](../../reports/eda/_template.md). Mọi nguồn làm theo template này.

| Bước | Câu hỏi |
|---|---|
| A1. Kiểm kê và toàn vẹn file | File nào, checksum có khớp manifest, đọc được bao nhiêu bản ghi so với số tài liệu công bố? |
| A2. Schema và ý nghĩa trường | Mỗi trường chứa gì: kiểu thực tế, token thô, giá trị đặc biệt? |
| A3. Thực thể và khóa | Có những thực thể nào, khóa có duy nhất không, các file nối với nhau được không? |
| A4. Dữ liệu thiếu | Thiếu bao nhiêu, kiểu thiếu nào, tập trung ở đâu? |
| A5. Hợp lệ, nhất quán, trùng lặp | Có giá trị sai miền, bản ghi mâu thuẫn hoặc trùng không? |
| A6. Toàn vẹn thời gian | Timestamp đọc được không; đơn vị, múi giờ, phạm vi, thứ tự? Phân tích thời gian nào được phép ở giai đoạn B? |
| A7. Độ bao phủ | Số bản ghi theo thời gian và theo nguồn; có khoảng trống không? |

**Đầu ra:**
- Notebook `notebooks/eda/<source_id>/01_structure_quality.ipynb`.
- Phần A của báo cáo `reports/eda/<source_id>/report.md`, tạo bằng cách copy template. Mỗi nguồn có đúng một báo cáo EDA.
- Bản cache Parquet tại `data/cache/<source_id>/` (mục A1.5 của template).

**Điều kiện hoàn thành:**
- Notebook chạy được từ đầu đến cuối bằng Restart & Run All.
- Mọi hạng mục của template có một trong bốn trạng thái: Đạt, Lệch, Không áp dụng, Không đo được; hai trạng thái sau có lý do.
- Mọi điểm trong mục "Điểm cần kiểm chứng" của datasheet có dòng tương ứng trong bảng đối chiếu.
- Quy tắc holdout của nguồn đã được kiểm tra theo mục A3.6 và đã commit. Đây là mốc chốt: sau mốc này không đổi quy tắc, trừ khi tăng phiên bản theo `research/holdout_rules.md`.

### B6. Đặc tả dữ liệu và mapping

**Mục đích:** khai báo cách chuyển nguồn thành sự kiện chuẩn hóa và nhãn, có bằng chứng ngữ nghĩa, trước khi xử lý dữ liệu thật. Đặc tả dữ liệu dùng chung được tạo khi lần đầu cần đến nó, tức ở B6 của nguồn đầu tiên, và được mở rộng ở B6 của các nguồn sau.

**Đặc tả dữ liệu dùng chung** (thư mục `contracts/`):

| File | Chức năng |
|---|---|
| `account_events.odcs.yaml` | Sự kiện đã chuẩn hóa và bảo vệ: provenance, `event_class`, `action_type`, `stage`, `outcome`, các mốc thời gian kèm trạng thái, khóa thực thể, ngữ cảnh; không chứa nhãn hay điểm rủi ro |
| `dataset_labels.odcs.yaml` | Annotation của nguồn: đối tượng được gán nhãn, giá trị, bằng chứng, mức xác minh, thời điểm biết; liên kết ngữ cảnh lưu riêng |
| `label_registry.yaml` | Ý nghĩa, miền giá trị và quy tắc dùng của từng nhãn theo nguồn |
| `mapping.schema.json` | Cấu trúc của source mapping: reader, định danh, thời gian, rule và transform được phép |
| `README.md` | Quy tắc nằm giữa nhiều file: định danh sự kiện và annotation, tuần tự hóa cho hash và HMAC, run manifest |

Thứ tự theo phụ thuộc: `account_events` → `dataset_labels` → `label_registry` → `mapping.schema.json`; mỗi file dùng định nghĩa của file trước.

**Các bước:**
1. Đặc tả dữ liệu:
   - Nguồn đầu tiên: tạo các file trên. Phần lõi của `account_events` lấy từ signal inventory của A1; phần riêng của nguồn (trường ngữ cảnh, từ vựng, tùy chọn reader) dựa trên datasheet và kết quả EDA giai đoạn A.
   - Nguồn sau: chỉ thêm trường, giá trị, transform hoặc tùy chọn reader mà đặc tả chưa biểu diễn được; tăng phiên bản và cập nhật test.
   - Mỗi tín hiệu trong `research/scenarios/catalog.yaml` được gắn với `action_type`, trường và giá trị của contract; test truy vết kiểm tra mọi tham chiếu đều tồn tại.
2. Nhãn của nguồn: khai báo trong label registry gồm giá trị nguồn thực sự phát ra, `absence_meaning`, mức xác minh, đối tượng và ngữ cảnh.
3. Mapping theo [hướng dẫn mapping](../../mappings/README.md): mỗi cột nguồn có loại theo privacy policy, transform, định danh và quy tắc thời gian; dùng token thô, token rỗng, định dạng timestamp và khóa bản ghi đo được ở EDA giai đoạn A.
4. Fixture tổng hợp kèm expected output được xác định độc lập với adapter.

**Nguyên tắc thiết kế đặc tả:**
- Phần lõi biểu diễn được mọi tín hiệu trong signal inventory của A1, kể cả khi chưa nguồn nào phát ra, để Evaluability Matrix ghi được nguồn nào thiếu tín hiệu nào.
- Một contract ngữ nghĩa cho nhiều nguồn; nguồn chỉ điền trường có bằng chứng, trường không quan sát được để `null`. Không có trường `metadata` tự do.
- Sự kiện nhân sự và ticket là ngữ cảnh có thời điểm hiệu lực, không phải hành vi tài khoản; chúng thuộc một đặc tả ngữ cảnh riêng, được định nghĩa khi có nguồn phát ra.
- Sự kiện, nhãn và feature tách nhau; nhãn không bao giờ là trường của sự kiện.
- Mỗi mốc thời gian có trạng thái `native` / `reconstructed` / `unknown`; không tự gán UTC hay thời điểm khả dụng.
- Trường định danh khai báo loại định danh trong `identifierType`, khớp với `pseudonymization.identifier_types` của privacy policy.
- Từ vựng phân loại đối chiếu với chuẩn có sẵn như OCSF khi phù hợp. Chỉ thêm trường hoặc giá trị khi có khái niệm nghiệp vụ cần thiết chưa được biểu diễn đúng.
- Mọi thay đổi cấu trúc tăng phiên bản; bên đọc không mặc định các phiên bản tương thích ngược.

**Điều kiện hoàn thành của đặc tả:**
- Kiểm thử theo [README của team2](../../README.md) pass: contract hợp lệ theo schema ODCS chính thức; quality SQL chạy được trên DuckDB với dữ liệu tổng hợp và bắt được bản ghi vi phạm; mapping schema hợp lệ và fixture ví dụ qua kiểm tra; registry, contract và privacy policy nhất quán với nhau.
- Contract được reviewer của cả hai team duyệt.

**Đầu ra:** đặc tả trong `contracts/` (tạo mới hoặc mở rộng), mục của nguồn trong label registry, `mappings/<source_id>/<resource>.yaml`, `tests/fixtures/mappings/<source_id>/`.

**Điều kiện hoàn thành:** mapping qua kiểm tra đặc tả (lệnh ở `mappings/README.md` mục 7) **và** test ngữ nghĩa với expected output; mọi giả định ngữ nghĩa quan trọng đã được ghi trong `limitations` của mapping.

### B7. Ingest, split, publish

**Mục đích:** chuyển dữ liệu nguồn thành snapshot development đã bảo vệ, tách holdout, với lineage đầy đủ.

**Các bước:** preflight (fingerprint, mapping hợp lệ, có khóa HMAC, mọi cột đã phân loại, quy tắc chia tập đã commit) → đọc theo batch → transform và HMAC trong bộ nhớ → validate theo contract và quality SQL → staging (`standardized`, `annotations`, `dlq`) → áp dụng quy tắc chia đã chốt → publish khi mọi kiểm tra đạt. Mỗi view đánh giá có manifest riêng.

**Đầu ra:** snapshot trong `data/development/<source_id>/`, membership hoặc split trong `data/holdout/<source_id>/`, `data/runs/<run_id>/manifest.json` theo [contracts/README.md](../../contracts/README.md) mục 4.5.

Pipeline local mới dùng `data/{development,holdout}/<source_id>/snapshots/<run_id>/`
với `standardized/`, `annotations/`, `dlq/`; split thuộc cùng run. Một con trỏ
`data/runs/current/<source_id>.json` chỉ được thay sau khi mọi artifact và manifest
đã hoàn tất. Consumer resolve một lần và cố định run; không ghép các vùng từ hai
run hoặc đọc staging. Giao thức chi tiết ở contracts README mục 6; output cũ của
các nguồn khác chưa được tự di chuyển.

Luồng B7 của nghiên cứu dùng `--purpose research` (mặc định để tương thích).
Với log hệ thống hoặc sandbox cần chuẩn hóa độc lập, `--purpose events` dùng cùng
reader, mapping, privacy và validation nhưng không yêu cầu nhãn/holdout. Snapshot
resource và bộ dữ liệu nhiều resource dùng con trỏ riêng theo
[data/README.md](../../data/README.md). Snapshot `events` không thay thế cổng
chia tập, audit và preregistration trước EDA-B/C.

**Điều kiện hoàn thành:**
- Secret canary không lọt vào output, DLQ, log hay manifest.
- Không có đơn vị hoặc sự kiện nằm ở cả development và holdout; chạy lại cho cùng kết quả.
- Batch lỗi không để lại output dùng được; rerun không nhân đôi dữ liệu.
- Các cổng của ingest đạt (contracts README mục 6): tỷ lệ bản ghi bị từ chối trong ngưỡng, không mất nhãn mang bằng chứng, đủ dung lượng.

### B8. Curated và chất lượng

**Mục đích:** dựng timeline và bảng tổng hợp theo tài khoản, đo chất lượng dữ liệu sau chuẩn hóa.

**Đầu ra:** `data/development/<source_id>/curated/`; báo cáo chất lượng gồm độ phủ của parse và mapping, missing, duplicate, xung đột định danh, provenance thời gian, liên kết nhãn và DLQ.

**Điều kiện hoàn thành:** số đếm đối soát được giữa các stage; không tạo phiên giả, không bỏ âm thầm sự kiện thiếu tài khoản hoặc thiếu thời gian.

### B9. Audit leakage và shortcut

**Mục đích:** phát hiện thông tin không được phép đi vào dữ liệu phân tích trước khi nhìn hành vi.

**Các bước:** phân loại mỗi phát hiện thành một trong: rò nhãn trực tiếp, thông tin tương lai, chồng lấn do chia tập, shortcut do cơ chế sinh dữ liệu, tín hiệu hành vi hợp lệ; ghi bằng chứng và cách xử lý.

**Đầu ra:** `reports/eda/<source_id>/data_integrity_audit.md`.

**Điều kiện hoàn thành:** chứng minh được EDA và dashboard không đọc holdout; mọi phát hiện có cách xử lý.

## C1. Khung đánh giá (trước EDA giai đoạn B)

**Mục đích:** chốt cách đánh giá trước khi nhìn dữ liệu hành vi, để lựa chọn metric, baseline hay ngưỡng không bị điều chỉnh theo kết quả.

**Đầu ra:** phần đầu của `research/protocols/<source_id>.md`:
- Đơn vị độc lập và metric chính, phụ cho giai đoạn 2: cảnh báo sai mỗi ngày trên 1.000 tài khoản, precision@k, recall theo ca, thời gian tới khi phát hiện, tỷ lệ người dùng hợp lệ bị yêu cầu xác thực thêm.
- Thang baseline bắt buộc: luật → baseline thống kê theo tài khoản và nhóm đồng cấp → Isolation Forest hoặc mô hình cây → mô hình phức tạp hơn chỉ khi vượt baseline trên cùng split.
- Chính sách ablation, ví dụ bỏ trường có tương quan giả với nhãn.
- Hàm tích lũy rủi ro của đơn vị cảnh báo và cách đặt ngưỡng từ ngân sách cảnh báo sai.
- Phân tích độ nhạy khi lịch sử baseline chứa tài khoản có nhãn dương.

**Điều kiện hoàn thành:** đã commit trước khi chạy EDA giai đoạn B của nguồn đầu tiên.

## D. Khám phá hành vi và evaluability

Chỉ chạy trên tập development đã publish; đọc nhãn chỉ trong tác vụ phân tích signal được phân quyền riêng.

| Việc | Nội dung | Đầu ra |
|---|---|---|
| EDA giai đoạn B | Sáu trục, ở mức tối thiểu hoặc ghi lý do không khả thi: nhịp hoạt động; quan hệ thực thể; chuỗi thao tác; nhóm đồng cấp; độ ổn định giữa hai cửa sổ; quan hệ đa biến và đa nguồn. Phân tích thời gian theo giới hạn ở mục A6.9 của báo cáo EDA. Không tạo trường mà nguồn không có | Phần B của `reports/eda/<source_id>/report.md`, `notebooks/eda/<source_id>/02_behavior.ipynb`, `research/exploration_log.md` |
| Feature | Spec gồm công thức, grain, cửa sổ, cutoff, warm-up, cách xử lý missing, điều kiện có thể tính. Mỗi feature là hàm chỉ dùng dữ liệu đã khả dụng tại thời điểm chấm; cùng một code cho phân tích và cho chấm điểm; dictionary sinh từ spec | `research/feature_specs/<source_id>.yaml`, `research/feature_dictionaries/<source_id>.md` (feature dictionary của vfinal, tách theo nguồn), phần C của `reports/eda/<source_id>/report.md`, `notebooks/eda/<source_id>/03_features.ipynb` |
| Signal | So ca có nhãn với phần chưa xác minh, giữ đúng tên gọi đó; có phân tích độ nhạy; không báo tỷ lệ báo nhầm, recall hay lead time khi thiếu căn cứ | `reports/signal_exploration.md` |
| Pattern | Định nghĩa chạy lại được, tần suất, độ ổn định, cách giải thích vô hại, giới hạn, trạng thái bằng chứng; mô tả bằng trạng thái hành vi (`observed_typical` / `observed_atypical` / `insufficient_history`), không phải nhãn bảo mật | `research/patterns/<pattern_id>.md` |
| Scenario | Bổ sung vào catalog các kịch bản phát hiện từ pattern (bottom-up), cùng cấu trúc với kịch bản đã có: đối chứng hợp lệ, thao tác mục tiêu, tín hiệu cần, trạng thái bằng chứng | `research/scenarios/catalog.yaml` |
| Evaluability | Mỗi cặp giả thuyết × dataset có sáu chiều: observability, độ hợp lệ của nhãn, độ hợp lệ của thời gian, độ đủ mẫu theo đơn vị độc lập, mức sẵn sàng (`Ready` / `Conditional` / `Not Evaluable`), giới hạn. Observability đo theo năm chiều chất lượng dữ liệu của DeTT&CT: độ đầy đủ của bản ghi, độ đầy đủ của trường, độ kịp thời, tính nhất quán, thời gian lưu giữ | `research/evaluability_matrix.yaml` |
| Dashboard và story | Panel Data Quality & Lineage, Behavior/Timeline, Feature Profiling, Evaluability/Coverage, kèm metric nghiệp vụ; ít nhất một Data Story theo khung câu hỏi → bằng chứng → giải thích khác → giới hạn → ý nghĩa nghiệp vụ | Dashboard HTML trong `data/runs/<run_id>/`, `reports/data_stories.md` |

Mức sẵn sàng:
- `Ready`: đủ feature, nhãn dương và âm/đối chứng phù hợp với metric, không có giả định thời gian thiết yếu, đủ đơn vị độc lập. Đây là sẵn sàng để kiểm chứng, không phải bằng chứng detector tốt.
- `Conditional`: có giới hạn kiểm soát được và phải công bố; chỉ làm case study hoặc phân tích mô tả.
- `Not Evaluable`: thiếu thành phần cốt lõi.

**Điều kiện hoàn thành:** mỗi trục có phát hiện kèm bằng chứng hoặc lý do không khả thi; feature có cutoff và provenance; ít nhất hai kịch bản có đối chứng; mỗi giả thuyết được chọn có đủ sáu chiều evaluability; có ít nhất một Data Story truy vết được về sự kiện nguồn.

## C2. Research protocol (trước khi mở holdout)

**Mục đích:** biến giả thuyết khám phá thành giả thuyết kiểm chứng và chốt cách đánh giá trước khi dùng holdout.

**Đầu ra:** `research/protocols/<source_id>.md` hoàn chỉnh. Với mỗi giả thuyết `Ready`: thời điểm cắt và đơn vị chấm điểm, luật baseline, feature và phiên bản, loại nhãn, đơn vị tính TP và FP, metric, điều kiện đủ mẫu, cách đo độ bất định, phân tích độ nhạy thời gian, cách xử lý ca không rõ nhãn, phần đăng ký trước và phần khám phá, dữ liệu đã từng được xem. Giả thuyết `Conditional` chỉ vào nhánh case study.

**Điều kiện hoàn thành:** holdout vẫn niêm phong; mọi giả thuyết có giới hạn đã ghi.

## E. Sandbox smoke test

**Mục đích:** kiểm chứng contract và pipeline trên log do ứng dụng sinh ra, không chỉ trên file dataset.

**Các bước:**
1. Ứng dụng tối thiểu: đăng nhập, MFA giả lập an toàn, xuất dữ liệu theo các stage requested → decided → completed hoặc denied; log theo OpenTelemetry hoặc structured event tương đương; phân quyền nghiệp vụ độc lập với gateway nghiên cứu.
2. Script gọi endpoint thật của ứng dụng để sinh một cặp kịch bản nghi vấn và đối chứng; log điều phối là ground truth và lưu riêng. Không tạo sẵn các dòng log rồi coi là log ứng dụng.
3. Log đi qua cùng adapter và pipeline tới dashboard.

**Đầu ra:** `sandbox/`, `data/sources/sandbox.yaml`, `mappings/sandbox/<resource>.yaml`, `reports/sandbox_smoke.md`.

**Điều kiện hoàn thành:** chuỗi sự kiện, provenance thời gian, point-in-time và lineage đúng trên cặp kịch bản đã chạy; secret canary được kiểm tra ngay tại điểm nhận và không lọt.

## F. Bàn giao giai đoạn 1

**Đầu ra:** `reports/phase1_report.md` và `reports/requirement_traceability.md`, gồm:
1. Định khung: hệ thống, tác nhân, đơn vị, kịch bản.
2. Danh mục nguồn: real hay synthetic, giấy phép, nhãn, vai trò.
3. Chất lượng: số tài khoản, phiên, ca độc lập; missing; duplicate; provenance thời gian; DLQ; độ đúng mapping; lineage; canary.
4. EDA, feature, pattern và Data Story.
5. Scenario Catalog và Evaluability Matrix: kiểm chứng được gì, không được gì, vì sao.
6. Audit leakage và shortcut; xác nhận holdout còn niêm phong.
7. Sandbox smoke test và giới hạn suy rộng.
8. Research protocol cho giai đoạn 2 và ma trận truy vết yêu cầu.

**Điều kiện hoàn thành:** mentor duyệt; một người ngoài nhóm chạy lại được từ fixture tới dashboard theo README; mọi yêu cầu có link bằng chứng hoặc ngoại lệ đã được duyệt; không tuyên bố hiệu quả detector khi chưa kiểm chứng.

## Định hướng giai đoạn 2

Mỗi detection, dù là luật hay mô hình, đi qua cùng một vòng đời:

| Bước | Đầu ra |
|---|---|
| Giả thuyết | Tài liệu theo khung Alerting and Detection Strategy: mục tiêu, mã ATT&CK, chiến lược, điểm mù, false positive đã biết, cách kiểm chứng, mức ưu tiên |
| Cài đặt | Code hoặc luật Sigma có phiên bản, được review |
| Test | Kịch bản sandbox phải kích hoạt; đối chứng hợp lệ không được kích hoạt |
| Shadow | Chạy replay trên development, ghi điểm vào bảng riêng, không phát cảnh báo; đo khối lượng và cảnh báo sai mỗi ngày |
| Đánh giá | Cross-validation theo protocol; holdout chỉ chạy một lần ở cổng cuối |
| Vận hành | Theo dõi khối lượng và phân phối điểm; lịch xem lại; loại bỏ detection hết giá trị |

Tầng quyết định tích lũy rủi ro theo tài khoản rồi chọn allow, monitor, step-up, quarantine hoặc lock. Nhãn từ analyst chỉ có ở cảnh báo đã phát, nên phải lấy mẫu ngẫu nhiên các trường hợp không có cảnh báo để kiểm tra trước khi dùng nhãn đó ước lượng recall hoặc huấn luyện lại.
