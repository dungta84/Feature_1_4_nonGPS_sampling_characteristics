# Rừng Sác — truy xuất ảnh nhỏ tâm đỉnh Voronoi, chấm bằng R(K) và SDM(K)

Chạy ngày 2026-11-12 và 2026-11-13 trên 48 ảnh DJI và orthomosaic Rừng Sác, với `τ_s = 20 px`, `R = 80 px`, trọng số hình học 1 và diện mạo 0,5. Lệnh chạy nằm ở cuối [README](../README.md). Theo quy định ngày 2026-11-13, hình và bảng dùng tiếng Anh.

## 1. Tóm tắt

- Gallery gồm **217 ảnh nhỏ** cắt từ orthomosaic. Mỗi ảnh nhỏ có tâm là một đỉnh Voronoi của database `τ_s = 20 px, R = 80 px`, có cùng kích thước và hình dạng với ảnh query, và được xử lý y hệt query.
- Một ảnh nhỏ được tính là đúng khi **IoU với vùng thật của query ≥ 0,5**. Đoán bừa cho R(1) = 3,4%.
- Các lượt trước có ba lỗi hình học ở khâu chuẩn bị ảnh (mục 2). Sau khi sửa, **R(1) tăng từ 12,5% lên 60,4%** với Algorithm 1 (cặp đỉnh tốt nhất), lên **87,5–89,6%** khi gộp nhiều cặp đỉnh và không gom cụm phía ảnh nhỏ, và lên **97,9%** khi so descriptor tại cùng vị trí trên lưới dày.
- Hạng 1 của Algorithm 1 không còn rơi vào vùng khác hẳn: cả 48 query đều chồng lấn với vùng thật. Với pipeline cũ, 30/48 hạng 1 không chồng lấn.
- Đây là kết quả trong điều kiện thuận lợi: orthomosaic nhiều khả năng được dựng từ chính các ảnh của chuyến bay này (mục 6). Nó cho thấy descriptor và pipeline hoạt động đúng khi hình học khớp, nhưng chưa phải độ chính xác cho một chuyến bay độc lập.

## 2. Ba lỗi hình học của các lượt trước

| Problem | Earlier runs | Measured on 2026-11-12 | Fix in this run |
|---|---|---|---|
| Query scale | Footprint of 105 × 79 m, from relative altitude and FOV | Image registration gives a true scale of 0.72–0.81 times that estimate (median 0.78), about 82 × 61 m. The query was magnified by about 29% relative to the map | One scale for the whole flight: 0.775 |
| Rotation | Tried 0°, 90°, 180° and 270° | True angle 190.7–191.2° CCW, 11° away from 180°, which is half of one 22.5° descriptor sector. 27 of the 48 earlier top-1 results came from the three wrong angles | Rotate the query by 190.95° at native resolution |
| Canopy segmentation of the map | Otsu over all pixels, including white NoData (64% of the image): threshold 6.94, with 95.6% of the valid area labelled canopy. 331 hulls on the whole map, against about 300 in a single query | Valid pixels only: threshold 12.99, canopy 56.6%, close to the queries (12.1–14.0) | Otsu on valid pixels, for crops and queries |

Ngoài ra GPS camera lệch so với orthomosaic tới 10,6 m theo hướng bắc–nam (trôi đều từ −10,6 m ở đầu bắc đến +7,3 m ở đầu nam). Vì vậy vùng thật của query lấy từ so khớp ảnh, không lấy trực tiếp từ GPS.

Các báo cáo cũ ([BAO_CAO.md](BAO_CAO.md), [EXPERIMENT_SUMMARY.md](EXPERIMENT_SUMMARY.md)) được giữ nguyên làm lịch sử. Số liệu trong đó đo với tỉ lệ và góc query chưa hiệu chỉnh.

## 3. Cách làm

### 3.1. So khớp ảnh: hiệu chỉnh và vùng thật của query

[register_queries.py](../register_queries.py) so khớp phần giữa của mỗi query với orthomosaic bằng tương quan chuẩn hóa (NCC), dò tỉ lệ và góc quanh vị trí GPS: dò thô ở 0,4 m/px, rồi dò mịn ở 0,2 m/px với bước 0,01 về tỉ lệ và 0,5° về góc.

