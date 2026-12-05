# Đặc tả câu hỏi nghiên cứu

Tài liệu này trình bày câu hỏi nghiên cứu của Account Behavior Security Gateway (ABSG): có thể nhận ra hành vi tài khoản rủi ro trước khi một thao tác nhạy cảm hoàn tất hay không? Tài liệu xác định thao tác nào được chấm điểm, cách hình thành cảnh báo, cách so sánh các phương án phát hiện và bằng chứng cần có để đánh giá kết quả.

Tài liệu liên quan:
- Hệ thống giả định, vai trò, thao tác và tác nhân: [system_context.md](system_context.md).
- Kịch bản và tín hiệu: [scenarios/catalog.yaml](scenarios/catalog.yaml).
- Cách chia development và holdout: [holdout_rules.md](holdout_rules.md).

## 1. Câu hỏi nghiên cứu

| Mức | Câu hỏi |
|---|---|
| Toàn dự án | Chỉ với dữ liệu đã có tại thời điểm ra quyết định, ABSG có thể phát hiện hành vi tài khoản rủi ro **trước khi thao tác nhạy cảm hoàn tất** và xử lý với chi phí thấp hơn các quy tắc đơn giản dùng để so sánh hay không? |
| Giai đoạn 1 | Khi kết hợp các nguồn nhật ký (log) về tài khoản và bảo mật có cấu trúc khác nhau, thông tin nào vẫn dùng được sau khi chuẩn hóa? Có thể quan sát những kiểu hành vi nào? Với nhãn và mốc thời gian hiện có, giả thuyết phát hiện nào **có thể đánh giá được**? |

Câu hỏi của giai đoạn 1 được chia thành bốn phần. Mỗi phần có sản phẩm cụ thể để trả lời:

| Nhánh | Câu hỏi | Sản phẩm trả lời |
|---|---|---|
| Nền dữ liệu (Foundation) | Có thể đọc, chuẩn hóa, bảo vệ và liên kết những loại sự kiện nào mà vẫn giữ đúng ý nghĩa và thứ tự thời gian của chúng? Khi cần, có truy ngược được về bản ghi nguồn không? | Hợp đồng dữ liệu (contract), quy tắc chuyển đổi (mapping), chương trình xử lý (pipeline), báo cáo chất lượng dữ liệu |
| Hành vi (Behavior) | Ở từng nguồn, hành vi nào xuất hiện thường xuyên, hành vi nào khác biệt và các kiểu hành vi có ổn định qua thời gian không? | Báo cáo khám phá dữ liệu (EDA), danh mục đặc trưng (feature dictionary), mô tả các kiểu hành vi |
| Kịch bản (Scenario) | Có thể xây dựng những tình huống rủi ro nào? Với mỗi tình huống, có trường hợp hợp lệ nào dễ bị nhầm là rủi ro không? | Danh mục kịch bản (scenario catalog) |
| Khả năng đánh giá (Evaluability) | Với từng giả thuyết và từng nguồn dữ liệu, có đủ sự kiện, nhãn, mốc thời gian và các ca độc lập để kiểm chứng hay không? | Bảng khả năng đánh giá (evaluability matrix), đề cương đánh giá (research protocol) |

## 2. Phạm vi

| | Giai đoạn 1 | Giai đoạn 2 |
|---|---|---|
| Trong phạm vi | Khảo sát và chuẩn hóa dữ liệu; bảo vệ thông tin nhạy cảm; khám phá dữ liệu, xây dựng đặc trưng và mô tả hành vi; thiết kế kịch bản; xác định giả thuyết nào có thể đánh giá; làm bảng điều khiển (dashboard), kiểm tra nhanh trong môi trường thử nghiệm và viết đề cương đánh giá | Xây dựng bộ phát hiện; đánh giá trên tập dữ liệu giữ riêng (holdout); thiết kế cách xử lý theo mức rủi ro, quy trình có người duyệt và cách vận hành |
| Ngoài phạm vi | Kết luận về độ chính xác, khả năng phát hiện hoặc ngưỡng tối ưu của bộ phát hiện; triển khai SIEM hoặc SOAR cho vận hành thực tế; khẳng định hiệu quả trên doanh nghiệp thật | — |

