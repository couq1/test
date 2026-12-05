---
source_id: lanl_cyber1
title: Comprehensive, Multi-Source Cyber-Security Events
document_type: dataset_survey
last_updated: 2026-11-28
source_manifest: ../../../data/sources/lanl_cyber1.yaml
---

# Dataset survey: Comprehensive, Multi-Source Cyber-Security Events

> **Tóm tắt:** `lanl_cyber1` phù hợp **có điều kiện** cho nghiên cứu hành vi xác thực trong mạng nội bộ doanh nghiệp: quan hệ người dùng–máy tính, di chuyển ngang và sử dụng thông tin đăng nhập bị đánh cắp.
> Đây là log thật từ mạng nội bộ đang vận hành của Los Alamos National Laboratory, đã khử định danh, với thời gian tương đối trong 58 ngày. Nhãn gồm 749 sự kiện xác thực của red team; phần còn lại chưa được xác minh, và dataset không có dữ liệu đăng nhập dịch vụ web, IP hay MFA.

## 1. Thông tin định danh

| Thuộc tính | Giá trị |
|---|---|
| Dataset Name | Comprehensive, Multi-Source Cyber-Security Events [S1, S2] |
| Abbreviation | Không có tên viết tắt chính thức; dự án dùng `lanl_cyber1` |
| Version / Release | Một bản phát hành, không đánh số phiên bản; định danh trên trang công bố là `cyber1` [S1] |
| Institution / Publisher | Los Alamos National Laboratory; tác giả Alexander D. Kent [S1, S2] |
| Publication Year | 2015 [S2] |
| DOI / Persistent Identifier | `10.17021/1179829` [S2] |
| Official URL | <https://csr.lanl.gov/data/cyber1/> [S1] |
| Primary Citation | Kent, A. D. (2015). *Comprehensive, Multi-Source Cyber-Security Events*. Los Alamos National Laboratory. doi:10.17021/1179829 [S2]. Mô tả chi tiết: Kent, A. D. (2015). *Cybersecurity Data Sources for Dynamic Network Research*. In *Dynamic Networks in Cybersecurity*, Imperial College Press [S3] |
| License | CC0; LANL từ bỏ mọi quyền tác giả và quyền liên quan [S2] |

## 2. Mục đích tạo dataset

| Thuộc tính | Giá trị |
|---|---|
| Target Task | Nghiên cứu an ninh mạng trên mạng động (dynamic network research); dữ liệu red team dùng cho phát hiện xâm nhập và bất thường [S1, S3] |
| Động cơ của tác giả | Cung cấp dữ liệu thật, nhiều nguồn, quy mô lớn từ một mạng doanh nghiệp cho cộng đồng nghiên cứu an ninh mạng [S3] |

## 3. Tổ chức phát sinh dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| Source Organization | Los Alamos National Laboratory [S1] |
| Organization Type | Phòng thí nghiệm quốc gia thuộc Bộ Năng lượng Hoa Kỳ [S2] |
| Industry | Nghiên cứu khoa học: phòng thí nghiệm quốc gia [S1, S2] |
| User Type | Nhân viên nội bộ, trên mạng máy tính nội bộ của tổ chức [S1] |
| Geography | Hoa Kỳ [S2]. Múi giờ: Không rõ (dữ liệu dùng thời gian tương đối, mục 6) |

## 4. Hệ thống sinh ra dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| System Category | Xác thực máy trạm và máy chủ, quản lý danh tính (Active Directory), hệ điều hành máy trạm, DNS, hạ tầng mạng [S1] |
| Specific Software / Platform | Windows, Active Directory [S1] |
| Log Sources | Năm nguồn: bốn nguồn log và một tập sự kiện red team [S1] |

| Nguồn log | Hệ thống / phần mềm | Ghi lại hoạt động gì |
|---|---|---|
| `auth.txt.gz` | Máy trạm, máy chủ Windows và máy chủ Active Directory | Sự kiện xác thực [S1] |
| `proc.txt.gz` | Máy trạm và máy chủ Windows | Tiến trình bắt đầu và kết thúc [S1] |
| `flows.txt.gz` | Router trung tâm của mạng | Network flow [S1] |
| `dns.txt.gz` | Máy chủ DNS trung tâm | Truy vấn DNS [S1] |
| `redteam.txt.gz` | Trích từ dữ liệu xác thực | Sự kiện xâm nhập đã biết của red team [S1] |

**Observable Scope:**

