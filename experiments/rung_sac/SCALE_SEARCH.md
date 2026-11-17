# Rừng Sác: định vị 48 ảnh query không dùng GPS, góc từ la bàn và dò tỉ lệ (2026-11-16)

τ_s = 20 px, R = 80 px, λg = 1, λa = 0,5, database Otsu trên pixel hợp lệ (275 đỉnh). Script: [scale_search.py](scale_search.py). Hình và bảng dùng tiếng Anh.

## 1. Cách làm

- **Góc:** mỗi ảnh query xoay ngược chiều kim đồng hồ 360 − `FlightYawDegree` của chính nó (la bàn/IMU của UAV), để hướng Bắc lên trên.
- **Tỉ lệ:** thử 15 bội số của vùng phủ EXIF (cao độ tương đối và FOV, rộng 104,85 m): 0,65; 0,675; …; 1,00. Khoảng này cố định trước khi chấm.
- **Matching:** ở mỗi bội số, Algorithm 1 so mọi CC medoid của ảnh query với 275 đỉnh của ảnh R. Ảnh query giữ bộ (bội số, đỉnh query, đỉnh database) có D_W nhỏ nhất trên mọi bội số. Descriptor so được giữa các bội số vì ảnh query luôn được đưa về lưới 0,20 m/px của ảnh R.
- **Vị trí:** như [VERTEX_LOCALIZATION.md](VERTEX_LOCALIZATION.md): đỉnh database, hoặc tâm ảnh ước lượng (đỉnh database trừ độ lệch của đỉnh query so với tâm ảnh query).
- **Không đọc GPS hay kết quả so khớp NCC khi suy luận.** Mọi kết quả từng bội số được khoá SHA-256 trước khi chấm, nên bảng cũng có kết quả khi cố định từng bội số (đường độ nhạy).

## 2. Kết quả, 48 ảnh query, tâm ảnh ước lượng, so với GPS camera

| Rotation | Scale | GPS used | <= 10 m | <= 20 m | <= 50 m | Median (m) | P90 (m) |
|---|---|---|---:|---:|---:|---:|---:|
| **Compass yaw (per image)** | **search over 15 multiples** | **no** | **45/48** | **48/48** | **48/48** | **5.33** | **8.87** |
| Registered 190.95° | registered 0.775 | yes, both | 45/48 | 47/48 | 47/48 | 5.17 | 9.39 |
| Compass yaw (median) | registered 0.775 | scale only | 40/48 | 44/48 | 44/48 | 5.14 | 10.78 |
| Compass yaw (median) | EXIF 1.00 | no | 16/48 | 19/48 | 25/48 | 42.89 | 549.39 |
| First pipeline (4 rotations, EXIF scale), matched vertex | EXIF 1.00 | no | 1/48 | 4/48 | 12/48 | 200.26 | 545.43 |

Các hàng 2–5 lấy từ [VERTEX_LOCALIZATION.md](VERTEX_LOCALIZATION.md) và [EXIF_CALIBRATION.md](EXIF_CALIBRATION.md).

- So với tâm ảnh từ so khớp NCC: dò tỉ lệ đạt **48/48 trong 10 m, trung vị 0,92 m**, P90 1,47 m.
- Lấy đỉnh database làm vị trí: 12/48 trong 10 m, 48/48 trong 50 m, trung vị 17,02 m (khoảng cách đỉnh–tâm ảnh).
- 40 ảnh không dùng để hiệu chỉnh: 38/40 trong 10 m, 40/40 trong 20 m, trung vị 5,21 m (so GPS).
- Sai số lớn nhất 10,9 m (DJI_0282). DJI_0311, ca sai 435 m của hiệu chỉnh có GPS, nay đúng.

### Độ nhạy theo tỉ lệ cố định (chỉ để tham khảo; chọn tỉ lệ tốt nhất ở đây là dùng đáp án)

| Fixed multiple | 0.65 | 0.70 | 0.75 | 0.775 | 0.80 | 0.85 | 0.90 | 0.95 | 1.00 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| <= 10 m (of 48) | 21 | 39 | 42 | 38 | 43 | 42 | 34 | 34 | 19 |
| Median (m) | 11.00 | 6.64 | 5.63 | 6.26 | 5.48 | 5.38 | 6.49 | 7.30 | 34.07 |

Đầy đủ 15 bội số, cả hai mốc chấm và hai cách đặt vị trí: [figures/scale_search/report.md](figures/scale_search/report.md).

### Tỉ lệ được chọn so với tỉ lệ từ so khớp NCC

