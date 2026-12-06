# Pattern: source-time activity distribution shift

- **Trạng thái bằng chứng:** `observed_atypical` ở mức phân phối dataset; không phải nhãn an ninh hay kết luận cho một account.
- **Nguồn:** CERT r4.2, run B `cert_r4.2-B-20261205T174328Z-b65462e243cc`, development-only; item B5.1.
- **Định nghĩa chạy lại:** chia các account development theo hai cửa sổ source-time như đã khai báo trong run B; so sánh phân phối `event_count` và `span_days` bằng PSI với binning của cửa sổ đầu. Kết quả run: PSI `event_count=0.7068` và `span_days=5.627` (đều large shift). Theo ngưỡng đã dùng trong EDA: `<0.10` stable, `0.10–0.25` moderate shift, `>0.25` large shift. So sánh này chỉ mô tả population shift của snapshot.
- **Tần suất:** là một phép so sánh hai cửa sổ; không đủ cửa sổ độc lập để ước lượng tần suất tái diễn theo thời gian.
- **Ổn định / đối chứng nội bộ:** các phân phối `failure_fraction` (PSI 0.0000053), `source_devices` (0.00382) và `active_days` (0.02429) ổn định theo run B; điều đó cho thấy shift không đồng đều trên mọi đại lượng. B5.1 không xác nhận nguyên nhân.
- **Diễn giải vô hại:** lịch công việc, cơ cấu dự án, thay đổi quy trình/thiết bị, phân đoạn snapshot hoặc cách sinh dữ liệu synthetic có thể làm thay đổi số event và span.
- **Giới hạn:** source time mô phỏng, thiếu timezone và `available_at`; hai cửa sổ không xác nhận thứ tự vận hành hoặc độ trễ. Không có vai trò/ticket trong snapshot chuẩn hóa, và không có nhãn development được link. Không suy luận ý định, exfiltration hoặc độ chính xác detector.
- **Trạng thái hành vi:** toàn bộ cặp cửa sổ dataset hiện tại là `observed_atypical` theo PSI; `observed_typical` chỉ áp dụng cho cặp cửa sổ đủ lịch sử có PSI `<0.10`; PSI `0.10–0.25` ghi là moderate, chưa phân loại typical/atypical; thiếu dữ liệu cửa sổ thì `insufficient_history`. Các trạng thái này không được gán cho từng account bởi vì B5.1 đo so sánh phân phối nhóm.
