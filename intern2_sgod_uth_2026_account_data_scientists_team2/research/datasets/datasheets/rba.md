---
source_id: rba
title: Login Data Set for Risk-Based Authentication
document_type: dataset_survey
last_updated: 2026-11-27
source_manifest: ../../../data/sources/rba.yaml
---

# Dataset survey: Login Data Set for Risk-Based Authentication

> **Tóm tắt:** `rba` phù hợp **có điều kiện** cho nghiên cứu hành vi đăng nhập và tín hiệu Account Takeover (ATO).
> Dữ liệu được tổng hợp từ log đăng nhập thật của một dịch vụ SSO production; hành vi theo từng tài khoản được giữ ở mức thống kê, nhưng IP, vị trí, user agent, RTT và timestamp là giá trị sinh lại. Dataset chỉ có sự kiện đăng nhập, nên không đánh giá được phiên, MFA, khôi phục tài khoản hay hành động sau đăng nhập; nhãn ATO gồm 87 lần đăng nhập dương do nguồn báo cáo, nhãn âm chưa được xác minh.

## 1. Thông tin định danh

| Thuộc tính | Giá trị |
|---|---|
| Dataset Name | Login Data Set for Risk-Based Authentication [S1] |
| Abbreviation | Không có tên viết tắt chính thức; dự án dùng `rba` |
| Version / Release | v1.0.0 [S4] |
| Institution / Publisher | Stephan Wiefling, Paul René Jørgensen, Sigurd Thunem, Luigi Lo Iacono [S1, S3] |
| Publication Year | 2022 [S2, S4] |
| DOI / Persistent Identifier | Dataset: `10.5281/zenodo.6782156` [S4]; bài báo: `10.1145/3546069` [S2] |
| Official URL | <https://github.com/das-group/rba-dataset> [S1]; bản phát hành trên Zenodo [S4] |
| Primary Citation | Wiefling, S., Jørgensen, P. R., Thunem, S., & Lo Iacono, L. (2022). *Pump Up Password Security! Evaluating and Enhancing Risk-Based Authentication on a Real-World Large-Scale Online Service*. ACM Transactions on Privacy and Security [S1, S2] |
| License | CC BY 4.0 [S1, S3] |

## 2. Mục đích tạo dataset

| Thuộc tính | Giá trị |
|---|---|
| Target Task | Risk-based authentication (RBA) [S1] |
| Động cơ của tác giả | Cho phép tái lập nghiên cứu về hành vi của mô hình RBA Freeman et al. (2016) trên một dịch vụ lớn ngoài thực tế, và hỗ trợ đánh giá, cải tiến thuật toán RBA trong điều kiện gần thực tế [S1, S2] |

## 3. Tổ chức phát sinh dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| Source Organization | Dịch vụ SSO của Telenor, công ty viễn thông Na Uy [S2] |
| Organization Type | Doanh nghiệp [S2] |
| Industry | Viễn thông [S2] |
| User Type | Khách hàng bên ngoài: khách hàng dùng SSO để truy cập dịch vụ của công ty, ví dụ lưu trữ đám mây và thông tin hóa đơn [S1, S2] |
| Geography | Dịch vụ đặt tại Na Uy [S1]; lượt đăng nhập đến từ nhiều quốc gia [S2]. Múi giờ của dữ liệu: Không rõ |

## 4. Hệ thống sinh ra dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| System Category | Xác thực đăng nhập qua Single Sign-On (SSO) [S1] |
| Specific Software / Platform | Không rõ |
| Log Sources | Một nguồn: các lần thử đăng nhập vào SSO [S1] |

**Observable Scope:**

- **Ghi được:** mỗi lần thử đăng nhập cùng kết quả thành công hoặc thất bại; IP và thông tin suy ra từ IP (quốc gia, vùng, thành phố, ASN); user agent và thông tin suy ra từ user agent (OS, trình duyệt, loại thiết bị); RTT đo phía server; tài khoản và thời điểm [S1].
- **Không ghi được:** hoạt động sau khi đăng nhập, phiên, MFA hoặc yêu cầu xác thực lại, thay đổi mật khẩu hoặc thông tin khôi phục, thao tác trên dữ liệu. Tài liệu chỉ mô tả trường của lần thử đăng nhập [S1].

## 5. Bản chất dữ liệu

### 5.1. Môi trường phát sinh

**Phân loại:** Production [S1, S2]