- Cả 48 ảnh so khớp được, NCC từ 0,54 đến 0,84 (trung vị 0,77). Hai giá trị thấp nhất thuộc hai ảnh ở hai đầu tuyến.
- **Hiệu chỉnh** là trung vị trên 8 ảnh `DJI_0284, 0290, 0296, 0302, 0308, 0314, 0320, 0326`: tỉ lệ 0,775 và góc 190,95°. Bước matching chỉ đọc hai hằng số này.
- **Vùng thật** của mỗi query là hình chữ nhật đặt theo tâm, tỉ lệ và góc so khớp được của chính ảnh đó. Nó chỉ được đọc khi chấm, sau khi kết quả matching đã đóng băng.
- Tỉ lệ thật trôi dọc tuyến, từ 0,81 ở đầu bắc xuống 0,72 ở đầu nam. Với một tỉ lệ chung, ảnh ở hai đầu còn lệch 4–7%.

### 3.2. Gallery ảnh nhỏ

[crop_gallery.py](../crop_gallery.py) xoay query ở độ phân giải gốc rồi đưa về lưới 0,20 m/px, được canvas 457 × 376 px hướng bắc với mặt nạ hình chữ nhật xoay (122.938 px, khoảng 81 × 61 m). Mỗi ảnh nhỏ là cửa sổ cùng canvas và cùng mặt nạ, đặt tâm tại một đỉnh của database, rồi đi qua đúng các bước của query: Lab/Otsu trên pixel hợp lệ → convex hull → đỉnh GVD → đỉnh có đĩa `R = 80 px` nằm trọn trong vùng hợp lệ → CC medoid `τ_s = 20 px` → descriptor 128D.

| Per image, median (min–max) | Crops (217) | Queries (48) |
|---|---:|---:|
| Canopy hulls | 166 (125–203) | 195.5 (178–213) |
| Vertices with a full descriptor disk, before clustering | 80 (34–121) | 109 (83–130) |
| Vertices after CC medoid | 11 (4–21) | 13 (4–20) |

Ảnh nhỏ có ít đỉnh hơn query vì dải orthomosaic hẹp: phần hợp lệ chỉ chiếm 70–100% ảnh nhỏ (trung vị 87%). Gallery còn kèm một trường descriptor dày: 36.483 nút trên lưới 5 px (1 m), ở mọi vị trí có đĩa nằm trọn trong vùng hợp lệ của bản đồ.

### 3.3. Các cách matching

Phía query luôn dùng các đỉnh sau CC medoid. [crop_retrieval.py](../crop_retrieval.py) cho mỗi cách một ma trận tương đồng 48 × 217.

| Method (name in the output files) | Score of a (query, crop) pair |
|---|---|
| First pipeline (`legacy`) | Query at 105 × 79 m, four rotations, against the single database vertex at the crop centre. This is the "before" row |
| Best vertex pair (`best_pair`) | Algorithm 1: the smallest D_W over all (query vertex, crop vertex) pairs |
| Mean of 5 best pairs (`top5_mean`) | Each query vertex takes its distance to the nearest crop vertex; the score is the mean of the 5 smallest |
| Translation voting (`vote`) | Each query vertex considers its 3 nearest crop vertices; the score counts query vertices that share one shift within 20 px |
| Same place on the dense grid (`dense`) | The query's vertices are slid over the dense field; the cost is the mean D_W between each query vertex and the map node at that place. Each position counts for the crop with the nearest centre |

Ba cách ở giữa được chạy hai lần: với đỉnh ảnh nhỏ đã gom cụm, và với đỉnh ảnh nhỏ chưa gom cụm (hậu tố `_raw`, "unclustered crop vertices" trong bảng). Cách lưới dày không dùng đỉnh Voronoi phía bản đồ.

Các cách đã cân nhắc nhưng chưa chạy: đếm cặp láng giềng gần nhất hai chiều (thử nhanh trên một ảnh thấy tách kém), ghép cặp tối ưu Hungarian, cosine trên một vector gộp toàn ảnh, và dò nhiều tỉ lệ, nhiều góc khi không được hiệu chỉnh.

### 3.4. Cách chấm

Chấm theo mét không có nghĩa khi ảnh trả về không chồng lấn với query, nên [evaluate_retrieval.py](../evaluate_retrieval.py) chấm theo độ chồng lấn:

- **IoU** giữa hình chữ nhật của ảnh nhỏ và vùng thật của query. Mỗi query có 2–15 ảnh nhỏ với IoU ≥ 0,5 (trung vị 7).
- **R(K)**: tỉ lệ query có ít nhất một ảnh nhỏ đúng trong top-K.
- **SDM(K)** = Σ (K − i + 1)·e^(−dᵢ/τ) ÷ Σ (K − i + 1), với dᵢ là khoảng cách (m) từ tâm thật của query đến tâm ảnh nhỏ hạng i, τ = 22 m. Giá trị này tương đương s = 5000 theo độ của DenseUAV.
- **IoU hạng 1** trung bình ("Top-1 IoU"), và số query có hạng 1 **không chồng lấn** với vùng thật ("Top-1 without overlap").
- Hai hàng tham chiếu: **đoán bừa** ("Chance", kỳ vọng của một thứ hạng ngẫu nhiên) và **trần** ("Ceiling", xếp theo IoU thật). SDM(1) của hàng trần là 75,5% chứ không phải 100%, vì tâm ảnh nhỏ gần nhất cách tâm query trung vị 5,9 m.

