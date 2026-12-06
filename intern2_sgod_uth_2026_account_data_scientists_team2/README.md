# Team 2 - Account Behavior Security Gateway

Data contract, source mapping, privacy policy và đánh giá dataset cho bài toán phát hiện hành vi tài khoản bất thường.

## Cài đặt và kiểm tra

Cần Python theo `.python-version` ở thư mục gốc repository và [uv](https://docs.astral.sh/uv/). Chạy trong thư mục này:

```bash
uv sync --locked --only-group dev                   # cài công cụ kiểm tra theo uv.lock
uv run --locked --only-group dev python -m pytest   # chạy toàn bộ kiểm thử
uv tool install "pre-commit>=4,<5"                  # cùng khoảng phiên bản với CI
pre-commit install                                  # bật hook trước mỗi commit
```

Notebook cần dependency chính của dự án và nhóm `analysis`:

```bash
uv sync --locked --group analysis                   # matplotlib, scipy, ipykernel, nbclient
```

Dashboard cần thêm nhóm `report`:

```bash
uv sync --locked --group report                     # jinja2
```

### Tái lập sandbox smoke tới dashboard

Fixture `sandbox/scenarios.json` mô tả các hành động kiểm thử; nó không chứa log ứng dụng dựng sẵn.
Runner khởi động ứng dụng loopback, gọi endpoint login/MFA/export, chuẩn hóa log được ứng dụng
sinh ra bằng pipeline `events`, rồi tạo dashboard HTML từ output chuẩn hóa. Chạy từ thư mục gốc:

```powershell
uv sync --locked --only-group dev
uv run --locked --only-group dev python sandbox/run_smoke.py
```

Run ID, kết quả kiểm tra và đường dẫn dashboard mới nhất được ghi trong
[`reports/sandbox_smoke.md`](reports/sandbox_smoke.md). Log thô, ground truth và output nằm trong
`data/` cục bộ và không cần đưa vào Git.

CI chạy cùng lệnh kiểm thử từ thư mục gốc với `--project` trỏ tới thư mục này.

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `contracts/` | Data contract, label registry, mapping schema và privacy policy; xem [contracts/README.md](contracts/README.md) |
| `mappings/` | Source mapping theo nguồn; xem [mappings/README.md](mappings/README.md) |
| `data/` | Dữ liệu local, không commit; xem [data/README.md](data/README.md) |
| `research/datasets/datasheets/` | Đánh giá từng dataset |
| `research/holdout_rules.md` | Quy tắc chia development/holdout và cross-validation |
| `research/scenarios/catalog.yaml` | Kịch bản rủi ro, đối chứng hợp lệ và signal inventory trỏ tới contract |
| `docs/` | Quy trình làm việc; xem [docs/guides/workflow.md](docs/guides/workflow.md) |
| `notebooks/` | Notebook phân tích |
| `src/absg_data/` | Package pipeline batch, snapshot, feature và công cụ EDA dùng chung |
| `reports/` | Báo cáo; template báo cáo EDA ở `reports/eda/_template.md` |
| `tests/` | Kiểm tra tính nhất quán giữa contract, mapping, policy và registry |

## Thiết kế pipeline

Pipeline dùng Python, DuckDB và Parquet trên filesystem local. Hai tác vụ dùng chung
reader, mapping, HMAC, validation, batch và checkpoint:

| Tác vụ | Đầu vào bổ sung | Kết quả |
|---|---|---|
| `research` | Label registry, contract nhãn, quy tắc holdout đã đăng ký | Snapshot development/holdout, annotation tách riêng |
| `events` | Chỉ cần đặc tả nguồn, mapping, contract event và privacy policy | Snapshot sự kiện của một resource, phục vụ các tác vụ hệ thống |

`research` là mặc định để giữ tương thích với các lệnh và notebook hiện có.
`events` không đọc nhãn hoặc holdout và không thay con trỏ nghiên cứu.
Hai tác vụ là hai lựa chọn thực thi; không bắt buộc chạy cả hai hoặc tạo hai bản sao dữ liệu.

| Package / module | Trách nhiệm |
|---|---|
| `ingestion/specifications.py` | Đặc tả nguồn `SourceSpec`, độc lập với nhãn và quy tắc nghiên cứu |
| `ingestion/readers.py` | CSV/gzip, JSONL và inventory gồm nhiều artifact bất biến |
| `ingestion/mapping.py` | Kiểm tra khả năng thực thi mapping; biên dịch chuyển đổi và HMAC |
| `ingestion/timestamps.py` | Chuyển timestamp có bằng chứng sang UTC; giữ tọa độ thời gian nguồn cho phân tích |
| `ingestion/validation.py` | Các điều kiện schema dùng chung cho DLQ và kiểm tra toàn snapshot |
| `jobs/batch_run.py` | Sở hữu vòng đời batch: xác minh đầu vào, khóa, plan, lời gọi compiler và thực thi; gốc của fingerprint resume |
| `jobs/batches.py` | Chuẩn bị nguồn, bảng batch trong work database, chia batch và checkpoint; kết hợp ingestion với research |
| `ingestion/contract_checks.py`, `jobs/snapshot_checks.py` | Schema một lần quét, duplicate chia phần theo hash và ranh giới CV từ tần suất |
| `jobs/ingest.py` | Gọi vòng đời batch, rồi kiểm tra snapshot, đối soát và phát hành |
| `storage/` | `layout.py`: ranh giới vùng dữ liệu; `files.py`: ghi nguyên tử và khóa writer; `snapshots.py`: xác minh và phát hành snapshot; `provenance.py`: bằng chứng của run (phiên bản runtime, Git, bản sao mã nguồn) |
| `research/` | `specifications.py`: `ResearchSpec`; `annotations.py`: nhãn; `splitting.py`: chia tập; `preparation.py`: curated và protocol; `intake_checks.py`: kiểm tra đầu vào nghiên cứu |
| `research/features.py`, `research/feature_validation.py` | Feature hồi cứu và kiểm chứng độc lập |
| `eda/` | `results.py`: ghi nhận và kiểm tra kết quả; `tables.py`, `plots.py`: hiển thị bảng và hình |
| `jobs/publish.py` | Công bố kết quả EDA đã validate và lineage đã ghim thành mart theo [eda_marts](contracts/eda_marts.odcs.yaml) |
| `dashboard/` | `marts.py`: mở mart sau khi kiểm SHA; `views.py`: view model theo panel; `render.py`, `templates/`: HTML tĩnh |
| `infrastructure/` | `configuration.py`: đọc YAML; `database.py`: DuckDB và SQL |
| `cli.py`, `__main__.py` | Tiếp nhận tham số dòng lệnh và gọi pipeline |

Các package dùng import tuyệt đối; `__init__.py` chỉ mô tả package, không nạp hàng loạt
module hoặc mở dữ liệu khi import. `storage` không phụ thuộc vào quy tắc nghiên cứu;
mapping và reader không phụ thuộc vào nhãn. `jobs/batch_run.py` và `jobs/batches.py` gọi
phần nghiên cứu khi chọn `purpose=research`; các module `ingestion` không import `research`
hoặc `jobs`. Phụ thuộc chỉ đi một chiều
`infrastructure` ← `storage` ← các module reader/mapping ← `research` ← batch/job ← `cli`.
`dashboard` chỉ đọc mart, phụ thuộc `infrastructure`, `storage` và hằng số hiển thị của `eda`;
không module nào phụ thuộc ngược vào nó.

`declaration.py` chỉ giữ các tên đặc tả cũ để tương thích với code bên ngoài.
Code và notebook trong dự án dùng đường dẫn module mới, ví dụ:

```python
from absg_data.jobs.ingest import ingest
from absg_data.storage.snapshots import resolve_snapshot, development_files
from absg_data.eda import results as eda, plots
```

Phép đo EDA nằm trong notebook; thay đổi tổ chức package không di chuyển các phép đo đó.
Lệnh batch là `absg-data` hoặc `python -m absg_data`; phần nghiên cứu chạy bằng
`python -m absg_data.research`, EDA bằng `python -m absg_data.eda`.
Đường dẫn import phẳng trước đây cần đổi sang module sở hữu tương ứng trong bảng trên.
Manifest và đường dẫn dữ liệu giữ nguyên; run đang dở từ phiên bản code cũ cần bắt đầu
bằng run ID mới vì fingerprint mã nguồn đã thay đổi.

## Cài và chạy package

```sh
uv sync --locked
uv run --locked absg-data --help
```

Package có thể build thành wheel bằng `uv build --wheel`. Dependency mặc định chỉ
gồm những thư viện pipeline cần; notebook dùng thêm nhóm `analysis`. Thư viện của thành
phần khác (ví dụ dịch vụ gateway) chỉ khai báo khi có code dùng chúng:

```sh
uv sync --locked --group analysis
```

Ví dụ chuẩn hóa một resource hệ thống, sau khi cấu hình khóa theo [data/README.md](data/README.md):

```sh
uv run --locked absg-data --root . --purpose events --mapping mappings/<source_id>/<resource>.yaml --temp-dir <restricted-temp-dir>
```

`--input` chỉ định artifact thay cho đường dẫn mặc định; `--csv` là tên tương thích cũ.
Input vẫn phải khớp fingerprint đã đăng ký. Khi nguồn là inventory, pipeline đọc đúng
danh sách artifact trong manifest và không chấp nhận thay thế bằng một file đơn lẻ.
Contract, mapping và manifest nguồn là cấu hình có version nằm dưới `--root`,
không được tự tạo hoặc suy đoán từ dữ liệu khi chạy wheel.

## Mart và dashboard

Notebook EDA là nơi đo; `jobs/publish.py` công bố kết quả completed ở chế độ full cùng lineage
(ingest → curated → preregistration) thành các bảng Parquet dạng dài theo
[eda_marts](contracts/eda_marts.odcs.yaml). Mỗi lần publish là một thư mục bất biến
`<outputs>/marts/eda/<run_id>/` có manifest; `<outputs>/marts/current/eda.json` trỏ tới bản mới nhất.
Cùng input, contract và code thì publish trả lại bản hiện có. Kết quả đang chạy hoặc chạy mẫu
được ghi vào `excluded` kèm lý do. Mart chỉ chứa số tổng hợp, không có số dương theo nhãn
của holdout.

```sh
uv run --locked --group report python -m absg_data.jobs.publish --root .
uv run --locked --group report python -m absg_data.dashboard --root . --out reports/dashboard/index.html
```

Dashboard là một file HTML tự chứa, không script và không gọi mạng. BI, database hoặc data lake
dùng trực tiếp các bảng Parquet của mart; schema của chúng là contract, không phải code dashboard.

## Giới hạn thực thi

Mỗi run xử lý một đầu vào hữu hạn: file cố định hoặc inventory đã đăng ký. Checkpoint
cho phép dùng lại batch đã ghi; khi resume, pipeline vẫn chuẩn bị và kiểm tra lại nguồn.
Đây chưa phải consumer liên tục của Kafka hay cơ chế incremental tự khám phá file mới.

Snapshot bộ dữ liệu có thể ghép tham chiếu tới nhiều resource của cùng nguồn mà
không sao chép Parquet. Cấu trúc và cách phát hành nằm trong [data/README.md](data/README.md).
Các snapshot nghiên cứu cũ vẫn được đọc theo phiên bản manifest đã phát hành.
Feature hiện có phục vụ batch/replay hồi cứu; hỗ trợ timestamp native trong ingest
không tự biến phép tính feature thành một dịch vụ chấm điểm online.

### Kiểm tra snapshot lớn và resume

Plan v3 ghim SHA-256 của bao đóng import tĩnh của `jobs.batch_run`, gồm cả lời gọi
compiler và việc chọn tham số thực thi, cùng input, đặc tả, runtime và khóa.
Nguồn, khóa và tham số thực sự dùng được xác minh và ghi vào plan ngay trong vòng đời
batch này. Khi đọc cache Parquet, plan ghim cả SHA-256 của file cache; đổi nội dung cache
hoặc chuyển giữa cache và CSV sẽ bị từ chối khi resume, dù file nguồn gốc không đổi.
`jobs.ingest`, `jobs.snapshot_checks` và `ingestion.contract_checks` nằm ngoài
bao đóng: sửa riêng kiểm tra sau batch không làm mất checkpoint; sửa module trong
bao đóng vẫn bị từ chối. Plan v1/v2 bị từ chối và cần run ID mới; không sửa plan cũ
để ép dùng lại checkpoint.
`code/` và `code.json` giữ code lần thử đầu; nếu code khi hoàn tất khác bản đó,
manifest có thêm `code_at_completion` trỏ tới bản lưu dưới `code-final/`.

Ingest kiểm tra duplicate từng phần có cùng hash khóa, kiểm tra chỗ tạm từ metadata
Parquet trước khi ghi phần, rồi dọn scratch. Ranh giới CV dùng tần suất timestamp
và vẫn giữ quy tắc half-up. `--max-temp-size 40GB` đặt trần spill tường minh;
không truyền thì giữ mặc định DuckDB. Tham số tài nguyên này không nằm trong plan.
Log `step_started`, `step_finished`, `step_failed` có tên bước, thời gian và dung
lượng trống; `failure.json` ghi bước lỗi bên trong cùng, không ghi message engine.
