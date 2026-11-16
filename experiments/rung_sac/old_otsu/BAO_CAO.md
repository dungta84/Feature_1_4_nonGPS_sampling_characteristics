# Báo cáo kết quả Feature 4 trên Rừng Sác

Ngày lập: 2026-11-10. Số liệu lấy từ các lượt chạy ngày 2026-11-06 và đã được tính lại từ `center_errors.csv`. Chi tiết đầy đủ nằm trong [EXPERIMENT_SUMMARY.md](EXPERIMENT_SUMMARY.md).

## 1. Tóm tắt

- Thử định vị **48 ảnh UAV** (`DJI_0282`–`DJI_0329`) trên orthomosaic Rừng Sác, không dùng GPS khi dự đoán.
- Cấu hình tốt nhất là **`τ_s = 20 px`, `R = 80 px`** (~4 m / ~16 m). Có **11/48 ảnh (22,9%)** với tâm dự đoán cách GPS camera không quá 20 m. Sai số trung vị là **102 m**.
- Hệ thống trả về dự đoán cho cả 48 ảnh, nhưng phần lớn dự đoán hạng 1 sai vùng. Vấn đề chính nằm ở **khả năng phân biệt của descriptor**. Độ phủ của database không phải nguyên nhân chính.

## 2. Thiết lập

| Mục | Giá trị |
|---|---|
| Bản đồ tham chiếu | `Rung_Sac_demo.png`, 11183 × 36644 px, ~2 cm/px, đưa về lưới 0,20 m/px |
| Query | 48 ảnh DJI 4000 × 3000 px, cao ~70 m, camera gần thẳng xuống, vùng phủ ước tính ~105 × 79 m |
| Pipeline | Lab/Otsu tách tán → convex hull → đỉnh GVD → CC medoid (`τ_s`) → descriptor 128D bán kính `R` |
| Matching | Euclidean có trọng số (hình học 1, diện mạo 0,5), thử 4 góc xoay 0/90/180/270° |
| Phương pháp chọn | **Top-K với K = 1**: lấy cặp đỉnh có khoảng cách descriptor nhỏ nhất |
| Ground truth | GPS camera ghi trong EXIF của mỗi ảnh DJI lúc chụp (không dùng khi dự đoán) |
| Chấm điểm | Khoảng cách từ tâm khung dự đoán đến GPS ground truth. Ngưỡng chính là **20 m**, kèm hai ngưỡng 10 và 50 m |

**Ví dụ phân hoạch trên một ảnh query (`DJI_0303.JPG`, `τ_s = 20 px`, `R = 80 px`, góc 0°).** (1) Tách tán Lab/Otsu cho 310 convex hull. (2) Ô Voronoi của các hull (biên đỏ, lấy mẫu 1 px) và 546 đỉnh GVD thô; 233 đỉnh có đĩa `R` nằm trọn trong ảnh (chấm xanh lá). (3) CC medoid `τ_s = 20 px` giữ 40 đỉnh để tính descriptor 128D; khung chấm trắng là vùng tâm đĩa hợp lệ, chấm đỏ là `q*` hạng 1 (ID 183).

![Phân hoạch Voronoi trên DJI_0303](../../algo_1/testing/08_localization/runs/trials/rung_sac/query_partition/run/DJI_0303_tau_20px_partition.png)

Hình được vẽ bằng [query_partition_figure.py](../old_pipeline/query_partition_figure.py), chạy lại đúng bước tiền xử lý query của lượt định vị.

**Phân hoạch trên bản đồ tham chiếu (`τ_s = 20 px`, `R = 80 px`).** Bản đồ đã được phân hoạch và tìm đỉnh khi xây database. Hình dưới vẽ lại hình học đó từ cùng các bước, và số lượng khớp chính xác với database: 331 hull, 555 đỉnh GVD thô, 365 đỉnh đủ đĩa `R` không chạm NoData, 217 CC medoid. (1) Toàn bản đồ; các đỉnh xám nằm ngoài dải ảnh là đỉnh thô bị loại vì đĩa chạm NoData. (2) Phóng to 600 × 600 px quanh `r*` (ID 341) của DJI_0303, kèm ô Voronoi của hull (biên đỏ).

![Phân hoạch bản đồ tham chiếu](../../algo_1/testing/06_descriptor/runs/trials/rung_sac/reference_partition/run/reference_tau_20px_partition.png)

**Nhận xét:** cùng lưới 0,20 m/px, một ảnh query 105 × 79 m có 310 hull, trong khi cả bản đồ khoảng 230 × 760 m chỉ có 331 hull. Trên bản đồ, Lab/Otsu gộp nhiều tán thành vùng lớn, nên ô Voronoi và đỉnh GVD ở hai phía có mật độ rất khác nhau. Đây có thể là một nguyên nhân khiến descriptor query và tham chiếu khó khớp, nhưng chưa được kiểm chứng bằng thí nghiệm riêng. Hình được vẽ bằng [reference_partition_figure.py](../old_pipeline/reference_partition_figure.py).