- Cả 48 ảnh có cặp khớp. Chênh lệch tuyệt đối trung vị 0,025 (đúng một bước dò); 41/48 ảnh lệch ≤ 0,05. Tỉ lệ NCC của các ảnh nằm trong 0,72–0,81.
- Bội số được chọn: 0,80 (14 ảnh), 0,775 (12), 0,825 (10), 0,75 (6), 0,85 (2), 0,725 (2), 0,70 (1), 0,90 (1).

## 3. Nhận xét

- **Không cần GPS ở bước nào của suy luận:** góc từ la bàn, tỉ lệ từ chính descriptor. Kết quả bằng hiệu chỉnh có GPS ở ngưỡng 10 m (45/48) và hơn ở ngưỡng 20 m (48/48 so với 47/48).
- **Dò tỉ lệ còn sửa được ca sai xa.** Một tỉ lệ chung không khớp mọi ảnh (tỉ lệ thật trôi 0,81 → 0,72 dọc tuyến); dò cho phép mỗi ảnh tự chọn, và D_W nhỏ nhất thường rơi đúng gần tỉ lệ thật.
- **Một tỉ lệ cố định rất nhạy:** chỉ một bước 0,025 có thể đổi 4–5 ảnh (ví dụ 0,775: 38/48; 0,80: 43/48), và tỉ lệ EXIF (1,00) chỉ còn 19/48. Vì thế dò tỉ lệ đáng tin hơn chọn một hằng số.

## 4. Chi phí

- 48 ảnh × 15 bội số, 4 tiến trình: 1576 giây (26 phút). Mỗi ảnh query khoảng 130 giây, tức khoảng 9 giây cho mỗi bội số; phần lớn là phân đoạn và tìm đỉnh Voronoi, phần so với 275 đỉnh không đáng kể.
- Chi phí online tăng tuyến tính theo số bội số S: O(S · (KP + |X|·L·D)) với K số hull, P số pixel, |X| số đỉnh query, L số đỉnh database, D = 128.

## 5. Giới hạn

- Một chuyến bay; ảnh R nhiều khả năng ghép từ chính các ảnh này. Mốc "registered" cũng đến từ so khớp NCC trên cùng ảnh R.
- Dò nhiều tỉ lệ tăng số cơ hội gặp cặp giống trùng hợp; trên bản đồ lớn hơn (L lớn hơn) rủi ro này tăng.
- Khoảng 0,65–1,00 được chọn trước khi chấm, nhưng sau khi đã biết tỉ lệ thật quanh 0,775 từ các lượt trước; khoảng này vẫn rộng gấp gần 4 lần dải tỉ lệ thật.
- Góc dùng la bàn của chuyến này (lệch khoảng 2°); chưa thử la bàn sai nhiều hơn.

## 6. Lệnh chạy và output

```powershell
$data = '../Dataset/Rung_Sac'
$reg = 'experiments/rung_sac/runs/localization/query_registration/run'
.venv312/Scripts/python.exe -B -m experiments.rung_sac.scale_search --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --registration "$reg/registration.csv" --calibration "$reg/calibration.json"
```

`--calibration` chỉ được đọc khi chấm, để tách 40 ảnh không dùng hiệu chỉnh. Thêm `--run <folder>` để chấm lại một lượt đã khoá.

Hình cho bản thảo Feature 4 (`scale_search_figures`, lượt `runs/localization/scale_search_figures/run`), chép vào [figures/feature4_paper/](figures/feature4_paper/) với tên dùng trong LaTeX: `rungsac_localization_map.png` (48 GPS và tâm ước lượng trên ảnh R), `rungsac_scale_sensitivity.png` (số ảnh ≤ 10 m theo từng tỉ lệ cố định; tỉ lệ chọn so với tỉ lệ NCC), `rungsac_match_example.png` (DJI_0320, ảnh có sai số trung vị: cặp đỉnh khớp), và `rungsac_reference_vertices_tau20_R80.png` (275 đỉnh và đĩa R = 80 px, chép từ `runs/database/reference_descriptor_regions/run_4`).

```powershell
.venv312/Scripts/python.exe -B -m experiments.rung_sac.scale_search_figures --run experiments/rung_sac/runs/localization/scale_search_tau_s_20px_R_80px_valid_otsu/run --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png"
```

Output (Git bỏ qua): `runs/localization/scale_search_tau_s_20px_R_80px_valid_otsu/run/` với `inference/per_scale.csv` (48 × 15 hàng), `inference/config.json`, `prediction_manifest.json`, `evaluation/run/{report.md, metrics.json, per_query.csv}`. Bản sao trong Git: [figures/scale_search/](figures/scale_search/).
