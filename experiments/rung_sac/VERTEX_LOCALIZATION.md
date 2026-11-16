# Rừng Sác: định vị 48 ảnh query trên đỉnh Voronoi của ảnh R, sai số theo mét (2026-11-16)

τ_s = 20 px, R = 80 px, λg = 1, λa = 0,5. Script: [vertex_localization.py](vertex_localization.py). Hình và bảng dùng tiếng Anh.

## 1. Bảng cũ được tính thế nào

Bảng cũ ([old_otsu/LOCALIZATION_R80.md](old_otsu/LOCALIZATION_R80.md)): ≤ 10 / 20 / 50 m đạt 1 / 6 / 16 trên 48 ảnh; trung bình 155,29 m, trung vị 95,23 m, P90 399,48 m, nhỏ nhất 5,7 m (DJI_0287), lớn nhất 499,1 m (DJI_0288).

1. **Mô tả query:** cỡ ảnh query ước từ độ cao và góc nhìn trong EXIF (105 × 79 m, lớn hơn thật 81 × 61 m khoảng 29 %); xoay 4 góc 0/90/180/270° (góc thật 190,95°, lệch 11° so với góc gần nhất).
2. **Matching (Algorithm 1):** mọi đỉnh CC medoid của query ở cả 4 góc so với mọi đỉnh của database; chọn cặp có D_W nhỏ nhất.
3. **Vị trí dự đoán = toạ độ đỉnh database trong cặp đó.**
4. **Sai số = khoảng cách ngang từ đỉnh đó tới GPS camera** (theo mét, WGS 84 quy về lưới 0,20 m).
5. **Thống kê** (`statistics` của HCMUT): "≤ t m" là số ảnh có sai số ≤ t trên 48; trung bình, trung vị, P90 (phân vị 90 %), nhỏ nhất, lớn nhất. Ảnh không có dự đoán tính sai số ∞ (lượt này không có).

Hai điểm yếu của cách tính: (a) cỡ và góc query sai nên descriptor của query không khớp với bản đồ; (b) dù khớp đúng, **đỉnh được chọn không phải tâm ảnh**: đỉnh có thể nằm cách tâm tới khoảng 40 m, nên sai số không thể nhỏ hơn khoảng cách đó.

Script mới chạy lại đúng cách cũ (hàng "First pipeline") trên database cũ và ra **đúng từng số** của bảng cũ, nên cách tính được giữ nguyên. Thêm hai cách đặt vị trí, cùng cặp đỉnh của Algorithm 1:

- **Calibrated query, matched vertex:** query co 0,775 và xoay 190,95° (hiệu chỉnh từ 8 ảnh), vị trí vẫn là đỉnh database.
- **Calibrated query, estimated image centre:** vị trí = đỉnh database trừ đi độ lệch của đỉnh query so với tâm ảnh query, tức ước lượng tâm ảnh.

Mỗi vị trí chấm với hai mốc: GPS camera (như cũ) và tâm ảnh từ so khớp ảnh (`registration.csv`). Hai mốc lệch nhau trung vị 4,9 m. Dự đoán được khoá SHA-256 trước khi đọc GPS hay vùng thật.

## 2. Kết quả trên database Otsu mới (275 đỉnh), 48 ảnh query

| Position | Scored against | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) | Min (m) | Max (m) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| First pipeline (EXIF scale, 4 rotations), matched vertex | camera GPS | 1/48 | 4/48 | 12/48 | 236.97 | 200.26 | 545.43 | 8.2 (DJI_0288) | 699.5 (DJI_0328) |
| Calibrated query, matched vertex | camera GPS | 11/48 | 25/48 | 47/48 | 26.09 | 19.44 | 26.60 | 2.5 (DJI_0299) | 426.0 (DJI_0311) |
| Calibrated query, estimated image centre | camera GPS | **45/48** | 47/48 | 47/48 | 14.04 | **5.17** | 9.39 | 0.3 (DJI_0314) | 435.1 (DJI_0311) |
| Calibrated query, estimated image centre | registered image centre | **47/48** | 47/48 | 47/48 | 9.88 | **0.68** | 1.70 | 0.0 (DJI_0292) | 435.6 (DJI_0311) |