**Mô tả:** Dữ liệu gốc là log đăng nhập của dịch vụ SSO đang phục vụ hơn 3,3 triệu người dùng thật, thu thập từ 02/2020 đến 02/2021 [S1, S2]. Bản công bố không phải log gốc mà là bản tổng hợp từ log đó (mục 5.2).

### 5.2. Tính xác thực của dữ liệu

**Phân loại:** Real-derived Synthetic; khớp `data_origin: public_synthetic_derived` trong manifest [S1]

Nhà phát hành cảnh báo giá trị các trường "hợp lý nhưng hoàn toàn nhân tạo" và không được dùng trong hệ thống production như IDS [S1]. Với dữ liệu phân loại, phân phối xác suất của giá trị trên toàn bộ người dùng và trong từng người dùng được giữ giống dữ liệu gốc. Các dữ liệu khác được sinh ngẫu nhiên nhưng giữ quan hệ logic và thứ tự thời gian giữa các trường [S1].

| Trường / thành phần | Trạng thái | Hệ quả cho phân tích |
|---|---|---|
| Phân phối của trường phân loại, toàn cục và theo người dùng | Giữ nguyên thống kê [S1] | Đặc trưng kiểu "giá trị mới hoặc hiếm so với lịch sử của tài khoản" (đúng loại đặc trưng mô hình Freeman dùng) vẫn có ý nghĩa thống kê |
| `Login Timestamp` | Bị thay đổi, có yếu tố ngẫu nhiên; giữ thứ tự thời gian [S1] | Dùng được cho thứ tự và số lượng đăng nhập; khoảng cách thời gian giữa các lần đăng nhập không phải giá trị thật, nên không dùng cho nhịp, giờ trong ngày hay thời điểm thật của sự kiện gốc |
| `IP Address`, `ASN`, `Country` | Sinh lại: quốc gia được gán ngẫu nhiên cho mỗi giá trị gốc khác nhau, ASN chọn theo quốc gia, IP sinh trong ASN đó; IP gần như chắc chắn không có trong dữ liệu gốc [S1] | Không tra được danh tiếng IP hay ASN bên ngoài; không suy luận được nhà mạng hay vị trí thật |
| `Region`, `City` | Suy ra từ IP đã sinh; không phản ánh quan hệ logic của dữ liệu gốc [S1] | Không dùng để phân tích quan hệ vị trí ở mức vùng hoặc thành phố, kể cả "di chuyển bất khả thi" |
| `Device Type` | Giữ nguyên như dữ liệu gốc [S1] | Dùng được |
| `OS Name and Version`, `Browser Name and Version`, `User Agent String` | Sinh lại theo chuỗi loại thiết bị → OS → trình duyệt → user agent; giữ quan hệ logic với dữ liệu gốc [S1] | Phân tích thay đổi môi trường máy khách dùng được; chuỗi user agent cụ thể không có thật |
| `Round-Trip Time [ms]` | Giá trị giống thực tế nhưng được rút ngẫu nhiên theo trạng thái đăng nhập và vị trí đã sinh, gán lại giữa các người dùng cùng vị trí [S1] | Phân phối theo vị trí còn ý nghĩa; chuỗi RTT của một người dùng không phải chuỗi thật |
| `User ID` | Bí danh ngẫu nhiên [S1] | Dùng được để nối lịch sử trong dataset; không nối được với nguồn khác |
| `Login Successful`, `Is Attack IP`, `Is Account Takeover` | Không rõ: tài liệu không nói trường này được giữ nguyên hay sinh lại | Phải đọc kết quả phân tích trên nhãn với giả định chưa kiểm chứng |

## 6. Bối cảnh thời gian

| Thuộc tính | Giá trị |
|---|---|
| Collection Start | 02/2020 [S1, S2] |
| Collection End | 02/2021 [S1, S2] |
| Duration | Khoảng một năm [S2] |
| Time Representation | Giờ đã được tổng hợp lại [S1] |
| Time Resolution | Không rõ; tài liệu chỉ ghi "64 Bit timestamp" mà không nêu đơn vị [S1] |
| Timezone của timestamp | Không rõ |

Hình phân bố lượt đăng nhập trong README dùng trục tháng từ tháng 1 đến tháng 12, trong khi dữ liệu gốc được thu thập từ 02/2020 đến 02/2021 [S1]. Tài liệu không giải thích timestamp tổng hợp nằm trong khoảng lịch nào.

