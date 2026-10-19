# So sánh các thuật toán segmentation

- [Hình tổng quan có input và bảng số liệu](figures/segmentation_overview.png)
- [Đối chiếu bốn phương pháp](figures/four_segmentations_comparison.png)
- [Summary](summary.md)
- [Audit ba phương pháp cũ](sources/baseline/metrics/audit.json)
- [Kết quả HSV + crowns](sources/hsv_crowns/summary.md)
- [Giải thích HSV Phase 02 FAIL và cấu trúc folder](../../../docs/SEGMENTATION_COMPARISON_BUNDLE.md)

`sources/baseline/` giữ dữ liệu của `run_20261011_114057_5157`; `sources/hsv_crowns/` giữ dữ liệu của `run_20261014_220330_693067_hsv_crowns`. Các folder cũ bên ngoài đã chuyển vào đây, nội dung giữ nguyên.

HSV + crowns có 99 compact sets hợp lệ nhưng 202 canopy pixels chưa được gán label (18 + 184 pixels theo 4-connectivity). Vì vậy check full-mask coverage FAIL ở Phase 02; Phase 03 vẫn PASS. Xem báo cáo giải thích chi tiết ở link trên.
