# Team 1 - Account Behavior Security Gateway

Thư mục làm việc của Team 1 cho bài toán phát hiện và cảnh báo bất thường hành vi
tài khoản. Quy trình Git, commit và PR theo [CONTRIBUTING.md](../CONTRIBUTING.md).

## Trạng thái

Team 1 hiện có môi trường phát triển, metadata/datasheet IAM-UEBA và kiểm
tra giao diện tối thiểu của `account_security.account_events` v0.3.0. Chưa có package
mã nguồn, pipeline, feature, detector, API hoặc model đã huấn luyện.

Data contract, source registry, privacy policy, mapping và adapter do Team 2 sở hữu.
Team 1 đọc contract để kiểm tra tương thích nhưng không sửa hoặc sao chép contract.

## Cài đặt và kiểm tra

Cần Python 3.12 và [uv](https://docs.astral.sh/uv/) (CI dùng `uv==0.13.8`). Chạy trong thư mục này:

```bash
uv sync --locked --group dev                    # cài thư viện và công cụ kiểm tra theo uv.lock
uv run --locked --group dev python -m pytest    # cùng lệnh CI chạy
uv run --locked --group dev python -m mypy tests
```

## Quản lý thư viện

- Thêm thư viện cho mã nguồn: `uv add <tên>`; công cụ kiểm tra: `uv add --group dev <tên>`.
- Commit `pyproject.toml` và `uv.lock` trong cùng commit, loại `build(deps): ...`.
- Không thêm thư viện chỉ phục vụ thử nghiệm cá nhân vào dependencies chung.

## Cấu trúc

| Đường dẫn | Nội dung |
|---|---|
| `data/sources/` | Metadata nguồn đề xuất phục vụ nghiên cứu, chưa phải registry canonical |
| `research/datasets/datasheets/` | Đánh giá mức phù hợp và giới hạn của dataset |
| `tests/test_setup.py` | Kiểm tra Python, lockfile và metadata dự án |
| `tests/test_team2_contract.py` | Xác nhận ID, version và các field Team 1 cần từ contract Team 2 |

## Phạm vi chưa triển khai

- Chưa có mã detector đọc `landing/`, raw identifier, label hoặc holdout.
- Chưa coi IAM-UEBA là nguồn đã tích hợp cho đến khi mapping, adapter, standardized
  snapshot và run manifest được hai team thống nhất và triển khai.
- Chưa triển khai Kafka/API/dashboard hoặc mô hình deep learning.
- Không công bố precision/recall trên IAM-UEBA vì nguồn không có ground truth sự cố.

Không commit dữ liệu thật, khóa HMAC hoặc model; xem mục *Quy định về dữ liệu và bảo
mật* trong CONTRIBUTING.
