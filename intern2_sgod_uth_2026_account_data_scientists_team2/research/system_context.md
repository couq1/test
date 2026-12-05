# Bối cảnh hệ thống

Tài liệu này mô tả hệ thống giả định mà ABSG bảo vệ: thành phần, vai trò và quyền, các thao tác cần quan sát, nguồn log, tác nhân và các giả định. Đây là đặc tả nghiên cứu cho sandbox, không phải yêu cầu dựng một hệ thống doanh nghiệp thật.

Tài liệu liên quan:
- Câu hỏi, đơn vị và nguồn xác minh: [research_question_spec.md](research_question_spec.md).
- Kịch bản và tín hiệu: [scenarios/catalog.yaml](scenarios/catalog.yaml).
- Cách các thao tác được biểu diễn thành sự kiện chuẩn hóa: [account_events.odcs.yaml](../contracts/account_events.odcs.yaml).

## 1. Hệ thống

Hệ thống là cổng báo cáo nội bộ của một doanh nghiệp. Nhân viên dùng cổng để xem dashboard, chạy truy vấn, xuất và chia sẻ báo cáo.

```mermaid
flowchart LR
    U[Nhân viên] -->|SSO + MFA| IdP[IdP]
    U -->|request kèm phiên| GW[Gateway]
    S[Hệ thống khác] -->|API key| GW
    GW --> APP[Ứng dụng báo cáo]
    IdP -.->|log| L[(Log)]
    GW -.->|log| L
    APP -.->|log| L
    HR[Hệ thống nhân sự] -.->|ngữ cảnh| L
    TK[Hệ thống ticket] -.->|ngữ cảnh| L
```

- Nhân viên đăng nhập qua SSO của IdP và xác thực MFA. Sau khi đăng nhập, IdP cấp phiên.
- Mọi request đi qua gateway trước khi tới ứng dụng.
- Hệ thống khác gọi cổng qua API, bằng tài khoản dịch vụ có API key.
- Phân quyền nghiệp vụ do ứng dụng và IAM thực thi. Gateway nghiên cứu chỉ chấm điểm rủi ro và đề xuất quyết định; nó không thay thế cơ chế phân quyền.

## 2. Tài khoản, vai trò và quyền

Mỗi tài khoản người có một vai trò chính, được gán tại IdP. Mọi thay đổi vai trò có thời điểm hiệu lực. Quản trị viên dùng tài khoản quản trị riêng và không có quyền nghiệp vụ, nên muốn đọc dữ liệu nghiệp vụ thì quản trị viên chỉ có thể tự gán quyền hoặc mạo danh, và cả hai đều để lại log.

Ô "—" nghĩa là hệ thống từ chối và **ghi lại lần từ chối**.

| Thao tác | Nhân viên nghiệp vụ | Chuyên viên phân tích | Quản lý bộ phận | Quản trị viên | Tài khoản dịch vụ |
|---|---|---|---|---|---|
| Xem báo cáo, dashboard | Được phân công | Có | Thuộc bộ phận | — | — |
| Chạy truy vấn | — | Có | — | — | Qua API |
| Xuất CSV hoặc Excel | — | Có | Có | — | Qua API |
| Chia sẻ, lập lịch gửi email trong công ty | — | Có | Có | — | — |
| Chia sẻ, lập lịch gửi email tới miền đối tác đã duyệt | — | Có | Có | — | — |
| Tạo hoặc khóa tài khoản, gán vai trò, mạo danh để hỗ trợ, cấu hình hệ thống và log, duyệt miền đối tác, quản lý API key | — | — | — | Có | — |

Gửi tới địa chỉ ngoài công ty và ngoài miền đối tác đã duyệt bị từ chối với mọi vai trò.

## 3. Thao tác cần quan sát

Mọi thao tác được ghi cả khi thành công lẫn khi bị từ chối hoặc thất bại.

| Nhóm | Thao tác |
|---|---|
| Xác thực và phiên | Đăng nhập; xác thực MFA và kết quả; tạo, làm mới, thu hồi phiên |
| Thay đổi tài khoản | Đổi hoặc đặt lại mật khẩu; đổi email hoặc số điện thoại khôi phục; thêm hoặc gỡ thiết bị MFA |
| Quản trị | Gán hoặc thu hồi vai trò; tạo hoặc khóa tài khoản; mạo danh; tạo hoặc thu hồi API key; thay đổi danh sách đối tác; đổi cấu hình |
| Dữ liệu | Xem báo cáo hoặc dashboard; chạy truy vấn; xuất dữ liệu; chia sẻ link; lập lịch gửi, kèm đích nhận thuộc trong công ty, đối tác đã duyệt hay bên ngoài |
| Ngữ cảnh | Ticket helpdesk; thay đổi phòng ban, chức vụ, trạng thái hợp đồng |

Thao tác xuất dữ liệu được ghi thành các stage tách nhau: được yêu cầu, được quyết định, rồi hoàn tất hoặc bị từ chối. Nhờ vậy, điểm rủi ro được tính tại lúc yêu cầu mà không biết trước kết quả.

## 4. Nguồn log và khóa liên kết

