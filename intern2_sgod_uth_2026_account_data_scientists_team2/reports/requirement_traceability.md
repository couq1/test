# Ma trận truy vết yêu cầu — giai đoạn 1

| Yêu cầu | Bằng chứng | Trạng thái |
|---|---|---|
| Dataset được đăng ký | `data/sources/cert_r4.2.yaml` | Đạt đặc tả |
| Datasheet có survey | `research/datasets/datasheets/cert_r4.2.md` | Đạt |
| Holdout theo người dùng | `research/holdout_rules.md` mục 3.2 | Đạt; chưa mở holdout |
| C1 Khung đánh giá | `research/protocols/cert_r4.2.md` v0.2.0 | Đã commit `26ee387`; commit sau EDA B, ngoại lệ thời điểm được ghi rõ |
| C2 Research protocol | `research/protocols/cert_r4.2.md` v0.3.0, SHA-256 `74d1244211832d033117b96ec1f58e1db68b5ad7852a2bb251c1a0eff90a26bb` | Amendment sau D; H1/H3 Conditional, H2 Not Evaluable, không có Ready; holdout vẫn niêm phong, chưa chạy metric hoặc CV |
| Mapping event core | `mappings/cert_r4.2/*.yaml` | Đạt đặc tả, chờ adapter thực tế |
| Registry nhãn | `contracts/label_registry.yaml` | Đạt |
| EDA A/B/C/D | `reports/eda/cert_r4.2/report.md`, `research/exploration_log.md`, `reports/signal_exploration.md` | A/B/C có run; D hoàn tất trên development. Signal chưa đo vì không có development label import; các giới hạn thời gian/peer/B6.6 đã ghi |
| Feature spec/dictionary | `research/feature_specs/cert_r4.2.yaml`, `research/feature_dictionaries/cert_r4.2.md` | Candidates và provenance/cutoff/warm-up được mô tả; chưa chọn theo nhãn |
| Evaluability | `research/evaluability_matrix.yaml` | H1–H3 có đủ sáu chiều; H1/H3 Conditional, H2 Not Evaluable; nhãn và cỡ mẫu theo scenario chưa đo |
| Audit leakage (B9) | `reports/eda/cert_r4.2/data_integrity_audit.md`, `reports/eda/cert_r4.2/results_b.json` | B9 development-only; dashboard D publish sau đó với manifest/hash và panel evaluability. Ngoại lệ B4 `split_rule.committed=false` cùng giới hạn C được ghi rõ |
| Snapshot development/holdout | `data/runs/cert-r4.2-http-k2-01/manifest.json` và manifest từng resource | Có snapshot nghiên cứu cho cả 5 resource; current pointer ghim HTTP |
| B8 curated và chất lượng | `reports/eda/cert_r4.2/curated_quality.md`, manifest B8 theo resource | Đạt đối soát cả 5 resource; thời gian unknown; ngoại lệ lịch sử B7 ghi trong audit |
| Pattern/scenario/story | `research/patterns/cert_r4.2-activity-shift.md`, `research/scenarios/catalog.yaml` SC-09, `reports/data_stories.md` | Pattern observed ở mức phân phối, SC-09 hypothesized có benign counterpart, story có event IDs và manifest lineage |
| Dashboard | `data/runs/cert-r4.2-D-20261206-a49fddcd43ca/dashboard.html`, cùng `manifest.json` | Panel A là chất lượng intake và ẩn mục A3.5 nguồn nhãn; behavior/features B/C development-only. Có Data Quality/Lineage, Behavior, Feature Profiling, Evaluability/Coverage |
| Sandbox | `sandbox/`, `reports/sandbox_smoke.md` | Chưa có |
| Mentor approval | Ngoài workspace | Chưa có |