## 4. Kết quả

### 4.1. Cả 48 query

R and SDM are percentages. A crop is relevant when its IoU with the true query footprint is at least 0.5.

| Matching method | R(1) | R(5) | R(10) | SDM(1) | SDM(5) | SDM(10) | Top-1 IoU | Top-1 without overlap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First pipeline (105 x 79 m, 4 rotations) | 12.5 | 37.5 | 45.8 | 13.1 | 10.1 | 9.5 | 0.15 | 30 |
| Best vertex pair (Algorithm 1) | 60.4 | 100.0 | 100.0 | 49.1 | 50.1 | 45.8 | 0.57 | 0 |
| Mean of 5 best pairs | 81.2 | 95.8 | 100.0 | 59.6 | 53.5 | 46.5 | 0.67 | 0 |
| Translation voting | 60.4 | 85.4 | 89.6 | 43.3 | 34.6 | 27.1 | 0.48 | 17 |
| Best vertex pair, unclustered crop vertices | 64.6 | 100.0 | 100.0 | 46.0 | 49.1 | 47.6 | 0.55 | 0 |
| Mean of 5 best pairs, unclustered crop vertices | 87.5 | 100.0 | 100.0 | 64.3 | 58.6 | 52.4 | 0.71 | 0 |
| Translation voting, unclustered crop vertices | 89.6 | 97.9 | 97.9 | 66.8 | 56.3 | 45.5 | 0.72 | 2 |
| Same place on the dense grid | 97.9 | 97.9 | 97.9 | 74.3 | 45.6 | 29.5 | 0.79 | 1 |
| Chance (expected) | 3.4 | 15.8 | 28.9 | 4.6 | 4.6 | 4.6 | 0.05 | 40.4 |
| Ceiling (ranked by true IoU) | 100.0 | 100.0 | 100.0 | 75.5 | 63.9 | 55.5 | 0.81 | 0 |

![R(K) and SDM(K) on the 48 queries](figures/crop_retrieval_curves.png)

### 4.2. 40 query không dùng để hiệu chỉnh

Same columns as above, on the 40 queries that were not used for calibration.

| Matching method | R(1) | R(5) | R(10) | SDM(1) | SDM(5) | SDM(10) | Top-1 IoU | Top-1 without overlap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First pipeline (105 x 79 m, 4 rotations) | 15.0 | 35.0 | 45.0 | 14.0 | 10.1 | 9.7 | 0.16 | 25 |
| Best vertex pair (Algorithm 1) | 65.0 | 100.0 | 100.0 | 50.4 | 50.3 | 46.2 | 0.59 | 0 |
| Mean of 5 best pairs | 82.5 | 97.5 | 100.0 | 60.4 | 54.0 | 46.8 | 0.68 | 0 |
| Translation voting | 62.5 | 85.0 | 87.5 | 44.3 | 35.9 | 27.9 | 0.49 | 14 |
| Best vertex pair, unclustered crop vertices | 72.5 | 100.0 | 100.0 | 48.2 | 50.5 | 48.4 | 0.57 | 0 |
| Mean of 5 best pairs, unclustered crop vertices | 92.5 | 100.0 | 100.0 | 67.3 | 59.8 | 53.0 | 0.74 | 0 |
| Translation voting, unclustered crop vertices | 90.0 | 97.5 | 97.5 | 68.8 | 56.7 | 45.7 | 0.74 | 2 |
| Same place on the dense grid | 97.5 | 97.5 | 97.5 | 75.6 | 46.2 | 29.8 | 0.80 | 1 |
| Chance (expected) | 3.4 | 15.9 | 29.1 | 4.6 | 4.6 | 4.6 | 0.05 | 33.6 |
| Ceiling (ranked by true IoU) | 100.0 | 100.0 | 100.0 | 77.1 | 64.6 | 56.1 | 0.82 | 0 |

Kết quả trên 40 ảnh này không thấp hơn trên cả 48 ảnh, nên 8 ảnh hiệu chỉnh không làm đẹp số liệu.

### 4.3. R(1) theo ngưỡng chồng lấn, và khoảng cách của hạng 1 (48 query)

