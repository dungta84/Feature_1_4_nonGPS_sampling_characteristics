# Tổng hợp các lượt thử Feature 4 trên Rừng Sác

Tổng hợp ngày **2026-11-06**. Phạm vi gồm bốn database tham chiếu, kiểm tra đỉnh trên 48 ảnh bay, ba cấu hình matching và ba cấu hình đo sai số tâm khung.

Trong các cấu hình đã chạy matching trên cùng 48 ảnh, `τ_s = 20 px, R = 80 px` có sai số tâm trung bình và trung vị thấp nhất. Có **11/48 ảnh (22,9%)** với tâm dự đoán cách GPS camera không quá **20 m**. Sai số trung bình là **154,10 m**, trung vị **102,24 m**. Giữ `τ_s = 20 px` và giảm `R` xuống 60 px làm tỷ lệ ở ngưỡng 20 m giảm còn **6/48 (12,5%)**.

## 1. Dữ liệu và quy trình

| Dữ liệu | Vai trò | Thông tin đã kiểm tra |
|---|---|---|
| `Rung_Sac_Demo/` | 48 query DJI gốc từ `DJI_0282.JPG` đến `DJI_0329.JPG` | Tất cả có kích thước `4000 × 3000 px`, tọa độ GPS camera, thời điểm chụp và metadata gimbal. Camera gần thẳng xuống. |
| `Rung_Sac_demo.png` | Orthomosaic RGB để xây database và tìm vị trí | `11183 × 36644 px`, WGS 84, khoảng 2,07 cm/pixel gốc. Gốc và bước pixel có trong metadata PNG. Cả 48 GPS chiếu lên vùng có ảnh theo alpha. |
| `Rung_Sac_demo_DEM.png` | Lớp hiển thị vị trí từ cùng tọa độ WGS 84 | `5592 × 18322 px`, khoảng 4,15 cm/pixel. Đây là PNG màu 8-bit và bộ nhận được chưa có bảng đổi màu sang độ cao theo mét. |

- **Tham chiếu.** Dùng toàn orthomosaic trên lưới `1159 × 3798 px` khoảng **0,20 m/pixel**, có 1.593.768 pixel hợp lệ. Tách tán bằng Lab/Otsu, tạo convex hull giữ ID vùng, tìm đỉnh GVD bậc ba bằng lấy mẫu số, lọc theo vùng tính descriptor rồi gom CC medoid. Lưu descriptor thô 128D cùng tọa độ pixel gốc và WGS 84.
- **Query.** Tỉ lệ ước tính từ góc nhìn ngang khoảng 73,74° và cao độ tương đối 69,9–70,0 m, với giả định camera gần thẳng xuống. Vùng phủ ước tính khoảng **105 × 79 m**, tương ứng `524 × 393` hoặc `525 × 394 px` trên lưới làm việc.
- **Tham số.** `R` là bán kính đĩa tính descriptor. 60 và 80 px tương đương khoảng 12 và 16 m. `τ_s` là ngưỡng nối các đỉnh để gom cụm, tính trên cùng lưới. Mỗi cụm giữ một đỉnh đại diện và có thể dài hơn ngưỡng nếu nhiều đỉnh nối chuỗi.
- **Matching.** So descriptor query với toàn bộ database cùng cặp tham số ở bốn góc xoay 0°, 90°, 180° và 270°. Dùng khoảng cách Euclidean có trọng số hình học 1 và diện mạo 0,5. Hạng 1 là cặp có khoảng cách descriptor nhỏ nhất. GPS vị trí được đọc để chấm sau khi xác minh hash dự đoán.
- **Chấm sai số.** Báo cáo riêng khoảng cách từ **đỉnh tham chiếu hạng 1 đến GPS camera** và khoảng cách từ **tâm khung query dự đoán đến GPS camera**. Khung được dựng bằng cách đặt hai đỉnh hạng 1 trùng nhau ở hướng và tỉ lệ đã dùng khi matching. Tiêu chí chính là **sai số tâm ≤ 20 m**, kèm hai ngưỡng 10 và 50 m.

## 2. Kết quả xây database và kiểm tra query

Cả bốn database xuất phát từ **331 convex hull** và **555 đỉnh GVD thô** trên cùng bản đồ.

