---
source_id: iam_ueba
title: IAM-UEBA Dataset
document_type: dataset_assessment
last_updated: 2026-11-17
source_manifest: ../../../data/sources/iam_ueba.yaml
---

# Đánh giá mức phù hợp của dataset

> **Kết luận:** IAM-UEBA phù hợp **có điều kiện** cho nghiên cứu chuỗi hành vi tài khoản trên nền tảng IAM: đăng nhập, vòng đời phiên, cấp quyền, quản trị người dùng và ngữ cảnh máy khách. Dataset **không có nhãn tấn công hoặc sự cố**, nên không đánh giá được precision/recall trên ca thật; chỉ đánh giá được bằng phương pháp không giám sát hoặc kịch bản chèn có kiểm soát.

## 1. Nguồn gốc và quyền sử dụng

| Thuộc tính | Thông tin |
|---|---|
| Dataset | **IAM-UEBA Dataset**; Zenodo không ghi số phiên bản [S1] |
| Nhà phát hành | Mayor Gallego, V. J.; Estepa Alonso, R. M.; Estepa Alonso, A. J.; Díaz-Verdejo, J. E. [S1] |
| Phân phối chính thức | Zenodo, công bố 2026-09-22, DOI `10.5281/zenodo.22871318` (concept DOI `10.5281/zenodo.22871317`) [S1] |
| Bản chất dữ liệu | **Log thật đã ẩn danh hóa** từ một sản phẩm IAM/SSO trên cloud đang vận hành [S1, S2]; `data_origin: public_observed` |
| Giấy phép | **CC BY 4.0**; cần ghi công. Điều khoản phát hành cấm tái nhận dạng người, tài khoản, địa chỉ hoặc tổ chức sau token, và cấm liên kết với nguồn khác cho mục đích đó [S1, S2] |

## 2. Cấu trúc dữ liệu và khả năng quan sát

| File | Số dòng (không tính header) | Nội dung |
|---|---|---|
| `events.csv` | 2.184.272 [M1] | Nhật ký sự kiện xác thực và phân quyền, 08/09/2021 – 25/10/2024 [S2] |

**CSV header được ghi nhận:**

```text
events.csv: event_id,timestamp,event_source,actor,session,action,action_target,action_data,os_family,os_variant,os_version,browser_family,browser_version,is_mobile,geo_ip,geo_country,geo_city
```

**Đơn vị quan sát:** một dòng là một sự kiện liên quan đến bảo mật, theo mô hình *ai – làm gì – với ai – trên đối tượng nào* (`actor`, `action`, `action_target`, `action_data`) [S2].

| Nhóm | Trường chính | Khả năng nghiên cứu | Giới hạn |
|---|---|---|---|
| Tài khoản | `actor`, `action_target` | Quan hệ người thực hiện – người bị tác động; hành vi quản trị lên tài khoản khác | 69,48% dòng có `actor = system` [M2]; một token người dùng thực hiện 559.483 sự kiện (25,61%) qua `provisioning_api`, `service_api`, có dạng tài khoản máy [M3] |
| Hành động | `action` (34 giá trị), `event_source` (5 kênh) | Chuỗi hành động; phân biệt kênh tương tác và kênh tự động | Từ vựng đóng [S2]; phân bố lệch mạnh, xem mục 5 |
| Phiên | `session` | Nhóm sự kiện theo phiên đã xác thực | 70,33% dòng không có phiên [M4]; phiên có `log_in`: trung vị 1 sự kiện, p90 2, tối đa 50; 2.903 / 74.481 phiên có ≥ 3 sự kiện [M5] |
| Đối tượng quản trị | `action_data` | Vai trò, nhóm, ứng dụng hoặc IP bị tác động | Chỉ có trên 15,09% dòng [M6]; thành viên vai trò/nhóm không có snapshot, phải dựng lại từ chuỗi `assign_*` / `unassign_*` [S2] |
| Máy khách | `os_family`, `os_variant`, `os_version`, `browser_family`, `browser_version`, `is_mobile` | Thay đổi OS, trình duyệt, loại thiết bị | 92,87% dòng trống; chỉ có đầy đủ ở `login_portal` và `admin_console` [M4, M7] |
| Mạng và vị trí | `geo_ip`, `geo_country`, `geo_city` | IP, quốc gia, thành phố mới so với lịch sử | Đều là token, không biết quốc gia thật [S2]; `geo_ip` trống 67,25% (`system_jobs` trống toàn bộ) [M4, M7]; người dùng có `log_in`: p90 chỉ 1 quốc gia [M8] |