| Nguồn | Sự kiện chính | Khóa liên kết |
|---|---|---|
| IdP | Đăng nhập (thử, thành công, thất bại), MFA push và kết quả, vòng đời phiên, đổi mật khẩu và thông tin khôi phục, thiết bị MFA, gán vai trò | Tài khoản, phiên, thiết bị, mạng, mã request xác thực, correlation ID |
| Gateway | HTTP request, route đã chuẩn hóa | Mã request, correlation ID, phiên, tài khoản, mạng |
| Ứng dụng báo cáo | Xem báo cáo, truy vấn, xuất, tải file xuất, tạo link chia sẻ, lập lịch gửi | Mã request, tài khoản, phiên, tài nguyên (báo cáo, dataset, truy vấn, file xuất) |
| Hệ thống nhân sự | Đổi phòng ban, chức vụ, trạng thái hợp đồng | Mã nhân viên, ánh xạ sang tài khoản |
| Hệ thống ticket | Tạo, duyệt, đóng ticket | Mã ticket; tài khoản yêu cầu, xử lý và bị tác động |

Log của IdP, gateway và ứng dụng là JSON Lines, thời gian theo UTC. Ba nguồn này ghi hành vi của tài khoản và được chuẩn hóa theo contract `account_events`.

Sự kiện nhân sự và ticket là ngữ cảnh có thời điểm hiệu lực, không phải hành vi của tài khoản, nên thuộc một đặc tả ngữ cảnh riêng. Một lần chấm chỉ được dùng giá trị ngữ cảnh đã có hiệu lực tại thời điểm chấm.

## 5. Tác nhân và nhóm đối chứng

| Mã | Tác nhân | Điều kiện ban đầu | Khả năng | Giới hạn giả định | Kỹ thuật ATT&CK | Sự cố thực tế tương ứng |
|---|---|---|---|---|---|---|
| T1 | Người ngoài chưa có phiên | Biết hoặc đoán được tên tài khoản; có thể có mật khẩu bị lộ, hoặc đúng mật khẩu nhưng thiếu MFA | Đăng nhập hàng loạt; password spray chậm và ít; dội push MFA tới khi nạn nhân chấp nhận; giả danh nhân viên gọi helpdesk xin reset; đăng ký thiết bị MFA mới | Không thao tác được khi chưa xác thực; không khai thác lỗ hổng của IdP | T1110.003, T1621, T1078, T1098.005; giả danh: T1684.001 | Uber 2022, Midnight Blizzard 2024, Snowflake 2024, Scattered Spider và MGM 2023 |
| T2 | Người ngoài đã chiếm phiên | Có cookie hoặc token của một phiên còn hiệu lực, đã qua MFA | Phát lại phiên từ thiết bị hoặc IP khác; làm mọi việc mà tài khoản đó được phép | Không vượt quyền của tài khoản | T1539, T1550.004 | Okta 2023 (token trong file HAR) |
| T3 | Người trong nội bộ lạm quyền | Tài khoản và quyền hợp lệ | Thao tác được cấp quyền nhưng sai mục đích hoặc sai quy trình | Không vượt qua phân quyền; ý định không suy ra chắc chắn được từ log | ATT&CK mô tả kém hành vi nội bộ, nên dùng thêm MITRE Insider Threat TTP Knowledge Base; hành động lấy dữ liệu gắn mã exfiltration, ví dụ T1052.001 (USB), T1567 (dịch vụ web) | Kịch bản của CERT r4.2 |
| A4 | Người dùng hợp lệ | — | Thao tác nghiệp vụ bình thường, kể cả thay đổi hợp lệ như đổi máy, đổi điện thoại, nhận nhiệm vụ mới | — | — | — |
| A5 | Người dùng thao tác sai | — | Gây lỗi; hành vi bất thường không có chủ đích, như nhập sai mật khẩu nhiều lần | — | — | — |

Mã kỹ thuật theo MITRE ATT&CK Enterprise v20. Mã có thể thay đổi giữa các phiên bản, ví dụ T1656 (Impersonation) đã được thay bằng T1684.001 từ v19, nên mọi nơi gắn mã đều ghi phiên bản đang dùng.

Mục tiêu của hệ thống là phân biệt T1–T3 với A4–A5. Vì vậy mỗi kịch bản tấn công trong catalog phải có một đối chứng hợp lệ dễ nhầm, thuộc A4 hoặc A5.

## 6. Giả định

| Giả định | Hệ quả |
|---|---|
| Phân quyền luôn được ứng dụng và IAM thực thi đúng | Mọi tác nhân chỉ làm được những gì tài khoản đang dùng được phép; thao tác vượt quyền xuất hiện dưới dạng lần bị từ chối |
| Đồng hồ của IdP, gateway và ứng dụng được đồng bộ; log ghi theo UTC | Sự kiện từ các nguồn trong sandbox xếp được theo một trục thời gian chung |
| Sandbox ghi đủ thời điểm phát sinh, thu nhận và khả dụng của mỗi sự kiện | Kiểm tra được quy tắc chỉ dùng dữ liệu đã khả dụng tại thời điểm chấm |
| Kẻ tấn công không khai thác lỗ hổng của IdP hay ứng dụng, và không cài malware vào máy chủ | Mọi hành vi tấn công đi qua các thao tác đã liệt kê ở mục 3; việc lấy cắp cookie (T2) là điều kiện ban đầu, không phải thao tác được quan sát |
| Tài khoản dịch vụ dùng API key, không dùng MFA | Tài khoản dịch vụ được chấm và báo cáo tách riêng với tài khoản người |