| `τ_s` (px) | `R` (px) | Đỉnh đủ vùng tính descriptor | Descriptor tham chiếu khác 0 | Cụm lớn nhất | Matching 48 ảnh |
|---:|---:|---:|---:|---:|---|
| 80 | 80 | 365 | 9 | 178 | Chỉ xây database và đếm đỉnh query |
| 40 | 80 | 365 | 124 | 20 | Hoàn tất |
| 20 | 80 | 365 | 217 | 8 | Hoàn tất |
| 20 | 60 | 411 | 244 | 9 | Hoàn tất |

Với `R = 80 px`, tỷ lệ pixel bản đồ hợp lệ cách điểm tham chiếu gần nhất không quá 16 m lần lượt là **76,0%**, **72,2%** và **11,4%** cho `τ_s = 20, 40, 80 px`. Với `τ_s = 80 px`, CC medoid giảm 365 đỉnh xuống 9 điểm, tương đương **97,5%**. Năm cụm có đường kính vượt ngưỡng do nối chuỗi. [Báo cáo so sánh ngưỡng gom cụm](COMPARE_TAU_R80.md) · [Hình phân bố điểm tham chiếu](../experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/compare_tau_s_R_80px/run/representatives.png)

| Số đỉnh hoặc descriptor trên query | Min–max mỗi ảnh | Trung vị | Tổng qua 48 ảnh |
|---|---:|---:|---:|
| Đỉnh GVD thô | 493–592 | 541,5 | 26.043 |
| Đỉnh đủ đĩa `R = 80 px`, trước CC medoid | 199–268 | 244 | 11.514 |
| Đỉnh đủ đĩa `R = 60 px`, trước CC medoid | 273–340 | 317 | 15.040 |
| Descriptor khác 0, `τ_s = 20 px, R = 80 px` | 16–40 | 29,5 | 1.401 |
| Descriptor khác 0, `τ_s = 40 px, R = 80 px` | 1–2 | 1 | 52 |
| Descriptor khác 0, `τ_s = 80 px, R = 80 px` | 1 | 1 | 48 |
| Descriptor khác 0, `τ_s = 20 px, R = 60 px` | 22–50 | 36,5 | 1.737 |

Ở `τ_s = 40 px, R = 80 px`, **44/48 query** chỉ còn một descriptor. Tổng qua 48 ảnh là số lượt đếm theo ảnh vì các ảnh liên tiếp có vùng phủ chồng lấn. [CSV audit query ở R = 80 px](../experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/query_support_R_80px/run/query_support.csv)

## 3. Kết quả định vị

Mỗi cấu hình dưới đây trả về một cặp hạng 1 duy nhất cho cả 48 ảnh. Tổng cộng có **144 dự đoán và 144 khung** được dùng để tổng hợp. Sai số tính bằng mét.

### Sai số từ đỉnh tham chiếu hạng 1 đến GPS camera

| `τ_s / R` (px) | ≤ 10 m | ≤ 20 m | ≤ 50 m | Trung bình | Trung vị | P90 |
|---|---:|---:|---:|---:|---:|---:|
| 20 / 80 | 1/48 | 6/48 | 16/48 | 155,29 | 95,23 | 399,48 |
| 40 / 80 | 0/48 | 2/48 | 7/48 | 270,48 | 234,83 | 561,54 |
| 20 / 60 | 0/48 | 2/48 | 7/48 | 242,62 | 200,80 | 511,29 |

### Sai số từ tâm khung dự đoán đến GPS camera

| `τ_s / R` (px) | ≤ 10 m | **≤ 20 m** | ≤ 50 m | Trung bình | Trung vị | P90 |
|---|---:|---:|---:|---:|---:|---:|
| **20 / 80** | **4/48 (8,3%)** | **11/48 (22,9%)** | **14/48 (29,2%)** | **154,10** | **102,24** | **415,29** |
| 40 / 80 | 1/48 (2,1%) | 2/48 (4,2%) | 7/48 (14,6%) | 271,54 | 245,79 | 562,80 |
| 20 / 60 | 0/48 (0%) | 6/48 (12,5%) | 9/48 (18,8%) | 242,49 | 214,61 | 514,99 |

Khi giữ `τ_s = 20 px` và giảm `R` từ 80 xuống 60 px, sai số tâm giảm ở 14 ảnh, bằng nhau ở 1 ảnh và tăng ở 33 ảnh. Có 3 ảnh mới đạt ngưỡng 20 m và 8 ảnh mất điều kiện này. [So sánh bán kính](tau_s_20px_R_60px/REPORT.md) · [Biểu đồ tỷ lệ và CDF sai số tâm](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/tau_s_20px_R_60px/run/footprints/run/radius_comparison.png)