- **Ghi được:** người dùng và máy nguồn, máy đích của từng lần xác thực; loại xác thực, loại logon, chiều xác thực, thành công hay thất bại; tiến trình chạy trên máy nào bởi người dùng nào; luồng mạng giữa các máy (cổng, giao thức, số gói, số byte); máy nào truy vấn DNS tới máy nào [S1].
- **Không ghi được:** địa chỉ IP (máy được ghi bằng tên đã khử định danh), hoạt động bên trong ứng dụng, nội dung truy cập web hay email, truy cập file, MFA; tài liệu chỉ mô tả các trường ở mục 7 [S1].

## 5. Bản chất dữ liệu

### 5.1. Môi trường phát sinh

**Phân loại:** Production [S1]

**Mô tả:** Dữ liệu thu thập từ mạng máy tính nội bộ đang vận hành của LANL trong 58 ngày liên tiếp [S1]. Red team là hoạt động tấn công được thực hiện trên chính mạng này trong khoảng thời gian thu thập [S1].

### 5.2. Tính xác thực của dữ liệu

**Phân loại:** Real-world; khớp `data_origin: public_observed` trong manifest [S1]

Dữ liệu là sự kiện thật đã khử định danh (mục 8.3); tài liệu không nêu thành phần nào được sinh nhân tạo [S1].

## 6. Bối cảnh thời gian

| Thuộc tính | Giá trị |
|---|---|
| Collection Start | Không rõ; ngày thật không được công bố |
| Collection End | Không rõ; ngày thật không được công bố |
| Duration | 58 ngày liên tiếp [S1] |
| Time Representation | Giờ tương đối: mốc thời gian bắt đầu từ 1 [S1] |
| Time Resolution | 1 giây [S1] |
| Timezone của timestamp | Không áp dụng: thời gian tương đối |

## 7. Thành phần dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| Record Unit | Theo từng file, xem bảng dưới [S1] |
| Quy mô công bố | 1.648.275.307 sự kiện; 12.425 người dùng; 17.684 máy tính; 62.974 tiến trình [S1] |

| File / bảng | Record Unit | Nội dung | Quy mô theo tài liệu |
|---|---|---|---|
| `auth.txt.gz` | Một sự kiện xác thực | Xác thực | 1.051.430.459 sự kiện; 7,2 GB nén [S1] |
| `proc.txt.gz` | Một lần tiến trình bắt đầu hoặc kết thúc | Tiến trình | Không rõ |
| `flows.txt.gz` | Một network flow | Luồng mạng | Không rõ |
| `dns.txt.gz` | Một truy vấn DNS | DNS | Không rõ |
| `redteam.txt.gz` | Một sự kiện xâm nhập của red team | Nhãn | 749 sự kiện; 4,8 KB nén [S1] |

Mọi file phân cách bằng dấu phẩy, không có header; trường không có giá trị hợp lệ ghi là `?` [S1].

| Nhóm trường | Trường | Ý nghĩa theo tài liệu |
|---|---|---|
| `auth` | `time`, `source user@domain`, `destination user@domain`, `source computer`, `destination computer`, `authentication type`, `logon type`, `authentication orientation`, `success/failure` | Một lần xác thực: thời điểm, người dùng và máy ở hai phía, loại xác thực, loại logon, chiều xác thực, kết quả [S1] |
| `proc` | `time`, `user@domain`, `computer`, `process name`, `start/end` | Tiến trình bắt đầu hoặc kết thúc trên một máy [S1] |
| `flows` | `time`, `duration`, `source computer`, `source port`, `destination computer`, `destination port`, `protocol`, `packet count`, `byte count` | Luồng mạng; `duration` tính bằng giây [S1] |
| `dns` | `time`, `source computer`, `computer resolved` | Máy nguồn truy vấn DNS tới máy được phân giải; thể hiện một kết nối mạng có khả năng xảy ra từ máy nguồn [S1] |
| `redteam` | `time`, `user@domain`, `source computer`, `destination computer` | Một sự kiện xâm nhập của red team tại thời điểm đó [S1] |

## 8. Thu thập, lựa chọn và xử lý trước khi công bố

### 8.1. Đường thu thập

**Cách thu thập:** thu tại các điểm khác nhau theo nguồn: xác thực từ máy trạm, máy chủ và máy chủ Active Directory; tiến trình từ máy Windows; DNS từ máy chủ DNS trung tâm; flow từ các router chính [S1]. Tài liệu không nêu có qua collector trung gian hay không.

### 8.2. Phạm vi dữ liệu

**Mức đầy đủ:** Một phần [S1]

