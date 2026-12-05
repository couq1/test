# Dữ liệu của dự án

Tài liệu này quy định vị trí lưu trữ, luồng xử lý và các nguyên tắc sử dụng dữ liệu trong dự án **Account Behavior Security Gateway (ABSG)**. Mục tiêu là bảo vệ dữ liệu, hạn chế data leakage và bảo đảm kết quả nghiên cứu có thể kiểm chứng.

## 1. Cấu trúc lưu trữ

```text
data/
├── landing/<source_id>/                 # Dữ liệu nguồn chưa xử lý; file nén đọc trực tiếp được thì giữ nguyên
├── cache/<source_id>/                   # Bản chuyển định dạng của landing (ví dụ Parquet); quyền như landing
├── events/<source_id>/<resource>/snapshots/<run_id>/ # Sự kiện chuẩn hóa của nhánh hệ thống
├── development/<source_id>/
│   ├── standardized/                    # Sự kiện theo Data Contract chung
│   ├── curated/                         # Timeline và dữ liệu tổng hợp
│   ├── features/                        # Đặc trưng hành vi
│   └── dlq/                             # Bản ghi không đạt kiểm tra hợp lệ
├── labels/<source_id>/                  # Ground truth và bằng chứng; truy cập hạn chế; answer key CERT dùng chung ở labels/cert/
├── holdout/<source_id>/                 # Danh sách thành viên holdout; quy tắc ở research/holdout_rules.md
├── sandbox_runs/<run_id>/              # Log được ứng dụng sandbox tạo ra
├── runs/<run_id>/manifest.json         # Metadata từng lần chạy pipeline
├── sources/                            # Metadata của từng nguồn dữ liệu: xuất xứ, phiên bản và checksum
└── README.md                           # File này
```
**Lưu ý:** Đây là cấu trúc đích. Chỉ tạo thư mục khi cần. `labels/` và `holdout/` cần **phân quyền truy cập**; đặt tên thư mục không tự tạo bảo mật.

## 2. Nguồn dữ liệu

Thông tin của từng nguồn (xuất xứ, release, giấy phép, checksum) nằm trong manifest; đánh giá mức phù hợp nằm trong datasheet.

| `source_id` | Manifest | Datasheet |
| --- | --- | --- |
| `ait_lds` | [ait_lds.yaml](sources/ait_lds.yaml) | [ait_lds.md](../research/datasets/datasheets/ait_lds.md) |
| `cert_r4.2` | [cert_r4.2.yaml](sources/cert_r4.2.yaml) | [cert_r4.2.md](../research/datasets/datasheets/cert_r4.2.md) |
| `cert_r5.2` | [cert_r5.2.yaml](sources/cert_r5.2.yaml) | [cert_r5.2.md](../research/datasets/datasheets/cert_r5.2.md) |
| `lanl_cyber1` | [lanl_cyber1.yaml](sources/lanl_cyber1.yaml) | [lanl_cyber1.md](../research/datasets/datasheets/lanl_cyber1.md) |
| `rba` | [rba.yaml](sources/rba.yaml) | [rba.md](../research/datasets/datasheets/rba.md) |

Mỗi file khai báo trong manifest có `path` (tính từ `data/`), `sha256` và `size_bytes` của
đúng file đã tải về. Pipeline so sánh chính xác hai giá trị này trước khi đọc; `sha256` phải
viết chữ thường vì `Get-FileHash` trả chữ hoa:

```powershell
$file = 'data/landing/<source_id>/<file>'
"sha256: $((Get-FileHash -Algorithm SHA256 $file).Hash.ToLower())"
"size_bytes: $((Get-Item $file).Length)"
```

## Snapshot pipeline local

Sự kiện và annotation chuẩn hóa nằm trong `data/{development,holdout}/<source_id>/snapshots/<run_id>/`, ở các thư mục `standardized/`, `annotations/`, `dlq/`. Annotation có cùng membership với event, không được đọc bởi job feature. `data/labels/` giữ nhãn nguồn, không chứa bản ghi event chuẩn hóa.

