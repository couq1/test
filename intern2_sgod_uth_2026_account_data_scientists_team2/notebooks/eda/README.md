# Notebook EDA

Thư mục này chứa notebook kiểm tra chất lượng dữ liệu, khám phá hành vi và đánh giá
feature theo từng nguồn. Notebook là bản gốc của EDA: mở ra phải thấy đầy đủ bảng số liệu
và hình bắt buộc của mọi mục. `reports/eda/<source_id>/report.md` chỉ tóm tắt từ notebook
và thêm phần diễn giải, quyết định của người làm EDA.

[Workflow](../../docs/guides/workflow.md) quy định thứ tự và điều kiện thực hiện.
[Template EDA](../../reports/eda/_template.md) quy định phép đo, ngưỡng, cấu trúc
JSON và nội dung báo cáo. README này hướng dẫn tổ chức và chạy notebook.

Kiểm tra kết quả và hình phát sinh `eda.ResultValidationError` (thuộc `ValueError`)
khi cấu trúc, mẫu số hoặc độ phủ hình không hợp lệ. Các kiểm tra này vẫn hoạt động
khi Python chạy với `-O`.

## Cấu trúc thư mục

Mỗi nguồn dùng một thư mục với `source_id` khớp manifest. Cấu trúc dự kiến:

```text
notebooks/eda/
├── README.md
└── <source_id>/
    ├── 01_structure_quality.ipynb
    ├── 02_behavior.ipynb
    └── 03_features.ipynb
```

Thư mục EDA dùng một README chung này. Đặc điểm và giới hạn của từng nguồn được
ghi trong datasheet, manifest, protocol, feature spec và ô markdown đầu notebook.

Chỉ tạo và thực hiện notebook khi đã có đầu vào của giai đoạn tương ứng.
Sự hiện diện của tệp notebook không xác nhận giai đoạn đó đã hoàn thành.

## Các giai đoạn

| Notebook | Mục đích | Đầu vào và điều kiện chạy |
|---|---|---|
| `01_structure_quality.ipynb` | Phần A: kiểm kê file, schema, thực thể, dữ liệu thiếu, tính hợp lệ, thời gian và độ bao phủ | Manifest, datasheet và quy tắc holdout đã có; đọc toàn bộ dữ liệu nguồn trong `landing/` và nhãn liên quan trong `labels/`. Thực hiện tại B5 của workflow |
| `02_behavior.ipynb` | Phần B: khám phá hành vi, quan hệ thực thể, chuỗi thao tác và độ ổn định | Các bước B5–B9 đã hoàn thành; snapshot development đã publish và khung đánh giá C1 đã commit. Chỉ phân tích thời gian trong giới hạn A6.9 |
| `03_features.ipynb` | Phần C: đo khả năng tính, phân phối, tính trùng lặp, độ ổn định và tính đúng tại thời điểm chấm của feature | Snapshot development, feature spec và mã tính feature trong `src/` đã có. Notebook gọi cùng mã dùng cho chấm điểm |

Phần A có đủ các mục A1.1–A9 theo phiên bản template (44 mục từ template 1.1.0), kể cả mục không áp dụng hoặc chưa đo được có lý do.

Với nguồn có nhiều loại log, phần A kiểm kê toàn bộ resource đã đăng ký. Phần B/C
phân tích những resource có mapping và snapshot development tương ứng; khai báo
rõ phạm vi trong notebook và metadata lần chạy. Phép đo cần resource chưa được
chuẩn hóa ghi `not_measured` kèm đầu vào còn thiếu. Khả năng phân tích khoảng cách,
chu kỳ hoặc ngày lịch phải theo datasheet và kết quả A6.9 của chính nguồn đó.

### Áp dụng cho từng nguồn

Các nguồn dùng chung câu hỏi kiểm tra của template, cấu trúc kết quả, quy tắc
privacy và các hàm hỗ trợ. Nội dung phân tích phải được xây dựng theo ngữ nghĩa
của từng nguồn. Số lượng file không đủ để quyết định dùng lại toàn bộ notebook.