| Khía cạnh | Phần được giữ lại | Phần bị loại bỏ | Kiểu tiêu chí | Ảnh hưởng tới phân tích | Nguồn |
|---|---|---|---|---|---|
| User | Người dùng trong mạng nội bộ | Sự kiện xác thực thất bại của người dùng không có lần xác thực thành công nào trong dataset | Theo điều kiện | Không quan sát được việc dò tài khoản không tồn tại; tỷ lệ xác thực thất bại thấp hơn thực tế | [S1] |
| Loại tài khoản | Tài khoản người dùng và tài khoản hệ thống (`SYSTEM`, `Local Service`) | Không rõ | Không rõ | Tài khoản hệ thống có trong dữ liệu và phải được tách khi phân tích hành vi người | [S1] |
| Host / thiết bị | Máy trạm, máy chủ Windows, máy chủ Active Directory, DNS, router | Không rõ | Không rõ | Không rõ | [S1] |
| Dịch vụ / nguồn log | Xác thực, tiến trình, flow, DNS | Mọi nguồn khác | Theo mục đích nghiên cứu | Không quan sát được hoạt động ứng dụng, web, email | [S1] |
| Loại sự kiện | Xác thực thành công và thất bại (theo điều kiện ở dòng User); tiến trình bắt đầu và kết thúc | Như dòng User | Theo điều kiện | Như dòng User | [S1] |
| Địa lý / vùng mạng | Chỉ mạng nội bộ của tổ chức | Mạng bên ngoài | Theo mục đích nghiên cứu | Không có truy cập từ bên ngoài như đăng nhập dịch vụ web | [S1] |
| Khối lượng | Không rõ | Không rõ | Không rõ | Không rõ | |

### 8.3. Ẩn danh hóa

| Thực thể | Có ẩn danh không | Cách ẩn danh | Nhất quán giữa các bản ghi / file | Giữ được quan hệ giữa các thực thể |
|---|---|---|---|---|
| User | Có, trừ tài khoản hệ thống phổ biến (`SYSTEM`, `Local Service`); tài khoản quản trị phổ biến vẫn được khử định danh | Thay bằng mã định danh | Nhất quán giữa `auth` và `redteam`, vì `redteam` trích từ dữ liệu xác thực; giữa các nguồn khác: Không rõ | Không rõ [S1] |
| IP | Không áp dụng: dataset ghi máy bằng tên đã khử định danh, không có trường IP | Không áp dụng | Không áp dụng | Không áp dụng |
| Host | Có | Thay bằng mã định danh | Không rõ | Không rõ [S1] |
| Cổng mạng | Có, trừ cổng phổ biến (ví dụ 80, 443) | Thay bằng mã định danh | Không rõ | Không rõ [S1] |

### 8.4. Known Gaps / Errors

| Vấn đề | Phạm vi | Nguồn |
|---|---|---|
| Tài liệu không công bố khoảng mất dữ liệu hay lỗi nào | Toàn dataset | [S1] |

## 9. Nhãn

| Thuộc tính | Giá trị |
|---|---|
| Label Availability | Một phần [S1] |
| Labeling Method | Các sự kiện xác thực được biết là do red team thực hiện bằng thông tin đăng nhập bị đánh cắp, trích từ dữ liệu xác thực [S1] |
| Mức chi tiết của nhãn | Bản ghi: một sự kiện xác thực [S1] |
| Độ phủ | 749 sự kiện [S1]. Chỉ gồm sự kiện xác thực; tài liệu không gắn nhãn hoạt động red team trong `proc`, `flows`, `dns`. Sự kiện không có trong `redteam` không được xác minh là bình thường |

| Trường / file nhãn | Giá trị | Ý nghĩa theo tác giả | Giới hạn diễn giải |
|---|---|---|---|
| Dòng trong `redteam.txt.gz` | `time`, `user@domain`, `source computer`, `destination computer` | Một sự kiện xâm nhập của red team tại thời điểm đó [S1] | Chỉ là các sự kiện red team đã biết; không bao phủ mọi hoạt động độc hại |
| Sự kiện xác thực không có trong `redteam` | Không có dòng | Không được liệt kê là sự kiện red team [S1] | Không đồng nghĩa với đã xác minh là bình thường |

Ngữ nghĩa nhãn dạng máy đọc được khai báo trong [label_registry.yaml](../../../contracts/label_registry.yaml). Trường nhãn không được dùng làm feature khi suy luận.

## 10. Hướng dẫn sử dụng của tác giả

