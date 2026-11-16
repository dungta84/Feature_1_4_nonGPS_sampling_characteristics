# Rừng Sác: script của pipeline định vị đầu tiên

Chuyển vào đây ngày 2026-11-16. Pipeline này ước lượng vùng phủ ảnh query từ độ cao và góc nhìn trong EXIF (105 × 79 m, lớn hơn thật khoảng 29%), chỉ thử bốn góc 0/90/180/270° (góc thật là 190,95°) và chạy trên database Otsu cũ. Kết quả của nó nằm trong [../old_otsu/](../old_otsu/README.md).

| Script | Việc |
|---|---|
| `localize_queries.py`, `localization_R80.json` | Matching query với database ở bốn góc và đóng băng dự đoán |
| `evaluate_localization.py`, `localization_figures.py` | Chấm dự đoán theo mét so với GPS camera và vẽ hình |
| `plot_query_footprints.py`, `error_illustration.py` | Đặt khung query lên bản đồ, minh hoạ hai loại sai số |
| `lambda_sweep.py`, `lambda_query_figures.py` | Quét tỉ lệ λa / λg trên pipeline này |
| `query_partition_figure.py`, `reference_partition_figure.py` | Vẽ hull, ô Voronoi và đỉnh (bản đồ dùng Otsu cả ảnh) |

Chạy bằng `-m experiments.rung_sac.old_pipeline.<module>`. Các hàm dùng chung (CSV, đọc database, kiểm tra đóng băng, GPS camera) đã chuyển sang `experiments/rung_sac/common.py`. Phần ước lượng vùng phủ theo EXIF (`estimate_footprint`, `prepare_query`) vẫn nằm trong `audit_query_support.py` vì `crop_retrieval.py` dùng nó cho hàng `legacy`.