Khi triển khai EDA cho một nguồn mới:

1. Xác định mỗi bản ghi biểu diễn sự kiện gì, các thực thể và khóa nào có thể
   liên kết, timestamp cho phép phân tích đến mức nào, nhãn có ý nghĩa gì.
2. Với 01, viết phần đọc và kiểm tra schema, khóa, giá trị hợp lệ, quan hệ giữa
   các file và đối chiếu công bố theo manifest và datasheet của nguồn đó.
3. Với 02, chọn các phép đo hành vi có đủ bằng chứng từ snapshot development
   đã chuẩn hóa. Không suy ra phiên, thiết bị, nhóm tài khoản hoặc hành động
   mà nguồn không quan sát được.
4. Với 03, khai báo feature phù hợp trong feature spec và dùng mã tính trong
   `src/`. Chỉ dùng lại công thức khi ý nghĩa đầu vào, đơn vị, cửa sổ lịch sử
   và thời điểm dữ liệu được phép sử dụng tương thích với nguồn mới.

Notebook hiện có là tài liệu tham khảo về cách tổ chức và thực hiện phép đo;
không chỉ sao chép rồi đổi đường dẫn hoặc tên cột. Mỗi mục phải có số liệu và
hình theo template khi áp dụng được. Mục không áp dụng ghi `not_applicable`
kèm lý do; mục có thể áp dụng nhưng còn thiếu đầu vào ghi `not_measured`
kèm điều kiện còn thiếu.

## Chuẩn output chung của 01, 02, 03

Mọi notebook dùng module [`absg_data.eda.results`](../../src/absg_data/eda/results.py), nên có cùng dạng output:

| Thành phần | Quy định |
|---|---|
| Ô đo của mỗi mục | Tiêu đề markdown theo mã mục → `with measure("<mã>")` → bảng số liệu hiển thị đầy đủ (bảng dài cuộn trong khung) → hình bắt buộc nếu template có dòng "Hình" → dòng trạng thái của mục |
| Hình | matplotlib, theme và bảng màu chung (`eda.apply_theme`); tiêu đề nêu kết luận; chân hình ghi tổng thể, mẫu số và `run_id`. Hiển thị trong notebook và lưu PNG cùng lúc (`RUN.figure`) |
| Cuối notebook | `RUN.finish()`: kiểm tra JSON, rồi hiển thị tổng quan số mục theo trạng thái, bảng trạng thái mọi mục và bảng flags |
| Tệp đi kèm | `results_<a\|b\|c>.json` và `figures/<run_id>/*.png`, sinh từ cùng phép đo đã hiển thị |

Phép đo nằm trong notebook; module dùng chung ghi, hiển thị và kiểm tra kết quả,
đồng thời cung cấp phép tổng hợp dùng để vẽ. Giai đoạn A dùng `pass`/`deviation`;
B/C dùng `measured`, còn vấn đề cần xem xét nằm trong `flags`. Mọi mục được yêu cầu
phải được thực hiện hoặc ghi lý do bỏ qua trước khi run được đánh dấu hoàn tất.
Histogram và ECDF có bảng số liệu riêng trong JSON; ECDF được tính từ tần suất giá trị,
không cộng dồn bin histogram. Khi lược bớt bước hiển thị, hình ghi rõ độ phân giải.
Code notebook có thể đã được cập nhật sau lần chạy official: chỉ `run_id`, checksum
và mã lưu trữ của lần chạy đó xác nhận kết quả, không suy từ code hiện tại.
Phần B và C chỉ đọc development; các so sánh theo nhãn thuộc tác vụ phân tích signal
riêng theo workflow.

## Chuẩn bị môi trường

