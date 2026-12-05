# Tổng quan nền dữ liệu Team 2

## Mục lục

0. [Bài toán và cách tiếp cận](#0-bài-toán-và-cách-tiếp-cận)
1. [Bước 1. Nền móng repo](#bước-1-nền-móng-repo)
2. [Bước 2. Định khung bài toán](#bước-2-định-khung-bài-toán)
3. [Bước 3. Quy tắc chia development và holdout](#bước-3-quy-tắc-chia-development-và-holdout)
4. [Bước 4. Đăng ký và khảo sát nguồn dữ liệu](#bước-4-đăng-ký-và-khảo-sát-nguồn-dữ-liệu)
5. [Bước 5. Chính sách bảo vệ dữ liệu](#bước-5-chính-sách-bảo-vệ-dữ-liệu)
6. [Bước 6. Hợp đồng dữ liệu](#bước-6-hợp-đồng-dữ-liệu)
7. [Bước 7. Mapping từng nguồn](#bước-7-mapping-từng-nguồn)
8. [Bước 8. EDA giai đoạn A: cấu trúc và chất lượng](#bước-8-eda-giai-đoạn-a-cấu-trúc-và-chất-lượng)
9. [Bước 9. Ingest: chuẩn hóa, ẩn danh, chia tập, publish](#bước-9-ingest-chuẩn-hóa-ẩn-danh-chia-tập-publish)
10. [Bước 10. Curated](#bước-10-curated)
11. [Bước 11. Audit rò rỉ thông tin](#bước-11-audit-rò-rỉ-thông-tin)
12. [Bước 12. Protocol đánh giá và preregistration](#bước-12-protocol-đánh-giá-và-preregistration)
13. [Bước 13. EDA giai đoạn B: hành vi](#bước-13-eda-giai-đoạn-b-hành-vi)
14. [Bước 14. Feature và EDA giai đoạn C](#bước-14-feature-và-eda-giai-đoạn-c)
15. [Bước 15. Mart và dashboard](#bước-15-mart-và-dashboard)
16. [Các nguyên tắc xuyên suốt](#16-các-nguyên-tắc-xuyên-suốt)
17. [Bản đồ mã nguồn](#17-bản-đồ-mã-nguồn)
18. [Trạng thái và việc tiếp theo](#18-trạng-thái-và-việc-tiếp-theo)

---

## 0. Bài toán và cách tiếp cận

**Mục tiêu cuối của dự án** (ABSG, Account Behavior Security Gateway) là một *cổng chấm điểm rủi ro*.
Mỗi khi một tài khoản yêu cầu thao tác (đăng nhập, xuất dữ liệu, đổi email khôi phục…), cổng cho một
điểm rủi ro từ 0 đến 1, rồi quyết định: cho phép, theo dõi thêm, yêu cầu xác thực lại, tạm cách ly hay khóa.

Muốn cổng đó đáng tin thì cần ba thứ, theo thứ tự:

1. **Dữ liệu hành vi đáng tin**: đọc đúng, chuẩn hóa về một dạng chung, đã che thông tin cá nhân.
2. **Cách đánh giá trung thực**: đo được mô hình tốt thật hay chỉ trông tốt.
3. **Mô hình phát hiện**: luật, thống kê, học máy.

Luồng tổng thể:

```mermaid
flowchart LR
  subgraph SPEC[Viết trước khi nhìn dữ liệu hành vi]
    Q[Câu hỏi, kịch bản] --> C[Hợp đồng dữ liệu, privacy]
    C --> M[Mapping từng nguồn]
    H[Quy tắc chia tập]
  end
  L[(File gốc)] --> A[EDA A: cấu trúc]
  A -. kiểm chứng .-> M
  M --> I[Ingest]
  H --> I
  L --> I
  I --> D[(Development)]
  I --> HO[(Holdout, niêm phong)]
  D --> CU[Curated] --> F[Preregistration] --> B[EDA B: hành vi] --> FE[EDA C: feature]
  A --> MA[Mart]
  B --> MA
  FE --> MA
  MA --> DB[Dashboard]
```

---

## Bước 1. Nền móng repo

### Là gì

Các cấu hình và công cụ quanh mã nguồn, đặt ra trước khi tải dữ liệu:

- **Git** lưu toàn bộ lịch sử thay đổi của mã nguồn. Đã đưa gì lên git thì lịch sử giữ mãi, kể cả khi xóa sau đó.
- **`.gitignore`** là danh sách những gì git không được theo dõi.
- **Pre-commit hook** là chương trình tự chạy mỗi lần commit, chặn commit nếu phát hiện vấn đề.
- **Lock file** (`uv.lock`) ghi chính xác phiên bản của mọi thư viện đang dùng, ví dụ `duckdb 1.5.6`.
- **CI** (Continuous Integration, `.github/workflows/ci.yml`) là máy chủ GitHub tự chạy toàn bộ kiểm tra
  mỗi khi có pull request.

### Vì sao phải làm

- Dữ liệu log chứa thông tin nhạy cảm, và khóa bí mật mà lọt lên git thì không rút lại được. Hàng rào phải dựng
  *trước* khi có byte dữ liệu nào trên máy.
- Cùng một đoạn code chạy với hai phiên bản thư viện khác nhau có thể cho hai kết quả khác nhau. Lock file
  bảo đảm mọi người, và CI, chạy cùng một môi trường. Nhờ vậy kết quả tái lập được.
- CI chặn việc merge code làm hỏng thứ đã chạy đúng.

### Làm thế nào

| Thành phần | Chức năng |
|---|---|
| `.gitignore` (root) | Không theo dõi `/*/data/*`, file `*.csv`, `*.parquet`, model, `.env`, `*.key` |
| `.pre-commit-config.yaml` | Chặn file lớn hơn 10MB, phát hiện private key, quét secret bằng gitleaks, kiểm tra code bằng ruff, kiểm tra cú pháp YAML/JSON |
| `pyproject.toml` + `uv.lock` | Khai báo và khóa phiên bản thư viện |
| `ci.yml` | Trên mỗi PR: pre-commit, toàn bộ test, kiểm tra kiểu dữ liệu, quét secret toàn repo |
| `CONTRIBUTING.md` | Quy ước đặt tên nhánh, viết commit, mở PR |

### Kết quả

Đã hoàn thành, và mọi commit đều đi qua các hàng rào này.

---

## Bước 2. Định khung bài toán

### Là gì

Ba tài liệu trả lời câu hỏi "dữ liệu dùng để làm gì":

- **Câu hỏi nghiên cứu** (`research/research_question_spec.md`): cần trả lời điều gì, bằng chứng nào được
  coi là đủ.
- **Bối cảnh hệ thống** (`research/system_context.md`): hệ thống giả định cần bảo vệ trông thế nào: ai dùng,
  làm được gì, log nào được ghi.
- **Danh mục kịch bản** (`research/scenarios/catalog.yaml`): các kiểu tấn công cụ thể, mỗi kiểu có dấu hiệu
  cần quan sát và một trường hợp bình thường dễ bị nhầm.

### Vì sao phải làm

Không biết câu hỏi thì không biết cần dữ liệu gì, cần trường nào, và cũng không biết khi nào là "đủ".
Chọn dữ liệu trước rồi mới nghĩ câu hỏi thì sẽ trả lời câu hỏi mà dữ liệu sẵn có cho phép, chứ không phải
câu hỏi mà doanh nghiệp cần.

### Làm thế nào

**Câu hỏi.** Toàn dự án: chỉ dùng dữ liệu đã có tại thời điểm ra quyết định, có phát hiện được hành vi rủi ro
*trước khi thao tác nhạy cảm hoàn tất*, với chi phí thấp hơn các quy tắc đơn giản không? Giai đoạn 1 hẹp hơn:
sau khi chuẩn hóa nhiều nguồn log, thông tin nào còn dùng được, hành vi nào quan sát được, và giả thuyết nào
*có thể đánh giá được* với nhãn và mốc thời gian hiện có.

**Ba giả thuyết**, mỗi giả thuyết so với một phương án đơn giản:

| Mã | Giả thuyết | So với |
|---|---|---|
| H1 | Sau khi tài khoản bị chiếm, xét *chuỗi* dấu hiệu (thiết bị, mạng, MFA, đổi thông tin khôi phục, khối lượng xuất) phát hiện nhiều ca hơn và sớm hơn | Quy tắc chỉ xét một dấu hiệu, ví dụ thiết bị mới |
| H2 | Xét đăng nhập thất bại theo cả mạng nguồn và tài khoản phát hiện được kiểu thử một mật khẩu trên nhiều tài khoản (password spray) trước khi kẻ tấn công vào được | Ngưỡng cố định số lần thất bại của mỗi tài khoản |
| H3 | Với người nội bộ, xét lịch sử bản thân, nhóm đồng cấp, vai trò và nhiệm vụ hiện hành thì giảm được cảnh báo sai | Cùng cách đo nhưng bỏ vai trò và nhiệm vụ |

**Đơn vị.** Tài liệu chốt ba đơn vị khác nhau:

- *Đơn vị chấm điểm*: mỗi thao tác được yêu cầu.
- *Đơn vị cảnh báo*: các lần chấm của một tài khoản trong khoảng 2 giờ được gộp thành một cảnh báo.
- *Đơn vị đánh giá*: ca sự cố độc lập.

Tách như vậy vì mười dòng log của cùng một vụ tấn công chỉ là *một* ca. Đếm thành mười thì kết quả bị thổi phồng.

**Quy tắc so sánh.** Các phương án phải được so *ở cùng một mức báo sai cho phép*. Một phương án bắt được nhiều
hơn chỉ vì được phép báo sai nhiều hơn thì chưa chắc tốt hơn.

**Kịch bản.** 16 tín hiệu cần quan sát (thiết bị mới, mạng mới, chuỗi yêu cầu MFA dồn dập, đổi thông tin
khôi phục, khối lượng xuất…) và 8 kịch bản SC-01 đến SC-08. Mỗi kịch bản gắn mã MITRE ATT&CK, là danh mục
kỹ thuật tấn công chuẩn của ngành. Mỗi kịch bản có một **đối chứng hợp lệ**: trường hợp bình thường trông giống
tấn công, ví dụ nhân viên đổi điện thoại thì cũng sinh ra "thiết bị mới". Không có đối chứng thì không đo được
báo sai.

### Kết quả

Đã hoàn thành. Mọi bước sau đều tham chiếu về các tài liệu này.

---

## Bước 3. Quy tắc chia development và holdout

### Là gì

**Development** và **holdout** là hai phần của cùng một bộ dữ liệu:

- **Development**: phần được phép xem, khám phá, xây đặc trưng, thử và chọn mô hình.
- **Holdout**: phần được *niêm phong*. Không ai được xem trong lúc phát triển. Chỉ mở **một lần** ở cuối để đo
  kết quả thật.

Ví dụ đời thường: development là đề ôn tập, holdout là đề thi thật. Học sinh xem trước đề thi thì điểm cao
nhưng không chứng minh được gì.

**Cross-validation** là cách chia nhỏ development thành nhiều lượt "học" và "kiểm tra" để chọn mô hình
mà không đụng tới holdout.

### Vì sao phải làm

- Mỗi lần nhìn kết quả rồi chỉnh mô hình, mô hình "học" thêm một chút về chính dữ liệu đó. Đo trên dữ liệu đã
  nhìn nhiều lần sẽ cho con số đẹp hơn thực tế. Holdout là phần dữ liệu duy nhất mô hình chưa từng gặp.
- Quy tắc chia phải được **chốt trước khi nhìn hành vi**. Nếu chọn cách chia sau khi thấy dữ liệu thì có thể vô
  tình chọn cách chia cho kết quả đẹp.
- Với dữ liệu theo thời gian, phải chia theo thời gian: mô hình học từ quá khứ, bị đo trên tương lai, đúng như
  khi vận hành thật. Chia ngẫu nhiên sẽ để mô hình học từ "tương lai" của chính sự kiện nó đang đoán.

### Làm thế nào

File `research/holdout_rules.md` có một khối YAML máy đọc được cho từng nguồn. Pipeline tính SHA-256 của khối này
và **từ chối publish nếu quy tắc chưa được commit lên git**. SHA-256 là "dấu vân tay" của nội dung: sửa một ký tự
thì dấu vân tay đổi hoàn toàn. Vì vậy quy tắc không thể bị sửa lặng lẽ sau khi đã thấy kết quả.

- **Chia theo thời gian** (RBA, LANL): sự kiện có thời điểm ≤ mốc T vào development, sau T vào holdout. Mọi sự kiện
  cùng thời điểm luôn nằm cùng một phía.
- **Chia theo đơn vị** (CERT): nhãn của CERT gắn với *một người trong một khoảng thời gian*, nên chia theo người,
  dùng hàm băm cố định để chọn ai vào holdout. Như vậy không cắt đôi một ca.
- **Cross-validation 5 fold theo thời gian** trong development: chia development thành 6 khối liên tiếp. Lượt *i*
  học trên khối 1 đến *i*, kiểm tra trên khối *i+1*, nên luôn học quá khứ, kiểm tra tương lai. Ranh giới các khối
  được tính sẵn lúc ingest và ghi vào output.
- **Feature chỉ dùng sự kiện xảy ra trước** sự kiện đang chấm.

Mã nguồn: `src/absg_data/research/splitting.py` (đọc quy tắc, tính mốc T) và `research/specifications.py`.

### Kết quả (RBA)

RBA có 141 bản ghi bị chiếm tài khoản (account takeover). Mốc T là thời điểm của bản ghi thứ 99 (70%):
`2020-08-20 15:45`. Development có 14.279.635 sự kiện, holdout 16.989.629, holdout đủ tối thiểu 20 tài khoản dương.

Ban đầu dự định cắt ở 70% *số sự kiện*. EDA bước 8 cho thấy cách đó để lại 0 tài khoản bị tấn công trong
holdout, tức không đo được gì. Cách chọn mốc vì vậy được đổi một lần, có ghi rõ lý do và cam kết không dịch mốc
tiếp, ngay trong file quy tắc.

---

## Bước 4. Đăng ký và khảo sát nguồn dữ liệu

### Là gì

- **Manifest nguồn** (`data/sources/<source_id>.yaml`): tờ khai của một bộ dữ liệu: tên, phiên bản, nơi phát hành,
  giấy phép, và với từng file thì kích thước và **checksum** SHA-256.
- **Checksum**: dấu vân tay của file. Hai file có cùng checksum thì giống nhau đến từng byte.
- **Datasheet** (`research/datasets/datasheets/<source_id>.md`): bản khảo sát tài liệu *về* bộ dữ liệu (bài báo
  gốc, README của nhà phát hành), chưa mở dữ liệu. Trả lời: dữ liệu được tạo thế nào, nhãn nghĩa là gì, thời gian
  có tin được không, giới hạn ở đâu.

### Vì sao phải làm

- File tải từ mạng có thể hỏng hoặc bị sửa. Checksum chứng minh mọi người đang dùng đúng một bản, và pipeline từ
  chối chạy nếu file không khớp.
- Không đọc tài liệu thì sẽ hiểu sai dữ liệu. Ví dụ: không biết thời gian của LANL là "số giây kể từ một mốc
  không công bố" thì sẽ phân tích theo ngày trong tuần, mà điều đó vô nghĩa.
- Datasheet có kết luận rõ một trong ba mức: phù hợp, có điều kiện, không phù hợp. Nguồn không phù hợp thì dừng
  sớm, không tốn công xử lý.

### Làm thế nào

Tải từ nơi phát hành chính thức, so checksum với giá trị công bố, đặt vào `data/landing/<source_id>/` (vùng chỉ đọc).
Nhãn đặt riêng ở `data/labels/` ngay từ đầu để không lẫn vào phân tích. Mỗi khẳng định trong datasheet có trích dẫn
`[S1]`, `[S2]`…, và test tự động kiểm tra manifest và datasheet trỏ đúng tới nhau.

### Kết quả

| Nguồn | Nội dung | Nhãn | Trạng thái |
|---|---|---|---|
| **RBA** | Log đăng nhập của một dịch vụ trực tuyến lớn (tổng hợp từ dữ liệu thật): 31,3 triệu lần đăng nhập, gồm IP, quốc gia, ASN, trình duyệt, thiết bị, kết quả | Chiếm tài khoản, IP tấn công (theo từng dòng) | Chạy hết chuỗi |
| **LANL Cyber1** | Log xác thực Windows trong mạng nội bộ Los Alamos National Lab, 58 ngày, 1,05 tỷ sự kiện xác thực | 749 sự kiện red team (file riêng) | Ingest đang sửa |
| CERT r4.2, r5.2 | Mô phỏng mối đe dọa nội bộ (đăng nhập, file, email, web) | Ca nội bộ theo người | Mới có datasheet |
| AIT-LDS | Log hệ thống từ môi trường thử nghiệm có kịch bản tấn công | Theo kịch bản | Mới có datasheet |

---

## Bước 5. Chính sách bảo vệ dữ liệu

### Là gì

**Privacy policy** (`contracts/privacy_policy.yaml`, kèm diễn giải `contracts/privacy_spec.md`) là bộ quy tắc
máy đọc được, quyết định mỗi loại thông tin được xử lý thế nào.

- **Loại trường**: mỗi cột dữ liệu phải được xếp vào một trong 14 loại, ví dụ định danh tài khoản, định danh
  thiết bị, địa chỉ mạng, tên người, bí mật xác thực, ngữ cảnh hành vi, nhãn.
- **Hành động**: mỗi loại chỉ được phép một số hành động: giữ nguyên, ẩn danh, suy ra giá trị mới, hoặc bỏ.
- **Ẩn danh bằng HMAC** (pseudonymization): thay `user_42` bằng một chuỗi 64 ký tự như `a3f9…`. HMAC là hàm băm
  có khóa bí mật. Cùng đầu vào và cùng khóa luôn ra cùng chuỗi, nên vẫn nối được mọi sự kiện của một người. Không có
  khóa thì không tìm ngược ra `user_42`, và cũng không đoán được bằng cách thử băm các tên phổ biến.

### Vì sao phải làm

- Phân tích hành vi cần biết "cùng một người" chứ không cần biết "người đó là ai". Ẩn danh giữ được giá trị phân
  tích mà giảm rủi ro lộ thông tin.
- Quy tắc phải có *trước* khi xử lý dữ liệu (privacy by design), và phải là file máy đọc được để pipeline
  **cưỡng chế**, không chỉ là tài liệu khuyến nghị.
- Dùng HMAC thay vì băm thường: băm thường (không khóa) thì ai cũng có thể băm thử danh sách tên người dùng rồi so
  lại.

### Làm thế nào

- Cột có tên giống bí mật (`password`, `token`…) bắt buộc phải bị bỏ; pipeline từ chối mapping nào giữ lại chúng.
- Trường định danh trong hợp đồng bắt buộc phải đi qua HMAC.
- Policy có danh sách mẫu giá trị bí mật (ví dụ chuỗi giống khóa API). Pipeline quét toàn bộ output theo các mẫu
  này, thấy là dừng. Kỹ thuật này gọi là **secret canary**.
- Khóa HMAC thật được Windows DPAPI mã hóa trên máy; script chạy giải mã đưa vào bộ nhớ, không bao giờ ghi ra file
  hay log. Manifest chỉ lưu một giá trị kiểm tra suy ra từ khóa, để biết có đúng khóa hay không.
- Log và báo cáo lỗi chỉ lưu mã lỗi ngắn, không lưu thông báo gốc của cơ sở dữ liệu, vì thông báo đó có thể
  chứa giá trị dữ liệu.

---

## Bước 6. Hợp đồng dữ liệu

### Là gì

**Hợp đồng dữ liệu** (data contract) là file đặc tả máy đọc được cho một bảng dữ liệu: có những cột nào, kiểu gì,
giá trị nào hợp lệ, quy tắc chất lượng nào phải đạt. Giống bản vẽ kỹ thuật: bên làm ra dữ liệu và bên dùng dữ liệu
cùng dựa vào một bản, và pipeline kiểm tra dữ liệu thật theo đúng bản đó. Team dùng chuẩn mở **ODCS**
(Open Data Contract Standard).

### Vì sao phải làm

- Mỗi nguồn có cấu trúc riêng: RBA ghi "Login Timestamp" dạng ngày giờ, LANL ghi "time" dạng số giây. Nếu mọi bước
  sau đều phải hiểu từng nguồn thì mã nguồn nhân lên theo số nguồn và rất dễ sai. Có một hợp đồng chung thì mọi
  bước sau chỉ cần hiểu một dạng.
- Hợp đồng là cam kết giữa hai team: Team 1 (mô hình) biết chắc dữ liệu nhận được trông thế nào.
- Có hợp đồng thì kiểm tra chất lượng được tự động, không dựa vào việc ai đó nhớ kiểm tra.

### Làm thế nào

**`contracts/account_events.odcs.yaml` (v0.6.1)**: hợp đồng cho sự kiện đã chuẩn hóa, khoảng 55 trường:

| Nhóm | Trường tiêu biểu | Ý nghĩa |
|---|---|---|
| Nguồn gốc | `source`, `event_id`, `raw_ref`, `mapping_version` | Truy ngược mọi sự kiện về đúng dòng trong file gốc |
| Phân loại | `event_class`, `action_type`, `stage`, `outcome` | Từ vựng chung cho mọi nguồn, ví dụ "đăng nhập / đã thử / thất bại" |
| Thời gian | `event_time` + `event_time_status`, `observed_at`, `available_at` | Mỗi mốc có trạng thái `native` (nguồn ghi), `reconstructed` (dựng lại) hoặc `unknown` |
| Thực thể (đã ẩn danh) | `account_key`, `device_key`, `network_key`, `session_key` | Nối sự kiện của cùng thực thể |
| Ngữ cảnh | `geo_country`, `network_asn`, `client_browser`, `auth_method`, `mfa_result`… | Nguyên liệu để xây đặc trưng |

Hai quyết định thiết kế quan trọng:

- **Thời gian có trạng thái.** Nguồn không cho biết múi giờ thì ghi `unknown`, không tự giả định UTC. Đoán sai múi
  giờ làm sai mọi phân tích "giờ đăng nhập bất thường".
- **Nhãn không nằm trong sự kiện.** Nhãn có hợp đồng riêng (`dataset_labels.odcs.yaml`). Nếu nhãn là một cột của
  bảng sự kiện, sớm muộn sẽ có người vô tình đưa nó vào mô hình, và mô hình "học đáp án".

Các file khác:

- `label_registry.yaml`: ý nghĩa của từng nhãn (ví dụ `rba.account_takeover`, `lanl_cyber1.redteam_compromise`),
  gồm nguồn thực sự phát ra giá trị nào, "không có nhãn" nghĩa là gì (bình thường hay chưa xác minh), và mức xác minh.
- `mapping.schema.json`: khuôn cho file mapping ở bước 7.
- `contracts/README.md`: quy tắc dùng chung giữa các file, ví dụ cách sinh `event_id`.

Hợp đồng có **quality rule chạy được** trên DuckDB, ví dụ:

- cặp `(source, event_id)` không được trùng;
- `event_time` rỗng thì trạng thái phải là `unknown`;
- sự kiện ở giai đoạn "yêu cầu" thì chưa được có kết quả.

Thứ tự viết bắt buộc là `account_events` → `dataset_labels` → `label_registry` → `mapping.schema.json`, vì file sau
dùng định nghĩa của file trước. Test (`tests/test_specs.py`) kiểm tra các file nhất quán với nhau, với privacy policy
và với danh mục kịch bản.

---

## Bước 7. Mapping từng nguồn

### Là gì

**Mapping** (`mappings/<source_id>/<resource>.yaml`) là file khai báo cách biến từng cột của *một nguồn cụ thể*
thành trường của hợp đồng chung. Đây là "bảng chuyển đổi" của nguồn đó.

### Vì sao phải làm

- Tách "biết nguồn" (mapping) khỏi "xử lý" (pipeline). Thêm nguồn mới chỉ cần viết một file YAML, không sửa code.
- Mọi quyết định chuyển đổi nằm ở một chỗ, đọc và review được, có phiên bản.
- Không có cột nào được xử lý ngầm định: mọi cột phải được khai báo loại privacy và hành động.

### Làm thế nào

Trích `mappings/lanl_cyber1/auth.yaml`:

```yaml
- inputs: [source_user]
  category: account_identifier     # loại theo privacy policy
  action: pseudonymize             # hành động được phép cho loại này
  outputs: [account_key]           # trường đích trong hợp đồng
  transform: identifier_hmac
- inputs: [orientation]            # LogOn, LogOff, TGT, ScreenLock...
  action: derive
  outputs: [event_class, action_type, stage]
  transform: enum_lookup           # LogOn → authentication / login / attempted
```

- Chỉ có 5 kiểu chuyển đổi được phép: `copy`, `nonnegative_integer`, `nonnegative_number`, `enum_lookup`,
  `identifier_hmac`. Giới hạn ít kiểu thì mỗi kiểu được kiểm thử kỹ, và không ai nhét được logic tùy ý vào YAML.
- Mapping được kiểm tra bằng JSON Schema và bằng code (`ingestion/mapping.py::load_source`):
  - mọi cột nguồn dùng đúng một lần;
  - hành động phải được policy cho phép;
  - cột giống secret phải bị bỏ;
  - trường định danh phải qua HMAC;
  - phiên bản hợp đồng và policy phải khớp.
- Mục `limitations` ghi các giả định, ví dụ thời gian LANL chỉ giữ thứ tự và khoảng cách tương đối, không có ngày lịch.
- Mỗi mapping có fixture (dữ liệu giả nhỏ) kèm kết quả mong đợi viết tay, độc lập với code, để test ngữ nghĩa.

### Kết quả

Đã có mapping cho RBA (`mappings/rba/login_log.yaml`) và LANL auth (`mappings/lanl_cyber1/auth.yaml`).

---

## Bước 8. EDA giai đoạn A: cấu trúc và chất lượng

### Là gì

**EDA** (Exploratory Data Analysis, phân tích khám phá dữ liệu) là đo đạc dữ liệu trước khi xây bất cứ thứ gì trên đó.
Giai đoạn A chỉ đo **cấu trúc và chất lượng**:

- file đúng checksum chưa;
- đọc được bao nhiêu dòng so với số công bố;
- mỗi cột thực sự chứa gì;
- giá trị thiếu được ghi bằng ký hiệu nào;
- khóa có trùng không;
- timestamp đọc được không và có ý nghĩa gì.

### Vì sao phải làm

- Tài liệu của nhà phát hành có thể sai hoặc thiếu. Viết mapping dựa trên tài liệu mà không kiểm chứng thì lỗi đi
  thẳng vào mọi bước sau.
- Kết quả đo là **bằng chứng** cho từng dòng mapping, và để kiểm tra quy tắc chia tập có đủ mẫu không (bước 3).
- Giai đoạn A chỉ *đếm* nhãn, không so sánh tấn công với bình thường, nên chưa nhìn vào hành vi và không làm lộ holdout.

### Làm thế nào

- Template `reports/eda/_template.md` quy định 44 hạng mục (A1.1 đến A9) với phép đo và ngưỡng cụ thể. Mỗi hạng mục phải
  có một trong bốn trạng thái: **Đạt**, **Lệch**, **Không áp dụng**, **Không đo được**. Hai trạng thái sau phải có lý do.
  Không được bỏ trống.
- Notebook `notebooks/eda/<source_id>/01_structure_quality.ipynb` là bản gốc: mở ra phải thấy đủ bảng và hình.
- Notebook chỉ gọi hàm trong `src/absg_data/eda/`, không tự viết logic đo:
  - `results.py` là "sổ kết quả". Mỗi hạng mục được đo trong khối `measure(item_id)`, kết quả ghi vào JSON có cấu trúc
    cố định rồi được kiểm tra (đủ hạng mục, mẫu số hợp lệ, đủ hình). Lần chạy nào đo hỏng thì bị đánh dấu `failed`.
  - `plots.py` vẽ hình theo chuẩn chung; `tables.py` định nghĩa schema bảng.
  - `exact_quantiles` tính phân vị chính xác từ bảng tần suất, vì hàm có sẵn của DuckDB giữ mọi giá trị trong RAM và
    không chạy được trên 1 tỷ dòng.
- Tạo bản cache Parquet của nguồn để các lần đo sau đọc nhanh.

### Kết quả

- RBA: hoàn thành.
- LANL: 27 Đạt, 9 Lệch, 7 Không áp dụng, 1 Không đo được. Ví dụ một phát hiện được đưa ngược vào mapping: cột
  `auth_type` ghi cùng một tên gói theo 18 cách (`MICROSOFT_AUTHENTICATION_PACKAGE_V1_0` và 17 bản bị cắt cụt), nên
  mapping gộp tất cả về `msv1_0`, kèm căn cứ "EDA A2.3". Một số phép đo trên 1,05 tỷ dòng phải chia 16 phần theo băm
  tài khoản để không tràn bộ nhớ.

---

## Bước 9. Ingest: chuẩn hóa, ẩn danh, chia tập, publish

### Là gì

**Ingest** là chương trình đọc dữ liệu gốc, chuyển về dạng của hợp đồng, ẩn danh, chia development và holdout,
kiểm tra, rồi công bố kết quả. Đây là phần mã nguồn lớn nhất (`src/absg_data/jobs/ingest.py` cùng các module
`ingestion/` và `research/`).

Một số khái niệm của bước này:

- **Snapshot**: một bản dữ liệu đã xử lý, gắn với một lần chạy (run), **bất biến**. Lần chạy sau tạo snapshot mới,
  không ghi đè bản cũ.
- **Run id**: tên của một lần chạy, ví dụ `rba-full-02`. Mọi thứ của lần chạy nằm trong `runs/<run_id>/`.
- **Manifest của run**: "biên bản" của lần chạy: input nào (kèm checksum), code nào, phiên bản thư viện nào, đếm được
  bao nhiêu dòng, kiểm tra nào đạt, file output nào (kèm checksum).
- **DLQ** (dead letter queue): nơi chứa bản ghi lỗi, kèm mã lỗi. Không dòng nào bị bỏ âm thầm.
- **Batch**: xử lý từng phần, mỗi phần 20 triệu dòng, thay vì cả tỷ dòng một lần.
- **Checkpoint và resume**: sau mỗi batch, ghi lại "đã xong batch này". Job bị ngắt thì chạy lại với `--resume`, tiếp
  từ batch chưa xong.
- **Con trỏ (pointer)**: file `runs/current/<nguồn>.json` chỉ ra snapshot nào đang là bản chính thức.
- **Parquet**: định dạng file lưu theo cột, nén tốt, đọc nhanh từng cột.
- **DuckDB**: cơ sở dữ liệu phân tích chạy ngay trong chương trình Python. Khi dữ liệu lớn hơn RAM, nó tạm ghi
  xuống đĩa (spill) để vẫn chạy được.

### Vì sao phải làm theo cách này

- **Batch, checkpoint**: LANL mất nhiều giờ. Không có checkpoint thì mất điện ở batch 25 là làm lại từ đầu.
- **Bất biến và con trỏ**: người đọc dữ liệu (EDA, dashboard) không bao giờ thấy một snapshot đang ghi dở. Lần chạy mới
  hỏng thì bản cũ vẫn nguyên vẹn.
- **Manifest**: người khác tái lập và kiểm chứng được kết quả, và mọi con số truy ngược được về đúng file và code.
- **Kiểm tra trước khi ghi**: phát hiện lỗi mapping trước khi tạo ra hàng tỷ dòng sai.

### Làm thế nào (10 bước)

```mermaid
flowchart TD
  P[1. Preflight] --> R[2. Đọc nguồn]
  R --> S[3. Đo mốc chia T]
  S --> PL[4. Lập plan]
  PL --> BT[5. Transform một batch]
  BT --> G{6. Cổng kiểm tra}
  G -- đạt --> W[7. Ghi Parquet + checkpoint]
  G -- không đạt --> X[Dừng, ghi failure.json]
  W --> BT
  W --> SC[8. Kiểm tra toàn snapshot]
  SC --> MF[9. Ghi manifest]
  MF --> PT[10. Đổi con trỏ]
```

1. **Preflight (kiểm tra trước khi bay).** So checksum file với manifest nguồn; kiểm tra mapping theo schema và policy;
   lấy khóa HMAC; kiểm tra quy tắc chia đã commit. Thiếu điều kiện nào là dừng trước khi ghi byte nào.
2. **Đọc nguồn** (`ingestion/readers.py`). Đọc CSV hoặc JSONL vào DuckDB, đánh số thứ tự dòng `rn` theo đúng thứ tự
   trong file. Reader khai báo tường minh quy tắc dấu ngoặc kép của chuẩn CSV (RFC 4180): để DuckDB tự đoán đã từng làm
   743 user agent của RBA bị loại nhầm. Có dòng sai cấu trúc thì không publish.
3. **Đo mốc chia** (`research/splitting.py`). Tính mốc T trên **toàn bộ** nguồn, không trên mẫu.
4. **Lập plan.** Ghi `plan.json`: tất cả những gì phải giống hệt để được phép dùng lại checkpoint cũ (checksum input,
   đặc tả, code, phiên bản thư viện, mốc T, giá trị kiểm tra khóa). Lệch bất cứ thứ gì thì resume bị từ chối, vì trộn
   batch của hai cấu hình khác nhau sẽ cho dữ liệu sai mà không ai biết.
5. **Transform một batch** (`ingestion/mapping.py`).
   - Mapping được biên dịch thành **một câu SQL**: mỗi rule thành một biểu thức cột, cộng một biểu thức trả về mã lỗi
     đầu tiên của dòng (thiếu trường bắt buộc, giá trị lạ, số âm, timestamp không đọc được…).
   - HMAC-SHA256 được viết thẳng bằng SQL theo chuẩn RFC 2104, nên chạy nhanh trong DuckDB thay vì gọi Python cho từng
     dòng. Khóa chỉ nằm trong bộ nhớ.
   - `event_id` là băm của (nguồn, phiên bản, file, số dòng), nên chạy lại cho đúng cùng ID.
   - Timestamp (`ingestion/timestamps.py`) được phân loại: đọc được, thiếu, mơ hồ (ví dụ giờ lặp lại khi đổi giờ mùa hè,
     giữ sự kiện nhưng để thời gian rỗng), hoặc sai (đưa vào DLQ). Không bao giờ đoán.
6. **Cổng kiểm tra, trước khi ghi:**
   - tỷ lệ dòng bị loại không vượt 1%; vượt thì nhiều khả năng mapping sai chứ không phải dữ liệu bẩn;
   - dòng vi phạm ràng buộc của hợp đồng vào DLQ với mã `schema_invalid_record`;
   - quét secret canary trên output; thấy là dừng toàn bộ;
   - không được mất nhãn có bằng chứng vì sự kiện mang nhãn bị loại;
   - đủ dung lượng đĩa cho phần còn lại (ước lượng từ batch đầu, hệ số an toàn 1,25).
7. **Ghi và checkpoint.** Mỗi batch ghi một file Parquet cho mỗi tập (development, holdout) và mỗi vai trò
   (`standardized` là sự kiện chuẩn, `dlq`, `annotations` là nhãn), rồi ghi checkpoint kèm checksum file.
8. **Kiểm tra toàn snapshot.**
   - Chạy lại mọi ràng buộc và quality rule trên *toàn bộ* output, ví dụ không trùng `event_id` trên cả snapshot chứ
     không chỉ trong từng batch.
   - Đối soát số dòng: đầu vào = chấp nhận + loại; tổng hai tập = số chấp nhận.
   - Tính ranh giới 5 khối cross-validation.
   - Kiểm tra lại input không bị đổi trong lúc chạy.
9. **Manifest.** Ghi đủ thông tin; một bản sao toàn bộ code được lưu vào thư mục run.
10. **Đổi con trỏ** sang run mới, bằng thao tác ghi nguyên tử (ghi file tạm rồi đổi tên, nên không có trạng thái ghi dở).

Lệnh chạy, ví dụ RBA:

```bash
python -m absg_data --root . --mapping mappings/rba/login_log.yaml \
       --temp-dir C:\absg_data\tmp\rba --run-id rba-full-02 --memory 4GB --threads 3
```

Ngoài chế độ nghiên cứu (`--purpose research`, mặc định), ingest có chế độ `--purpose events`: dùng cùng reader,
mapping, privacy, kiểm tra nhưng không cần nhãn hay holdout. Chế độ này dành cho log hệ thống hoặc log sandbox sau này.

### Kết quả

- **RBA (`rba-full-02`)**: 31.269.264 dòng vào, 31.269.264 được chấp nhận, 0 bị loại. Development 14.279.635 sự kiện,
  holdout 16.989.629. Mỗi sự kiện có 2 bản ghi nhãn (chiếm tài khoản, IP tấn công).
- **LANL**: đang sửa, xem [mục 18](#18-trạng-thái-và-việc-tiếp-theo).

---

## Bước 10. Curated

### Là gì

**Curated** là tầng dữ liệu đã được tổng hợp sẵn cho phân tích, dựng từ snapshot development. Hiện gồm bảng theo tài
khoản (`account_summary.parquet`: mỗi tài khoản có bao nhiêu sự kiện) và báo cáo chất lượng (`quality.json`: số giá trị
rỗng từng cột, phân bố trạng thái thời gian).

### Vì sao phải làm

- Nhiều phân tích cần góc nhìn theo tài khoản; tính sẵn một lần thì không phải tính lại ở mỗi notebook.
- Đây là lớp đối soát thứ hai: số sự kiện phải khớp với manifest ingest. Lệch là có lỗi ở đâu đó.
- Kiểm tra lần nữa rằng không có cột nhãn lọt vào dữ liệu sự kiện.

### Làm thế nào

`python -m absg_data.research --source rba --curated-run rba-curated-02 ...` gọi `research/preparation.py::curate`.
Chỉ đọc development. Không khớp số đếm hoặc thấy cột nhãn thì dừng, không ghi kết quả.

### Kết quả (RBA)

14.279.635 sự kiện, 2.657.144 tài khoản, 0 sự kiện thiếu tài khoản; khớp hoàn toàn với ingest.

---

## Bước 11. Audit rò rỉ thông tin

### Là gì

**Rò rỉ thông tin** (leakage) là khi mô hình vô tình được thấy đáp án:

- dùng chính nhãn làm đầu vào;
- dùng thông tin từ tương lai;
- cùng một ca xuất hiện ở cả development và holdout;
- học một "đường tắt" do cách sinh dữ liệu chứ không phải hành vi thật. Ví dụ dữ liệu tổng hợp mà mọi vụ tấn công
  đều dùng một phiên bản trình duyệt hiếm, thì mô hình học "trình duyệt hiếm = tấn công", vô dụng ngoài đời.

**Audit** (`reports/eda/<source_id>/data_integrity_audit.md`) là bản rà soát có hệ thống các nguy cơ đó.

### Vì sao phải làm

Rò rỉ là lỗi phổ biến nhất và nguy hiểm nhất trong khoa học dữ liệu: kết quả trông xuất sắc nhưng vô giá trị, và không
báo lỗi gì. Cách duy nhất là chủ động tìm trước khi nhìn hành vi.

### Làm thế nào

Mỗi phát hiện được xếp vào một trong năm loại (rò nhãn trực tiếp, thông tin tương lai, chồng lấn giữa hai tập, đường tắt
do cách sinh dữ liệu, tín hiệu hành vi hợp lệ), kèm bằng chứng và cách xử lý.

### Kết quả

Đã có bản cho RBA; **chưa có người rà soát**. Bản cho LANL viết sau khi ingest xong.

---

## Bước 12. Protocol đánh giá và preregistration

### Là gì

- **Protocol đánh giá** (`research/protocols/<source_id>.md`): bản chốt trước cách đánh giá: metric nào (ví dụ số cảnh
  báo sai mỗi ngày trên 1.000 tài khoản, tỷ lệ phát hiện theo ca), phương án so sánh nào, cách đặt ngưỡng.
- **Preregistration** (đăng ký trước): khóa cứng protocol và các đặc tả liên quan *trước* khi được nhìn dữ liệu hành vi.
  Đây là thực hành chuẩn trong nghiên cứu khoa học, ví dụ thử nghiệm lâm sàng phải đăng ký phương pháp trước khi có
  kết quả.

### Vì sao phải làm

Khi đã thấy dữ liệu, người làm rất dễ chọn metric, ngưỡng hay đặc trưng sao cho kết quả đẹp mà không tự nhận ra.
Niêm phong cách đánh giá trước khi nhìn là cách duy nhất để kết quả sau này có giá trị.

Protocol quy định **thang baseline bắt buộc**:

1. luật đơn giản;
2. thống kê theo tài khoản và nhóm đồng cấp;
3. Isolation Forest hoặc mô hình cây;
4. mô hình phức tạp hơn, chỉ khi vượt được các baseline trên cùng cách chia.

Không có baseline thì không biết mô hình phức tạp có thực sự đáng giá hay không.

### Làm thế nào

Hàm `freeze` (`research/preparation.py`) sao chép protocol, quy tắc chia, mapping, template EDA và audit vào một run bất biến
(`rba-prereg-01`), cùng SHA-256 của từng file. Notebook EDA B và C kiểm tra các hash này trước khi chạy. Ai sửa protocol
sau khi đã thấy kết quả thì hash lệch và notebook từ chối chạy.

### Kết quả

`rba-prereg-01` đã freeze. LANL sẽ là `lanl-prereg-01`.

---

## Bước 13. EDA giai đoạn B: hành vi

### Là gì

Khám phá **hành vi** của tài khoản trên development đã publish, theo sáu trục:

- nhịp hoạt động;
- quan hệ giữa tài khoản, thiết bị và mạng;
- chuỗi thao tác;
- nhóm đồng cấp;
- độ ổn định giữa hai khoảng thời gian;
- quan hệ giữa nhiều biến.

### Vì sao phải làm

- Muốn phát hiện "bất thường" thì phải hiểu "bình thường" trông thế nào và thay đổi ra sao theo thời gian.
- Đây là căn cứ để chọn đặc trưng (bước 14) và để biết giả thuyết nào khả thi trên nguồn nào.

### Làm thế nào

Notebook `02_behavior.ipynb`, chỉ đọc development, ghi kết quả vào JSON theo cùng cơ chế "sổ kết quả" như EDA A. Chỉ phân
tích những gì nguồn thực sự quan sát được: không tự dựng phiên đăng nhập hay thiết bị khi nguồn không có. Ví dụ với RBA:
đo mức tập trung hoạt động giữa các tài khoản bằng hệ số Gini.

### Kết quả

RBA đã hoàn thành (kết quả `results_b.json` đạt kiểm tra). LANL chờ ingest.

---

## Bước 14. Feature và EDA giai đoạn C

### Là gì

**Feature** (đặc trưng) là một con số tính từ lịch sử tài khoản để mô hình dùng, ví dụ "tỷ lệ đăng nhập thất bại trong
10 lần trước" hay "số lần đăng nhập đã có trước đó".

**Cutoff** (mốc cắt) là quy tắc feature chỉ được dùng dữ liệu có *trước* thời điểm chấm điểm.

### Vì sao phải làm

- Mô hình không đọc log thô; nó đọc feature. Feature tốt thì mô hình đơn giản cũng làm tốt.
- Feature dùng dữ liệu tương lai là một dạng rò rỉ: lúc nghiên cứu thì chạy được, lúc vận hành thật thì không có dữ liệu
  đó. Phải chặn bằng thiết kế.
- Feature lúc nghiên cứu và lúc vận hành phải tính bằng **cùng một mã**. Hai mã khác nhau sẽ lệch nhau theo những cách
  rất khó phát hiện.

### Làm thế nào

**Đặc tả trước, code sau.** Mỗi feature được khai báo trong `research/feature_specs/<source_id>.yaml`:

```yaml
- id: failure_fraction_prev10
  description: Tỷ lệ thất bại trong 10 lần đăng nhập trước
  window_events: 10
  warmup: 10                              # chưa đủ 10 lần lịch sử thì không tính, ghi rõ lý do
  cutoff: strictly_earlier_source_time    # chỉ dùng sự kiện xảy ra TRƯỚC lần đang chấm
  not_computable: [missing_account, missing_time, insufficient_history]
```

- `research/features.py` biên dịch đặc tả thành SQL (hàm cửa sổ theo tài khoản). Mã này dùng chung cho phân tích và
  chấm điểm sau này.
- `research/feature_validation.py` là bộ **kiểm chứng độc lập**: tính lại feature trên một mẫu bằng cách phát lại lịch
  sử từng sự kiện bằng Python thuần, *không dùng chung code* với `features.py`, rồi so kết quả. Nếu SQL vô tình nhìn thấy
  tương lai thì hai kết quả lệch nhau.
- Từ điển feature (`research/feature_dictionaries/<source_id>.md`) được sinh tự động từ đặc tả, nên luôn khớp.

**EDA giai đoạn C** (`03_features.ipynb`) đo cho từng feature: tỷ lệ tính được, phân phối, mức trùng thông tin với feature
khác, độ ổn định theo thời gian, và kết quả kiểm chứng độc lập. Feature được chọn vì *quan sát được và tính được đúng
thời điểm*, **không** vì tách tốt nhãn, vì chọn theo nhãn là một dạng rò rỉ.

### Kết quả

RBA đã hoàn thành (`results_c.json` đạt kiểm tra). LANL chờ ingest.

---

## Bước 15. Mart và dashboard

### Là gì

- **Mart** (data mart): các bảng dữ liệu đã tổng hợp sẵn để hiển thị. Ở đây là kết quả EDA của mọi nguồn, gom từ nhiều
  file JSON về một bộ bảng Parquet theo hợp đồng riêng `contracts/eda_marts.odcs.yaml`.
- **Dashboard**: trang HTML hiển thị mart.

### Vì sao phải làm

- Người xem (mentor, team khác) không cần mở notebook vẫn thấy được chất lượng dữ liệu, hành vi và feature.
- Tách **tính** (EDA, publish) khỏi **hiển thị** (dashboard): dashboard không tính lại con số nào, nên mọi con số trên
  dashboard truy được về đúng lần chạy đã kiểm tra.
- Mart có phiên bản: luôn biết dashboard đang hiển thị dữ liệu của lần chạy nào.

### Làm thế nào

```bash
python -m absg_data.jobs.publish --root .     # JSON kết quả → mart có phiên bản
python -m absg_data.dashboard --root .        # mart → reports/dashboard/index.html
```

- `jobs/publish.py`: đọc các kết quả EDA đã đạt kiểm tra, ghép lineage (số dòng qua ingest, curated, preregistration),
  kiểm tra theo hợp đồng mart, ghi thành phiên bản mới có dấu vân tay rồi mới đổi con trỏ, giống cơ chế ingest.
- `dashboard/`: `marts.py` mở mart và kiểm tra checksum; `views.py` dựng nội dung từng panel; `render.py` xuất một trang
  HTML tự chứa (không gọi mạng, không chạy script). Ba panel: **Chất lượng dữ liệu** (EDA A), **Hành vi** (EDA B),
  **Feature profiling** (EDA C), cùng phần lineage.

### Kết quả

Mart `eda-marts-20261201T114416Z-5108c722437e`, dashboard tại `reports/dashboard/index.html`, hiện chỉ có RBA. LANL sẽ tự
xuất hiện khi kết quả EDA của LANL được publish.

---

## 16. Các nguyên tắc xuyên suốt

| Nguyên tắc | Nghĩa là gì | Cài đặt |
|---|---|---|
| Tái lập được | Người khác chạy lại phải ra cùng kết quả | Mỗi run lưu checksum input, bản sao code, phiên bản Python và thư viện; cùng input và khóa cho cùng `event_id` |
| Bất biến | Dữ liệu đã công bố không bị sửa | Luôn tạo run mới và đổi con trỏ; ghi file kiểu ghi tạm rồi đổi tên; khóa chống hai tiến trình cùng ghi (`storage/files.py`) |
| Không mất dòng âm thầm | Mọi dòng đều có chỗ | Dòng lỗi vào DLQ có mã; đối soát số đếm ở mọi bước |
| Bảo vệ từ thiết kế | Không dựa vào việc người làm nhớ | HMAC trước khi ghi; policy cưỡng chế bằng code; secret canary; log chỉ chứa mã lỗi |
| Holdout niêm phong | Không bước khám phá nào đọc holdout | Curated và EDA B/C chỉ nhận file development (`storage/snapshots.py::development_files`); hợp đồng mart từ chối tài nguyên holdout và số nhãn của holdout, có test cho việc này |
| Đặc tả trước, code sau | Quyết định nằm trong file đọc được, có phiên bản | Hợp đồng, policy, mapping, quy tắc chia, feature spec đều là YAML được kiểm tra |
| Kiểm thử tự động | Lỗi bị bắt trước khi merge | 17 file test: đặc tả nhất quán, HMAC SQL khớp thư viện chuẩn, mapping cho đúng kết quả trên dữ liệu giả, resume cho kết quả giống chạy mới, các cổng dừng đúng lúc, notebook chạy được, dashboard |

---

## 17. Bản đồ mã nguồn

Package `src/absg_data` chia theo tầng. Tầng dưới không phụ thuộc tầng trên.

| Thư mục | Module | Vai trò |
|---|---|---|
| `infrastructure/` | `database.py` | Mở kết nối DuckDB (giới hạn RAM, số luồng, thư mục spill), hàm trích dẫn SQL an toàn |
| | `configuration.py` | Đọc YAML, từ chối khóa trùng |
| `storage/` | `files.py` | Ghi nguyên tử, checksum, khóa ghi |
| | `layout.py` | Ranh giới thư mục project, input, output |
| | `snapshots.py` | Publish và đọc snapshot qua con trỏ |
| | `provenance.py` | Dấu vân tay môi trường chạy, lưu bản sao code, trạng thái git |
| `ingestion/` | `readers.py` | Đọc CSV, JSONL, nhiều file nguồn |
| | `mapping.py` | Kiểm tra mapping, biên dịch thành SQL, HMAC trong SQL |
| | `timestamps.py` | Phân loại và đọc timestamp |
| | `validation.py` | Ràng buộc hợp đồng, dùng chung cho loại dòng và kiểm tra cuối |
| | `specifications.py` | Gom và kiểm tra đặc tả của một nguồn |
| `research/` | `splitting.py` | Quy tắc chia tập, đo mốc T |
| | `annotations.py` | Nhãn trong cột và nhãn từ file riêng (khớp red team LANL) |
| | `specifications.py` | Đặc tả nghiên cứu: nhãn, quy tắc chia |
| | `preparation.py` | Curated và freeze |
| | `intake_checks.py` | Kiểm tra tổng hợp trên cache nguồn |
| | `features.py` | Đặc tả feature thành SQL |
| | `feature_validation.py` | Kiểm chứng feature độc lập |
| `jobs/` | `ingest.py` | Điều phối toàn bộ ingest |
| | `publish.py` | Publish mart |
| `eda/` | `results.py`, `tables.py`, `plots.py` | Sổ kết quả, schema bảng, hình, chạy notebook |
| `dashboard/` | `marts.py`, `views.py`, `render.py` | Đọc mart, dựng nội dung panel, xuất HTML |
| (gốc) | `cli.py` | Dòng lệnh ingest |

Ngoài mã nguồn:

| Thư mục | Nội dung |
|---|---|
| `contracts/` | Hợp đồng dữ liệu, privacy policy |
| `mappings/` | Mapping từng nguồn |
| `data/sources/` | Manifest nguồn (dữ liệu thật không lên git) |
| `research/` | Câu hỏi, bối cảnh, kịch bản, quy tắc chia, protocol, feature spec, datasheet |
| `notebooks/eda/` | Notebook EDA A, B, C theo nguồn |
| `reports/` | Template EDA, audit, dashboard |
| `tests/` | Test tự động và dữ liệu giả |
| `docs/guides/` | Quy trình và tài liệu này |

---

## 18. Trạng thái và việc tiếp theo

### Đang xử lý: ingest LANL

Lần chạy `lanl-full-03` đã ghi đủ 26/26 batch (508.854.306 sự kiện trong phạm vi đánh giá) nhưng hỏng ở bước 8
(kiểm tra toàn snapshot). Nguyên nhân đã phân tích và đo:

- **Kiểm tra trùng `event_id`** nhóm 508 triệu khóa cùng lúc, tràn xuống đĩa khoảng 56GB và chạm giới hạn mặc định
  của DuckDB (90% dung lượng trống). DuckDB báo lỗi dưới dạng thiếu bộ nhớ.
- **Batch chậm dần** (từ 15 lên khoảng 50 phút) trong cùng một tiến trình; nguyên nhân chưa xác định. Đã thử đổi bảng
  trung gian sang bảng tạm: nhanh hơn trên thí nghiệm nhỏ vừa bộ nhớ, nhưng chậm hơn khoảng 2,5 lần ở quy mô LANL vì
  bảng tạm vượt bộ nhớ bị ghi ra đĩa không nén. Đã quay lại bảng trong work database.
- **Sửa bất kỳ dòng code nào cũng phải chạy lại từ đầu**, vì checkpoint khóa theo checksum của toàn bộ code.

Đã sửa:

- kiểm tra trùng khóa chia phần theo băm, để bộ nhớ có giới hạn trên;
- checkpoint chỉ khóa theo code thực sự tạo ra batch;
- kiểm tra chỗ trống trước khi chạy;
- log từng bước.

RBA chạy lại với code mới cho dữ liệu khớp tuyệt đối với bản cũ. LANL chạy lại thành `lanl-full-05` và so nội dung
với `lanl-full-03`.

### Còn thiếu để gọi là xong nền dữ liệu

| Việc | Vì sao cần |
|---|---|
| LANL đi hết chuỗi: curated, audit, freeze, EDA B/C, mart | Chứng minh pipeline chạy được ở quy mô tỷ dòng; có nguồn thứ hai cho các giả thuyết |
| Job sinh bảng feature theo tài khoản và thời điểm | Mảnh nối dữ liệu với mô hình ở giai đoạn 2 |
| Bảng khả năng đánh giá (evaluability matrix) | Trả lời câu hỏi giai đoạn 1: giả thuyết nào kiểm chứng được trên nguồn nào. Hiện RBA và LANL chỉ quan sát được một phần tín hiệu của các kịch bản |
| CERT, AIT: reader, mapping, chia tập | Nguồn duy nhất cho giả thuyết H3 (người nội bộ) |
| Sandbox tối thiểu và dữ liệu tổng hợp | Kiểm tra hợp đồng trên log do ứng dụng sinh ra, có ground truth chính xác |
| Data Story, báo cáo bàn giao giai đoạn 1 | Đầu ra theo yêu cầu, truy vết được về sự kiện nguồn |

Mô hình phát hiện (baseline luật, baseline thống kê, Isolation Forest, mô hình cây) và tầng quyết định thuộc giai đoạn 2,
chỉ bắt đầu khi có protocol đã niêm phong cho ít nhất một giả thuyết đủ điều kiện đánh giá.