**Không có trong dataset:** lần đăng nhập thất bại riêng lẻ (chỉ có `exceed_failed_password_limit` khi vượt ngưỡng) [S2]; sự kiện xác minh MFA từng lần; truy cập tài nguyên, file hoặc xuất dữ liệu; ASN; định danh thiết bị; trường kết quả riêng (kết quả nằm trong tên hành động). Không suy diễn các sự kiện này từ dữ liệu hiện có.

### Khả năng tích hợp với Team 2

| Điều kiện | Trạng thái hiện tại |
|---|---|
| Đăng ký nguồn và privacy admission | **Chưa có.** `iam_ueba` chưa nằm trong `data/sources/` và `privacy_policy.yaml` của Team 2. |
| Mapping và adapter | **Chưa có.** Manifest của Team 1 chỉ là đề xuất nghiên cứu. |
| Từ vựng hành động | IAM-UEBA có 34 giá trị `action`; contract `account_events` v0.3.0 chỉ cho phép 12 `action_type`. Chưa có ánh xạ được review cho các hành động quản trị như `assign_role`, `assign_group`, `create_user` và `lock_user`. |
| Kênh tương tác | `event_source` có 5 kênh nhưng chưa có trường đích tương ứng rõ ràng trong contract. |

Vì vậy IAM-UEBA hiện chỉ là dataset khảo sát của Team 1, chưa phải đầu vào có thể chạy
qua pipeline hoặc detector dùng contract Team 2.

## 3. Ngữ nghĩa và độ tin cậy của nhãn

Dataset **không có nhãn tấn công hoặc sự cố** [S1].

Một số hành động là tín hiệu kiểm soát của nền tảng, **không phải nhãn**: `exceed_failed_password_limit` (18.542), `flag_session_mismatch` (2.215), `exceed_session_limit` (128), `lock_user` (25), `force_otp_reconfigure` (1) [M10].

**Hệ quả đối với nghiên cứu:**
- Không coi tài khoản không có tín hiệu trên là bình thường đã xác minh.
- Nếu dùng tín hiệu trên làm mục tiêu thay thế, phải loại chúng khỏi đặc trưng đầu vào và nêu rõ đây không phải ground truth.

## 4. Ngữ nghĩa thời gian

| Khái niệm | Hiện trạng | Hệ quả nghiên cứu |
|---|---|---|
| `source_event_time` / `event_time` | `timestamp`, định dạng `YYYY-MM-DDTHH:MM:SS`, không có offset [S2]; 100% dòng đúng định dạng; từ `2021-09-08T10:18:00` đến `2024-10-25T06:34:18` [M1] | Độ phân giải giây; 4.019 dòng `login_portal` trùng (`actor`, `timestamp`) [M11] |
| Timezone | Chưa xác định | Không coi là UTC. Phân bố `log_in` theo giờ thô đạt đỉnh lúc 08 [M12], không đủ làm bằng chứng múi giờ |
| Thứ tự sự kiện | `event_id` tăng theo thứ tự dòng trong file [M13]; nhưng khi sắp theo `event_id`, `timestamp` giảm ở 146.170 dòng, 146.148 trong số đó thuộc `system_jobs`; trong cùng một người dùng chỉ có 4 trường hợp [M13] | `event_id` không phản ánh thứ tự thời gian toàn cục |
| `observed_at` | Không được cung cấp | Không suy ra thời điểm ghi log |
| `available_at` | Không được cung cấp | Không kiểm chứng trực tiếp được tính khả dụng của đặc trưng tại thời điểm quyết định |
| `label_available_at` | Không áp dụng; không có nhãn | — |