## 3. Database tham chiếu

Cả bốn cấu hình có cùng 331 convex hull và 555 đỉnh GVD thô.

| `τ_s` / `R` (px) | Descriptor tham chiếu | Descriptor/query (trung vị) | Độ phủ bản đồ ≤ 16 m |
|---|---:|---:|---:|
| 80 / 80 | 9 | 1 | 11,4% |
| 40 / 80 | 124 | 1 | 72,2% |
| **20 / 80** | **217** | **29,5** | **76,0%** |
| 20 / 60 | 244 | 36,5 | — |

`τ_s = 80 px` gom 365 đỉnh còn 9 điểm, nên không đủ để matching. Với `τ_s = 40 px`, 44/48 query chỉ còn 1 descriptor.

## 4. Kết quả định vị

Phương pháp định vị dùng **Top-K với K = 1**: mỗi ảnh chỉ lấy **cặp đỉnh hạng 1**, tức cặp có khoảng cách descriptor nhỏ nhất qua 4 góc xoay. Không chọn đỉnh gần GPS nhất, vì cách đó cần biết GPS trước. Ground truth là **GPS camera**: mỗi ảnh DJI đã có sẵn tọa độ GPS (kinh độ, vĩ độ) ghi trong EXIF ngay lúc chụp, nên dùng làm vị trí đối chứng. GPS không tham gia dự đoán và chỉ được đọc khi chấm điểm. Báo cáo hai loại sai số so với GPS ground truth.

### Cách chọn hạng 1 và cách tính hai sai số

![Định nghĩa đỉnh hạng 1, khung dự đoán, e_đỉnh và e_tâm](../figures/error_definitions.svg)

1. **Chọn cặp hạng 1.** Xoay ảnh query theo từng góc θ ∈ {0°, 90°, 180°, 270°}, rồi tính descriptor 128D cho mỗi đỉnh query `q` trên đĩa bán kính `R`. So từng đỉnh query với mọi đỉnh tham chiếu `r` trong database bằng khoảng cách

   `d(q, r) = √( 1·‖W_geom(q) − W_geom(r)‖² + 0,5·‖W_app(q) − W_app(r)‖² )`.

   Cặp hạng 1 `(θ*, q*, r*)` là cặp có `d` nhỏ nhất trên toàn bộ góc, đỉnh query và đỉnh tham chiếu. Nếu hai cặp bằng nhau, chọn theo ID query rồi đến ID tham chiếu. Bước này không dùng GPS. GPS chỉ được đọc khi chấm điểm, sau khi đã xác minh hash của dự đoán.
2. **Sai số đỉnh** `e_đỉnh = ‖r* − GPS‖` là khoảng cách ngang (m) từ vị trí WGS 84 của đỉnh tham chiếu hạng 1 đến GPS camera. Đỉnh `q*` thường không nằm ở tâm ảnh query, nên sai số này còn gồm khoảng cách từ `q*` đến tâm ảnh (tối đa ~65 m với khung 105 × 79 m). Vì vậy `e_đỉnh` vẫn khác 0 kể cả khi match đúng.
3. **Sai số tâm khung** `e_tâm = ‖ĉ − GPS‖`. Đặt hình chữ nhật query đã xoay θ\*, ở tỉ lệ ước tính 0,20 m/px, lên bản đồ sao cho `q*` trùng `r*`. Đây chỉ là một phép tịnh tiến. Tâm khung dự đoán là `ĉ = r* + v`, trong đó `v` là vector từ `q*` đến tâm ảnh query. Camera gần thẳng xuống nên GPS camera xấp xỉ tâm ảnh. Do đó `e_tâm` bù được độ lệch của `q*` so với tâm ảnh và được dùng làm **tiêu chí chính**.

Hai sai số dùng chung một cặp hạng 1 nên luôn cùng đúng hoặc cùng sai vùng. Chúng chỉ khác nhau ở độ lệch của đỉnh khớp so với tâm ảnh.

**Ví dụ trên dữ liệu thật (`τ_s = 20 px`, `R = 80 px`).** Bên trái là ảnh query đã xoay θ\* với `q*`, đĩa `R` và vector `v` từ `q*` đến tâm ảnh. Bên phải là orthomosaic với `r*`, khung query đã đặt lên, tâm khung `ĉ` và GPS camera.

