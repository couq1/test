---
source_id: cert_r4.2
title: CERT Insider Threat Test Dataset r4.2
document_type: dataset_survey
last_updated: 2026-11-27
source_manifest: ../../../data/sources/cert_r4.2.yaml
---

# Dataset survey: CERT Insider Threat Test Dataset r4.2

> **Tóm tắt:** `cert_r4.2` phù hợp **có điều kiện** cho nghiên cứu hành vi bất thường của người dùng nội bộ: giờ đăng nhập, đăng nhập vào máy người khác, dùng thiết bị lưu trữ di động, email và duyệt web.
> Đây là dữ liệu mô phỏng, sinh hoàn toàn bằng chương trình cho một tổ chức giả định, với mật độ ca tấn công cao bất thường. Dataset không có đăng nhập thất bại, IP hay MFA, nên không đánh giá được ATO trên dịch vụ web, và không ước lượng được tỷ lệ báo nhầm trong vận hành thật.

## 1. Thông tin định danh

| Thuộc tính | Giá trị |
|---|---|
| Dataset Name | Insider Threat Test Dataset [S5] |
| Abbreviation | CERT r4.2 |
| Version / Release | r4.2 (Release 4, Dataset 2) [S1, S5] |
| Institution / Publisher | CERT Division, Software Engineering Institute, Carnegie Mellon University, hợp tác với ExactData, LLC; tài trợ bởi DARPA I2O [S5] |
| Publication Year | 2020 trên KiltHub [S5]. Dữ liệu được sinh trước đó; thông báo bản quyền của dữ liệu ghi năm 2011 [S4] |
| DOI / Persistent Identifier | `10.1184/R1/12841247.v1` [S5] |
| Official URL | <https://kilthub.cmu.edu/articles/dataset/Insider_Threat_Test_Dataset/12841247> [S5] |
| Primary Citation | Lindauer, B. (2020). *Insider Threat Test Dataset*. Carnegie Mellon University, KiltHub [S5]. Phương pháp sinh dữ liệu: Glasser, J., & Lindauer, B. (2013). *Bridging the Gap: A Pragmatic Approach to Generating Insider Threat Data*. IEEE Security and Privacy Workshops [S6] |
| License | CC BY 4.0 theo KiltHub [S5]; archive kèm End User Agreement của ExactData [S4] |

## 2. Mục đích tạo dataset

| Thuộc tính | Giá trị |
|---|---|
| Target Task | Insider threat detection; anomaly detection trên hành vi người dùng [S1, S5] |
| Động cơ của tác giả | Cung cấp dữ liệu nền và dữ liệu tác nhân độc hại tổng hợp để kiểm thử các phương pháp phát hiện insider threat, thay cho dữ liệu thật vốn khó tiếp cận [S5, S6] |

## 3. Tổ chức phát sinh dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| Source Organization | Tổ chức giả định; nhân viên dùng địa chỉ email của "DTAA" [S1] |
| Organization Type | Không rõ (giả định) |
| Industry | Không rõ (giả định) |
| User Type | Nhân viên nội bộ; người ngoài tổ chức chỉ xuất hiện như người nhận hoặc người gửi email [S1] |
| Geography | Không rõ (giả định) |

## 4. Hệ thống sinh ra dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| System Category | Mô phỏng nhiều hệ thống của một tổ chức: đăng nhập máy trạm, thiết bị lưu trữ di động, email, web, thư mục nhân sự [S1] |
| Specific Software / Platform | Không có hệ thống thật. Dữ liệu sinh bằng ExactData Dynamic Data Generator (DDG) [S4] |
| Log Sources | Nhiều nguồn, liệt kê dưới đây [S1] |

| Nguồn log | Hệ thống / phần mềm | Ghi lại hoạt động gì |
|---|---|---|
| `logon.csv` | Đăng nhập máy trạm (mô phỏng) | Logon và Logoff trên máy tính [S1] |
| `device.csv` | Thiết bị lưu trữ di động (mô phỏng) | Cắm và rút thiết bị [S1] |
| `file.csv` | Sao chép file (mô phỏng) | Mỗi dòng là một lần sao chép file ra thiết bị di động [S1] |
| `email.csv` | Email (mô phỏng) | Email kèm người gửi, người nhận, kích thước, số tệp đính kèm và từ khóa nội dung [S1] |
| `http.csv` | Truy cập web (mô phỏng) | URL và từ khóa nội dung trang [S1] |
| `LDAP/*.csv` | Thư mục nhân sự (mô phỏng) | Vai trò công việc của nhân viên, ví dụ `ITAdmin` [S1]; readme không mô tả các thuộc tính khác |
| `psychometric.csv` | Thuộc tính tâm lý (mô phỏng) | Điểm tính cách Big Five của từng nhân viên [S1] |

