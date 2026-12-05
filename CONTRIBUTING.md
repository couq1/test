# Quy chuẩn phát triển và đóng góp mã nguồn

Tài liệu này quy định cách làm việc với Git trong suốt quá trình nghiên cứu, phát triển, phát hành và bảo trì dự án.

Xem `README.md` của thư mục liên quan để cài đặt môi trường và chạy chương trình liên quan.

## Nhánh Git

- Dự án sử dụng hai nhánh chính để quản lý quá trình phát triển và phát hành:

  - `dev` (Development): Nhánh tích hợp các chức năng và thay đổi đang được phát triển. Các thành viên tạo nhánh công việc riêng từ dev và gửi Pull Request (PR) để đưa thay đổi trở lại `dev`.

  - `master` (Release): Nhánh lưu trữ các phiên bản ổn định đã được kiểm tra và sẵn sàng phát hành. Khi chuẩn bị phát hành, tạo PR từ `dev` vào `master`.

- Không push commit trực tiếp lên `dev` hoặc `master`. Mọi thay đổi phải thông qua PR.

- Sau khi version mới được kiểm tra và hợp merge vào nhánh `master`, tạo một Git tag (ví dụ: v1.0.0) tại commit phát hành.

Đặt tên nhánh công việc theo dạng `<loại>/<mô-tả-ngắn>`, dùng chữ thường và dấu gạch nối. Các nhánh sử dụng trong dự án

| Nhánh / tiền tố | Mục đích |
| --- | --- |
| `dev` | Nhánh tích hợp các thay đổi trước khi đưa vào `master`. |
| `feat/` | Thêm chức năng hoặc khả năng mới. |
| `data/` | Thay đổi nguồn dữ liệu, hợp đồng dữ liệu hoặc pipeline dữ liệu. |
| `fix/` | Sửa lỗi, kể cả lỗi cần xử lý gấp. |
| `docs/`, `test/` | Chỉ thay đổi tài liệu hoặc kiểm thử. |
| `refactor/`, `perf/` | Cải tổ mã không đổi hành vi hoặc cải thiện hiệu năng có kiểm chứng. |
| `ci/`, `build/`, `chore/` | Thay đổi quy trình tự động, cách đóng gói hoặc công việc bảo trì khác. |

## Bước cần thực hiện trước khi bắt đầu code

Cập nhật repository và tạo nhánh làm việc riêng: Lấy code mới nhất từ repository trên GitHub, sau đó tạo nhánh mới từ origin/dev để thực hiện nhiệm vụ.

```bash
git fetch origin
git switch -c feat/ten-cong-viec origin/dev
```

Thay `feat/ten-cong-viec` bằng tên nhánh phù hợp với loại và nội dung công việc, theo quy tắc đặt tên nhánh đã quy định trên.

## Quy định về thay đổi code và Git commit

**1. Quản lý các thay đổi:**

- Khi thay đổi code, cập nhật file test và doc liên quan nếu những thay đổi đó ảnh hưởng đến những file này.

- Không commit file tạm, log phát sinh khi chạy chương trình, môi trường ảo hoặc file cấu hình dành riêng cho máy cá nhân.

- Khi thêm, xóa hoặc nâng cấp thư viện được sử dụng trong mã nguồn của dự án, phải cập nhật cấu hình dependencies và lockfile tương ứng (nếu có). Không đưa các thư viện chỉ phục vụ thử nghiệm cá nhân vào dependencies chung.

**2. Kiểm tra trước khi commit:**

- Sử dụng `git status` để kiểm tra các file đã được chọn đưa vào commit, tránh chọn nhầm hoặc bỏ sót file.

- Sau đó, sử dụng `git diff --staged` để rà soát nội dung thay đổi trước khi commit.

**3. Quy tắc viết commit:** mỗi commit nên tập trung vào một mục đích cụ thể, không gộp các thay đổi không liên quan. Thông điệp commit phải mô tả ngắn gọn nội dung thay đổi theo cấu trúc:

```text
<type>(<scope>): <mô tả ngắn>
```

Danh sách `type` sử dụng trong dự án:

