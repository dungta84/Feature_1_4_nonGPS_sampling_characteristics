# Kết quả ConvexHull

Ngày chạy: 2026-10-09 22:02:55 +07:00  
Run: `results/ConvexHull/run_2026_10_09_01/`

## Cấu hình và kiểm chứng

- Dữ liệu: `examples/output_steps/C_k_crowns.geojson`, 106 vùng và 8.205 đỉnh không kể điểm đóng vòng.
- GSD giả định: 0,10 m/pixel; ConvexHull không dùng epsilon.
- Native: `CGAL::ch_melkman()` với EPECK, C++17/Release, CGAL 6.2.1-I-900, MSVC.
- Tất cả 106 đầu vào và 106 đầu ra hợp lệ; không có output lỗi.
- GeoJSON nguồn và ảnh được giữ nguyên; SHA-256 được lưu trong `metrics/manifest.json`.
- Run có 108 PNG: overview, shape metrics và 106 hình riêng vùng.

## Kết quả hình dạng

| Chỉ số | Giá trị |
|---|---:|
| Vùng đầu vào / đầu ra hợp lệ | 106 / 106 |
| Đỉnh trước / sau raw | 8.205 / 1.727 |
| Giảm số đỉnh | 78,95% |
| Tổng diện tích trước (m²) | 4.988,270 |
| Tổng diện tích sau raw (m²) | 5.662,575 |
| Thay đổi diện tích tổng | +13,52% |
| Diện tích thêm tổng (m²) | 674,305 |
| Diện tích mất tổng (m²) | 0 |
| IoU trung vị | 0,8945 |
| Hausdorff biên xấp xỉ trung vị (m) | 0,8192 |
| Median native algorithm (µs/vùng) | 4,013 |
| Median preprocessing (µs/vùng) | 492,4 |

ConvexHull chỉ thêm diện tích vì đầu ra là bao lồi bao phủ polygon gốc. Mức biến dạng lớn nhất theo từng vùng là 68,63% thay đổi diện tích và IoU nhỏ nhất 0,5930.

## Quan hệ giữa các vùng và guarded output

- Raw ConvexHull: 64 cặp overlap có diện tích và 1 cặp tiếp xúc biên.
- Tổng diện tích giao theo cặp: 198,199 m².
- Guarded output: khôi phục 74 vùng, chạy 1 lượt kiểm tra; còn 0 overlap và 0 contact.
- Guarded geometry là biến thể an toàn riêng, không được xem là output thuần của ConvexHull.
- Baseline polygon gốc đã pairwise-disjoint, nên trạng thái guarded `ok` có ý nghĩa trong run này.

## Artifact và hình

- Geometry: `geometry/source.geojson`, `geometry/convex_hull_raw.geojson`, `geometry/convex_hull_guarded.geojson`, `geometry/convex_hull_diagnostics.json`.
- Metrics: `metrics/regions.csv`, `metrics/regions.json`, `metrics/summary.json`, `metrics/convex_hull_family.json`, `metrics/convex_hull_pairs.csv`, `metrics/native_timing_samples.json`, `metrics/manifest.json`.
- Hình tổng quan: `figures/convex_hull/overview.png`.
- Hình chỉ số: `figures/convex_hull/shape_metrics.png`.
- Hình từng vùng: `figures/convex_hull/region_001.png` đến `region_106.png`.

## Kiểm thử

- ConvexHull tests: 63 passed.
- RDP tests: 73 passed.
- Regression repository: 306 passed, 8 cảnh báo deprecation từ scikit-image/NumPy.
- Chạy ghép hai thư mục test trong cùng một lệnh pytest gây lỗi collection do hai file test có cùng basename; chạy riêng từng package là trạng thái kiểm thử hợp lệ.

## Kết luận giới hạn

ConvexHull giảm mạnh số đỉnh nhưng lấp toàn bộ phần lõm, làm diện tích tăng và tạo nhiều overlap giữa các vùng. Vì vậy run này chỉ hỗ trợ nhận xét về biến dạng hình dạng và điều kiện hình học đầu vào; chưa chứng minh candidate hoặc độ ổn định Voronoi.