Chạy các lệnh từ thư mục dự án chứa [pyproject.toml](../../pyproject.toml)
và [uv.lock](../../uv.lock). Dùng phiên bản Python trong
[.python-version](../../../.python-version) ở gốc repository.

```sh
uv sync --locked --group analysis
```

Lệnh trên cài dependency chính và nhóm `analysis`, gồm kernel Jupyter và công cụ
thực thi notebook. Trong IDE, chọn Python interpreter của `.venv` làm kernel.
Với trình đọc notebook khác, dùng cùng môi trường này.

Dữ liệu đầu vào phải có sẵn tại đường dẫn manifest đăng ký. Chuẩn bị đủ dung lượng
cho cache và tệp tạm của bộ xử lý; notebook không tự tải dữ liệu.

## Cách chạy

1. Đọc datasheet, quy tắc holdout và phần tương ứng của template trước khi chạy.
2. Mở notebook và đặt thư mục làm việc tại gốc dự án hoặc thư mục chứa notebook.
   Đường dẫn dữ liệu được xác định từ gốc dự án; không ghi đường dẫn tuyệt đối của
   máy cá nhân vào mã.
3. Kiểm tra ô tham số đầu notebook: phạm vi dữ liệu, chế độ đầy đủ hoặc mẫu,
   phương pháp lấy mẫu, seed nếu có, cùng giới hạn bộ nhớ và số luồng.
4. Chọn **Restart & Run All** rồi lưu notebook kèm output; hoặc chạy không giao diện
   (khuyến nghị cho lần chạy toàn nguồn dài), lệnh này luôn lưu output vào notebook, kể cả khi
   một ô lỗi:

   ```powershell
   $env:PYTHONPATH = 'src'
   .venv\Scripts\python.exe -m absg_data.eda notebooks/eda/<source_id>/01_structure_quality.ipynb
   ```

   Notebook phải chạy được với kernel mới, không phụ thuộc biến còn lại từ lần trước.
   Notebook lưu không có output không được coi là đã hoàn thành.
5. Kiểm tra trạng thái lần chạy, từng mục đo và các flags trong JSON. Nếu chạy mẫu,
   chỉ dùng kết quả để kiểm tra mã; chạy lại trên phạm vi đầy đủ trước khi chốt báo cáo.
6. Ghi tệp kết quả và `run_id` được sử dụng vào báo cáo. Bổ sung nhận xét,
   giới hạn, phát hiện và quyết định xử lý vào `report.md`.

Tên tham số và cách lấy mẫu được khai báo trong từng notebook. Chế độ mẫu phải lưu
kết quả riêng và nêu rõ tổng thể đã đọc; không thay thế bằng số liệu toàn nguồn.
Với phần B và C, phạm vi đầy đủ là snapshot development, không bao gồm holdout.

### Cấu hình đường dẫn và tài nguyên

| Cấu hình | Ý nghĩa |
|---|---|
| `ABSG_INPUT_ROOT` | Gốc dữ liệu đầu vào; mặc định `data/` của dự án |
| `ABSG_OUTPUT_ROOT` | Gốc artifact pipeline; mặc định `data/` của dự án |
| `ABSG_DUCKDB_TEMP` | Nơi lưu cơ sở dữ liệu làm việc và tệp spill, nếu notebook hỗ trợ |
| `ABSG_DUCKDB_MEMORY`, `ABSG_DUCKDB_THREADS` | Giới hạn bộ nhớ DuckDB và số luồng, nếu notebook hỗ trợ |
| `ABSG_PREREG_RUN_ID` | Run cố định protocol, audit và lineage mà notebook B/C yêu cầu |

Giữ cùng cấu hình input/output khi chuẩn hóa dữ liệu và chạy EDA. Bộ nhớ DuckDB
không phải tổng RAM của tiến trình; cache và tệp spill cần đủ dung lượng riêng.
Khả năng tái sử dụng cache phụ thuộc fingerprint, số dòng và schema mà notebook
kiểm tra. Giữ cache hợp lệ để chạy lại; cache có tên cột cũ cần được đối chiếu với
reader trước khi truyền cho pipeline.

