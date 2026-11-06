# Rừng Sác — kết quả matching 48 ảnh với R = 80 px

Chạy ngày 2026-11-06 trên 48 ảnh DJI và hai database đồng ngưỡng (217 điểm với `τ_s = 20 px` và 124 điểm với `τ_s = 40 px`). Thử bốn hướng 0°, 90°, 180° và 270° CCW. Mỗi query chỉ tách tán và tìm đỉnh một lần. Thời gian suy luận chung cho hai cấu hình là 127,2 giây với bốn worker.

| τ_s | Match duy nhất | Success@10 m | Success@20 m | Success@50 m | Median proxy | P90 proxy |
|---:|---:|---:|---:|---:|---:|---:|
| 20 px | 48/48 | 1/48 | 6/48 | 16/48 | 95,23 m | 399,48 m |
| 40 px | 48/48 | 0/48 | 2/48 | 7/48 | 234,83 m | 561,54 m |

Sai số proxy đo khoảng cách ngang từ **đỉnh tham chiếu được chọn đến GPS camera**. Tỉ lệ query ước tính từ cao độ tương đối và góc nhìn. Hai cấu hình đều tạo vị trí cho mọi ảnh, nhưng nhiều vị trí nằm xa GPS camera. Lượt này chưa xác định tâm ảnh đã hiệu chỉnh hoặc đối chiếu với tọa độ khảo sát độc lập.

Median/P90 thời gian xếp hạng bốn hướng là 36,62/54,95 ms/query với 20 px và 0,83/1,06 ms/query với 40 px. Đây là thời gian xếp hạng, tách riêng phần xử lý query dùng chung.

## Đầu ra và kiểm chứng

Thư mục local là `experiments/algo_1/testing/08_localization/runs/trials/rung_sac/run/`.

- `inference/predictions.csv`, `inference/predictions.jsonl` và `prediction_manifest.json` chứa 96 dự đoán đã xác minh hash trước khi đọc GPS. Thư mục từng query lưu ứng viên, top 5 cặp và chẩn đoán.
- `evaluation/run/per_query.csv`, `failure_cases.csv`, `metrics.json` và `report.md` chứa sai số từng ảnh và chỉ số theo mẫu HCMUT.
- `evaluation/run/figures/` chứa biểu đồ Success@10/20/50 m, CDF, runtime và vị trí trên orthomosaic/DEM. Thư mục `evaluation/run/per_query/` có 96 hình query–reference, một hình cho mỗi ảnh và ngưỡng.

Số điểm ở hướng 0° khớp audit trước trên cả 48 ảnh. ID của các cặp top 5 khớp hai database. Tất cả dự đoán hợp lệ nằm trong khung của cả hai raster, và phép đổi qua WGS 84 đã được kiểm tra. Có 82 test đạt trên checkout sạch, gồm test Rừng Sác và các kernel Algorithm 1 liên quan.