Một con trỏ duy nhất `data/runs/current/<source_id>.json` trỏ tới manifest bất biến `data/runs/<run_id>/manifest.json` của cả hai vùng; consumer resolve một lần và cố định run. Chỉ thay con trỏ sau mọi kiểm tra, không ghi đè snapshot cũ. Snapshot không còn current vẫn là bằng chứng, không tự xóa.

Curated/feature là dẫn xuất development có run riêng: `data/development/<source_id>/{curated,features}/<run_id>/`; manifest riêng chỉ hoàn tất sau khi artifact ghi xong, không thay current B7. Timeline dùng thứ tự nguồn; bảng tài khoản có một dòng/account_key và event_count để đối soát, không phải feature tại mọi thời điểm. Các dòng thiếu khóa/thời gian vẫn ở snapshot cha và được đếm riêng; không tạo session giả.

### B8: grain và lineage

| Sản phẩm | Một dòng / khóa | Nội dung và giới hạn |
|---|---|---|
| `timeline.json` | Một định nghĩa view đã pin | Manifest cha và SHA, danh sách file chuẩn hóa development, điều kiện có `account_key`, thứ tự account/time nguồn/thứ tự vật lý trong file. Không sao chép event hoặc dựng thời gian khả dụng. |
| `account_summary.parquet` | Một `account_key`, khóa duy nhất | `event_count` trong đúng development cha; không chứa nhãn, baseline, vai trò hoặc feature tại mọi thời điểm. Parent và phạm vi nằm trong manifest dẫn xuất. |
| `quality.json` | Một hồ sơ đo của run | Missing/provenance development, đối soát summary và count cha; validation toàn nguồn chỉ dẫn lại manifest B7 và giữ nguyên phạm vi. |

Chỉ nhận dẫn xuất khi manifest tương ứng hoàn tất, không đọc bằng glob hoặc resolve
current lại. Giao diện snapshot này áp dụng cho pipeline mới; output cũ của các
nguồn khác chưa được tự di chuyển. Các đường dẫn ngoài snapshot trong cây tổng
quan phía trên không phải một output thứ hai của pipeline này.

### Khóa local của lần chạy

Khóa HMAC quyết định giá trị của mọi định danh đã bảo vệ (`account_key`, `device_key`...).
Chỉ ingest cần khóa; EDA phần A đọc dữ liệu gốc và notebook development đọc dữ liệu đã
bảo vệ nên đều không cần. Manifest ghi `key_version`, kế hoạch resume ghi mã kiểm tra khóa,
nên một số phiên bản phải luôn ứng với đúng một khóa.

Quy tắc trong nhóm:

- Mỗi người dùng một số phiên bản riêng (`K1`, `K2`, ...), không đặt cùng số cho hai khóa khác nhau.
- Mỗi nguồn chỉ do một người chạy ingest, nên mọi snapshot của nguồn đó dùng cùng một khóa.
  Không cần chia sẻ khóa giữa các nguồn vì contract không liên kết danh tính giữa nguồn độc lập.
- Không commit, không gửi khóa qua chat hoặc email. Mất khóa thì tạo phiên bản mới và chạy
  lại ingest của nguồn đó.

Tạo khóa một lần trên máy (32 byte ngẫu nhiên, đúng `min_bytes` của privacy policy), lưu
ngoài repo tại `%LOCALAPPDATA%/ABSG/keys/<phiên bản>.dpapi`, mã hóa bằng Windows DPAPI
CurrentUser; lệnh từ chối ghi đè khóa đã có:

```powershell
$version = 'K2'   # số phiên bản đã thống nhất cho người chạy
$dir = Join-Path $env:LOCALAPPDATA 'ABSG\keys'
$file = Join-Path $dir "$version.dpapi"
if (Test-Path $file) { throw "Khóa $version đã tồn tại; không ghi đè" }
New-Item -ItemType Directory -Force $dir | Out-Null
$bytes = New-Object byte[] 32   # RandomNumberGenerator::Fill không có trong Windows PowerShell 5.1
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes); $rng.Dispose()
$hex = -join ($bytes | ForEach-Object { $_.ToString('x2') })
ConvertTo-SecureString $hex -AsPlainText -Force | ConvertFrom-SecureString | Set-Content -NoNewline $file
```