## 7. Thành phần dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| Record Unit | Một lần thử đăng nhập vào SSO [S1] |
| Quy mô công bố | Hơn 3,3 triệu người dùng [S1, S2]. Số lần thử đăng nhập: README và Zenodo ghi hơn 33 triệu [S1, S4], bài báo ghi 31,3 triệu [S2] |

| File / bảng | Record Unit | Nội dung | Quy mô theo tài liệu |
|---|---|---|---|
| `rba-dataset.csv` | Lần thử đăng nhập | Toàn bộ dữ liệu | Xem dòng Quy mô công bố |
| `README.md`, `RESULTS.md`, `LICENSE`, `images/` | Không áp dụng | Tài liệu, kết quả tái lập, giấy phép | Không áp dụng |

| Nhóm trường | Trường | Ý nghĩa theo tài liệu |
|---|---|---|
| Tài khoản | `User ID` | Số định danh của tài khoản liên quan; bí danh ngẫu nhiên [S1] |
| Thời gian | `Login Timestamp` | Thời điểm của lần thử đăng nhập; 64-bit [S1] |
| Kết quả | `Login Successful` | `True` nếu đăng nhập thành công, `False` nếu thất bại [S1] |
| Mạng | `IP Address` | IP của lần thử đăng nhập [S1] |
| | `Country`, `Region`, `City` | Suy ra từ IP [S1] |
| | `ASN` | Số hiệu hệ tự trị suy ra từ IP; miền 0–600000 [S1] |
| Máy khách | `User Agent String` | Chuỗi user agent máy khách gửi lên [S1] |
| | `OS Name and Version`, `Browser Name and Version` | Suy ra từ user agent [S1] |
| | `Device Type` | `mobile`, `desktop`, `tablet`, `bot`, `unknown`; để trống khi không phân tích được user agent [S1] |
| Độ trễ | `Round-Trip Time [ms]` | Độ trễ giữa máy khách và server đo phía server, miền 1–8.600.000 ms [S1] |
| Nhãn | `Is Attack IP`, `Is Account Takeover` | Xem mục 9 [S1] |

## 8. Thu thập, lựa chọn và xử lý trước khi công bố

### 8.1. Đường thu thập

**Cách thu thập:** Không rõ. Tài liệu chỉ nêu dữ liệu đăng nhập được thu thập tại dịch vụ SSO, không nêu thu trực tiếp hay qua hệ thống trung gian [S1, S2].

### 8.2. Phạm vi dữ liệu

**Mức đầy đủ:** Không rõ. Tài liệu không nói bản công bố chứa mọi lần thử đăng nhập trong khoảng thu thập hay chỉ một phần [S1, S2].

| Khía cạnh | Phần được giữ lại | Phần bị loại bỏ | Kiểu tiêu chí | Ảnh hưởng tới phân tích | Nguồn |
|---|---|---|---|---|---|
| User | Hơn 3,3 triệu người dùng của SSO | Không rõ | Không rõ | Không rõ | [S1, S2] |
| Loại tài khoản | Không rõ | Không rõ | Không rõ | Không biết dữ liệu có tài khoản dịch vụ hay tài khoản kiểm thử | |
| Host / thiết bị | Không áp dụng: không có trường máy chủ; có `Device Type` của máy khách, gồm cả `bot` | Không rõ | Không rõ | Lượt đăng nhập từ bot nằm trong dữ liệu | [S1] |
| Dịch vụ / nguồn log | Chỉ log đăng nhập SSO | Mọi hoạt động khác của các dịch vụ phía sau SSO | Theo mục đích nghiên cứu: dataset phục vụ RBA | Không quan sát được hành vi sau đăng nhập | [S1] |
| Loại sự kiện | Lần thử đăng nhập thành công và thất bại; gồm cả 1.526 dòng có user agent không phân tích được | Không rõ | Theo mục đích nghiên cứu (giữ lại dòng lỗi vì có thể hữu ích) | Có thể nghiên cứu đăng nhập thất bại | [S1] |
| Địa lý / vùng mạng | Lượt đăng nhập từ nhiều quốc gia | Không rõ | Không rõ | Không rõ | [S2] |
| Khối lượng | Không rõ | Không rõ | Không rõ | Không rõ | |

### 8.3. Ẩn danh hóa