**Observable Scope:**

- **Ghi được:** đăng nhập và đăng xuất, mở khóa màn hình (ghi là đăng nhập), cắm và rút thiết bị di động, sao chép file ra thiết bị di động, email, truy cập web, cấu trúc tổ chức theo tháng [S1].
- **Không ghi được:** khóa màn hình, đăng nhập thất bại, IP và vị trí mạng, phương thức xác thực, MFA, truy cập file không phải sao chép ra thiết bị di động, nội dung email thật (chỉ có danh sách từ khóa) [S1].

## 5. Bản chất dữ liệu

### 5.1. Môi trường phát sinh

**Phân loại:** Simulation [S4, S5]

**Mô tả:** Không có hệ thống nào vận hành. Bộ sinh DDG tạo trực tiếp các bản ghi từ mô hình người dùng: thói quen làm việc riêng của từng người, đồ thị bạn bè và đồ thị tổ chức, chủ đề quan tâm, và một biến ẩn về mức hài lòng công việc [S1]. Các kịch bản red team được chèn vào dữ liệu nền [S1, S2].

### 5.2. Tính xác thực của dữ liệu

**Phân loại:** Fully Synthetic; khớp `data_origin: public_synthetic` trong manifest [S1, S5]

Toàn bộ người dùng, hành vi nền và hành vi độc hại đều được sinh. Hành vi tuân theo quy tắc của bộ sinh, ví dụ: điểm Conscientiousness quyết định việc đi làm muộn, điểm Extroversion quyết định số kết nối trong đồ thị bạn bè, vai trò quyết định số email mỗi ngày [S1].

## 6. Bối cảnh thời gian

| Thuộc tính | Giá trị |
|---|---|
| Collection Start | Không áp dụng (dữ liệu sinh) |
| Collection End | Không áp dụng (dữ liệu sinh) |
| Duration | Không rõ |
| Time Representation | Giờ mô phỏng [S1] |
| Time Resolution | Giây, theo định dạng thời gian trong answer key [S3] |
| Timezone của timestamp | Không rõ |

Lịch mô phỏng có cuối tuần và ngày lễ chính thức (ít người làm việc hơn), nhưng không có kỳ nghỉ cá nhân [S1]. Tài liệu không nói ngày lễ theo quốc gia nào.

## 7. Thành phần dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| Record Unit | Theo từng file, xem bảng dưới [S1] |
| Quy mô công bố | 1.000 người dùng, mỗi người có một máy tính riêng; thêm 100 máy dùng chung [S1]. Số dòng của từng file: Không rõ |

| File / bảng | Record Unit | Nội dung | Quy mô theo tài liệu |
|---|---|---|---|
| `logon.csv` | Một lần Logon hoặc Logoff | Đăng nhập máy trạm | Không rõ |
| `device.csv` | Một lần cắm hoặc rút thiết bị | Thiết bị di động | Không rõ |
| `file.csv` | Một lần sao chép file ra thiết bị di động | Sao chép file | Không rõ |
| `email.csv` | Một email | Email | Không rõ |
| `http.csv` | Một lần truy cập URL | Web | Không rõ |
| `LDAP/*.csv` | Không rõ | Thông tin tổ chức, gồm vai trò công việc [S1] | Không rõ |
| `psychometric.csv` | Một nhân viên | Điểm Big Five | 1.000 người dùng [S1] |