Toàn dự án không xét tấn công làm nghẽn dịch vụ (DDoS), lưu lượng bất thường ở tầng mạng hoặc bot không gắn với tài khoản.

Kết luận phải giới hạn theo loại dữ liệu được dùng:

| Dữ liệu | Kết luận được phép |
|---|---|
| Bộ dữ liệu công khai có nhãn | Chỉ kết luận về hiệu quả trên chính bộ dữ liệu đó và trong khoảng thời gian đã quan sát; không suy rộng sang doanh nghiệp khác |
| Môi trường thử nghiệm (sandbox) | Chỉ kết luận về kết quả trong điều kiện thử nghiệm có kiểm soát. Dữ liệu này giúp kiểm tra chương trình xử lý và các chuỗi kịch bản, nhưng không đại diện cho hành vi của người dùng thật |

## 3. Giả thuyết

Ba giả thuyết ban đầu dưới đây được xây dựng từ các nhóm kịch bản trong [danh mục kịch bản](scenarios/catalog.yaml). Giai đoạn 1 chỉ xác định nguồn dữ liệu nào đủ điều kiện để đánh giá từng giả thuyết; kết quả được ghi trong bảng khả năng đánh giá. Nhóm sẽ kiểm chứng các giả thuyết ở giai đoạn 2 theo đề cương đánh giá. Nếu quá trình khám phá dữ liệu gợi ra giả thuyết mới, giả thuyết đó sẽ được bổ sung và ghi rõ nguồn gốc.

Các phương án phát hiện phải được so sánh ở **cùng một mức cho phép về số cảnh báo sai**. Nếu một phương án được phép báo sai nhiều hơn, việc nó phát hiện nhiều ca hơn chưa đủ để kết luận phương án đó tốt hơn.

| Mã | Giả thuyết | Kịch bản | So với | Điều kiện để đánh giá được |
|---|---|---|---|---|
| H1 | Sau khi một tài khoản bị chiếm, việc xét **chuỗi dấu hiệu** của tài khoản và phiên đăng nhập — thiết bị, mạng, xác thực nhiều yếu tố (MFA), thay đổi thông tin khôi phục và khối lượng dữ liệu xuất — giúp phát hiện nhiều ca hơn và sớm hơn cách chỉ xét một dấu hiệu. | SC-01, SC-02, SC-05, SC-06 | Quy tắc dựa vào một dấu hiệu, chẳng hạn thiết bị mới | Có thao tác sau đăng nhập của cùng tài khoản và có ca chiếm tài khoản đã được xác minh |
| H2 | Nếu xét các lần đăng nhập thất bại theo cả mạng nguồn và tài khoản, nhóm có thể phát hiện hành vi thử một mật khẩu trên nhiều tài khoản (password spray) **trước khi** một lần đăng nhập từ mạng đó tạo được phiên, đồng thời giảm cảnh báo sai. | SC-07 | Ngưỡng cố định về số lần đăng nhập thất bại của từng tài khoản | Có bản ghi đăng nhập thất bại kèm mạng nguồn và có nhãn tấn công theo lần đăng nhập hoặc theo mạng nguồn |
| H3 | Khi đánh giá hành vi của người nội bộ, việc xét cả lịch sử của chính tài khoản, nhóm người có vai trò tương tự, vai trò và nhiệm vụ đang có hiệu lực sẽ giảm cảnh báo sai do thay đổi nhiệm vụ hợp lệ mà không bỏ sót thêm ca. | SC-03, SC-04, SC-08 | Cùng cách đo nhưng không xét vai trò và nhiệm vụ | Có bản ghi truy cập hoặc xuất dữ liệu, thông tin về vai trò hoặc nhóm, và ca nội bộ đã được xác minh |

## 4. Đơn vị chấm điểm, cảnh báo và đánh giá

