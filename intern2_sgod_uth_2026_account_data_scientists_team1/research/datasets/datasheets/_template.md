---
source_id: <source_id>
title: <Tên dataset>
document_type: dataset_assessment
last_updated: <YYYY-MM-DD>
source_manifest: ../../../data/sources/<source_id>.yaml
---

<!--
Cách dùng:
- Copy file thành <source_id>.md; source_id trùng tên file trong data/sources/.
- Mỗi khẳng định phải có nguồn: [S#] là tài liệu của nhà phát hành, [M#] là số liệu nhóm tự đo.
- Không biết thì ghi "Chưa xác định"; không suy đoán. Xóa các comment hướng dẫn trước khi commit.
-->

# Đánh giá mức phù hợp của dataset

> **Kết luận:** <source_id> phù hợp **<có / có điều kiện / không>** cho <hướng nghiên cứu>. <Một câu nêu giới hạn lớn nhất và những gì dataset không đánh giá được.>

## 1. Nguồn gốc và quyền sử dụng

| Thuộc tính | Thông tin |
|---|---|
| Dataset | <Tên đầy đủ, phiên bản> [S#] |
| Nhà phát hành | <Tổ chức hoặc tác giả> [S#] |
| Phân phối chính thức | <Nơi phân phối, phiên bản, DOI> [S#] |
| Bản chất dữ liệu | <Log thật / tổng hợp từ log thật / sinh hoàn toàn>; khớp `data_origin` trong manifest |
| Giấy phép | <Tên giấy phép và điều kiện chính>. Nếu các nguồn ghi khác nhau, nêu rõ và áp dụng điều khoản chặt hơn [S#] |

## 2. Cấu trúc dữ liệu và khả năng quan sát

| File | Số dòng (không tính header) | Nội dung |
|---|---|---|
| `<file>` | <số dòng> [M#] | <Mô tả ngắn> |

**CSV header được ghi nhận:**

```text
<file>: <header đọc trực tiếp từ dòng đầu tiên>
```

**Đơn vị quan sát:** một dòng là <một sự kiện / một lần đăng nhập / ...>.

| Nhóm | Trường chính | Khả năng nghiên cứu | Giới hạn |
|---|---|---|---|
| <Tài khoản / Đăng nhập / Mạng / Thiết bị / ...> | `<trường>` | <Phân tích làm được> | <Giới hạn> |

**Không có trong dataset:** <các tín hiệu dự án cần nhưng nguồn không có>. Không suy diễn các sự kiện này từ dữ liệu hiện có.

**Lưu ý khi ánh xạ sang `account_events`:** <cách tạo `event_id` duy nhất trong phạm vi source; giá trị `action_type` dự kiến; trường định danh cá nhân cần bỏ hoặc giả danh hóa theo `privacy_spec.md`>.

### Khả năng tích hợp với Team 2

| Điều kiện | Trạng thái và bằng chứng |
|---|---|
| Đăng ký nguồn và privacy admission | <Chưa đăng ký / đang review / admitted; dẫn nguồn> |
| Mapping và adapter | <Chưa có / đang review / đã có; đường dẫn nếu có> |
| Tương thích `account_events` | <Trường hoặc từ vựng ánh xạ được; khoảng trống còn lại> |

Team 1 chỉ ghi nhận trạng thái quan sát được; không tự tuyên bố nguồn đã được Team 2
admit và không sửa contract trong datasheet.

## 3. Ngữ nghĩa và độ tin cậy của nhãn

<!-- Dataset không có nhãn: ghi rõ và bỏ bảng. -->

| Trường | Ý nghĩa theo nguồn | Đơn vị áp dụng | Giới hạn diễn giải |
|---|---|---|---|
| `<trường nhãn>` | <Ý nghĩa, ai gắn nhãn> [S#] | <Sự kiện / phiên / người dùng / ca> | <Giá trị âm có được xác minh không> |

**Hệ quả đối với nghiên cứu:**
- Không coi giá trị âm là đã xác minh bình thường nếu nguồn không xác minh.
- Không đưa trường nhãn vào model input.

Chi tiết ngữ nghĩa nhãn dùng contract/registry do Team 2 sở hữu; không tạo registry
song song trong Team 1. Xem
[label_semantics.yaml](../../../../intern2_sgod_uth_2026_account_data_scientists_team2/research/datasets/label_semantics.yaml).

## 4. Ngữ nghĩa thời gian

| Khái niệm | Hiện trạng | Hệ quả nghiên cứu |
|---|---|---|
| `source_event_time` / `event_time` | <Trường nguồn, định dạng> | <Dùng được cho gì> |
| Timezone | <Có bằng chứng / chưa xác định> | <Có điền `event_time` UTC hay để null> |
| `observed_at` | <Có / không được cung cấp> | <Hệ quả> |
| `available_at` | <Có / không được cung cấp> | <Hệ quả> |
| `label_available_at` | <Có / không được cung cấp> | <Hệ quả> |

## 5. Chất lượng dữ liệu và khả năng đánh giá

| Giới hạn | Tác động nghiên cứu |
|---|---|
| <Giá trị thiếu, dữ liệu tổng hợp, lệch tỷ lệ nhãn, dung lượng lớn, ...> [S#/M#] | <Ảnh hưởng tới kết luận hoặc cách xử lý> |

## 6. Holdout và nguy cơ sai lệch đánh giá

- <Tách development và holdout theo người dùng, thời gian hay ca; nêu lý do.>
- <Đơn vị độc lập khi tính recall.>
- Không chọn threshold hoặc feature sau khi xem kết quả trên holdout.

## 7. Mức phù hợp

Đánh giá **sơ bộ theo tín hiệu sẵn có**. Thang: **Suitable** (đủ tín hiệu và nhãn), **Conditional** (dùng được với giới hạn nêu ở cột Căn cứ), **Not Evaluable** (thiếu tín hiệu hoặc nhãn cần thiết).

| Hướng nghiên cứu | Đánh giá | Căn cứ |
|---|---|---|
| <Hướng nghiên cứu> | **<Suitable / Conditional / Not Evaluable>** | <Tín hiệu có hoặc thiếu> |

**Vai trò đề xuất:** <Dataset dùng cho phần nào của dự án và không thay thế được gì.>

## 8. Tài liệu tham chiếu

**Nguồn nhà phát hành**

- **[S1]** <Tên tài liệu>: <URL hoặc đường dẫn file> — <nội dung dùng để trích>.

**Đo trực tiếp trên dữ liệu đã tải**

- **[M1]** <Nội dung đo, ngày đo, lệnh hoặc script đã dùng>.