Đọc lại bằng cùng tài khoản Windows để đặt môi trường cho pipeline; không in giá trị khóa:

```powershell
$version = 'K1'
$env:PSEUDONYM_KEY_VERSION = $version
$keyFile = Join-Path $env:LOCALAPPDATA "ABSG\keys\$version.dpapi"
$secureKey = Get-Content -Raw -LiteralPath $keyFile | ConvertTo-SecureString
Set-Item "env:PSEUDONYM_HMAC_KEY_$version" ([System.Net.NetworkCredential]::new('', $secureKey).Password)
```

### Chạy ingest (B7)

Mỗi lần chạy xử lý một mapping (`mappings/<source_id>/<resource>.yaml`); nhãn ngoài log của nguồn
được ghép theo registry. Điều kiện chặn (quy tắc chia tập đã commit, tỷ lệ DLQ, nhãn bị mất theo
bản ghi lỗi, dung lượng, snapshot mẫu) theo [contracts/README.md](../contracts/README.md) mục 6.

| Biến môi trường | Ý nghĩa | Mặc định |
|---|---|---|
| `ABSG_INPUT_ROOT` | Gốc của `landing/`, `labels/`, `cache/`; đường dẫn trong manifest nguồn tính từ đây | `data/` |
| `ABSG_OUTPUT_ROOT` | Gốc của `development/`, `holdout/`, `runs/`; manifest ghi đường dẫn tương đối với gốc này | `data/` |

Mọi job đọc snapshot (curate, feature, notebook) phải chạy với cùng `ABSG_OUTPUT_ROOT` của lần ingest.

Manifest và con trỏ mới dùng `schema_version: 2.0.0`: đường dẫn artifact và snapshot
cha tính từ `ABSG_OUTPUT_ROOT`; nguồn intake tính từ `ABSG_INPUT_ROOT`. Đường dẫn
đặc tả trong repo vẫn tính từ gốc dự án. Bản `1.0.0` đã phát hành dùng đường dẫn
từ gốc dự án và được đọc theo đúng quy ước cũ, không sửa file lịch sử hay đoán
đường dẫn dựa trên file nào tồn tại. Check record và JSON EDA có phiên bản riêng.

```powershell
# Từ thư mục team2, sau khi đặt khóa như trên
$env:PYTHONPATH = 'src'
$env:ABSG_OUTPUT_ROOT = 'C:\absg_data\outputs'   # khi ổ dự án không đủ chỗ
.venv\Scripts\python.exe -m absg_data --root . `
    --mapping mappings/lanl_cyber1/auth.yaml --temp-dir C:\absg_data\tmp `
    --run-id lanl-full-01 --memory 6GB --threads 4
```

- `--resume` dùng lại các batch đã ghi của cùng `--run-id` khi kế hoạch chạy (`plan.json`: mapping,
  nội dung contract/policy/registry, hash mã nguồn, fingerprint nguồn và nhãn, mốc cắt,
  phiên bản khóa và mã kiểm tra HMAC của khóa thực tế, kích thước batch, ngưỡng DLQ) không đổi;
  khác kế hoạch thì bị từ chối.
- Code lưu trữ cũng phải còn nguyên hash. Không lưu khóa HMAC vào kế hoạch; đổi khóa
  dù giữ tên phiên bản vẫn phải tạo run mới. Run dang dở từ trước khi có các ràng buộc
  này không được resume bằng code mới.
- `--limit N` tạo snapshot mẫu, không cập nhật con trỏ current.
- `--allow-uncommitted-rule` cho phép phát hành khi quy tắc chia tập chưa commit; manifest ghi lại
  trạng thái commit và SHA-256 của quy tắc.

