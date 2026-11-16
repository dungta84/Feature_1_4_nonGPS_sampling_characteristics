# Rừng Sác: cắt ảnh R thành lưới ảnh nhỏ hướng Bắc và matching 48 ảnh query (2026-11-16)

τ_s = 20 px, R = 80 px, λg = 1, λa = 0,5. Không dùng đỉnh Voronoi của ảnh R: ảnh R được cắt thành lưới ảnh nhỏ cỡ ảnh query, rồi mỗi ảnh nhỏ được xử lý như một ảnh query. Hình và bảng dùng tiếng Anh.

## 1. Cắt ảnh nhỏ ([tile_gallery.py](tile_gallery.py))

- Ảnh nhỏ hướng Bắc, cỡ ảnh query đã hiệu chỉnh: 406 × 305 px = 81,2 × 61,0 m (cạnh dài theo Đông–Tây, ngang qua dải rừng như ảnh query).
- Một ảnh mỗi hàng, đặt giữa dải rừng của hàng đó; hai hàng cách nhau 152 px = 30,4 m theo Bắc–Nam (chồng 50 %). Hàng cuối chạm mép nam.
- Kết quả: **24 ảnh nhỏ**, phủ 98,3 % vùng có dữ liệu, không ảnh nào bị loại (phần có dữ liệu 0,87–0,99). Mỗi ảnh nhỏ đi qua đúng các bước của ảnh query (Otsu trên pixel hợp lệ → hull → đỉnh Voronoi → đĩa R đầy đủ → CC medoid → descriptor 128D). Thời gian 59 giây.
- Kiểm tra hình học (chỉ dùng vùng thật để xem cách chấm có đạt được không, trước khi có matching): cả 48 ảnh query đều có ảnh nhỏ với IoU ≥ 0,5; IoU tốt nhất thấp nhất 0,67, trung vị 0,73. Ảnh query nghiêng khoảng 11° so với hướng Bắc nên IoU tối đa khi trùng tâm chỉ là 0,84.

| Per image, min – median – max | Tiles (24) | Queries (48) |
|---|---:|---:|
| Otsu threshold | 12.2 – 13.0 – 14.0 | 12.1 – 14.0 |
| Canopy hulls | 162 – 194 – 213 | 178 – 196 – 213 |
| Vertices with a full disk, before clustering | 69 – 105 – 126 | 83 – 109 – 130 |
| Vertices after CC medoid | 7 – 13 – 20 | 4 – 13 – 20 |

Ảnh nhỏ theo lưới giống ảnh query hơn nhiều so với 275 ảnh nhỏ đặt tâm tại đỉnh Voronoi (trung vị 156 hull, 72 đỉnh, 10 CC medoid), vì chúng nằm gọn trong dải rừng.

## 2. Matching ([tile_retrieval.py](tile_retrieval.py))

Ảnh query được co 0,775 và xoay 190,95° rồi xử lý như ảnh nhỏ. Sáu cách tính điểm lấy từ `crop_retrieval`: cặp giống nhất (Algorithm 1), trung bình 5 cặp giống nhất, bỏ phiếu tịnh tiến; mỗi cách chạy với đỉnh CC medoid của ảnh nhỏ và với mọi đỉnh của ảnh nhỏ (chưa gom cụm). Phía query luôn dùng CC medoid. Ma trận điểm 48 × 24 được khoá bằng SHA-256 trước khi đọc vùng thật. Thời gian 98 giây.

Một ảnh nhỏ là đúng khi IoU với vùng thật của query ≥ 0,5.

