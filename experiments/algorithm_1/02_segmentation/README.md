> **Phase 02: Segmentation và fields Φ, g.** Xem [contract](docs/CONTRACT.md), [code](code/), [config](configs/phase.json) và [phase index](../README.md). Algorithm 1 chưa được triển khai; script hiện có là baseline legacy.

2026-10-18: [Reusable phases 01-07, tau/R sweeps and configurable crop](../docs/REUSABLE_PIPELINE.md).

# So sánh segmentation hiện tại

Thí nghiệm gọi trực tiếp production functions, không thay đổi thuật toán:

- `hsv_components`: HSV + Connected Components.
- `lab_components`: Lab + Connected Components.
- `lab_watershed`: Lab + Watershed (`region_mode="crowns"` trong code).

Ảnh mặc định: `examples/rung-ngap-man-can-gio-viviu-14.jpg`.
GSD 0.10 m/px là giả định, không phải ground truth đo độc lập.

Chạy từ repository root:

```powershell
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/phase_02_segmentation/code/compare_segmentations.py
```

Mỗi lần chạy tạo thư mục mới trong `../testing/phase_02_segmentation/runs/`, không ghi đè kết quả cũ.
Trong mỗi run có ảnh gốc, hai ảnh comparison, ba method subfolders và metadata.
Mỗi method có overlay trực tiếp trên ảnh gốc, mask, labels, compact-set GeoJSON và parameters/metrics.