- `DJI_0303.JPG` khớp đúng vùng. `q*` cách tâm ảnh khoảng 20 m, nên **`e_đỉnh` = 21,66 m** nhưng **`e_tâm` = 3,94 m**. Ảnh này đạt ngưỡng 20 m theo sai số tâm, nhưng không đạt nếu chấm bằng sai số đỉnh.

  ![DJI_0303: e_đỉnh 21,66 m, e_tâm 3,94 m](../../algo_1/testing/08_localization/runs/trials/rung_sac/error_illustration/run/DJI_0303_tau_20px_error_definitions.png)

- `DJI_0288.JPG` khớp sai vùng. Khung bị đặt cách GPS gần 500 m, và cả hai sai số đều lớn: **`e_đỉnh` = 499,06 m**, **`e_tâm` = 485,68 m**.

  ![DJI_0288: e_đỉnh 499,06 m, e_tâm 485,68 m](../../algo_1/testing/08_localization/runs/trials/rung_sac/error_illustration/run_2/DJI_0288_tau_20px_error_definitions.png)

Hình được vẽ bằng [error_illustration.py](../old_pipeline/error_illustration.py) từ các cặp hạng 1 đã lưu. Script tính lại hai sai số từ tọa độ và kiểm tra rằng chúng khớp với `per_query.csv` và `center_errors.csv`. Script cũng kiểm tra `ĉ = r* + (c − q*)` khớp với `footprints.jsonl`.

### 4.1. Sai số từ đỉnh tham chiếu hạng 1 đến GPS camera

GPS đối chứng là tọa độ GPS camera được ghi vào EXIF ngay lúc chụp từng ảnh. Sai số là khoảng cách ngang (m) từ đỉnh tham chiếu hạng 1 (Top-K, K = 1) đến tọa độ này.

| `τ_s` / `R` (px) | ≤ 10 m | **≤ 20 m** | ≤ 50 m | Trung bình | Trung vị | P90 |
|---|---:|---:|---:|---:|---:|---:|
| **20 / 80** | 1/48 (2,1%) | **6/48 (12,5%)** | 16/48 (33,3%) | 155,3 m | 95,2 m | 399,5 m |
| 40 / 80 | 0/48 (0%) | 2/48 (4,2%) | 7/48 (14,6%) | 270,5 m | 234,8 m | 561,5 m |
| 20 / 60 | 0/48 (0%) | 2/48 (4,2%) | 7/48 (14,6%) | 242,6 m | 200,8 m | 511,3 m |

Đỉnh khớp có thể nằm bất kỳ đâu trong ảnh query, không nhất thiết ở tâm ảnh. Vì vậy sai số này vẫn khác 0 ngay cả khi match đúng.

### 4.2. Sai số từ tâm khung dự đoán đến GPS camera (tiêu chí chính)

Khung query được dựng bằng cách đặt đỉnh query hạng 1 (Top-K, K = 1) trùng với đỉnh tham chiếu, giữ góc xoay và tỉ lệ đã dùng khi matching. GPS đối chứng vẫn là tọa độ GPS camera ghi trong EXIF lúc chụp. Camera chụp gần thẳng xuống, nên tọa độ này xấp xỉ tâm ảnh, và tâm khung dự đoán được so trực tiếp với nó.

| `τ_s` / `R` (px) | ≤ 10 m | **≤ 20 m** | ≤ 50 m | Trung bình | Trung vị | P90 |
|---|---:|---:|---:|---:|---:|---:|
| **20 / 80** | 4/48 (8,3%) | **11/48 (22,9%)** | 14/48 (29,2%) | 154,1 m | 102,2 m | 415,3 m |
| 40 / 80 | 1/48 (2,1%) | 2/48 (4,2%) | 7/48 (14,6%) | 271,5 m | 245,8 m | 562,8 m |
| 20 / 60 | 0/48 (0%) | 6/48 (12,5%) | 9/48 (18,8%) | 242,5 m | 214,6 m | 515,0 m |

- Ảnh tốt nhất là `DJI_0303` với sai số 3,94 m. Ảnh tệ nhất là `DJI_0288` với sai số 485,68 m. Cả hai đều ở cấu hình 20/80.
- Khi giảm `R` từ 80 xuống 60 px, sai số tăng ở 33/48 ảnh. Vì vậy chọn **R = 80 px**.
### 4.3. Tốc độ tính toán

Số liệu lấy từ cột thời gian trong `per_query.csv` và từ `summary.json` của mỗi lượt build database. Máy chạy là Windows, Python 3.12, CPU, không dùng GPU.

**Xây database (offline, chạy một lần cho mỗi cấu hình)**

| `τ_s` / `R` (px) | Tổng thời gian build |
|---|---:|
| 20 / 80 | 167,8 s |
| 40 / 80 | 167,9 s |
| 80 / 80 | 159,6 s |
| 20 / 60 | 162,0 s |

Phần lớn thời gian nằm ở ba lượt lấy mẫu GVD trên ba lưới: khoảng 7,5 s, 26 s và 105–111 s.