| Đơn vị | Định nghĩa | Quy tắc |
|---|---|---|
| **Chấm điểm** | Mỗi lần chấm ứng với một thao tác vừa được yêu cầu; với đăng nhập, đó là một lần thử đăng nhập. Điểm rủi ro nằm trong khoảng [0, 1] và được tính trong bối cảnh lịch sử của tài khoản. | Chấm trước khi hệ thống trả kết quả. Chỉ dùng thông tin đã có tại thời điểm đó (mục 5); không dùng kết quả của chính thao tác, sự kiện xảy ra sau hoặc nhãn. Nếu nguồn chỉ có một dòng cho mỗi thao tác, như RBA, thì chấm theo dòng đó nhưng không dùng trường kết quả của dòng làm dữ liệu đầu vào. |
| **Cảnh báo** | Một cảnh báo thể hiện một nghi vấn sự cố. Các lần chấm của cùng tài khoản trong một khoảng thời gian được gộp lại; khoảng ban đầu dự kiến là 2 giờ. | Mỗi lần chấm đóng góp vào mức rủi ro tích lũy của tài khoản. Hệ thống phát cảnh báo khi mức này vượt ngưỡng, nhưng không cộng trực tiếp các xác suất vì dấu hiệu lặp lại có thể làm điểm tăng sai. Cách tích lũy được chốt ở bước C1 của workflow; ngưỡng được chọn theo mức cảnh báo sai cho phép trên tập phát triển (development). |
| **Đánh giá** | Đơn vị phụ thuộc vào câu hỏi: dùng phiên hợp lệ đã xác minh để tính báo nhầm, ca sự cố độc lập để tính tỷ lệ phát hiện, hoặc tài khoản nếu nguồn chỉ gắn nhãn ở mức tài khoản. | Bản ghi không có nhãn không được xem là trường hợp hợp lệ đã xác minh. Chỉ tính tỷ lệ phát hiện ca (recall) khi có nguồn xác minh độc lập với bộ phát hiện. |

Tài khoản của người dùng và tài khoản dịch vụ được chấm điểm, báo cáo riêng vì hoạt động tự động của dịch vụ khác với hành vi của con người.

Ở giai đoạn 2, hệ thống có thể cho phép thao tác (`allow`), tiếp tục theo dõi (`monitor`), yêu cầu xác thực thêm (`step-up`), tạm cách ly (`quarantine`) hoặc khóa (`lock`). Mỗi quyết định ảnh hưởng đến người dùng ở mức khác nhau, vì vậy cần đặt ngưỡng riêng.

| Loại lỗi | Ai chịu chi phí | Chi phí |
|---|---|---|
| Báo nhầm | Người dùng hợp lệ và người phân tích cảnh báo | Người dùng có thể bị yêu cầu xác thực thêm, bị giữ thao tác hoặc bị khóa. Người phân tích mất thời gian điều tra; quá nhiều cảnh báo sai còn khiến cảnh báo đúng dễ bị bỏ qua. |
| Bỏ sót | Doanh nghiệp và người chịu trách nhiệm về dữ liệu | Dữ liệu có thể bị xuất hoặc gửi ra ngoài; kẻ tấn công có thể tiếp tục truy cập, chẳng hạn sau khi đổi thông tin khôi phục. |

**Ví dụ SC-05: kẻ tấn công biết mật khẩu và liên tục gửi yêu cầu xác thực nhiều yếu tố, chờ người dùng chấp nhận một yêu cầu (MFA fatigue).** Giờ trong bảng là giờ Việt Nam; các điểm số chỉ dùng để minh họa.

| Giờ | Thao tác được yêu cầu | Ngữ cảnh khả dụng tại thời điểm chấm | Điểm |
|---|---|---|---|
| 08:50–08:58 | Yêu cầu xác thực qua thông báo đẩy lần thứ 7 | 6 yêu cầu trước bị từ chối hoặc hết hạn trong 8 phút; mật khẩu đúng; mạng nguồn (ASN) lạ | 0,62 |
| 08:58 | Tạo phiên đăng nhập | Người dùng vừa chấp nhận yêu cầu xác thực sau 6 lần từ chối; thiết bị và trình duyệt chưa từng xuất hiện | 0,74 |
| 09:05 | Xem bảng điều khiển của bộ phận | Phiên đăng nhập mới được tạo 7 phút, sau chuỗi dấu hiệu trên | 0,40 |
| 09:12 | Đổi email khôi phục | Một năm chưa đổi; email mới thuộc miền cá nhân | 0,81 |
| 09:30 | Xuất dữ liệu khách hàng | Email khôi phục vừa bị thay đổi; lượng dữ liệu yêu cầu xuất lớn hơn nhiều so với lịch sử của tài khoản | 0,93 |
| 09:33 | Lập lịch gửi email ra ngoài | Chưa từng lập lịch gửi ra ngoài | 0,88 |

