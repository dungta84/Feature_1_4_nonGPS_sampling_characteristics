# So sánh 4 phương pháp segmentation

Ngày 2026-10-14, tổng hợp trực tiếp từ hai lượt được yêu cầu:

- `run_20261011_114057_5157`: HSV components, Lab components, Lab crowns.
- `run_20261014_220330_693067_hsv_crowns`: HSV crowns.

Ảnh input của hai lượt trùng SHA-256, 876 × 1095 RGB; dùng cùng hệ tọa độ, tỷ lệ và GSD giả định 0,10 m/pixel. Không chạy lại segmentation, GVD hoặc các thuật toán sau; không thay đổi source runs.

## Hình dùng cho báo cáo

- [Tổng quan: input + 4 phương pháp + bảng số liệu](../phase_03_compact_sets/runs/run_20261014_221051_783415_four_segmentations/figures/segmentation_overview.png): 3600 × 3000 px, 200 dpi.
- [Đối chiếu 4 ô](../phase_03_compact_sets/runs/run_20261014_221051_783415_four_segmentations/figures/four_segmentations_comparison.png): 2800 × 3600 px, 200 dpi.
- [Summary và số liệu nguồn](../phase_03_compact_sets/runs/run_20261014_221051_783415_four_segmentations/summary.md).

Tất cả overlays vẽ lại từ **GeoJSON compact sets sau tách vùng chạm nhau**. Màu bán trong suốt đánh dấu vùng; trắng là biên ngoài, hồng là lỗ, số là original region ID. IDs chỉ có ý nghĩa trong từng phương pháp, không phải correspondence giữa phương pháp. Không lấy trực tiếp hình audit cũ có đường GVD để trộn với segmentation overlay mới.

| Phương pháp | Số vùng | Mask canopy / ảnh | Chưa gán label trước tách | Pixel bị loại khi tách | Mask còn giữ sau tách |
|---|---:|---:|---:|---:|---:|
| HSV + Components | 24 | 58,62% | 0 | 0 | 100% |
| HSV + Crowns | 99 | 58,62% | 202 | 6137 | 98,8726% |
| Lab/Otsu + Components | 39 | 52,83% | 0 | 0 | 100% |
| Lab/Otsu + Crowns | 106 | 52,83% | 1158 | 6729 | 98,4437% |

Quan sát ở ảnh này: HSV cho canopy mask lớn hơn Lab; watershed chia mask thành nhiều vùng hơn connected components. Hai cấu hình crowns còn pixel chưa có label. Các số liệu này mô tả output; không xếp hạng độ chính xác semantic segmentation vì chưa có ground truth độc lập. Missing labels và pixel mất do tách vùng là hai lượng khác nhau.

## Tái tạo và kiểm tra

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/compare_four_segmentations.py
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
```

Script tạo lượt mới trong `testing/phase_03_compact_sets/runs/`. Ảnh input nằm cùng output trong `figures/`. Metrics/provenance lưu đường dẫn và hash nguồn.

Kiểm tra PASS: shared input hash/dimensions; count và ID unique của cả 4 families; polygon validity, nonempty, containment và all-pair disjointness; tổng polygon area khớp metrics với tolerance 1e-8 m². Cả hai PNG đã được xem và điều chỉnh bố cục để không chồng tiêu đề. Đây là kiểm tra artifact và dữ liệu đã lưu; không chạy lại regression geometry vì không sửa thuật toán.
