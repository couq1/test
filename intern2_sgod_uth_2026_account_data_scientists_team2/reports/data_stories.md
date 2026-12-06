# Data Stories — CERT r4.2

## DS-CERT-02: Ba event cùng account trong source-time replay

- **Câu hỏi:** Một chuỗi event device/file/web trông như thế nào trong development snapshot, và có thể kết luận gì về thứ tự?
- **Bằng chứng truy vết:** B7 development manifests ghim cho `http`, `device`, `file` (xem `data/runs/cert-r4.2-http-k2-01/manifest.json`, `cert-r4.2-device-k2-01/manifest.json`, `cert-r4.2-file-k2-01/manifest.json`). Các event chuẩn hóa cùng account token, không ghi token ra story:
  - `web_access`, source time `01/03/2011 08:11:04`, event `9678baeacb54d7d290aaf051e88c728a` (HTTP).
  - `device_connect`, source time `01/03/2011 08:12:46`, event `f154231bda5172b177f4f559f2424e94` (device).
  - `file_copy`, source time `01/03/2011 10:12:45`, event `4a25a2de582602bd7326b5716812763d` (file).
  - Artifact lineage: B run `cert_r4.2-B-20261205T174328Z-b65462e243cc`, population ghi rõ development-only; event IDs là HMAC identity IDs từ nguồn đã chuẩn hóa.
- **Giải thích:** các event có thứ tự source-time trong snapshot và có thể mô tả để điều tra. Dữ liệu cho thấy hành vi cùng account token; riêng chuỗi này không chứng minh liên hệ nhân quả hoặc bất thường.
- **Giải thích khác:** thiết bị/file hoạt động theo lịch công việc, cập nhật hệ thống hoặc quy trình hợp lệ.
- **Giới hạn:** source time là thời gian mô phỏng; timezone, `available_at`, ticket, vai trò hiệu lực và nhãn development không có. Các event gần nhau theo source-time không có nghĩa hệ thống đã quan sát hoặc xử lý chúng theo thứ tự đó. Không kiểm tra answer-key membership.
- **Ý nghĩa nghiệp vụ:** giữ timeline để analyst kiểm tra khi có dữ liệu vận hành và ngữ cảnh hợp lệ; không tạo cảnh báo hay phán xét người dùng từ story này.