**Định vị một ảnh query (online)**

| Bước | `τ_s` / `R` (px) | Trung vị / ảnh | P90 / ảnh |
|---|---|---:|---:|
| Tiền xử lý query: tách tán, tìm đỉnh GVD, tính descriptor cho 4 góc | 20 / 80 | 10,26 s | 10,65 s |
| Matching và xếp hạng Top-K, K = 1, qua 4 góc | 20 / 80 | **36,6 ms** | 55,0 ms |
| Matching | 40 / 80 | 0,8 ms | 1,1 ms |
| Matching | 20 / 60 | 50,9 ms | 71,7 ms |

- Khoảng **10,3 s/ảnh** là thời gian xử lý tuần tự của một worker. Chạy 4 worker song song thì cả 48 ảnh xong trong **127,2 s**, tương đương khoảng 2,7 s/ảnh trên toàn lượt.
- Gần như toàn bộ thời gian nằm ở tiền xử lý query. Matching chỉ chiếm dưới 0,5%, nên tăng số đỉnh hoặc kích thước database không phải nút thắt hiện tại.
- Matching ở `τ_s = 40 px` nhanh hơn vì mỗi query chỉ còn 1–2 descriptor, nhưng độ chính xác thấp hơn nhiều (mục 4.2).

## 5. Chẩn đoán

| `τ_s` / `R` (px) | Database có điểm ≤ 20 m quanh GPS | Top-5 có cặp ≤ 20 m | Top-1 ≤ 20 m |
|---|---:|---:|---:|
| 20 / 80 | 48/48 | 16/48 | 6/48 |
| 40 / 80 | 47/48 | 12/48 | 2/48 |
| 20 / 60 | 48/48 | 11/48 | 2/48 |

- **Database đã phủ đủ.** Ảnh nào cũng có điểm tham chiếu gần GPS, nhưng điểm đó hiếm khi được xếp hạng 1.
- **Descriptor khó phân biệt các vùng.** Ở cấu hình 20/80, khoảng cách hạng 1 và hạng 2 chênh không quá 5% trên 43/48 ảnh. Ví dụ `DJI_0293` có hạng 1 cách GPS 409 m, trong khi một cặp trong top 5 chỉ cách 9,8 m. Tán rừng ngập mặn đồng dạng nên nhiều vùng có descriptor gần nhau.

## 6. Giới hạn

- GPS camera chỉ là mốc gần đúng cho tâm ảnh. Tỉ lệ query được ước tính từ cao độ và FOV. Chưa có bốn góc vùng phủ thực hoặc điểm khảo sát độc lập.
- 48 ảnh thuộc cùng một tuyến bay và có vùng phủ chồng lấn. Chưa xác minh orthomosaic có được dựng từ chính các ảnh này hay không, nên kết quả chưa chứng minh khả năng tổng quát hóa sang chuyến bay độc lập.
- Khi đổi `τ_s`, tập ứng viên thay đổi đồng thời ở cả query và database. Chưa tách riêng tác động của từng phía.

## 7. Đề xuất bước tiếp theo

1. Dùng thêm **kiểm tra nhất quán hình học trên top-k**, chẳng hạn RANSAC hoặc bỏ phiếu theo nhiều cặp, thay vì chỉ lấy hạng 1. Top-5 đã chứa cặp đúng ở 16/48 ảnh.
2. Thử các trọng số hình học/diện mạo khác và các `τ_s` trung gian (10–30 px) với `R = 80 px`.
3. Đánh giá trên một chuyến bay độc lập với orthomosaic, có điểm kiểm tra thực địa.

## Tệp tham chiếu

- Tổng hợp chi tiết và sai số từng ảnh: [EXPERIMENT_SUMMARY.md](EXPERIMENT_SUMMARY.md)
- So sánh `τ_s`: [COMPARE_TAU_R80.md](COMPARE_TAU_R80.md). So sánh `R`: [tau_s_20px_R_60px/REPORT.md](tau_s_20px_R_60px/REPORT.md)
- Matching: [LOCALIZATION_R80.md](LOCALIZATION_R80.md). Khung và sai số tâm: [FOOTPRINT_R80.md](FOOTPRINT_R80.md)
- Hình minh họa: [DJI_0303 (3,94 m)](../../algo_1/testing/08_localization/runs/trials/rung_sac/run/footprints/run_2/figures/DJI_0303_tau_20px.png), [DJI_0288 (485,68 m)](../../algo_1/testing/08_localization/runs/trials/rung_sac/run/footprints/run_2/figures/DJI_0288_tau_20px.png), [so sánh R](../../algo_1/testing/08_localization/runs/trials/rung_sac/tau_s_20px_R_60px/run/footprints/run/radius_comparison.png)