Tên tham số lấy mẫu và độ phân giải hình được khai báo trong notebook. Khi có
`ABSG_EDA_SAMPLE_ROWS` hoặc `ABSG_EDA_PLOT_DPI`, dùng đúng ý nghĩa tại ô cấu hình;
không mặc định mọi notebook đều hỗ trợ chúng. Tăng dpi hoặc số phân đoạn làm tăng
dung lượng notebook; kiểm tra giới hạn tệp 10 MB của repository khi commit output.

01 đọc dữ liệu nguồn nên không cần khóa HMAC. B7 dùng khóa hiện có theo privacy
policy để chuẩn hóa; 02–03 đọc dữ liệu đã chuẩn hóa nên không cần giá trị khóa.
Protocol và audit dùng cho B/C phải thuộc đúng nguồn và snapshot đang phân tích.
API `absg_data.research.preparation.freeze` nhận `protocol_path` và `audit_path` khi cần chọn
tài liệu theo nguồn; các tham chiếu được cố định trong manifest preregistration.

### Import code dùng chung

Notebook theo chuẩn mới tự thêm `src/` của dự án vào `sys.path` ở ô đầu, nên mở trực tiếp
trong IDE là chạy được. Notebook dạng cũ cần kế thừa `PYTHONPATH` từ tiến trình khởi chạy
IDE/Jupyter. Ví dụ PowerShell từ gốc team2:

```powershell
$env:PYTHONPATH = Join-Path (Get-Location).Path 'src'
# Mở IDE/Jupyter từ phiên shell này, rồi chọn Python trong .venv.
```

Notebook không cài dependency hoặc thay môi trường. Máy chạy cần các nhóm
dependency `dev` và `analysis`; không sync lại môi trường đang có tác vụ khác.
Với pipeline CLI, dùng cùng thiết lập import và interpreter đã chọn:

```powershell
& .\.venv\Scripts\python.exe -m absg_data --help
& .\.venv\Scripts\python.exe -m absg_data.research.features --help
```

Tham số run, bộ nhớ và input được khai báo trong ô đầu notebook. Không dùng mẫu
thay số đo đầy đủ; không sửa snapshot để chạy lại notebook.

## Đầu vào và đầu ra

Các đường dẫn dưới đây tính từ gốc dự án:

| Đường dẫn | Vai trò |
|---|---|
| `data/sources/<source_id>.yaml` | Manifest: định danh nguồn, resource, định dạng và checksum đối chiếu |
| `research/datasets/datasheets/<source_id>.md` | Ngữ nghĩa trường, phạm vi quan sát và các điểm cần kiểm chứng |
| `research/holdout_rules.md` | Quy tắc chia tập và điều kiện kiểm tra tại A3.6 |
| `research/protocols/<source_id>.md` | Protocol được chọn và cố định cho lần chạy B/C |
| `research/feature_specs/<source_id>.yaml` | Định nghĩa feature, cửa sổ lịch sử, cutoff và xử lý thiếu mà notebook sử dụng; `research/feature_dictionaries/<source_id>.md` sinh từ đây |
| `data/cache/<source_id>/` | Bản chuyển định dạng của dữ liệu nguồn; có cùng mức bảo vệ với `landing/` |
| `data/development/<source_id>/` | Snapshot đã publish dùng cho phần B và C |
| `reports/eda/<source_id>/results_a.json` | Kết quả phần A; phần B và C dùng `results_b.json`, `results_c.json` |
| `reports/eda/<source_id>/results_a.sample.json` | Kết quả chạy mẫu; áp dụng hậu tố `.sample.json` tương tự cho B và C |
| `reports/eda/<source_id>/figures/<run_id>/` | PNG của các hình bắt buộc, tên `<mã mục>_<tên>.png`; hình chạy mẫu lưu ở `figures_sample/` |
| `reports/eda/<source_id>/report.md` | Một báo cáo cho cả ba giai đoạn, gồm Phát hiện và Data Quality Log |