| Nhóm trường | Trường | Ý nghĩa theo tài liệu |
|---|---|---|
| Chung (mọi file hoạt động) | `id` | Mã bản ghi; chỉ duy nhất trong một file, không duy nhất trên toàn dataset [S1] |
| | `date`, `user`, `pc` | Thời điểm, người dùng, máy tính [S1] |
| Đăng nhập | `activity` | `Logon` hoặc `Logoff` [S1] |
| Thiết bị | `activity` | `connect` hoặc `disconnect` [S1] |
| File | `filename`, `content` | Tên file; header file mã hóa hex kèm danh sách từ khóa nội dung [S1] |
| Email | `to`, `cc`, `bcc`, `from` | Người nhận và người gửi; nhân viên dùng email DTAA, người ngoài dùng email khác [S1] |
| | `size` | Số byte của thư, không tính tệp đính kèm [S1] |
| | `attachment_count` | Số tệp đính kèm; không tương quan với `size` [S1] |
| | `content` | Danh sách từ khóa, không phân biệt tiêu đề với thân thư [S1] |
| Web | `url`, `content` | URL đầy đủ có đường dẫn; danh sách từ khóa nội dung trang [S1] |
| Tổ chức | Vai trò công việc | Vai trò quyết định số email mỗi ngày; quản trị viên có vai trò `ITAdmin`. Readme không mô tả các trường khác của file LDAP [S1] |
| Tâm lý | `employee_name`, `user_id`, `O`, `C`, `E`, `A`, `N` | Điểm Big Five [S1] |

## 8. Thu thập, lựa chọn và xử lý trước khi công bố

### 8.1. Đường thu thập

**Cách thu thập:** Không áp dụng. Dữ liệu được sinh bằng chương trình, không thu thập từ hệ thống [S4, S5].

### 8.2. Phạm vi dữ liệu

**Mức đầy đủ:** Không áp dụng theo nghĩa lấy mẫu, vì không có hệ thống gốc. Bộ sinh chủ động bỏ hoặc không sinh một số loại sự kiện; các quyết định này được ghi trong bảng [S1].

| Khía cạnh | Phần được giữ lại | Phần bị loại bỏ | Kiểu tiêu chí | Ảnh hưởng tới phân tích | Nguồn |
|---|---|---|---|---|---|
| User | 1.000 nhân viên giả định; nhân viên nghỉ việc vẫn xuất hiện như người ngoài trong email | Không có | Theo mục đích nghiên cứu | Có hiện tượng nghỉ việc để nghiên cứu | [S1] |
| Loại tài khoản | Tài khoản người dùng; quản trị viên có vai trò `ITAdmin` | Tài khoản dịch vụ, tài khoản máy | Theo mục đích nghiên cứu | Không nghiên cứu được lạm dụng tài khoản dịch vụ | [S1] |
| Host / thiết bị | Máy riêng của từng người và 100 máy dùng chung | Máy chủ | Theo mục đích nghiên cứu | Không có hoạt động trên máy chủ | [S1] |
| Dịch vụ / nguồn log | Đăng nhập, thiết bị, sao chép file, email, web, LDAP, tâm lý | Mọi nguồn khác, như VPN, ứng dụng, cơ sở dữ liệu | Theo mục đích nghiên cứu | Kịch bản ngoài các nguồn này không quan sát được | [S1] |
| Loại sự kiện | Logon, Logoff, mở khóa màn hình (ghi là Logon) | Khóa màn hình; một số Logon hằng ngày bị cố ý không ghi để mô phỏng dữ liệu bẩn; một số Disconnect bị thiếu | Theo mục đích nghiên cứu (mô phỏng dữ liệu bẩn) | Số Logon không tương ứng số phiên làm việc; không ghép cặp Logon–Logoff hay Connect–Disconnect một cách tuyệt đối được | [S1] |
| Địa lý / vùng mạng | Không áp dụng: không có trường mạng | Không áp dụng | Không áp dụng | Không áp dụng | [S1] |
| Khối lượng | Dữ liệu red team được chèn với mật độ cao bất thường (*dense needles*) | Không áp dụng | Theo mục đích nghiên cứu | Tỷ lệ ca dương bị đẩy lên rất cao so với thực tế; precision và khối lượng cảnh báo không đại diện cho vận hành thật | [S1, S2] |

### 8.3. Ẩn danh hóa

| Thực thể | Có ẩn danh không | Cách ẩn danh | Nhất quán giữa các bản ghi / file | Giữ được quan hệ giữa các thực thể |
|---|---|---|---|---|
| User | Không áp dụng: danh tính được sinh, không có người thật | Không áp dụng | Không rõ; tài liệu không nói trực tiếp | Không rõ |
| IP | Không áp dụng: không có trường IP | Không áp dụng | Không áp dụng | Không áp dụng |
| Host | Không áp dụng: tên máy được sinh | Không áp dụng | Không rõ | Không rõ |

### 8.4. Known Gaps / Errors