| `τ_s / R` (px) | Sai số tâm thấp nhất | Sai số tâm cao nhất |
|---|---|---|
| 20 / 80 | [DJI_0303.JPG · 3,94 m](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/run/footprints/run_2/figures/DJI_0303_tau_20px.png) | [DJI_0288.JPG · 485,68 m](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/run/footprints/run_2/figures/DJI_0288_tau_20px.png) |
| 40 / 80 | DJI_0283.JPG · 8,13 m | DJI_0329.JPG · 731,24 m |
| 20 / 60 | [DJI_0322.JPG · 10,61 m](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/tau_s_20px_R_60px/run/footprints/run/figures/DJI_0322_tau_20px.png) | DJI_0283.JPG · 594,28 m |

## 4. Chẩn đoán và giới hạn

### Kiểm tra độ phủ và xếp hạng ở ngưỡng 20 m

| `τ_s / R` (px) | Có điểm database cách GPS ≤ 20 m | Có cặp trong top 5 cách GPS ≤ 20 m | Hạng 1 cách GPS ≤ 20 m |
|---|---:|---:|---:|
| 20 / 80 | 48/48 | 16/48 | 6/48 |
| 40 / 80 | 47/48 | 12/48 | 2/48 |
| 20 / 60 | 48/48 | 11/48 | 2/48 |

- Điểm gần GPS có sẵn cho gần như mọi ảnh, nhưng thường không được chọn ở hạng 1. Ví dụ, `DJI_0293.JPG` với `τ_s = 20 px, R = 80 px` có đỉnh hạng 1 cách GPS 409,10 m và một cặp khác trong top 5 chỉ cách 9,76 m. Ở cấu hình này, khoảng cách descriptor giữa hạng 1 và hạng 2 chênh không quá 5% trên 43/48 ảnh. Thống kê điểm gần GPS đo độ phủ và chưa xác nhận các đỉnh đó là điểm đối ứng thật giữa hai ảnh.
- Tăng `τ_s` từ 20 lên 40 px ở cả query và database làm thay đổi đồng thời hai tập ứng viên. Các lượt đã chạy chưa tách riêng tác động của hai phía. Giảm `R` xuống 60 px giữ được nhiều ứng viên hơn, nhưng tỷ lệ thành công thấp hơn ở cả ba ngưỡng và sai số trung bình cao hơn.
- GPS camera là mốc gần đúng cho tâm ảnh chụp hướng xuống. Tỉ lệ query vẫn là ước tính. Bộ dữ liệu chưa có bốn góc vùng phủ thực hoặc điểm kiểm tra khảo sát độc lập, nên thống kê tâm chưa đo được độ trùng của cả khung. Các ảnh thuộc cùng một tuyến bay và có vùng phủ chồng lấn. Chưa xác minh nguồn ảnh dùng để dựng orthomosaic, nên chưa có kết quả tổng quát hóa sang chuyến bay độc lập.

## 5. Kiểm chứng và tệp kết quả

Các số liệu ở mục 3 được tính lại từ CSV và đối chiếu với `metrics.json`. Các lượt trước đã kiểm tra hash database, ID của các match, phép xoay tọa độ, trường hợp đồng hạng, phép đổi pixel–WGS 84 và kích thước khung. Bộ test liên quan trên checkout sạch đạt **88 test** ở mốc R = 60 px. Tỷ lệ thành công định vị được báo riêng với số test phần mềm đạt.

| Giai đoạn | Báo cáo và tệp chi tiết |
|---|---|
| Database đầu tiên `80 / 80` | [Báo cáo build](tau_s_80px_R_80px/REPORT.md) |
| So sánh `τ_s = 20, 40, 80 px` | [Báo cáo và audit](COMPARE_TAU_R80.md) |
| Matching `R = 80 px` | [Báo cáo matching](LOCALIZATION_R80.md) · [CSV sai số đỉnh](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/run/evaluation/run/per_query.csv) |
| Khung `R = 80 px` | [Báo cáo sai số tâm](FOOTPRINT_R80.md) · [CSV sai số tâm](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/run/footprints/run_2/center_errors.csv) |
| Lượt `τ_s = 20 px, R = 60 px` | [Cấu hình](tau_s_20px_R_60px/config.json) · [CSV sai số đỉnh](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/tau_s_20px_R_60px/run/evaluation/run/per_query.csv) · [CSV sai số tâm](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/tau_s_20px_R_60px/run/footprints/run/center_errors.csv) |