| Type | Mục đích |
| --- | --- |
| `feat` | Thêm chức năng mới hoặc mở rộng chức năng hiện có |
| `fix` | Sửa lỗi khiến chương trình hoạt động không đúng như mong đợi |
| `docs` | Thêm, sửa hoặc cập nhật tài liệu mà không thay đổi mã nguồn chức năng |
| `test` | Thêm hoặc cập nhật các bài test  mà không thay đổi chức năng của chương trình |
| `refactor` | Cải thiện cấu trúc mã nguồn mà không thay đổi hành vi của chương trình |
| `perf` | Tối ưu hiệu năng của chương trình, có kết quả đo lường hoặc kiểm chứng |
| `ci` | Thêm hoặc thay đổi cấu hình tự động kiểm tra mã nguồn, chạy kiểm thử hoặc triển khai phần mềm thông qua CI/CD |
| `build` | Thêm, xóa hoặc cập nhật thư viện phụ thuộc; thay đổi cấu hình hoặc công cụ dùng để đóng gói và xây dựng phần mềm |
| `chore` | Thực hiện các công việc bảo trì kỹ thuật không thuộc những loại thay đổi trên |

Chọn `scope` theo phần chịu tác động chính. Khi kiến trúc thay đổi, cập nhật bảng này để thống nhất cách đặt tên:

| Scope | Phạm vi |
| --- | --- |
| `repo` | Cấu trúc kho mã và quy ước dùng chung. |
| `ci` | Quy trình kiểm tra, tích hợp và triển khai tự động. |
| `deps` | Thư viện phụ thuộc và tệp khóa phiên bản. |
| `docs` | Tài liệu chung, hướng dẫn và thiết kế. |
| `tests` | Hạ tầng kiểm thử, dữ liệu mẫu và công cụ chạy test. |
| `infra` | Hạ tầng, môi trường chạy và cấu hình triển khai. |
| `contract` | Cấu trúc sự kiện, nhãn và giao diện dữ liệu giữa các thành phần. |
| `data` | Nguồn dữ liệu, tập dữ liệu, metadata và chất lượng dữ liệu. |
| `ingest` | Thu thập log và kết nối các nguồn sự kiện. |
| `privacy` | Ẩn danh, bảo vệ thông tin nhạy cảm và kiểm soát truy cập dữ liệu. |
| `pipeline` | Kiểm tra, chuẩn hóa, biến đổi và làm giàu dữ liệu. |
| `labels` | Quy tắc gán nhãn và tập nhãn đánh giá. |
| `features` | Đặc trưng hành vi tài khoản và quá trình tạo đặc trưng. |
| `detector` | Luật phát hiện, mô hình và tính điểm rủi ro. |
| `evaluation` | Thiết kế thử nghiệm, chỉ số và phân tích kết quả. |
| `generator` | Sinh kịch bản và dữ liệu mô phỏng phục vụ phát triển, kiểm thử. |
| `gateway` | Tích hợp gateway và áp dụng chính sách theo mức rủi ro. |
| `api` | Giao diện dịch vụ cung cấp điểm rủi ro và quyết định. |
| `dashboard` | Giao diện theo dõi, tra cứu và phân tích rủi ro. |
| `observability` | Log, metric, cảnh báo và theo dõi trạng thái hệ thống. |
| `soar` | Tự động hóa quy trình phản ứng với sự kiện bảo mật. |
| `runbook` | Hướng dẫn vận hành và xử lý sự cố. |

**4. Quản lý lịch sử Git:** Không tự ý viết lại lịch sử commit đã được đẩy lên GitHub của nhánh đang được nhiều thành viên sử dụng (ví dụ: sử dụng `git rebase` hoặc `git commit --amend` để thay đổi các commit đã chia sẻ). Nếu cần cập nhật lịch sử nhánh trên GitHub bằng `git push --force-with-lease`, phải thống nhất với các thành viên liên quan trước khi thực hiện.

## Kiểm tra code và pull request

Sau khi hoàn thành và commit các thay đổi trên nhánh công việc, thực hiện quy trình sau để kiểm tra và tích hợp code vào nhánh `dev`.