Trên 40 ảnh không dùng để hiệu chỉnh: ước lượng tâm ảnh đạt 38/40 trong 10 m so với GPS (trung vị 5,17 m) và 39/40 so với tâm từ so khớp ảnh (trung vị 0,67 m).

Cùng script trên database Otsu cũ (217 đỉnh), để so sánh:

| Position | Scored against | <= 10 m | <= 20 m | <= 50 m | Mean (m) | Median (m) | P90 (m) |
|---|---|---:|---:|---:|---:|---:|---:|
| First pipeline, matched vertex | camera GPS | 1/48 | 6/48 | 16/48 | 155.29 | 95.23 | 399.48 |
| Calibrated query, estimated image centre | camera GPS | 40/48 | 44/48 | 45/48 | 31.92 | 5.43 | 12.86 |
| Calibrated query, estimated image centre | registered image centre | 43/48 | 44/48 | 45/48 | 28.14 | 1.19 | 6.76 |

## 3. Nhận xét

- **Cách cũ trên database mới còn kém hơn** (trung vị 200 m so với 95 m): khi cỡ và góc query sai, descriptor không khớp, database đổi thì kết quả gần như ngẫu nhiên đổi theo.
- **Hiệu chỉnh cỡ và góc là bước quyết định:** cùng database mới, ≤ 50 m tăng từ 12/48 lên 47/48.
- **Lấy tâm ảnh thay vì đỉnh** bỏ được độ lệch đỉnh–tâm: trung vị từ 19,4 m xuống 5,2 m so với GPS. Phần 5 m còn lại chủ yếu là sai số GPS: GPS và tâm từ so khớp ảnh lệch nhau trung vị 4,9 m, còn so với tâm từ so khớp ảnh thì trung vị chỉ 0,68 m.
- **Database Otsu mới tốt hơn cũ:** 45/48 so với 40/48 trong 10 m (so GPS), sai xa từ 3 ảnh còn 1 ảnh.
- **Ca sai duy nhất: DJI_0311**, chọn cặp đỉnh ở nơi cách 435 m. Algorithm 1 chỉ dựa vào một cặp đỉnh giống nhất, nên một cặp trùng hợp là đủ để sai xa.

## 4. Giới hạn

- Ảnh R và ảnh query cùng một chuyến bay, nhiều khả năng ảnh R ghép từ chính các ảnh này; chưa chứng minh được cho chuyến bay khác.
- Cỡ và góc query lấy từ so khớp ảnh có GPS khoanh vùng (8 ảnh hiệu chỉnh); tâm ảnh "registered" cũng từ so khớp ảnh trên cùng ảnh R, nên sai số dưới 1 m là so với một mốc không độc lập.
- Ước lượng tâm ảnh giả định ảnh query nhìn thẳng xuống và góc đúng 190,95°; góc thật từng ảnh dao động khoảng ±0,5°.

## 5. Lệnh chạy và output

```powershell
$data = '../Dataset/Rung_Sac'
$reg = 'experiments/rung_sac/runs/localization/query_registration/run'
.venv312/Scripts/python.exe -B -m experiments.rung_sac.vertex_localization --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --calibration "$reg/calibration.json" --registration "$reg/registration.csv"
# database cũ, chỉ để đối chiếu với bảng cũ:
# thêm --database experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/tau_s_20px_R_80px/run
```

| Database | Folder (under `experiments/rung_sac/runs/localization/`, ignored by Git) |
|---|---|
| Otsu mới (275 đỉnh) | `vertex_localization_tau_s_20px_R_80px_valid_otsu/run/` |
| Otsu cũ (217 đỉnh) | `vertex_localization_tau_s_20px_R_80px/run/` |

Mỗi folder có `inference/predictions.csv`, `prediction_manifest.json`, `evaluation/run/report.md`, `metrics.json`, `per_query.csv`. Bản sao trong Git: [figures/vertex_localization/](figures/vertex_localization/).
