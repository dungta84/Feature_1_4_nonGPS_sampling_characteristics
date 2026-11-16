# Rừng Sác: gallery ảnh nhỏ trên database Otsu mới (2026-11-16, tạm dừng)

Trạng thái: **đã cắt ảnh nhỏ, chưa chạy matching.** Hướng này tạm dừng ngày 2026-11-16 để triển khai hướng khác. Output được giữ nguyên để dùng lại.

## Đã làm

- Database mặc định `runs/database/tau_s_20px_R_80px_valid_otsu/run` (Otsu trên pixel hợp lệ, ngưỡng 12,99, τ_s = 20 px, R = 80 px): 275 đỉnh. Dựng lại ở `run_2` cho kết quả giống hệt từng byte.
- 275 ảnh nhỏ, tâm tại 275 đỉnh đó, cùng canvas và mặt nạ với ảnh query đã hiệu chỉnh (tỉ lệ 0,775, góc 190,95°, canvas 457 × 376 px, 122.938 pixel ảnh). Mỗi ảnh nhỏ được xử lý lại từ đầu như ảnh query. Không ảnh nào lỗi; thời gian 475 giây (4 tiến trình, gồm lưới dày 36.483 nút).

| Per image, min – median – max | Crops (275) | Queries (48) |
|---|---:|---:|
| Otsu threshold | 12.0 – 13.1 – 14.1 | 12.1 – 14.0 |
| Canopy hulls | 120 – 156 – 205 | 178 – 196 – 213 |
| Vertices with a full disk, before clustering | 33 – 72 – 124 | 83 – 109 – 130 |
| Vertices after CC medoid | 4 – 10 – 22 | 4 – 13 – 20 |
| Valid fraction of the footprint | 0.65 – 0.82 – 1.00 | 1.00 |

Tổng: 20.223 đỉnh đủ đĩa, 2.918 CC medoid.

## Đỉnh tâm có xuất hiện lại khi tính trên ảnh nhỏ không

| Nearest recomputed vertex to the crop centre | Median distance | ≤ 1 px | ≤ 5 px (1 m) |
|---|---:|---:|---:|
| Any vertex, before clustering | 1.2 px | 126/275 | 229/275 |
| CC medoids only | 15.3 px | 61/275 | 99/275 |

Trước khi gom cụm, tính lại trên ảnh nhỏ tìm lại gần đúng đỉnh của ảnh R. Sau CC medoid, đỉnh đại diện thường đổi vì chuỗi nối của cụm bị đứt ở mép ảnh nhỏ.

## Chi phí

| Step | Recorded time |
|---|---:|
| Image R database (GVD search on the whole map) | 367 s |
| Cutting and re-describing 275 crops, plus the dense field | 475 s |
| Algorithm 1, 48 queries against the 275 database vertices directly | 14.5 s |

Theo diện tích N của ảnh R (48 ảnh query cố định), cả quy trình gần như O(N): dựng database O(N), gallery O(k·N) với k ≈ 11 là số ảnh nhỏ chồng lên một điểm (C·p ≈ 47 triệu pixel so với N ≈ 4,4 triệu), xử lý query O(Q·n), matching O(Q · v_q · V_g · D). Hai phần bậc hai: matching thành O(N²) nếu số query tăng theo diện tích; gom cụm CC medoid là O(V²) vì code tạo ma trận khoảng cách đầy đủ (V = 2.686).

Trong luồng ảnh nhỏ, đỉnh Voronoi của ảnh R chỉ dùng để đặt tâm ảnh nhỏ, rồi mọi đỉnh được tính lại. Đề xuất chưa làm: so gallery tâm tại đỉnh với gallery tâm theo lưới đều cùng số ảnh (bước khoảng 76 px = 15 m); nếu lưới không kém thì bỏ bước dựng đỉnh trên ảnh R cho luồng này.

## Output (Git bỏ qua)

- Gallery: `runs/database/crop_gallery_tau_s_20px_R_80px/run/` (`gallery.npz`, `gallery.csv`, `summary.json`).
- Hình: `runs/database/crop_gallery_figures/run/` (`overview.png`, `contact_sheet_1.png` – `contact_sheet_7.png`).
- Đĩa descriptor của 275 đỉnh: `runs/database/reference_descriptor_regions/run_4/`.
- So sánh Otsu cũ và mới: `runs/database/otsu_comparison/run_3/` (`otsu_comparison.png`, `otsu_old.png`, `otsu_new.png`).

## Chạy tiếp khi quay lại

```powershell
$data = '../Dataset/Rung_Sac'
$db = 'experiments/rung_sac/runs/database/tau_s_20px_R_80px_valid_otsu/run'
$reg = 'experiments/rung_sac/runs/localization/query_registration/run'
$gallery = 'experiments/rung_sac/runs/database/crop_gallery_tau_s_20px_R_80px/run'
.venv312/Scripts/python.exe -B -m experiments.rung_sac.crop_retrieval --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --database $db --gallery $gallery --calibration "$reg/calibration.json"
```

Không truyền `--baseline`: nó so hàng `legacy` với kết quả đã đóng băng của database cũ 217 đỉnh nên sẽ báo sai. Sau đó chấm bằng `evaluate_retrieval` và vẽ ca sai bằng `r1_failure_figures` như trong [README](README.md).