Git lưu bản chụp [database và audit](../experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/) cùng [matching, đánh giá và hình vùng phủ](../experiments/algo_1/testing/08_localization/runs/trials/rung_sac/) để đối chiếu với các bảng trong báo cáo.

## Phụ lục — sai số tâm của từng query

Đơn vị mét. Các giá trị làm tròn đến hai chữ số thập phân.

| Ảnh query | τ_s 20 / R 80 | τ_s 40 / R 80 | τ_s 20 / R 60 |
|---|---:|---:|---:|
| `DJI_0282.JPG` | 57,71 | 83,38 | 13,46 |
| `DJI_0283.JPG` | 16,34 | 8,13 | 594,28 |
| `DJI_0284.JPG` | 12,23 | 545,33 | 16,95 |
| `DJI_0285.JPG` | 76,66 | 27,82 | 14,08 |
| `DJI_0286.JPG` | 11,81 | 51,68 | 11,81 |
| `DJI_0287.JPG` | 11,68 | 495,00 | 89,18 |
| `DJI_0288.JPG` | 485,68 | 603,56 | 259,97 |
| `DJI_0289.JPG` | 47,27 | 59,05 | 430,39 |
| `DJI_0290.JPG` | 437,95 | 28,35 | 446,50 |
| `DJI_0291.JPG` | 389,32 | 62,54 | 498,84 |
| `DJI_0292.JPG` | 391,51 | 182,35 | 173,46 |
| `DJI_0293.JPG` | 386,91 | 348,24 | 373,32 |
| `DJI_0294.JPG` | 27,69 | 351,79 | 186,13 |
| `DJI_0295.JPG` | 164,63 | 334,22 | 27,29 |
| `DJI_0296.JPG` | 96,02 | 411,39 | 91,42 |
| `DJI_0297.JPG` | 265,82 | 226,97 | 121,01 |
| `DJI_0298.JPG` | 226,52 | 249,59 | 240,39 |
| `DJI_0299.JPG` | 7,52 | 241,99 | 258,93 |
| `DJI_0300.JPG` | 12,40 | 170,23 | 326,35 |
| `DJI_0301.JPG` | 18,24 | 85,04 | 66,24 |
| `DJI_0302.JPG` | 210,59 | 279,16 | 217,23 |
| `DJI_0303.JPG` | 3,94 | 258,19 | 319,04 |
| `DJI_0304.JPG` | 7,84 | 307,31 | 186,05 |
| `DJI_0305.JPG` | 191,28 | 215,84 | 211,99 |
| `DJI_0306.JPG` | 90,79 | 213,06 | 36,72 |
| `DJI_0307.JPG` | 123,92 | 267,45 | 64,40 |
| `DJI_0308.JPG` | 122,40 | 111,38 | 345,41 |
| `DJI_0309.JPG` | 108,46 | 269,31 | 133,82 |
| `DJI_0310.JPG` | 86,15 | 37,74 | 104,26 |
| `DJI_0311.JPG` | 159,85 | 184,80 | 472,43 |
| `DJI_0312.JPG` | 153,04 | 50,75 | 303,06 |
| `DJI_0313.JPG` | 52,45 | 343,34 | 383,07 |
| `DJI_0314.JPG` | 49,23 | 25,41 | 396,20 |
| `DJI_0315.JPG` | 52,80 | 188,14 | 110,53 |
| `DJI_0316.JPG` | 426,95 | 27,15 | 463,54 |
| `DJI_0317.JPG` | 410,75 | 107,16 | 515,13 |
| `DJI_0318.JPG` | 435,58 | 490,60 | 64,01 |
| `DJI_0319.JPG` | 71,11 | 506,77 | 286,17 |
| `DJI_0320.JPG` | 83,54 | 523,66 | 545,10 |
| `DJI_0321.JPG` | 76,18 | 474,66 | 19,62 |
| `DJI_0322.JPG` | 7,45 | 12,90 | 10,61 |
| `DJI_0323.JPG` | 269,70 | 434,66 | 514,93 |
| `DJI_0324.JPG` | 14,14 | 642,82 | 25,39 |
| `DJI_0325.JPG` | 120,96 | 302,34 | 573,58 |
| `DJI_0326.JPG` | 425,88 | 165,71 | 132,16 |
| `DJI_0327.JPG` | 188,18 | 633,73 | 188,06 |
| `DJI_0328.JPG` | 137,99 | 661,89 | 529,12 |
| `DJI_0329.JPG` | 171,59 | 731,24 | 248,03 |