| Thực thể | Có ẩn danh không | Cách ẩn danh | Nhất quán giữa các bản ghi / file | Giữ được quan hệ giữa các thực thể |
|---|---|---|---|---|
| User | Có | Thay bằng bí danh ngẫu nhiên [S1] | Không rõ; tài liệu không nói trực tiếp | Không rõ |
| IP | Có | Sinh lại theo chuỗi quốc gia → ASN → IP; quốc gia gán theo từng giá trị gốc khác nhau [S1] | Không rõ | Quan hệ IP–vị trí của dữ liệu gốc không được giữ [S1] |
| Host | Không áp dụng: dataset không có trường máy chủ | Không áp dụng | Không áp dụng | Không áp dụng |

Nhà phát hành cho biết người dùng đã đồng ý cho việc thu thập dữ liệu phục vụ nghiên cứu, và bản tổng hợp được tạo theo thỏa thuận với chủ dữ liệu để không thể nhận dạng lại khách hàng [S1].

### 8.4. Known Gaps / Errors

| Vấn đề | Phạm vi | Nguồn |
|---|---|---|
| Một số IP và ASN không có thật ngoài thực tế, sinh ra do xung đột khi tổng hợp; theo tác giả không ảnh hưởng điểm rủi ro của mô hình Freeman | IP trong `10.0.0.0/8`; ASN ≥ 500.000 | [S1] |
| User agent không phân tích được, `Device Type` để trống | 1.526 dòng | [S1] |
| RTT theo quốc gia và theo vùng trong Na Uy chỉ có xu hướng tương tự, không giống kết quả gốc, do số bản ghi theo vị trí thay đổi khi tổng hợp | `Round-Trip Time [ms]` | [S1, S5] |
| Tài liệu không thống nhất về quy mô: hơn 33 triệu lần thử đăng nhập theo README và Zenodo, 31,3 triệu theo bài báo | Toàn dataset | [S1, S2, S4] |

## 9. Nhãn

| Thuộc tính | Giá trị |
|---|---|
| Label Availability | Có [S1] |
| Labeling Method | `Is Account Takeover`: do đội ứng cứu sự cố của dịch vụ xác định [S1]. `Is Attack IP`: IP có trong một tập dữ liệu kẻ tấn công đã biết; tài liệu không nêu tập dữ liệu đó là gì [S1] |
| Mức chi tiết của nhãn | Bản ghi: từng lần thử đăng nhập [S1] |
| Độ phủ | 87 lần đăng nhập thành công được xác định là ATO [S2]. Không rõ đội ứng cứu sự cố đã phát hiện được bao nhiêu phần trong tổng số ATO thật. Nhãn âm không được xác minh |

| Trường / file nhãn | Giá trị | Ý nghĩa theo tác giả | Giới hạn diễn giải |
|---|---|---|---|
| `Is Account Takeover` | `True` | Lần đăng nhập được đội ứng cứu sự cố xác định là ATO [S1] | Chỉ gồm ca đã bị phát hiện; nhiều lần đăng nhập dương có thể thuộc cùng một sự cố, mà tài liệu không có mã sự cố |
| | `False` | Lần đăng nhập không được gắn nhãn ATO [S1] | Chưa gắn nhãn, không phải đã xác minh hợp lệ |
| `Is Attack IP` | `True` | IP có trong tập dữ liệu kẻ tấn công đã biết [S1] | Là chỉ báo về IP, không phải kết luận ATO. IP trong bản công bố đã được sinh lại (mục 5.2), nên không đối chiếu được với nguồn threat intelligence bên ngoài |
| | `False` | IP không có trong tập dữ liệu đó [S1] | Không khẳng định IP an toàn |

Ngữ nghĩa nhãn dạng máy đọc được khai báo trong [label_registry.yaml](../../../contracts/label_registry.yaml). Trường nhãn không được dùng làm feature khi suy luận.

## 10. Hướng dẫn sử dụng của tác giả

| Thuộc tính | Giá trị |
|---|---|
| Intended Use | Tái lập kết quả của bài báo về hành vi RBA với các đặc trưng IP (IP, quốc gia, ASN) và user agent (chuỗi đầy đủ, OS, trình duyệt, loại thiết bị); đánh giá và cải tiến thuật toán RBA trong điều kiện gần thực tế [S1] |
| Not Recommended For | Hệ thống production, ví dụ hệ thống phát hiện xâm nhập, vì giá trị các trường là nhân tạo [S1] |

## 11. Đánh giá mức phù hợp với dự án

Nhóm đánh giá dựa trên mục 1–10.

