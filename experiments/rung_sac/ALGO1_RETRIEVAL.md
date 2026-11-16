# Algorithm 1 trên Rừng Sác: ảnh query so với database ảnh R (2026-11-15)

Theo bước 8–9 của Algorithm 1: mọi đỉnh (CC medoid) của ảnh query được so với mọi đỉnh của database ảnh R bằng D_W (λg = 1, λa = 0,5, τ_s = 20 px, R = 80 px); top-1 là đỉnh database của cặp có D_W nhỏ nhất. Top-K là phần mở rộng: xếp các đỉnh database theo D_W nhỏ nhất của chúng với một đỉnh query. Không tính lại đỉnh trong ảnh crop; khung cỡ ảnh query chỉ dùng để chấm IoU. Xếp hạng được khoá bằng SHA-256 trước khi đọc vùng thật.

Ảnh query vẫn được xoay 190,95° và co 0,775 theo hiệu chỉnh của `register_queries` trước khi tính descriptor; bản thảo không có bước biến đổi ảnh query này.

| Database of image R | Vertices | R(1) | R(5) | R(10) | Error at x*, median (m) | x* within 5 m | Implied query frame, IoU >= 0.5 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Whole-image Otsu (old, threshold 6.94) | 217 | 66.7 | 83.3 | 85.4 | 1.1 | 43/48 | 44/48 |
| Otsu on valid pixels (threshold 12.99) | 275 | 66.7 | 93.8 | 95.8 | 0.6 | 47/48 | 47/48 |

- R(K): một đỉnh trong top-K đúng khi khung cỡ ảnh query **đặt tâm tại đỉnh đó** có IoU ≥ 0,5 với vùng thật. Đoán bừa: R(1) ≈ 3 %.
- Error at x*: khoảng cách từ đỉnh database top-1 đến vị trí thật trên ảnh R của đỉnh query đã khớp (chiếu qua phép đăng ký NCC).
- Implied query frame: tâm ảnh query = đỉnh database top-1 trừ độ lệch của đỉnh query khớp so với tâm ảnh (chỉ dùng hiệu chỉnh). Khung này có IoU trung bình 0,93 (database mới).

Nhận xét: cặp đỉnh top-1 gần như luôn đúng chỗ (47/48 trong 5 m), nhưng đỉnh khớp thường nằm xa tâm ảnh query nên khung đặt tâm tại đỉnh có IoU < 0,5; R(1) = 66,7 % vì thế đánh giá thấp kết quả định vị. Khi đặt khung theo tâm suy ra từ cặp khớp, 47/48 ảnh đúng.

Giới hạn: database dựng từ chính orthomosaic mà 48 ảnh query nhiều khả năng đã tạo ra; hiệu chỉnh và vùng thật dùng so khớp NCC có GPS khoanh vùng; chưa có chuyến bay độc lập.

Lượt chạy: `runs/localization/algo1_retrieval/run_3` (database mới) và `runs/old_otsu/localization/algo1_retrieval/run_4` (database cũ). `run` và `runs/old_otsu/localization/algo1_retrieval/run_2` là cùng phép chạy trước khi thêm chỉ số khung suy ra.