Sáu lần chấm trên được gộp thành **một** cảnh báo cho tài khoản. Lúc 09:30, hệ thống chưa biết yêu cầu xuất dữ liệu có thành công hay không. Kết luận "tài khoản đã bị chiếm" cũng chỉ được xác minh và ghi nhận sau đó, nên không thể dùng làm dữ liệu để chấm điểm lúc 09:30.

Để đối chiếu, hãy xét một ngày khác khi chính người dùng đó đổi thiết bị hợp lệ:

- Yêu cầu xác thực được chấp nhận ngay lần đầu; địa chỉ IP và mạng nguồn quen thuộc.
- Người dùng đã có phiếu hỗ trợ về việc đổi điện thoại; số khôi phục mới thuộc cùng nhà mạng.
- Báo cáo được xuất có dung lượng nhỏ, đúng lịch cuối tháng như những tháng trước.

Nếu chỉ xét dấu hiệu "thiết bị mới", hệ thống khó phân biệt hai trường hợp. Các dấu hiệu xuất hiện trước và sau lần đổi thiết bị mới cho thấy sự khác biệt.

## 5. Mốc thời gian

| Khái niệm | Định nghĩa |
|---|---|
| Thời điểm chấm | Lúc người dùng hoặc hệ thống yêu cầu thực hiện thao tác, trước khi có kết quả |
| Thao tác mục tiêu | Thao tác có thể gây thiệt hại mà hệ thống cần cảnh báo trước khi nó hoàn tất; mỗi kịch bản chỉ rõ thao tác này trong danh mục kịch bản |
| Mốc cuối còn hữu ích | Thời điểm muộn nhất mà cảnh báo vẫn có thể giúp ngăn thiệt hại, chẳng hạn trước khi yêu cầu xuất dữ liệu hoàn tất; được xác định cho từng kịch bản |
| Thời gian phát hiện | Khoảng từ lần chấm đầu tiên trong chuỗi đến lúc phát cảnh báo; chỉ có ý nghĩa khi cảnh báo đến trước mốc cuối còn hữu ích |

Một sự kiện có thể có ba mốc thời gian khác nhau:

- **Thời điểm phát sinh** (`event_time`): lúc thao tác xảy ra.
- **Thời điểm được ghi nhận** (`observed_at`): lúc hệ thống nguồn ghi sự kiện vào log.
- **Thời điểm có thể sử dụng** (`available_at`): lúc sự kiện đã sẵn sàng để hệ thống dùng khi chấm điểm.

Khi chấm điểm, các đặc trưng chỉ được tính từ sự kiện đã có thể sử dụng trước thời điểm chấm. Mỗi mốc thời gian có một trạng thái: `native` nếu nguồn ghi sẵn, `reconstructed` nếu được dựng lại bằng quy tắc có tài liệu, hoặc `unknown` nếu chưa đủ căn cứ. Nếu nguồn không ghi thời điểm sự kiện có thể được sử dụng, nghiên cứu tạm giả định mốc này trùng với thời điểm phát sinh và phải nêu rõ giả định trong mọi kết quả đánh giá dùng nguồn đó.

## 6. Nguồn xác minh

Nhãn dùng để đánh giá phải đến từ nguồn độc lập với bộ phát hiện. Nếu lấy chính kết quả của bộ phát hiện làm nhãn, việc đánh giá sẽ không cho biết bộ phát hiện đúng hay sai. Mỗi trường hợp được đánh giá thuộc một trong ba trạng thái:

- **Sự cố đã xác minh:** có bằng chứng xác nhận sự cố.
- **Hợp lệ đã xác minh:** có bằng chứng xác nhận hoạt động hợp lệ.
- **Chưa xác minh:** chưa đủ bằng chứng cho một trong hai kết luận trên; việc không có nhãn không có nghĩa là hoạt động hợp lệ.