| Hướng nghiên cứu | Đánh giá | Căn cứ (dẫn mục) |
|---|---|---|
| Số lượng và lịch sử đăng nhập theo tài khoản, theo thứ tự sự kiện | **Conditional** | Có tài khoản và thứ tự thời gian; timestamp đã tổng hợp lại với yếu tố ngẫu nhiên nên không phân tích được nhịp hay khoảng cách thời gian; chưa rõ đơn vị và múi giờ (mục 5.2, 6) |
| Giá trị mới hoặc hiếm so với lịch sử tài khoản: quốc gia, ASN, OS, trình duyệt, loại thiết bị | **Conditional** | Phân phối theo người dùng được giữ, nhưng giá trị cụ thể đã sinh lại (mục 5.2) |
| Đăng nhập thất bại, dò mật khẩu, credential stuffing | **Conditional** | Có `Login Successful` và `Is Attack IP`, nhưng không rõ nguồn của chỉ báo IP tấn công (mục 7, 9) |
| Mối liên hệ giữa ngữ cảnh đăng nhập và ATO | **Conditional** | 87 lần đăng nhập dương, không có mã sự cố, nhãn âm chưa xác minh (mục 9) |
| Phân tích vị trí ở mức vùng hoặc thành phố, di chuyển bất khả thi, nhịp và giờ đăng nhập | **Not Evaluable** | Quan hệ IP–vị trí không được giữ và timestamp đã tổng hợp lại (mục 5.2) |
| MFA, khôi phục tài khoản, chiếm phiên, xuất dữ liệu | **Not Evaluable** | Dataset chỉ có lần thử đăng nhập (mục 4) |
| Đánh giá tại đúng thời điểm ra quyết định | **Not Evaluable** | Không có thời điểm khả dụng của dữ liệu và của nhãn (mục 6, 9) |

**Vai trò đề xuất:** dùng cho kịch bản đăng nhập và tín hiệu ATO trên dịch vụ (mục 4, 9). Không dùng cho phiên, MFA, khôi phục tài khoản và hành động sau đăng nhập (mục 4). Nhãn là sự cố do nguồn báo cáo; nhãn âm chưa được xác minh (mục 9).

**Điểm cần kiểm chứng khi làm EDA:**
- Quy mô thật của file, vì tài liệu ghi hai con số khác nhau (mục 7). Kiểm kê ban đầu của nhóm đếm được 31.269.264 dòng, khớp với bài báo, và 4.304.857 giá trị `User ID`, nhiều hơn con số "hơn 3,3 triệu người dùng" trong tài liệu. Cần tìm nguyên nhân trước khi dùng `User ID` làm đơn vị phân tích.
- Định dạng, đơn vị và khoảng lịch thật của `Login Timestamp` (mục 6).
- Số dòng `Is Account Takeover = True` so với con số 87 trong bài báo, và số tài khoản liên quan (mục 9).
- Tỷ lệ thiếu của từng trường, đặc biệt `Round-Trip Time [ms]` và `Device Type` (mục 8.4).


> Kiểm chứng trên toàn dữ liệu và các lệch tài liệu: xem [báo cáo EDA RBA](../../../reports/eda/rba/report.md), gồm quy mô, cột index, số ATO và bản ghi ATO thất bại; giữ nguyên mô tả nguồn bên dưới.

## 12. Tài liệu tham chiếu

- **[S1]** DAS Group. *Login Data Set for Risk-Based Authentication*, README. <https://github.com/das-group/rba-dataset/blob/v1.0.0/README.md>; bản đi kèm dataset `README.md`. v1.0.0. Nội dung dùng: mục 1–10.
- **[S2]** Wiefling, S., Jørgensen, P. R., Thunem, S., & Lo Iacono, L. *Pump Up Password Security! Evaluating and Enhancing Risk-Based Authentication on a Real-World Large-Scale Online Service*. ACM Transactions on Privacy and Security, 2022. DOI <https://doi.org/10.1145/3546069>; preprint <https://arxiv.org/abs/2206.15139>. Nội dung dùng: tổ chức nguồn, quy mô, số lần đăng nhập ATO (mục 3, 5–9).
- **[S3]** `LICENSE` đi kèm dataset. CC BY 4.0. Nội dung dùng: mục 1.
- **[S4]** Zenodo. *Login Data Set for Risk-Based Authentication*, v1.0.0. <https://zenodo.org/records/6782156>. Nội dung dùng: phiên bản, DOI, quy mô công bố (mục 1, 7).
- **[S5]** `RESULTS.md` đi kèm dataset. v1.0.0. Nội dung dùng: giới hạn tái lập RTT (mục 8.4).