| Vấn đề | Phạm vi | Nguồn |
|---|---|---|
| `id` chỉ duy nhất trong một file, không duy nhất trên toàn dataset | `logon.csv`, `device.csv` (errata của tác giả) | [S1] |
| Một số Logon hằng ngày cố ý không được ghi | `logon.csv` | [S1] |
| Một số Connect thiếu Disconnect, vì người dùng tắt máy trước khi rút thiết bị | `device.csv` | [S1] |
| Phần lớn tên miền được sinh ngẫu nhiên và có thể trỏ tới trang độc hại; không truy cập các URL | `http.csv` | [S1] |
| Tài liệu không thống nhất về số ca: readme ghi "two instances of insider threats", answer key liệt kê 70 ca cho r4.2 | Toàn dataset | [S1, S2, S3] |

## 9. Nhãn

| Thuộc tính | Giá trị |
|---|---|
| Label Availability | Có, trong answer key tách riêng khỏi log [S2] |
| Labeling Method | Ground truth theo kịch bản cài sẵn: nhà phát hành liệt kê các ca red team đã chèn vào dữ liệu [S2] |
| Mức chi tiết của nhãn | Hai mức: user trong một khoảng thời gian, kèm danh sách sự kiện quan sát được của từng ca [S2] |
| Độ phủ | Toàn bộ ca đã chèn được liệt kê; `insiders.csv` là "master file of true positives" [S2]. Người dùng không có trong answer key không có ca nào được chèn, nhưng hành vi của họ không được xác minh độc lập |

Answer key của r4.2 có 70 ca, mỗi ca thuộc một người dùng khác nhau [S3]:

| Kịch bản | Mô tả [S2] | Số ca [S3] |
|---|---|---|
| 1 | Người dùng trước đây không dùng thiết bị di động hay làm ngoài giờ bắt đầu đăng nhập ngoài giờ, dùng thiết bị di động, tải dữ liệu lên wikileaks.org, rồi nghỉ việc ngay sau đó | 30 |
| 2 | Người dùng bắt đầu xem trang tuyển dụng và xin việc ở công ty đối thủ; trước khi nghỉ, dùng thiết bị di động với tần suất cao hơn hẳn để lấy dữ liệu | 30 |
| 3 | Quản trị viên bất mãn tải keylogger, dùng thiết bị di động chép nó sang máy của cấp trên; hôm sau dùng thông tin đánh cắp để đăng nhập dưới tên cấp trên, gửi email hàng loạt gây hoảng loạn, rồi nghỉ việc | 10 |

Kịch bản 4 và 5 có mô tả trong `scenarios.txt` [S2], nhưng không có ca nào cho r4.2 trong answer key [S3].

| Trường / file nhãn | Giá trị | Ý nghĩa theo tác giả | Giới hạn diễn giải |
|---|---|---|---|
| Dòng trong `insiders.csv` | `dataset`, `scenario`, `details`, `user`, `start`, `end` | Một ca red team: kịch bản, người dùng, file quan sát chi tiết, thời điểm bắt đầu và kết thúc [S2] | Không phải mọi hoạt động của người dùng trong khoảng thời gian đó đều thuộc ca |
| File chi tiết `r4.2-<kịch bản>/<file>` | Dòng có độ dài thay đổi; cột đầu là loại dữ liệu, các dòng sắp theo thời gian | Các sự kiện quan sát được của một ca [S2] | Thuộc danh sách không chứng minh từng sự kiện là độc hại |
| Người dùng không có trong `insiders.csv` | Không có dòng | Không có ca nào được chèn [S2] | Không đồng nghĩa với đã xác minh là bình thường |

Ngữ nghĩa nhãn dạng máy đọc được khai báo trong [label_registry.yaml](../../../contracts/label_registry.yaml). Trường nhãn không được dùng làm feature khi suy luận.

## 10. Hướng dẫn sử dụng của tác giả

| Thuộc tính | Giá trị |
|---|---|
| Intended Use | Kiểm thử phương pháp phát hiện insider threat [S5]. Các chiều dữ liệu tác giả coi là hợp lệ cho anomaly detection: thay đổi hành vi đột ngột, giờ đăng nhập bất thường với chính người đó, đăng nhập vào máy riêng của người khác, dùng thiết bị di động bất thường, nghỉ việc (như một chỉ báo), số email mỗi ngày, thay đổi thói quen duyệt web, người nhận email bất thường, chủ đề của web, email và file [S1] |
| Not Recommended For | Tác giả không nêu trực tiếp. Tác giả lưu ý hai điểm: mật độ dữ liệu red team cao một cách phi thực tế, và dữ liệu tâm lý sẽ không quan sát được trong triển khai thật [S1] |

