# Rừng Vi Vu (Cần Giờ) — định vị Feature 4

Dataset: `C:\TuanNghia\Work\IVS\UAVSeg\Dataset\Can_Gio\`. Reference R = `rung-ngap-man-can-gio-viviu-14.jpg`
(876 × 1095 px). 16 query trong `queries/` là các ô 233 × 299 px cắt thẳng từ R (JPEG q95), cùng tỉ lệ, không xoay.
Ground truth là hình chữ nhật cắt trong `metadata/queries.csv`; tâm GT = `x + 233/2, y + 299/2`.

Tham số: `tau_s = 80 px`, `R = 80 px`, `lambda_g = 1`, `lambda_a = 0.5`, top-5, chỉ góc 0° ([localization.json](localization.json)).
Toàn bộ thuật toán dùng `core`, không viết lại.

## Chạy (từ gốc repo)

```powershell
$data = 'C:/TuanNghia/Work/IVS/UAVSeg/Dataset/Can_Gio'
$cfg = 'experiments/rungvivu/tau_s_80px_R_80px/config.json'
.venv312/Scripts/python.exe -B -m experiments.rungvivu.build_database --reference "$data/rung-ngap-man-can-gio-viviu-14.jpg" --config $cfg
.venv312/Scripts/python.exe -B -m experiments.rungvivu.localize_queries --queries "$data/queries" --database <database run> --config $cfg
.venv312/Scripts/python.exe -B -m experiments.rungvivu.evaluate_localization --run <localization run> --queries "$data/queries" --ground-truth "$data/metadata/queries.csv"
```

Giống `rung_sac`: bước 2 chỉ đọc file ảnh query (không mở CSV ground truth) và đóng băng dự đoán bằng hash;
bước 3 kiểm hash rồi mới đọc ground truth và chấm bằng `core.evaluation.evaluate_crop`.

## Database được dựng thế nào

`core.run_pipeline` trên R: Lab + Otsu tách tán (GSD giả định 0,1 m/px) → 106 convex hull (không EDT) →
171 đỉnh GVD (`core.hull_distance`, lưới 2/1/0,5 px, kiểm hình học `core.filter.revalidate`) → gom CC medoid ở
`tau_s = 80 px` còn 21 điểm → descriptor 128D (4 vòng × 16 sector, R = 80 px, Φ = ExG, g = xám).

Lọc:
- **Không** dùng mặt nạ sông/nước. Compact set chỉ là tán cây nên đỉnh GVD vẫn có thể nằm trên sông.
- Descriptor bằng 0 hoặc gần 0 (tổng `W_geom` ≤ 1% diện tích đĩa πR²) bị `core.run_descriptor` loại trước khi ghi database.
  Lượt `database/run_2` loại 1 điểm (ID 26, trên sông) còn 20; lượt `database/run` dựng trước khi có bộ lọc, giữ 21.
- Đĩa bị cắt bởi mép ảnh được giữ (chính sách disk-intersect-image của `core`); 5/21 điểm như vậy.

Chi tiết: `runs/tau_s_80px_R_80px/database/<run>/summary.json`.

## Kết quả (16 query, sai số tâm ảnh, pixel trên R)

| Lượt | Database | Dự đoán | ≤ 10 px | ≤ 25 px | ≤ 50 px | Trung vị | Trung bình | P90 | Max |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `evaluation/run` (không lọc) | 21 điểm | 16/16 | 7 | 7 | 7 | 66,2 | 135,2 | 346,4 | 459,9 |
| `evaluation_dropzero/run` (bỏ descriptor = 0 lúc khớp) | 21 điểm | 16/16 | 7 | 7 | 7 | 66,2 | 135,2 | 346,4 | 459,9 |
| `evaluation/run_2` (lọc gần 0 trong core) | 20 điểm | 16/16 | 7 | 7 | 7 | 66,2 | 137,3 | 346,4 | 459,9 |

Không query nào thất bại hay hòa tuyệt đối. 7 query đúng (≤ 5,3 px): 004, 007, 008, 009, 010, 012, 015.
9 query sai 55–460 px; đa số chỉ có 1 descriptor trên query vì đĩa R = 80 px chiếm gần hết ô 233 × 299.

Mỗi query: `per_query/<query>/` (output của `core.run_localization`), `evaluation/<run>/per_query.csv`
(vị trí dự đoán, ground truth, sai số) và `evaluation/<run>/figures/<query>.png` (xanh lá = ground truth,
đỏ = dự đoán, sao vàng = điểm tham chiếu được khớp). Tổng quan: `figures/overview.png`.

Giới hạn: query cắt từ chính R nên không chứng minh độ chính xác bay thật; GSD chưa biết nên sai số chỉ báo bằng pixel.