R(1) in percent at three overlap thresholds. "Nearest crop" is the strict version: the top-1 crop must be the one with the largest IoU. The last two columns are the distance in metres from the true query centre to the centre of the top-1 crop.

| Matching method | IoU ≥ 0.5 | IoU ≥ 0.39 | IoU ≥ 0.3 | Nearest crop | Median distance (m) | Largest distance (m) |
|---|---:|---:|---:|---:|---:|---:|
| First pipeline (105 x 79 m, 4 rotations) | 12.5 | 22.9 | 25.0 | 0.0 | 97.9 | 491.4 |
| Best vertex pair (Algorithm 1) | 60.4 | 93.8 | 100.0 | 10.4 | 18.3 | 29.3 |
| Mean of 5 best pairs | 81.2 | 95.8 | 100.0 | 37.5 | 10.7 | 28.1 |
| Translation voting | 60.4 | 60.4 | 62.5 | 31.2 | 12.4 | 471.7 |
| Best vertex pair, unclustered crop vertices | 64.6 | 93.8 | 97.9 | 8.3 | 18.2 | 33.4 |
| Mean of 5 best pairs, unclustered crop vertices | 87.5 | 100.0 | 100.0 | 41.7 | 9.8 | 26.0 |
| Translation voting, unclustered crop vertices | 89.6 | 91.7 | 95.8 | 50.0 | 7.4 | 486.5 |
| Same place on the dense grid | 97.9 | 97.9 | 97.9 | 93.8 | 5.9 | 407.1 |
| Chance (expected) | 3.4 | 5.4 | 7.3 | 0.5 | n/a | n/a |

### 4.4. Nhận xét

- **Algorithm 1 (hàng "Best vertex pair")** luôn trả về một ảnh nhỏ chồng lấn với query và cách tâm thật không quá 29,3 m. Cả 19 lần không đạt ngưỡng 0,5 vẫn chồng lấn đáng kể (IoU 0,32–0,50), và R(5) = 100%. Lý do: một cặp đỉnh khớp chỉ xác định được một điểm chung, và mọi ảnh nhỏ chứa điểm đó đều cho điểm số gần bằng nhau, nên ảnh hạng 1 thường lệch tâm 18 m.
- **Gộp nhiều cặp đỉnh ("Mean of 5 best pairs")** chọn được ảnh nhỏ gần tâm hơn: R(1) tăng lên 81,2%, và 87,5% khi phía ảnh nhỏ không gom cụm.
- **Không gom cụm phía ảnh nhỏ** giúp cả ba cách chấm điểm, nhiều nhất ở bỏ phiếu tịnh tiến (60,4% → 89,6%). Đỉnh đại diện của CC medoid không lặp lại giữa query và ảnh nhỏ: thử trên DJI_0303, 0/16 đỉnh đại diện trùng nhau trong 5 px, so với 53/99 đỉnh chưa gom cụm. Descriptor lại rất nhạy vị trí: D_W trung vị tăng từ 136 lên 238 khi lệch 10 px và lên 318 khi lệch 20 px, gần mức 380 của hai điểm không liên quan.
- **Bỏ phiếu tịnh tiến ("Translation voting")** trên đỉnh đã gom cụm kém ổn định (17 hạng 1 không chồng lấn), vì mỗi ảnh chỉ có khoảng 11–13 đỉnh nên số phiếu nhỏ và dễ hoà.
- **Lưới dày ("Same place on the dense grid")** đạt 97,9% và chọn đúng ảnh nhỏ gần nhất ở 93,8% query. Ở hàng này mỗi vị trí chỉ thuộc một ảnh nhỏ, nên các hạng sau hạng 1 không được sắp theo vị trí; SDM(5) và SDM(10) của nó không so được với các hàng khác.

## 5. Descriptor tại cùng một điểm, và tâm ước lượng trực tiếp

Phần này trả lời trực tiếp câu hỏi của paper: descriptor quanh một đỉnh Voronoi trên ảnh UAV có giống descriptor tại đúng điểm đó trên bản đồ không.

- 48 query có 602 đỉnh sau CC medoid; 577 đỉnh có nút lưới dày tại đúng vị trí thật trên bản đồ.
- Trong 36.483 nút của bản đồ, nút đúng đứng **hạng 1 ở 336/577 đỉnh (58,2%)** và trong 10 hạng đầu ở 572/577 đỉnh (99,1%).
- Nút giống nhất cách vị trí thật **không quá 2 m ở cả 577 đỉnh**.