## 11. Đánh giá mức phù hợp với dự án

Nhóm đánh giá dựa trên mục 1–10.

| Hướng nghiên cứu | Đánh giá | Căn cứ (dẫn mục) |
|---|---|---|
| Baseline giờ đăng nhập theo người dùng | **Conditional** | Có thói quen ổn định theo người dùng, nhưng dữ liệu sinh theo quy tắc và một số Logon bị cố ý bỏ (mục 5.2, 8.2) |
| Đăng nhập vào máy của người khác | **Conditional** | Có cặp người dùng–máy và máy được giao; liên quan kịch bản 3 (mục 7, 9) |
| Dùng thiết bị di động và sao chép file bất thường | **Conditional** | Có `device.csv` và `file.csv`; liên quan kịch bản 1 và 2 (mục 4, 9) |
| Lạm dụng quyền quản trị | **Conditional** | Có vai trò `ITAdmin`, quan hệ quản lý và 10 ca kịch bản 3; nhãn là ground truth mô phỏng (mục 7, 9) |
| Brute-force, password spray, ATO trên dịch vụ web | **Not Evaluable** | Không có đăng nhập thất bại, IP hay MFA (mục 4) |
| Khối lượng cảnh báo và tỷ lệ báo nhầm thực tế | **Not Evaluable** | Mật độ ca dương phi thực tế (mục 8.2) |
| Feature từ dữ liệu tâm lý | **Not Evaluable** cho phát hiện | Không quan sát được trong thực tế (mục 10) |

**Vai trò đề xuất:** dùng cho kịch bản lạm dụng quyền và hành vi nội bộ (mục 4, 9). Không dùng cho đăng nhập trên dịch vụ và ước lượng tỷ lệ báo nhầm thực tế (mục 4, 8.2). Nhãn là ground truth của kịch bản mô phỏng (mục 9).

**Điểm cần kiểm chứng khi làm EDA:**
- Tên cột thật của file email: tài liệu ghi `attachment_count`; kiểm kê ban đầu của nhóm thấy header là `attachments`.
- Số dòng của từng file và khoảng thời gian thật của dữ liệu hoạt động (mục 6, 7).
- `user` và `pc` có nhất quán giữa các file và với LDAP không (mục 8.3).
- Cấu trúc, ý nghĩa và khoảng thời gian của các file `LDAP/*.csv`, mà readme không mô tả (mục 4, 6, 7).
- Mỗi dòng trong file chi tiết của answer key có khớp với đúng một dòng trong log gốc không (mục 9).

## 12. Tài liệu tham chiếu

- **[S1]** CERT Division, SEI, CMU. *Release 4, Dataset 2 Notes*, `readme.txt` đi kèm bản r4.2. Nội dung dùng: mô tả file, trường, quy tắc sinh dữ liệu, dấu hiệu bất thường, errata (mục 2–10).
- **[S2]** CERT Division, SEI, CMU. `answers/readme.txt` và `answers/scenarios.txt` trong `answers.tar.bz2`. Nội dung dùng: cấu trúc answer key, mô tả kịch bản (mục 8, 9).
- **[S3]** CERT Division, SEI, CMU. `answers/insiders.csv` trong `answers.tar.bz2`: danh sách ca red team. Nội dung dùng: số ca theo kịch bản của r4.2, định dạng thời gian (mục 6, 9).
- **[S4]** ExactData, LLC. *End User Agreement*, `license.txt` đi kèm dữ liệu. Copyright 2011. Nội dung dùng: công cụ sinh dữ liệu (mục 1, 4, 5).
- **[S5]** Lindauer, B. *Insider Threat Test Dataset*. Carnegie Mellon University, KiltHub, 2020. <https://doi.org/10.1184/R1/12841247.v1>. Nội dung dùng: nhà phát hành, tài trợ, giấy phép, mục đích (mục 1, 2, 5).
- **[S6]** Glasser, J., & Lindauer, B. *Bridging the Gap: A Pragmatic Approach to Generating Insider Threat Data*. IEEE Security and Privacy Workshops, 2013. <https://www.ieee-security.org/TC/SPW2013/papers/data/5017a098.pdf>. Nội dung dùng: phương pháp sinh dữ liệu (mục 1, 2).
