# HSV + crowns, 2026-10-14

Đã chạy riêng HSV + watershed (`veg_feature="hsv", region_mode="crowns"`) bằng môi trường `.venv312`, tái sử dụng segmentation production và audit Phase 01-03. Không tính GVD hoặc các bước phía sau, không đổi thuật toán production.

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_03_compact_sets/code/run_hsv_crowns.py
```

Lượt mới: `testing/phase_03_compact_sets/runs/segmentation_comparison/sources/hsv_crowns/`. Không sửa lượt lịch sử. Command trả exit code 1 vì kiểm tra canopy coverage FAIL, không phải lỗi thực thi.

Ảnh gốc `examples/rung-ngap-man-can-gio-viviu-14.jpg`, 876 × 1095 × 3 RGB, không resize. GSD 0,10 m/pixel là giả định, không phải ground truth. `figures/input.jpg` là bản sao byte-identical của JPEG nguồn; `figures/input_rgb.png` lưu RGB đã decode không mất thêm dữ liệu. Cả hai đều nằm cùng các hình kết quả trong `figures/`.

| Kết quả | HSV + crowns |
|---|---:|
| Canopy pixels | 562288 |
| Labelled pixels | 562086 |
| Canopy pixels chưa có label | **202** |
| Original labels / compact sets | 99 / 99 |
| Pixel bị loại khi tách vùng chạm nhau | 6137 |
| Diện tích pixel bị loại, m² giả định | 61,37 |
| Polygon area trước / sau, m² | 5620,365 / 5558,990 |
| Polygon area loss, m² | 61,375 |
| Pair checks / intersections | 4851 / 0 |
| Minimum gap, m | 0,070710678 |
| Holes / multi-component regions | 0 / 1 |
| Phase 01 / 02 / 03 | PASS / **FAIL coverage** / PASS |

Φ hữu hạn trong [1,4391544474391852e-25; 0,9999988568804911]; g hữu hạn trong [0;1]. Dimensions khớp ảnh input, không có label trên background. Hai canopy components có pixel chưa được gán label (IDs 1 và 10 trong 8-connected mask), trong đó component 10 hoàn toàn chưa có label. IDs của 99 compact sets được giữ nguyên; tất cả nonempty, valid, closed, nằm trong Ω và pairwise disjoint. Một region gồm nhiều components, được giữ dưới cùng parent ID. GeoJSON đã round-trip kiểm tra.

HSV lấy từ RGB Gaussian sigma=(1,1,0) pixel. Với sigmoid(z)=1/(1+exp(-z)):

```text
Phi = sigmoid((S-0.30)/0.03)
    * sigmoid((H_degrees-55)/4)
    * sigmoid((170-H_degrees)/4)
initial_canopy = Phi > 0.5
```

Không dùng Lab/Otsu. Appearance g, morphology, watershed và polygon conversion dùng defaults production không đổi; toàn bộ parameters nằm trong metrics JSON. Các field choices là lựa chọn implementation, khác ví dụ Section 4.2 của NEW manuscript; đây chỉ là kiểm tra Algorithm 1 line 1. Chưa có semantic ground truth, đo GSD hoặc georeference độc lập. Chưa chấp nhận handoff Phase 04 do canopy coverage FAIL.

## Mở output

- [Input JPEG](../phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/figures/input.jpg)
- [Hình so sánh input / labels / compact sets](../phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/figures/hsv_crowns_comparison.png)
- [HSV + crowns overlay](../phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/figures/hsv_crowns.png)
- [Compact sets overlay](../phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/figures/compact_sets_hsv_crowns.png)
- [Summary](../phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/summary.md)

Metrics, GeoJSON, NPZ và log đi cùng lượt chạy. Các hình đã kiểm tra trực quan; file input đối chiếu hash/RGB thành công. Dependency phát sinh scikit-image/NumPy deprecation warning, không làm dừng chạy. Tests đã thêm HSV + crowns vào audit geometry và expected-failure canopy coverage; expected failure không làm phase PASS.

Regression: **32 passed, 2 xfailed, 0 unexpected failures**, 6 dependency warnings. Hai expected failures là canopy coverage của Lab + crowns và HSV + crowns. Evidence: `experiments/regression/runs/run_562cfcf10c/`; bản sao execution evidence trong `metrics/regression_results.json` của lượt mới.
