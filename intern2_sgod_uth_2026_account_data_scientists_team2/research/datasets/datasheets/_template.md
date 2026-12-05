---
source_id: <source_id>
title: <Dataset Name>
document_type: dataset_survey
last_updated: <YYYY-MM-DD>
source_manifest: ../../../data/sources/<source_id>.yaml
---

<!--
CÁCH DÙNG TEMPLATE

Dataset survey là bước tìm hiểu dataset qua tài liệu mô tả: bài báo gốc, README, trang
công bố, các nghiên cứu đã sử dụng. Mục tiêu là xác định dataset là gì, được tạo ra thế
nào, đáng tin đến đâu và có phù hợp với bài toán hay không. Bước này làm TRƯỚC khi phân
tích nội dung dữ liệu.
- Survey đọc VỀ dữ liệu qua tài liệu; EDA đọc CHÍNH dữ liệu.
- Survey cho biết khi vào EDA cần kiểm tra gì và không được tin vào điều gì.

Quy ước:
1. Copy file thành <source_id>.md; source_id trùng tên file trong data/sources/.
2. Mỗi khẳng định phải ghi nguồn [S#], khai báo ở mục 12.
3. Tài liệu không nêu thì ghi "Không rõ"; không suy đoán. Mục không liên quan thì ghi
   "Không áp dụng" và nêu lý do. Thông tin mô phỏng thì ghi "giả định".
4. Tách bạch lời tác giả (mục 1–10) với nhận định của mục 11. Nhận định của
   nhóm ghi "Nhóm đánh giá", không gắn [S#] như thể đó là lời tác giả.
5. Viết phần Tóm tắt sau cùng.
6. Xóa mọi comment hướng dẫn trước khi commit.
-->

# Dataset survey: <Dataset Name>

> **Tóm tắt:** <source_id> phù hợp **<có / có điều kiện / không>** cho <hướng nghiên cứu>.
> <Một câu về bản chất dữ liệu (môi trường + tính xác thực)>. <Một câu về giới hạn lớn nhất và những gì dataset không đánh giá được.>

## 1. Thông tin định danh

| Thuộc tính | Giá trị |
|---|---|
| Dataset Name | <Tên chính thức> [S#] |
| Abbreviation | <Tên viết tắt / Không có> |
| Version / Release | <Phiên bản đang dùng>; khớp `release` trong manifest [S#] |
| Institution / Publisher | <Tổ chức hoặc tác giả tạo và công bố> [S#] |
| Publication Year | <Năm công bố dataset, khác thời gian thu thập> [S#] |
| DOI / Persistent Identifier | <DOI / Không có> [S#] |
| Official URL | <Website hoặc repository chính thức> [S#] |
| Primary Citation | <Bài báo gốc cần trích dẫn khi sử dụng> [S#] |
| License | <Tên giấy phép; nếu các nguồn ghi khác nhau thì nêu từng nguồn>; khớp `license` trong manifest [S#] |

## 2. Mục đích tạo dataset

| Thuộc tính | Giá trị |
|---|---|
| Target Task | <authentication / risk-based authentication / insider threat / UEBA / anomaly detection / intrusion detection / log parsing / root cause analysis (RCA) / ...> [S#] |
| Động cơ của tác giả | <Vấn đề tác giả muốn giải quyết khi tạo dataset> [S#] |

## 3. Tổ chức phát sinh dữ liệu

Log trong dataset ghi lại hoạt động bên trong tổ chức nào.

| Thuộc tính | Giá trị |
|---|---|
| Source Organization | <Tổ chức mà log phản ánh hoạt động; có thể khác Publisher; ghi "giả định" nếu là mô phỏng> [S#] |
| Organization Type | <Doanh nghiệp / viện nghiên cứu / cơ quan nhà nước / tổ chức giáo dục / tổ chức phi lợi nhuận / ...> [S#] |
| Industry | <Dịch vụ IT / viễn thông / tài chính / nghiên cứu / giáo dục / ...> [S#] |
| User Type | <Nhân viên nội bộ / khách hàng bên ngoài / cả hai> [S#] |
| Geography | <Quốc gia; múi giờ của tổ chức> [S#] |

## 4. Hệ thống sinh ra dữ liệu

Các bản ghi bắt nguồn từ hoạt động của hệ thống nào.

| Thuộc tính | Giá trị |
|---|---|
| System Category | <Xác thực đăng nhập / SSO, quản lý danh tính / lưu trữ đám mây / máy chủ web / email / cơ sở dữ liệu / hệ điều hành máy trạm / hạ tầng mạng (firewall, DNS, VPN) / IDS / SIEM / ...> [S#] |
| Specific Software / Platform | <Nextcloud, Active Directory, Apache, Suricata, ... / Không rõ> [S#] |
| Log Sources | <Một nguồn / nhiều nguồn>; nếu nhiều nguồn, liệt kê trong bảng dưới [S#] |

<!-- Bỏ bảng dưới nếu chỉ có một nguồn log. -->

| Nguồn log | Hệ thống / phần mềm | Ghi lại hoạt động gì |
|---|---|---|
| <logon / email / http / ...> | <...> | <...> [S#] |

**Observable Scope:**

- **Ghi được:** <các hoạt động hệ thống này quan sát được> [S#]
- **Không ghi được:** <các hoạt động nằm ngoài tầm nhìn của hệ thống, ví dụ log đăng nhập không thấy người dùng làm gì sau khi đăng nhập> [S#]

## 5. Bản chất dữ liệu

### 5.1. Môi trường phát sinh

Dữ liệu được tạo ra trong hoàn cảnh nào.

**Phân loại:** <Production / Testbed / Simulation / Other> [S#]

<!--
- Production: hệ thống thật phục vụ người dùng thật; log là sản phẩm phụ của hoạt động thật.
- Testbed: hệ thống dựng riêng bằng phần mềm thật để thu dữ liệu; người dùng và tấn công
  do chương trình giả lập.
- Simulation: không có hệ thống thật vận hành; chương trình trực tiếp sinh ra bản ghi log.
- Other: môi trường khác, ví dụ phòng lab có người thật tham gia theo kịch bản. Bắt buộc mô tả.
-->

**Mô tả:** <Bối cảnh cụ thể; bắt buộc nếu chọn Other>

### 5.2. Tính xác thực của dữ liệu

Các giá trị trong dataset có phải là giá trị thật đã xảy ra không.

**Phân loại:** <Real-world / Real-derived Synthetic / Fully Synthetic / Hybrid>; khớp `data_origin` trong manifest [S#]

<!--
- Real-world: ghi nhận từ hoạt động thực; có thể đã ẩn danh định danh nhưng hành vi giữ nguyên.
- Real-derived Synthetic: dữ liệu nhân tạo được tổng hợp dựa trên dữ liệu thực.
- Fully Synthetic: dữ liệu được tạo ra hoàn toàn nhân tạo.
- Hybrid: nền hoạt động thật cộng thành phần nhân tạo được chèn vào (ví dụ log thật +
  tấn công giả lập được tiêm vào).
Với Real-derived Synthetic và Hybrid: bắt buộc điền bảng dưới.
-->

| Trường / thành phần | Trạng thái | Hệ quả cho phân tích |
|---|---|---|
| `<trường>` | <Giữ nguyên giá trị thật / bị thay đổi / sinh ngẫu nhiên / chèn nhân tạo> [S#] | <Phân tích nào còn hoặc không còn ý nghĩa> |

## 6. Bối cảnh thời gian

| Thuộc tính | Giá trị |
|---|---|
| Collection Start | <Thời điểm bắt đầu thu thập> [S#] |
| Collection End | <Thời điểm kết thúc thu thập> [S#] |
| Duration | <Tổng khoảng thời gian> |
| Time Representation | <Ngày giờ thực / Giờ tương đối / Giờ mô phỏng / Giờ đã được tổng hợp lại> [S#] |
| Time Resolution | <Đơn vị thời gian nhỏ nhất, ví dụ giây, mili giây / Không rõ> [S#] |
| Timezone của timestamp | <UTC / giờ địa phương / Không rõ> [S#] |

<!--
Time Representation:
- Ngày giờ thực: mốc theo lịch thật (ngày, tháng, năm, giờ), đúng là lúc sự kiện xảy ra.
- Giờ tương đối: không có ngày thật, chỉ có số đơn vị tính từ một mốc bắt đầu.
- Giờ mô phỏng: trông như ngày giờ thật nhưng là lịch của thế giới giả lập; sự kiện không
  thực sự xảy ra vào lúc đó.
- Giờ đã được tổng hợp lại: gốc là thời gian thật, nhưng khi công bố đã được sinh ngẫu
  nhiên lại để bảo vệ quyền riêng tư.
Nếu Collection Start/End trong tài liệu khác với phạm vi timestamp trong dữ liệu (ví dụ
do giờ bị tổng hợp lại), ghi cả hai và giải thích.
-->

## 7. Thành phần dữ liệu

| Thuộc tính | Giá trị |
|---|---|
| Record Unit | <Một bản ghi đại diện cho: một lần đăng nhập / một hành động / một dòng log hệ thống / ...> [S#] |
| Quy mô công bố | <Số bản ghi, số user, số host, dung lượng theo tài liệu> [S#] |

| File / bảng | Record Unit | Nội dung | Quy mô theo tài liệu |
|---|---|---|---|
| `<file>` | <...> | <Mô tả ngắn> | <Số dòng / dung lượng> [S#] |

| Nhóm trường | Trường | Ý nghĩa theo tài liệu |
|---|---|---|
| <Tài khoản / Đăng nhập / Mạng / Thiết bị / ...> | `<trường>` | <Ý nghĩa, đơn vị, miền giá trị> [S#] |

## 8. Thu thập, lựa chọn và xử lý trước khi công bố

### 8.1. Đường thu thập

**Cách thu thập:** <Trực tiếp từ hệ thống / qua collector trung gian (log server, SIEM) / Không rõ> [S#]

### 8.2. Phạm vi dữ liệu

Trong khoảng thời gian thu thập, dataset có chứa tất cả log mà hệ thống đã ghi ra không, hay tác giả chỉ công bố một phần, và phần đó được chọn như thế nào.

**Mức đầy đủ:** <Đầy đủ / Một phần / Không rõ> [S#]

<!--
Điền một dòng cho mỗi khía cạnh. Khía cạnh không bị giới hạn ghi "Giữ toàn bộ".
Khía cạnh tài liệu không nói gì ghi "Không rõ", không suy đoán.

Khía cạnh cần xác định:
- User: những người dùng nào có trong dữ liệu (ví dụ chỉ một phòng ban; loại tài khoản lãnh đạo).
- Loại tài khoản: có tài khoản hệ thống, dịch vụ, máy không (ví dụ chỉ giữ tài khoản người dùng thật).
- Host / thiết bị: máy, thiết bị nào được ghi log (ví dụ chỉ máy chủ; chỉ máy Windows).
- Dịch vụ / nguồn log: hệ thống, ứng dụng nào được bao gồm (ví dụ chỉ log đăng nhập, bỏ email, web).
- Loại sự kiện: loại sự kiện và kết quả (thành công/thất bại) nào được giữ hoặc bỏ
  (ví dụ bỏ đăng xuất; bỏ đăng nhập thất bại của user chưa từng đăng nhập thành công).
- Địa lý / vùng mạng: giới hạn theo quốc gia hoặc vùng mạng nội bộ/bên ngoài.
- Khối lượng: giới hạn số sự kiện theo user, máy hoặc thời điểm (ví dụ tối đa 1.000 sự kiện mỗi user).

Kiểu tiêu chí (một dataset có thể dùng nhiều kiểu cho các khía cạnh khác nhau):
- Ngẫu nhiên: chọn không thiên vị (ví dụ lấy ngẫu nhiên 10% user).
- Theo điều kiện: chỉ giữ phần thỏa một quy tắc (ví dụ LANL chỉ giữ đăng nhập thất bại
  của user từng thành công).
- Theo mục đích nghiên cứu: giữ phần liên quan đến bài toán.
- Theo quyền riêng tư: bỏ phần nhạy cảm (ví dụ tài khoản lãnh đạo, nội dung email).
- Theo kỹ thuật / tiện lợi: do giới hạn dung lượng, hệ thống (ví dụ chỉ dữ liệu còn trong kho log).

Ảnh hưởng tới phân tích:
- Tiêu chí ngẫu nhiên: dữ liệu vẫn đại diện cho hệ thống gốc.
- Các kiểu còn lại làm dữ liệu lệch có hệ thống: ghi rõ thống kê nào bị đẩy lên hoặc kéo
  xuống, và hiện tượng nào không còn quan sát được.
-->

| Khía cạnh | Phần được giữ lại | Phần bị loại bỏ | Kiểu tiêu chí | Ảnh hưởng tới phân tích | Nguồn |
|---|---|---|---|---|---|
| User | | | | | [S#] |
| Loại tài khoản | | | | | [S#] |
| Host / thiết bị | | | | | [S#] |
| Dịch vụ / nguồn log | | | | | [S#] |
| Loại sự kiện | | | | | [S#] |
| Địa lý / vùng mạng | | | | | [S#] |
| Khối lượng | | | | | [S#] |

### 8.3. Ẩn danh hóa

| Thực thể | Có ẩn danh không | Cách ẩn danh | Nhất quán giữa các bản ghi / file | Giữ được quan hệ giữa các thực thể |
|---|---|---|---|---|
| User | <Có / Không / Không rõ> | <Hash / thay ID / ...> | <Có / Không / Không rõ> | <Có / Không / Không rõ> [S#] |
| IP | | | | [S#] |
| Host | | | | [S#] |

### 8.4. Known Gaps / Errors

| Vấn đề | Phạm vi | Nguồn |
|---|---|---|
| <Khoảng thời gian mất dữ liệu / lỗi tác giả đã công bố / Không có công bố nào> | <Thời gian, file, trường bị ảnh hưởng> | [S#] |

## 9. Nhãn

<!-- Dataset không có nhãn: ghi Label Availability = Không, bỏ phần còn lại của mục này. -->

| Thuộc tính | Giá trị |
|---|---|
| Label Availability | <Có / Không / Một phần> [S#] |
| Labeling Method | <Ai gán (chuyên gia, red team, đội ứng cứu sự cố, ...) và cách gán (thủ công, theo quy tắc, theo kịch bản cài sẵn)> [S#] |
| Mức chi tiết của nhãn | <Bản ghi / Phiên / User trong một khoảng thời gian / Kịch bản> [S#] |
| Độ phủ | <Nhãn bao phủ toàn bộ hay một phần sự cố; giá trị âm có được xác minh không> [S#] |

<!--
Mức chi tiết của nhãn (một nhãn được gắn cho đơn vị dữ liệu nào):
- Bản ghi: một dòng log. Ví dụ dòng "08:05 user_a đăng nhập từ IP 5.6.7.8" bị gắn nhãn tấn công.
- Phiên: một chuỗi dòng log liên quan, ví dụ từ đăng nhập đến đăng xuất. Ví dụ cả phiên
  08:05–08:40 của user_a bị gắn nhãn tấn công.
- User trong một khoảng thời gian: toàn bộ hoạt động của một user trong một giai đoạn.
  Ví dụ user_a bị gắn nhãn xấu từ 01/03 đến 15/03.
- Kịch bản: tác giả chỉ mô tả câu chuyện (tấn công gì, khi nào, nhắm vào máy nào), không
  đánh dấu dòng log nào thuộc cuộc tấn công. Ví dụ "ngày 05/03, 14:00–16:00, kẻ tấn công
  dò mật khẩu vào máy chủ mail": biết có tấn công, nhưng dòng nào của kẻ tấn công trong
  hàng nghìn dòng lúc đó thì người dùng phải tự xác định.
-->

| Trường / file nhãn | Giá trị | Ý nghĩa theo tác giả | Giới hạn diễn giải |
|---|---|---|---|
| `<trường nhãn>` | `<giá trị>` | <Ý nghĩa> [S#] | <Ví dụ giá trị âm chỉ là "chưa gắn nhãn", không phải "đã xác minh bình thường"> |

Ngữ nghĩa nhãn dạng máy đọc được khai báo trong [label_registry.yaml](../../../contracts/label_registry.yaml). Trường nhãn không được dùng làm feature khi suy luận.

## 10. Hướng dẫn sử dụng của tác giả

| Thuộc tính | Giá trị |
|---|---|
| Intended Use | <Bài toán tác giả khuyến nghị> [S#] |
| Not Recommended For | <Mục đích tác giả nêu là không phù hợp / Tác giả không nêu> [S#] |

## 11. Đánh giá mức phù hợp với dự án

<!-- Mục này trở đi là nhận định của nhóm, dựa trên mục 1–10. -->

Thang đánh giá:
- **Suitable:** đủ tín hiệu và nhãn.
- **Conditional:** dùng được với giới hạn nêu ở cột Căn cứ.
- **Not Evaluable:** thiếu tín hiệu hoặc nhãn cần thiết.

| Hướng nghiên cứu | Đánh giá | Căn cứ (dẫn mục) |
|---|---|---|
| <Hướng nghiên cứu> | **<Suitable / Conditional / Not Evaluable>** | <Tín hiệu có hoặc thiếu; ví dụ "thiếu MFA (mục 4)"> |

**Vai trò đề xuất:** <Dataset dùng cho phần nào của dự án và không thay thế được gì.>

**Điểm cần kiểm chứng khi làm EDA:**
- <Thông tin tài liệu nêu mà cần đo lại trên dữ liệu thật, hoặc chỗ các tài liệu mâu thuẫn nhau; dẫn mục liên quan.>

## 12. Tài liệu tham chiếu

- **[S1]** <Tác giả / tổ chức>. *<Tên tài liệu>*. <URL, DOI hoặc đường dẫn file đi kèm dataset>. <Phiên bản / ngày truy cập>. Nội dung dùng: <mục trong datasheet trích từ tài liệu này>.
- **[S2]** <...>