| Dữ liệu | Nguồn xác minh | Tính được |
|---|---|---|
| Môi trường thử nghiệm (sandbox) | Nhật ký điều phối kịch bản được lưu riêng với nhật ký ứng dụng, cho biết ca nào là tấn công và phiên nào là hợp lệ. | Tỷ lệ phát hiện theo ca (recall), số cảnh báo sai trên phiên hợp lệ và thời gian phát hiện |
| Bộ dữ liệu công khai | Nhãn do nhà phát hành công bố. [Danh mục nhãn](../contracts/label_registry.yaml) giải thích mỗi nhãn có nghĩa gì, mức xác minh ra sao và việc không có nhãn được hiểu thế nào. | Tùy từng nguồn; giới hạn được ghi trong bảng khả năng đánh giá |
| Kết luận của người phân tích cảnh báo (giai đoạn 2) | Kết quả điều tra những cảnh báo đã phát. | Tỷ lệ cảnh báo đúng trong nhóm được điều tra (precision). Muốn ước lượng tỷ lệ phát hiện ca (recall), cần điều tra thêm một mẫu ngẫu nhiên các trường hợp không có cảnh báo. |

## 7. Chỉ số đánh giá

### 7.1. Giai đoạn 1

Giai đoạn 1 tập trung kiểm tra chất lượng dữ liệu và xác định điều gì có thể đánh giá được. Giai đoạn này chưa đo hiệu quả của bộ phát hiện.

| Phần việc | Chỉ số cần báo cáo |
|---|---|
| Nền dữ liệu | Tỷ lệ bản ghi đọc và chuyển đổi được; số bản ghi bị đưa vào hàng lỗi (DLQ) theo từng lý do; tỷ lệ thiếu của từng trường; mức khớp giữa kết quả chuyển đổi và kết quả mong đợi trên dữ liệu mẫu; kết quả kiểm tra chuỗi thử rò rỉ (canary); số bản ghi đối soát được qua từng bước xử lý |
| Hành vi | Số tài khoản, phiên và ca độc lập; số sự kiện trên mỗi tài khoản ở các phân vị 50, 90, 99 và mức lớn nhất; mức thay đổi phân phối giữa hai khoảng thời gian, đo bằng PSI |
| Kịch bản | Số kịch bản có trường hợp hợp lệ để đối chiếu; số kịch bản chạy được trong môi trường thử nghiệm |
| Khả năng đánh giá | Mức sẵn sàng của từng cặp giả thuyết và nguồn dữ liệu (`Ready`: đủ điều kiện; `Conditional`: có điều kiện; `Not Evaluable`: không đánh giá được), kèm số ca dương độc lập |

### 7.2. Giai đoạn 2 (chỉ số đề xuất, chốt ở bước C1)

| Chỉ số | Vì sao cần đo |
|---|---|
| Số cảnh báo sai mỗi ngày trên 1.000 tài khoản; tỷ lệ cảnh báo đúng trong `k` cảnh báo được ưu tiên (`precision@k`) | Ca dương rất hiếm: ở LANL, tỷ lệ sự kiện được liệt kê là red team chỉ khoảng 7×10⁻⁷. Vì vậy, một chỉ số AUC cao vẫn có thể đi kèm rất nhiều cảnh báo sai mỗi ngày. |
| Tỷ lệ phát hiện tính theo ca (`recall`), không tính theo dòng; thời gian phát hiện trước mốc cuối còn hữu ích | Mỗi ca cần được tính một lần và cảnh báo phải đến trước khi thao tác mục tiêu hoàn tất. Nếu nguồn không có mã sự cố, dùng tài khoản có nhãn dương làm đơn vị. |
| Tỷ lệ người dùng hợp lệ bị yêu cầu xác thực thêm | Cho biết giải pháp gây thêm bao nhiêu phiền toái cho người dùng. |
| Diện tích dưới đường cong precision–recall (`PR-AUC`); khoảng tin cậy tính theo các ca độc lập | Đây là các chỉ số bổ sung. Không dùng tỷ lệ dự đoán đúng chung (`accuracy`) làm chỉ số chính; `AUC` chỉ để tham khảo. |