| Thuộc tính | Giá trị |
|---|---|
| Intended Use | Nghiên cứu an ninh mạng; sự kiện red team thể hiện hành vi xấu trong 58 ngày [S1, S3] |
| Not Recommended For | Tác giả không nêu |

## 11. Đánh giá mức phù hợp với dự án

Nhóm đánh giá dựa trên mục 1–10.

| Hướng nghiên cứu | Đánh giá | Căn cứ (dẫn mục) |
|---|---|---|
| Quan hệ người dùng–máy tính và di chuyển ngang | **Conditional** | Có người dùng, máy nguồn, máy đích của từng lần xác thực; nhãn red team ở mức sự kiện (mục 4, 9) |
| Sử dụng thông tin đăng nhập bị đánh cắp | **Conditional** | 749 sự kiện red team dùng thông tin đăng nhập bị đánh cắp; phần còn lại chưa xác minh (mục 9) |
| Xác thực thất bại, dò mật khẩu | **Conditional** | Có kết quả xác thực, nhưng xác thực thất bại của người dùng chưa từng thành công đã bị loại (mục 8.2) |
| Nhịp hoạt động theo thời gian | **Conditional** | Thời gian tương đối, độ phân giải 1 giây; phân tích được thứ tự và chu kỳ 24 giờ tương đối, không phân tích được theo lịch (mục 6) |
| Hành vi tiến trình, mạng, DNS gắn với tài khoản | **Conditional** | Có `proc`, `flows`, `dns`; không có nhãn red team trong các nguồn này (mục 4, 9) |
| ATO trên dịch vụ web, MFA, khôi phục tài khoản | **Not Evaluable** | Chỉ có mạng nội bộ; không có IP, đăng nhập web hay MFA (mục 4, 8.2) |

**Vai trò đề xuất:** dùng cho kịch bản xác thực trong mạng nội bộ: quan hệ người dùng–máy, di chuyển ngang, sử dụng thông tin đăng nhập bị đánh cắp (mục 4, 9). Không dùng cho đăng nhập dịch vụ web, MFA và khôi phục tài khoản (mục 4, 8.2). Nhãn gồm các sự kiện red team đã biết; phần còn lại chưa được xác minh (mục 9).

**Điểm cần kiểm chứng khi làm EDA:**
- Số sự kiện của `proc`, `flows`, `dns`; tài liệu đã đọc chỉ nêu tổng số và số của `auth` (mục 7).
- Tổng số sự kiện, số người dùng, số máy tính, số tiến trình so với con số công bố (mục 7).
- Mỗi sự kiện trong `redteam` có khớp đúng một sự kiện trong `auth` không (mục 9).
- Định danh người dùng và máy có nhất quán giữa các file không (mục 8.3).
- Phạm vi thời gian có đúng 58 ngày tính bằng giây từ mốc 1 không (mục 6).
- Tỷ lệ giá trị `?` của từng trường (mục 7).
- Cách nhận biết tài khoản máy và tài khoản hệ thống trong `user@domain` (mục 8.2).
- Ý nghĩa của giá trị `AuthMap` trong `authentication orientation`, mà tài liệu không giải thích (mục 7).
- Nhãn có tập trung vào ít host nguồn hoặc trùng với một loại xác thực (ví dụ NTLM) không, như phân tích của [S4] (mục 9).
- `user@domain` trong `redteam` tương ứng với người dùng nguồn hay người dùng đích của `auth` (mục 7, 9).

## 12. Tài liệu tham chiếu

- **[S1]** Los Alamos National Laboratory. *Comprehensive, Multi-Source Cyber-Security Events*, trang công bố và mô tả dữ liệu. <https://csr.lanl.gov/data/cyber1/>. Truy cập 2026-11-28. Nội dung dùng: mục 1, 3–10.
- **[S2]** Kent, A. D. *Comprehensive, Multi-Source Cyber-Security Events Data Set*. OSTI, DOE Data Explorer, 2015. doi:10.17021/1179829. <https://www.osti.gov/dataexplorer/biblio/1179829>. Nội dung dùng: định danh, năm công bố, giấy phép, tổ chức (mục 1, 3).
- **[S3]** Kent, A. D. *Cybersecurity Data Sources for Dynamic Network Research*. In *Dynamic Networks in Cybersecurity*, Imperial College Press, 2015. Nội dung dùng: mục đích tạo dataset (mục 1, 2, 10).
- **[S4]** *Designing a reliable lateral movement detector using a graph foundation model*. arXiv:2504.13527. <https://arxiv.org/abs/2504.13527>. Nội dung dùng: phân tích độ tập trung của nhãn red team (mục 11).