## 5. Chất lượng dữ liệu và khả năng đánh giá

| Giới hạn | Tác động nghiên cứu |
|---|---|
| `system_jobs` chiếm 67,25% dòng; riêng `notify_password_expiring` 1.466.172 dòng [M7, M14] | Hành vi người dùng chỉ là phần nhỏ; cần tách kênh tự động khi phân tích hành vi người |
| Một token người dùng chiếm 25,61% dòng, hành động gần như toàn bộ là `assign_role`, `assign_group`, `create_user`, `complete_password_reset`, `delete_user` [M3] | Tài khoản máy lấn át thống kê; tách định danh máy và người trước khi tạo baseline |
| Lịch sử từng người dùng ngắn: 21.742 người dùng có `log_in`, 1.452 có ≥ 10 lần, 43 có ≥ 50 lần [M15] | Baseline theo từng tài khoản yếu; cần baseline theo nhóm hoặc toàn cục |
| Phiên ngắn [M5] | Chuỗi trong phiên ít thông tin; chuỗi giữa các phiên của cùng tài khoản quan trọng hơn |
| Quản trị tương tác ít: `admin_console` 1.058 dòng [M7] | Hành vi quản trị bất thường của người có ít mẫu |
| Năm 2021 chỉ có 238 dòng; 2022: 857.764; 2023: 882.828; 2024: 443.442 [M16] | Chia tập theo thời gian cần tính độ lệch khối lượng giữa các năm |
| Vị trí và IP là token [S2] | Chỉ đo được tính mới so với lịch sử, không đo khoảng cách địa lý |

## 6. Holdout và nguy cơ sai lệch đánh giá

- Không có nhãn, holdout dùng cho đánh giá không giám sát và kịch bản chèn. Ưu tiên tách theo thời gian (giai đoạn cuối làm holdout) vì phát hiện vận hành theo thời gian.
- Kịch bản chèn phải được sinh và ghi nhận độc lập với detector; đơn vị độc lập khi tính recall là một kịch bản, không phải một sự kiện.
- Không chọn threshold hoặc feature sau khi xem kết quả trên holdout.

## 7. Mức phù hợp

Đánh giá **sơ bộ theo tín hiệu sẵn có**. Thang: **Suitable** (đủ tín hiệu và nhãn), **Conditional** (dùng được với giới hạn nêu ở cột Căn cứ), **Not Evaluable** (thiếu tín hiệu hoặc nhãn cần thiết).

| Hướng nghiên cứu | Đánh giá | Căn cứ |
|---|---|---|
| Chuỗi đăng nhập và phiên theo tài khoản | **Conditional** | Có `session`, `log_in`, `log_out`, `close_session`; phiên ngắn và ít người dùng có lịch sử dài |
| Chuỗi cấp quyền và quản trị người dùng | **Conditional** | Có `assign_*`, `create_user`, `lock_user`…; bị một tài khoản máy chi phối, quản trị tương tác ít |
| Ngữ cảnh máy khách và vị trí mới lạ | **Conditional** | Có OS, trình duyệt, IP, quốc gia, thành phố dạng token; chỉ đầy đủ ở kênh tương tác |
| Dò mật khẩu, brute-force | **Conditional** | Chỉ thấy khi vượt ngưỡng (`exceed_failed_password_limit`), không thấy từng lần thất bại |
| Phát hiện ATO hoặc insider với ca đã xác minh | **Not Evaluable** | Không có nhãn |
| MFA fatigue | **Not Evaluable** | Không có sự kiện xác minh MFA từng lần |
| Truy cập tài nguyên, xuất dữ liệu | **Not Evaluable** | Không có sự kiện tài nguyên hoặc xuất dữ liệu |
| Đánh giá point-in-time, độ trễ phát hiện | **Not Evaluable** | Không có `available_at` |

**Vai trò đề xuất:** nguồn log IAM thật cho nghiên cứu chuỗi tương tác và ngữ cảnh tài khoản. Không thay thế nguồn có nhãn khi cần đánh giá có giám sát, và không thay thế ca đã xác minh.