| Matching method | R(1) | R(3) | R(5) | SDM(1) | SDM(3) | SDM(5) | Top-1 IoU | Top-1 without overlap | Median top-1 distance (m) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Best vertex pair (Algorithm 1) | 72.9 | 91.7 | 91.7 | 57.5 | 38.0 | 27.6 | 0.62 | 3 | 9.4 |
| Mean of 5 best pairs | 81.2 | 91.7 | 91.7 | 61.2 | 37.7 | 27.1 | 0.65 | 2 | 8.9 |
| Translation voting | 64.6 | 77.1 | 81.2 | 46.3 | 27.6 | 20.7 | 0.49 | 14 | 9.8 |
| Best vertex pair, unclustered tile vertices | 77.1 | 100.0 | 100.0 | 62.6 | 44.3 | 31.7 | 0.67 | 0 | 8.7 |
| Mean of 5 best pairs, unclustered tile vertices | **93.8** | 100.0 | 100.0 | 68.1 | 45.4 | 32.4 | 0.72 | 0 | 8.4 |
| Translation voting, unclustered tile vertices | 91.7 | 100.0 | 100.0 | 65.3 | 36.6 | 26.7 | 0.69 | 3 | 8.4 |
| Chance (expected) | 4.2 | 12.5 | 20.8 | 5.6 | 5.6 | 5.6 | 0.06 | 39.8 | n/a |
| Ceiling (ranked by true IoU) | 100.0 | 100.0 | 100.0 | 70.0 | 49.1 | 36.8 | 0.74 | 0 | 8.1 |

Trên 40 ảnh query không dùng để hiệu chỉnh, kết quả tương đương (Algorithm 1: R(1) 75,0 %; trung bình 5 cặp, đỉnh chưa gom cụm: 92,5 %).

## 3. Nhận xét

- **Algorithm 1 đạt R(1) = 72,9 %**, cao hơn 60,4 % của lượt 217 ảnh nhỏ đặt tâm tại đỉnh Otsu cũ ([old_otsu/CROP_RETRIEVAL.md](old_otsu/CROP_RETRIEVAL.md)); hai lượt khác cả database lẫn số ảnh nhỏ nên không so trực tiếp được.
- **Phần lớn ca sai ở hạng 1 là ảnh nhỏ kề bên.** Với Algorithm 1, 10/13 ca sai có IoU 0,21–0,47 với ảnh nhỏ liền kề ảnh đúng; 3 ca chọn sai hẳn vùng (DJI_0303, DJI_0319, DJI_0322). Với "trung bình 5 cặp, đỉnh chưa gom cụm", cả 3 ca sai đều là ảnh kề bên (IoU 0,42–0,46).
- **Đỉnh chưa gom cụm phía ảnh nhỏ** lại cho kết quả tốt hơn ở cả ba cách, như ở các lượt trước.
- **Chi phí:** không cần dựng đỉnh trên ảnh R (tiết kiệm 367 giây); cắt và xử lý 24 ảnh nhỏ mất 59 giây so với 475 giây cho 275 ảnh nhỏ.

## 4. Giới hạn

- Cùng nguồn: ảnh R nhiều khả năng ghép từ chính 48 ảnh query.
- Tỉ lệ và góc của ảnh query lấy từ so khớp ảnh có GPS khoanh vùng; vùng thật cũng từ so khớp ảnh.
- Bước 152 px được chọn sau khi xem IoU tốt nhất có thể đạt của 48 ảnh query (chưa có matching lúc đó); ngưỡng 0,5 vẫn là lựa chọn.
- Cắt một cột dọc dải là vì dải rừng chỉ rộng khoảng một ảnh query; bản đồ rộng hơn sẽ cần nhiều cột.

## 5. Lệnh chạy và output

```powershell
$data = '../Dataset/Rung_Sac'
$reg = 'experiments/rung_sac/runs/localization/query_registration/run'
.venv312/Scripts/python.exe -B -m experiments.rung_sac.tile_gallery --reference "$data/Rung_Sac_demo.png" --calibration "$reg/calibration.json" --registration "$reg/registration.csv"
.venv312/Scripts/python.exe -B -m experiments.rung_sac.tile_retrieval --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --gallery experiments/rung_sac/runs/database/tile_gallery_stride_152px/run --registration "$reg/registration.csv"
```

| Step | Folder (under `experiments/rung_sac/runs/`, ignored by Git) | Main files |
|---|---|---|
| Tiles | `database/tile_gallery_stride_152px/run/` | `gallery.npz`, `gallery.csv`, `query_ceiling.csv`, `overview.png`, `contact_sheet_1.png`, `tiles/tile_00.png` – `tile_23.png` |
| Matching | `localization/tile_retrieval/run/` | `inference/similarity.npz`, `prediction_manifest.json` |
| Scoring | `localization/tile_retrieval/run/evaluation/run/` | `metrics.json`, `per_query.csv`, `report.md`, `curves.png` |