1. **Đồng bộ nhánh công việc:** Đồng bộ nhánh công việc với `origin/dev` trước khi mở hoặc hoàn tất PR. Có thể dùng `git merge origin/dev`; chỉ dùng `git rebase origin/dev` khi việc viết lại lịch sử nhánh không ảnh hưởng đến người khác. Giải quyết xung đột và chạy lại các kiểm tra bị ảnh hưởng.

2. Rà soát diff, chạy các lệnh trong `README.md` của thư mục bị ảnh hưởng và `pre-commit run --all-files` nếu đã cài pre-commit. CI chạy pre-commit, test của Team 1, Team 2 và quét secret; người đóng góp vẫn cần chạy kiểm thử phù hợp với thay đổi.

3. **Push code và tạo PR:**

   - Sau khi hoàn thành các kiểm tra cần thiết, đẩy nhánh công việc lên GitHub và tạo PR với nhánh đích là `dev`. Cấu trúc mẫu PR (`\.github\pull_request_template.md`) được Github tự động điền vào, bao gồm:

      - **Mục đích:** Vì sao cần thực hiện thay đổi.

      - **Nội dung thay đổi:** Những chức năng, file hoặc thành phần đã được chỉnh sửa.

      - **Kết quả kiểm tra:** Các bài test và kiểm tra chất lượng code đã thực hiện.

      - **Tác động và rủi ro:** Những thành phần có thể bị ảnh hưởng hoặc vấn đề cần lưu ý.

      - **GitHub Issue:** Liên kết đến Issue tương ứng nếu có.

   - Mỗi PR nên tập trung vào một nhiệm vụ hoặc nhóm thay đổi liên quan trực tiếp để thuận tiện cho việc review.

4. **Review và merge Pull Request**

   Sau khi PR được gửi để review:

   **Người tạo PR:**

   - Theo dõi kết quả kiểm tra tự động (CI) và xử lý các lỗi được phát hiện.
   - Tiếp nhận, trao đổi và xử lý góp ý từ người review.
   - Commit và push các chỉnh sửa bổ sung lên cùng nhánh để cập nhật PR.
   - Chạy lại các kiểm tra liên quan sau khi thay đổi code.

   **Người review:**

   - Kiểm tra tính đúng đắn của code, phạm vi thay đổi và khả năng đáp ứng yêu cầu.
   - Đánh giá kết quả kiểm thử, khả năng bảo trì và các rủi ro liên quan đến dữ liệu hoặc bảo mật.
   - Yêu cầu chỉnh sửa nếu phát hiện vấn đề và chỉ chấp thuận PR khi các yêu cầu review đã được đáp ứng.

   **Điều kiện trước khi merge:**

   - PR hướng đến đúng nhánh `dev` và không còn xung đột chưa giải quyết.
   - Các góp ý bắt buộc đã được xử lý.
   - Các kiểm tra CI bắt buộc đã đạt yêu cầu.
   - PR đã nhận đủ số lượt phê duyệt theo quy định của nhóm.
   - Nhánh công việc được cập nhật với `dev` nếu quy định bảo vệ nhánh yêu cầu hoặc nếu cần để giải quyết vấn đề tích hợp.

   Chỉ thực hiện merge khi PR đáp ứng đầy đủ các điều kiện trên. Không đưa code trực tiếp vào `dev` để bỏ qua quy trình kiểm tra và review.

## Quản lý nhánh sau khi merge, phát hành phiên bản và sửa lỗi khẩn cấp

### 1. Sau khi PR được merge vào `dev`

Sau khi PR được chấp thuận và merge vào `dev`, thành viên thực hiện:

- **Cập nhật nhánh `dev` trên máy cá nhân:** Lấy phiên bản mới nhất từ GitHub để tiếp tục phát triển trên cơ sở code đã được tích hợp.
- **Dọn dẹp nhánh công việc:** Xóa nhánh đã hoàn thành nếu không còn sử dụng và không còn thay đổi cần giữ lại. Có thể xóa nhánh trên máy cá nhân và trên GitHub.

### 2. Phát hành phiên bản mới

Khi nhóm quyết định phát hành một phiên bản ổn định, thực hiện quy trình sau:

1. **Kiểm tra phiên bản chuẩn bị phát hành:** Đảm bảo các chức năng được đưa vào phiên bản đã hoàn thành, vượt qua các kiểm tra bắt buộc và đáp ứng yêu cầu phát hành.
2. **Chuẩn bị thông tin phát hành:** Xác định số phiên bản, cập nhật tài liệu và ghi lại những thay đổi quan trọng của phiên bản.
3. **Tạo Pull Request:** Mở PR từ `dev` vào `master` để kiểm tra và phê duyệt phiên bản chuẩn bị phát hành.
4. **Merge và xác nhận:** Chỉ merge PR vào `master` khi các điều kiện review và CI bắt buộc đã đạt. Kiểm tra kết quả trên `master` trước khi phát hành.
5. **Đánh dấu phiên bản:** Tạo và đẩy Git tag (ví dụ: `v1.0.0`) tại commit phát hành trên `master` để có thể xác định và truy xuất lại mã nguồn của phiên bản.

### 3. Sửa lỗi khẩn cấp (Hotfix)

Khi phát hiện lỗi nghiêm trọng trong phiên bản đã phát hành và cần sửa ngay mà không chờ chu kỳ phát triển tiếp theo, thực hiện:

1. **Tạo nhánh sửa lỗi:** Tạo nhánh `fix/ten-loi` từ `master` hoặc commit của phiên bản cần sửa, tùy theo phiên bản đang được bảo trì.
2. **Sửa lỗi và kiểm tra:** Chỉ thực hiện những thay đổi cần thiết để xử lý lỗi. Bổ sung hoặc cập nhật kiểm thử liên quan và xác nhận lỗi đã được khắc phục.
3. **Tạo Pull Request vào `master`:** Gửi bản sửa để review và chạy các kiểm tra bắt buộc trước khi merge.
4. **Phát hành bản sửa:** Sau khi PR được merge và kiểm tra đạt yêu cầu, cập nhật phiên bản, tạo Git tag mới và thực hiện các bước phát hành cần thiết.
5. **Đồng bộ bản sửa trở lại `dev`:** Đưa cùng bản sửa vào `dev` thông qua PR, giải quyết xung đột nếu có và chạy lại các kiểm tra liên quan để đảm bảo lỗi không xuất hiện trở lại trong các phiên bản tiếp theo.

## Quy định về dữ liệu và bảo mật

1. **Bảo vệ dữ liệu và thông tin nhạy cảm:** Không đưa log gốc, dữ liệu cá nhân, mật khẩu, API key, access token hoặc dataset lớn lên GitHub thông qua commit, Issue hoặc Pull Request (PR). Tuân thủ quy định lưu trữ và quản lý dữ liệu của dự án.

2. Chỉ dùng dữ liệu kiểm thử nhỏ, không nhạy cảm khi cần minh họa. Ghi rõ nguồn và phiên bản dữ liệu trong tài liệu hoặc PR khi kết quả phụ thuộc vào chúng.

3. **Xử lý khi làm lộ thông tin bí mật:** Nếu vô tình commit mật khẩu, API key hoặc thông tin xác thực khác, phải thông báo ngay cho người phụ trách và vô hiệu hóa hoặc thay thế thông tin đã bị lộ. Việc xóa thông tin ở commit tiếp theo không làm thông tin đó biến mất khỏi lịch sử Git.

4. **Báo cáo lỗ hổng bảo mật:** Khi phát hiện lỗ hổng bảo mật, phải thông báo qua kênh riêng cho người phụ trách để được xử lý. Không công khai thông tin chi tiết về lỗ hổng trong GitHub Issues hoặc PR công khai.

## Báo cáo lỗi và đề xuất thay đổi

- **Báo cáo lỗi:** Khi phát hiện lỗi, cần mô tả các bước để người khác có thể tái hiện lỗi, mô tả kết quả của chương trình đáng lẽ phải thực hiện đúng, kết quả thực tế do lỗi gây ra và thông tin môi trường liên quan (nếu cần).

- **Đề xuất thay đổi:** Khi đề xuất thêm chức năng hoặc cải tiến dự án, cần nêu rõ nội dung muốn thay đổi, lý do thay đổi, phương án đề xuất và các thành phần có thể bị ảnh hưởng.
