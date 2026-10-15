# Đối chiếu ConvexHull và RDP

Ngày đối chiếu: 2026-10-09  
ConvexHull run: `results/ConvexHull/run_2026_10_09_01/`  
RDP run: `results/RDP/run_2026_10_09_02/`  
Comparison: `results/Comparison/run_2026_10_09_02/`

## Phạm vi

Hai thuật toán chạy độc lập trên cùng GeoJSON gốc gồm 106 vùng, 8.205 đỉnh và cùng hash SHA-256 `f30c79114ee490789b669fa70e4abbfd1dc450e7b2280d56b57ad30d9c5c4f52`. GSD giả định là 0,10 m/pixel. So sánh hình dạng, giảm đỉnh, validity, quan hệ vùng và timing native; không đánh giá candidate hay độ ổn định Voronoi.

## Kết quả

| Phương pháp | Đỉnh sau raw | Giảm đỉnh | Diện tích tổng đổi | IoU median | Hausdorff median (m) | Raw overlap/contact | Guarded khôi phục |
|---|---:|---:|---:|---:|---:|---:|---:|
| ConvexHull | 1.727 | 78,95% | +13,52% | 0,8945 | 0,8192 | 64 / 1 | 74 |
| RDP 0 px | 8.205 | 0,00% | ~0,00% | 1,0000 | ~0 | 0 / 0 | 0 |
| RDP 0,5 px | 4.878 | 40,55% | -0,08% | 0,9916 | 0,0496 | 0 / 0 | 0 |
| RDP 1 px | 2.728 | 66,75% | -0,10% | 0,9786 | 0,0949 | 0 / 0 | 0 |
| RDP 2 px | 1.756 | 78,60% | -0,27% | 0,9616 | 0,1822 | 3 / 0 | 6 |
| RDP 3 px | 1.332 | 83,77% | -1,05% | 0,9377 | 0,2656 | 6 / 0 | 11 |
| RDP 5 px | 936 | 88,59% | -1,55% | 0,9019 | 0,4389 | 16 / 0 | 29 |

Hausdorff là GEOS discrete boundary Hausdorff, densify từng đoạn 0,25. Overlap là cặp có diện tích giao dương; contact là giao chỉ ở biên. Không đồng nhất guarded với raw output.

## Nhận xét

- ConvexHull đạt giảm đỉnh gần RDP 2 px nhưng làm diện tích tổng tăng 13,52%, median IoU thấp hơn và gây 64 cặp overlap cùng 1 contact. Guarded phải khôi phục 74/106 vùng, nên hiệu quả giảm đỉnh của biến thể guarded thấp hơn raw.
- RDP 0,5–1 px giữ hình dạng tốt hơn rõ rệt trong dữ liệu này và không tạo overlap/contact raw; 1 px giảm khoảng 66,75% số đỉnh với median IoU 0,9786.
- RDP 2 px gần mức giảm đỉnh của ConvexHull raw, nhưng bắt đầu xuất hiện overlap. Khi epsilon tăng lên 3–5 px, số đỉnh thấp hơn nữa nhưng Hausdorff, diện tích khác biệt, overlap và số vùng khôi phục đều tăng.
- Median native algorithm time của RDP trong run này thấp hơn ConvexHull, nhưng khác biệt này chỉ thuộc cách đo native backend, không thể suy ra tổng thời gian pipeline hay hiệu năng Voronoi.
- Với mục tiêu giữ hình dạng và duy trì các vùng rời nhau, các mức RDP 0,5–1 px là các điểm đánh đổi thuận lợi nhất trong sweep hiện tại. Chọn mức dùng thực tế cần xét thêm yêu cầu downstream và kiểm tra trên dữ liệu khác.

## Hình và dữ liệu tái lập

- Bảng CSV/JSON: `../results/Comparison/run_2026_10_09_02/metrics/comparison.csv` và `comparison.json`.
- Overview so sánh chỉ số: `../results/Comparison/run_2026_10_09_02/figures/summary.png`.
- Hình đối chiếu từng vùng: `../results/Comparison/run_2026_10_09_02/figures/region_001_comparison.png` đến `region_106_comparison.png`.
- Hình RDP theo từng epsilon: `../results/RDP/run_2026_10_09_02/figures/epsilon_*/`.
- Hình ConvexHull: `../results/ConvexHull/run_2026_10_09_01/figures/convex_hull/`.
- Manifest comparison ghi hash manifest của hai run và hash output comparison.

Tái lập RDP bằng lệnh trong `RDP/EXPERIMENT_PROTOCOL.md`; tái lập comparison bằng:

```powershell
.venv312\Scripts\python.exe -m uav_rdp_experiment.compare `
  --hull-run experiments\polygon_boundary_preprocessing\results\ConvexHull\run_2026_10_09_01 `
  --rdp-run experiments\polygon_boundary_preprocessing\results\RDP\run_2026_10_09_02 `
  --out experiments\polygon_boundary_preprocessing\results\Comparison\<new-run-id>
```

## Giới hạn

Kết quả là một thí nghiệm hình dạng trên bản xuất polygon hiện có với GSD giả định, không phải đánh giá định vị địa lý. Guarded output chỉ là biến thể bảo vệ tính rời nhau bằng cách hoàn nguyên polygon gốc. Không chạy segmentation, engine Voronoi, candidate generation hay đánh giá stability trong lượt này.
