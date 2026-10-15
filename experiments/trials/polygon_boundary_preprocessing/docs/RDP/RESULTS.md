# Kết quả RDP

Ngày chạy: 2026-10-09 22:32:34 +07:00  
Run: `results/RDP/run_2026_10_09_02/`

## Cấu hình và kiểm chứng

- Dữ liệu: `examples/output_steps/C_k_crowns.geojson`, 106 vùng và 8.205 đỉnh không kể điểm đóng vòng.
- GSD giả định: 0,10 m/pixel; epsilon pixel được đổi sang mét trước native call.
- Epsilon chạy độc lập trên polygon gốc: 0; 0,5; 1; 2; 3; 5 pixel.
- Native: `cv::approxPolyDP(..., closed=true)`, OpenCV 4.12.0, C++17/Release, MSVC. Tọa độ được tâm hóa trước khi đổi float32; các đỉnh được giữ ánh xạ về tọa độ float64 gốc.
- 106/106 đầu vào hợp lệ; mỗi epsilon cho 106/106 output hợp lệ, không có output lỗi.
- Baseline family có 0 overlap, 0 contact. Cùng nguồn và hash với run ConvexHull.
- Có 648 PNG: 6 × (overview + shape metrics + 106 hình riêng vùng).

## Tổng hợp

| Epsilon (pixel) | Đỉnh sau raw | Giảm đỉnh | Thay đổi diện tích tổng | Diện tích thêm / mất (m²) | IoU median | Hausdorff median (m) | Raw overlap | Khôi phục |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 8.205 | 0,00% | ~0,00% | 0,000 / 0,000 | 1,0000 | ~0 | 0 | 0 |
| 0,5 | 4.878 | 40,55% | -0,08% | 8,427 / 12,542 | 0,9916 | 0,0496 | 0 | 0 |
| 1 | 2.728 | 66,75% | -0,10% | 24,777 / 29,657 | 0,9786 | 0,0949 | 0 | 0 |
| 2 | 1.756 | 78,60% | -0,27% | 45,205 / 58,857 | 0,9616 | 0,1822 | 3 | 6 |
| 3 | 1.332 | 83,77% | -1,05% | 57,588 / 110,110 | 0,9377 | 0,2656 | 6 | 11 |
| 5 | 936 | 88,59% | -1,55% | 100,968 / 178,421 | 0,9019 | 0,4389 | 16 | 29 |

Diện tích thêm/mất là tổng phần khác biệt của từng vùng với polygon gốc. Hausdorff là GEOS discrete boundary Hausdorff với densification từng đoạn 0,25; không phải khoảng cách liên tục chính xác.

## Diễn giải

- Epsilon 0 không làm đổi hình học trong dữ liệu này; đây là quan sát của run, không phải bảo đảm chung vì OpenCV có thể loại đỉnh thẳng hàng.
- 0,5 pixel cho cân bằng giữ hình dạng tốt và giảm 40,55% số đỉnh: IoU trung vị 0,9916, Hausdorff trung vị khoảng 5 cm, chưa có overlap/contact.
- 1 pixel giảm 66,75% số đỉnh, vẫn không tạo overlap/contact trong raw family; IoU trung vị 0,9786.
- Từ 2 pixel xuất hiện giao nhau. 5 pixel giảm nhiều đỉnh nhất nhưng raw có 16 cặp overlap và 29 vùng khôi phục trong guarded output.
- Guarded output ở mọi epsilon có trạng thái `ok`; vùng được khôi phục không đại diện cho đầu ra raw của epsilon đó.

## Thời gian

Median native algorithm trên một vùng giảm từ khoảng 1,546 µs ở epsilon 0 xuống 0,651 µs ở epsilon 5 trong backend hiện tại. Median preprocessing từng vùng dao động khoảng 447–948 µs; đây không phải timing toàn pipeline. Mỗi vùng dùng 5 warmup và 31 mẫu native; xem `metrics/native_timing_samples.json` để biết mẫu chi tiết.

## Artifact và hình

- Geometry raw/guarded/diagnostics theo từng epsilon cùng `geometry/source.geojson`.
- CSV/JSON vùng: `metrics/regions.csv`, `metrics/regions.json`; tổng hợp: `metrics/summary.json`; manifest/hash: `metrics/manifest.json`.
- Overview và shape metrics theo từng epsilon nằm tại `figures/epsilon_*/`.
- Mỗi vùng có một hình riêng trong thư mục epsilon tương ứng; hình thể hiện polygon gốc, RDP, overlay và diện tích thêm/mất.

## Kiểm thử

- RDP tests: 73 passed.
- ConvexHull tests: 63 passed.
- Regression repository: 306 passed, 8 cảnh báo deprecation từ scikit-image/NumPy.
- CSV có 636 dòng dữ liệu (106 vùng × 6 epsilon); đọc lại cả 6 raw GeoJSON xác nhận hình học hợp lệ. Tất cả PNG trong experiment/comparison đều được Pillow mở kiểm tra thành công.

## Kết luận giới hạn

RDP epsilon 0,5–1 pixel giảm đáng kể số đỉnh với biến dạng thấp hơn và chưa phát sinh xung đột vùng trong run này; epsilon lớn hơn tăng rủi ro overlap và phải đánh đổi độ trung thành hình dạng. Đây là đánh giá hình học trên một bộ dữ liệu, không phải khuyến nghị triển khai Voronoi hoặc bằng chứng về candidate/stability.