Cách lưới dày còn cho thẳng một ước lượng tâm query. So với tâm thật từ so khớp ảnh, sai số trung vị là **0,36 m** (P90 0,72 m), không quá 1 m ở 46/48 query và không quá 5 m ở 47/48. Ảnh sai là `DJI_0329.JPG` (407,8 m), ảnh cuối tuyến: chỉ 2/7 đỉnh của nó rơi vào vùng bản đồ còn đủ đĩa descriptor, nên vị trí thật không phải là một giả thuyết hợp lệ.

## 6. Giới hạn

- **Ảnh cùng nguồn.** 48 ảnh thuộc một tuyến bay, và orthomosaic nhiều khả năng được dựng từ chính các ảnh này: độ phân giải gốc của nó (2,07 cm/px) gần bằng của query (khoảng 2,03 cm/px) và NCC giữa hai bên đạt 0,77. Cùng ánh sáng, cùng bóng đổ, cùng trạng thái tán cây làm bài toán dễ hơn nhiều so với một chuyến bay khác ngày. Các con số ở đây chưa chứng minh độ chính xác cho chuyến bay độc lập.
- **Hiệu chỉnh dùng dữ liệu của chính chuyến bay.** Tỉ lệ và góc lấy từ 8 ảnh của tuyến bay này, và bước so khớp dùng GPS để khoanh vùng. Trong vận hành không GNSS, tỉ lệ phải đến từ độ cao trên tán cây và góc phải đến từ la bàn. Góc từ EXIF (gimbal yaw 173,3°, tương ứng 186,7° CCW) lệch khoảng 4° so với góc so khớp được.
- **Vùng thật đến từ so khớp ảnh**, không phải từ điểm khảo sát độc lập. Sai số của nó chưa được đo riêng.
- **Một tỉ lệ chung** cho cả chuyến bay, trong khi tỉ lệ thật trôi từ 0,81 xuống 0,72.
- **Ngưỡng IoU 0,5 là lựa chọn.** Bảng 4.3 báo thêm 0,39 và 0,3.
- **Cách lưới dày không dùng đỉnh Voronoi phía bản đồ**, nên khác với Algorithm 1, nơi cả hai phía đều là ứng viên. Nó cho biết descriptor làm được gì khi phía bản đồ có descriptor ở mọi vị trí.
- **Cỡ mẫu nhỏ.** 48 query, các ảnh liên tiếp chồng nhau khoảng 74% theo hướng bay.

## 7. Kiểm chứng và tệp kết quả

- Database `τ_s 20 / R 80` build lại sau khi tách hàm `select()` trùng SHA-256 với bản cũ ở cả bốn tệp (`reference_descriptors.npz` = `6e2fa795…`).
- Hàng `legacy` lặp lại đúng đỉnh tham chiếu hạng 1 đã đóng băng của cả 48 query.
- Hàng đoán bừa cho R(1) = 3,4% và hàng trần cho R(1) = 100%, đúng như tính trước.
- Ma trận tương đồng được đóng băng bằng SHA-256; bước chấm kiểm hash rồi mới đọc vùng thật. Hai lượt matching độc lập cho tám ma trận trùng nhau từng bit.
- 101 test của `experiments/rung_sac/tests` và `core/tests` đạt, gồm 11 test mới.

Các lượt chạy nằm dưới `experiments/rung_sac/runs/` (Git bỏ qua):

| Step | Folder | Main files |
|---|---|---|
| Registration | `localization/query_registration/run/` | `registration.csv`, `calibration.json` |
| Gallery | `old_otsu/database/crop_gallery_tau_s_20px_R_80px/run/` | `gallery.npz`, `gallery.csv`, `summary.json` |
| Matching | `old_otsu/localization/crop_retrieval/run_2/` | `inference/similarity.npz`, `inference/queries.csv`, `prediction_manifest.json` |
| Scoring | `old_otsu/localization/crop_retrieval/run_2/evaluation/run/` | `metrics.json`, `per_query.csv`, `report.md`, `curves.png` |

Lượt `old_otsu/localization/crop_retrieval/run/` là lượt matching đầu tiên, cùng số liệu nhưng dùng tên cách matching và nhãn tiếng Việt; nó được giữ nguyên.

## 8. Việc để sau

1. Build lại database toàn bản đồ với Otsu trên pixel hợp lệ, rồi chạy Algorithm 1 ở mức bản đồ với query đã hiệu chỉnh.
2. Thử cách chọn đỉnh đại diện ổn định hơn CC medoid. Việc này đổi thuật toán nên cần được duyệt trước.
3. Đo độ nhạy theo sai số tỉ lệ và góc, và thử lấy tỉ lệ, góc từ cảm biến thay cho so khớp ảnh.
4. Đánh giá trên một chuyến bay độc lập với orthomosaic.