## 8. Tài liệu tham chiếu

**Nguồn nhà phát hành**

- **[S1]** Zenodo record: <https://zenodo.org/records/22871318> — mô tả, tác giả, giấy phép, DOI, kích thước và MD5 của file.
- **[S2]** `README.md` trong deposit (MD5 `648392a15a71be7252f3e209eba9f774`) — lược đồ cột, từ vựng `action` và `event_source`, quy ước token, lưu ý khi đọc và điều khoản phát hành.

**Đo trực tiếp trên dữ liệu đã tải**

Đo cục bộ ngày 2026-11-17 trên `events.csv` (SHA-256 trong manifest) bằng DuckDB 1.5.6,
`read_csv(header=true, all_varchar=true, delim=',', quote='"')`; ô rỗng được đọc là
`NULL`. Các phép đo M1–M16 là bằng chứng khảo sát, chưa được tự động hóa trong CI; cần
tái lập trước khi dùng làm tiêu chí phát hành.

- **[M1]** Số dòng; `event_id` là số nguyên và duy nhất; `timestamp` khớp `\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}` trên mọi dòng; giá trị nhỏ nhất và lớn nhất.
- **[M2]** `actor = 'system'`: 1.517.689 dòng; token `<user:N>`: 666.583; giá trị khác: 0.
- **[M3]** Đếm sự kiện theo `actor` (bỏ `system`): lớn nhất 559.483 dòng, kênh `provisioning_api`, `service_api`; lớn thứ hai 673 dòng.
- **[M4]** Tỷ lệ ô rỗng: `session` 70,33%; `os_family`, `browser_family`, `is_mobile` 92,87%; `geo_ip` 67,25%; `geo_country` 93,21%; `geo_city` 94,47%.
- **[M5]** Phiên có ít nhất một `log_in`: 74.481 phiên; số sự kiện mỗi phiên trung vị 1, p90 2, tối đa 50; 2.903 phiên có ≥ 3 sự kiện. Không có phiên nào thuộc nhiều `actor`.
- **[M6]** Loại token trong `action_data`: `role` 218.666, `group` 109.291, `ip` 1.599, `app` 18; rỗng 1.854.698.
- **[M7]** Theo `event_source` (số dòng; % `geo_ip` rỗng; % `os_family` rỗng; % `session` rỗng): `system_jobs` 1.468.953; 100; 100; 100 — `provisioning_api` 546.290; 0; 100; 0 — `login_portal` 152.971; 0; 0; 44,0 — `service_api` 15.000; 0; 88,6; 0 — `admin_console` 1.058; 0; 0; 0.
- **[M8]** Số `geo_country` khác nhau trên các dòng `log_in` của mỗi người dùng: trung vị 1, p90 1, tối đa 4.
- **[M9]** Dòng có dấu phẩy trong `os_version` hoặc `browser_version`: 45.
- **[M10]** Số dòng của các hành động `exceed_failed_password_limit`, `flag_session_mismatch`, `exceed_session_limit`, `lock_user`, `force_otp_reconfigure`.
- **[M11]** Dòng `login_portal` thuộc nhóm (`actor`, `timestamp`) có từ 2 dòng trở lên: 4.019.
- **[M12]** Số `log_in` theo giờ (hai ký tự giờ của `timestamp`); cao nhất lúc 08 với 9.151.
- **[M13]** `event_id` giảm theo thứ tự dòng: 0 lần. Sắp theo `event_id`, `timestamp` nhỏ hơn dòng trước: 146.170 dòng (`system_jobs` 146.148, `provisioning_api` 16, `service_api` 5, `login_portal` 1); trong cùng `actor` khác `system`: 4 dòng.
- **[M14]** Số dòng theo `action`; 34 giá trị khác nhau, khớp từ vựng [S2].
- **[M15]** Số `log_in` theo người dùng: ≥ 1 lần 21.742; ≥ 10 lần 1.452; ≥ 50 lần 43.
- **[M16]** Số dòng theo năm của `timestamp`.