Mã phép đo EDA nằm trực tiếp trong notebook, được chia thành các ô theo mục của
template. Các hàm hỗ trợ có thể được định nghĩa trong notebook; logic tính feature
dùng lại từ `src/` theo feature spec. Không phụ thuộc script sinh notebook để thực thi.

Các tiện ích dùng chung nằm trong `absg_data.eda`, `absg_data.eda.tables` và `absg_data.eda.plots`:
ghi/kiểm tra kết quả, khai báo cột và vẽ từ bảng tổng hợp. Hàm vẽ không truy vấn dữ liệu.
Notebook gọi phép đo và hàm vẽ ngay tại từng mục; không kích hoạt vẽ ngầm khi ghi bảng.
Bảng, JSON và hình dùng cùng kết quả tổng hợp, cùng đơn vị và bộ lọc. Các trường chưa tính
không được tự điền `null` để làm đủ cấu trúc.

## Kết quả JSON và báo cáo

Tuân theo quy định JSON trong comment cuối [template EDA](../../reports/eda/_template.md):

- JSON lưu metadata lần chạy, phạm vi, tham chiếu, resource, phép đo, artifact và `flags`.
  Số liệu giữ đúng kiểu, đơn vị và mẫu số; tỷ lệ lưu chưa làm tròn. Nhãn trình bày và
  việc làm tròn hai chữ số thập phân thuộc báo cáo.
- `run.execution_status` mô tả thực thi: `running`, `completed`, `failed`.
  `completed` xác nhận đã xử lý các mục được yêu cầu; dữ liệu vẫn có thể có kết quả
  `deviation`, `not_applicable` hoặc `not_measured`.
- JSON 1.1.0 lưu yêu cầu bảng/hình của template trong `run.requirements`. Mục thiếu hình
  bắt buộc hoặc C2 thiếu thống kê/hình của một phân đoạn không được hoàn tất. Notebook
  đã sửa code cần chạy lại trước khi dùng làm bằng chứng; không giữ output của code cũ.
- Mỗi flag do code phát hiện có mã ổn định và đúng một dòng trong Data Quality Log.
  Giữ nguyên số lượng và mẫu số của flag. Diễn giải, giả định và quyết định xử lý
  do người làm EDA viết trong báo cáo; vấn đề phát hiện thủ công dùng mã `M1`, `M2`, …
- Kết quả được lưu sau từng mục bằng tệp tạm rồi thay thế tệp đích. Khi bị lỗi,
  giữ các mục đã đo và thông báo lỗi an toàn. Khi chuyển cấu trúc JSON cũ sang
  phiên bản mới, giữ bản gốc và chỉ gán phiên bản mới sau khi kiểm tra đầy đủ.

Hoàn thành một giai đoạn cần cả notebook chạy từ đầu đến cuối, kết quả có thể truy vết
và báo cáo đã được rà soát theo điều kiện của workflow.

## Bảo vệ dữ liệu

Tuân theo [privacy spec](../../contracts/privacy_spec.md). Phần A là tác vụ intake:
chỉ xuất thống kê tổng hợp, token phân loại được phép và số đếm nhãn dương theo
template. Không xuất định danh gốc, nội dung tự do, so sánh nhóm theo nhãn hoặc
thống kê hành vi từng thực thể.

Không đưa dữ liệu nguồn, cache, secret hoặc bản ghi holdout vào Git hay output
notebook được chia sẻ. Rà soát cả bảng, biểu đồ, đường dẫn và thông báo lỗi trước
khi chia sẻ kết quả. Không tự gán múi giờ, thời điểm khả dụng hoặc ngữ nghĩa nhãn
khi nguồn chưa cung cấp bằng chứng.