## Snapshot sự kiện hệ thống

`--purpose events` ghi `standardized/` và `dlq/` dưới
`events/<source_id>/<resource>/snapshots/<run_id>/`. Nhánh này không tạo annotation,
development hoặc holdout. Con trỏ riêng:
`runs/current/resources/<source_id>/<resource>.json`.
`resolve_resource` và `resource_files` trong `absg_data.storage.snapshots` chỉ nhận đúng phạm vi này.

Các file trong `events/` vẫn là dữ liệu hạn chế; cấu hình quyền truy cập theo
privacy spec. Tác vụ EDA-B/C tiếp tục đọc development của nhánh nghiên cứu,
không tự đọc toàn bộ vùng `events/` thay thế holdout.

Nguồn sinh nhiều file đăng ký một inventory hữu hạn trong source manifest:

```yaml
resources:
  - resource: authentication
    artifacts:
      - path: landing/<source_id>/<sealed-file>
        sha256: <sha256-of-the-exact-file>
        size_bytes: <file-size>
```

Đây là mẫu cấu trúc, không phải cấu hình để chạy trực tiếp. Mapping v0.4.0 xác định
reader và schema chung của resource. Cache hiện có tiếp tục dùng cho đầu vào một
artifact; inventory không tự ghép hoặc đoán cache. Thêm file mới phải tạo run mới
với danh sách đầu vào đã cập nhật, không sửa snapshot cũ.

## Bộ dữ liệu gồm nhiều resource

`publish_dataset` tạo manifest chỉ chứa tham chiếu tới các resource snapshot đã
hoàn tất. Người gọi khai báo `required_resources`; thiếu resource bắt buộc thì
không phát hành. Mỗi resource xuất hiện đúng một lần. Các snapshot phải cùng
source, release, identity namespace, khóa HMAC thực tế và phiên bản event contract.
Thống kê coverage đi theo từng resource; không suy ra dữ liệu đầy đủ chỉ từ min/max timestamp.

```python
from pathlib import Path
from absg_data.storage.snapshots import publish_dataset, resolve_dataset

publish_dataset(
    root=Path("."), source_id="<source_id>", run_id="<dataset-run-id>",
    manifests=[Path("data/runs/<resource-run-id>/manifest.json")],
    required_resources=("<resource>",),
)
dataset, files_by_resource = resolve_dataset(Path("."), "<source_id>")
```

Đường dẫn trong ví dụ cần thay bằng run thật; khi đặt `ABSG_OUTPUT_ROOT` bên ngoài
project, truyền đường dẫn manifest dưới gốc output đó. Con trỏ bộ dữ liệu nằm ở
`runs/current/datasets/<source_id>.json`. Nó không thay con trỏ nghiên cứu hoặc
resource. Consumer cố định manifest bộ dữ liệu, xác minh checksum các thành viên
và tiếp tục dùng đúng các phiên bản đó khi resource có run mới.

Không ghép các dataset độc lập thành một lịch sử tài khoản. Cùng một hệ thống có
nhiều nguồn log chỉ chia sẻ namespace khi có bằng chứng chúng dùng cùng thực thể
và cùng quy tắc chuẩn hóa định danh.

## Khả năng chạy lại

Manifest mới ghi phiên bản runtime và archive các đặc tả đã dùng. Resume từ chối
thay đổi runtime/lockfile; thay code vẫn yêu cầu run mới theo quy tắc cũ. File
khóa writer trong `runs/locks/` do hệ điều hành quản lý, không chứa payload hay khóa HMAC.
Không xóa cache hoặc dữ liệu nguồn để áp dụng việc tổ chức lại package.

Trên Windows, nên đặt gốc output và thư mục tạm ngắn, như ví dụ B7 ở trên;
đường dẫn fixture hoặc snapshot lồng quá sâu có thể vượt giới hạn của thư viện I/O.
Đổi gốc output không thay đổi quy ước đường dẫn tương đối trong manifest.
