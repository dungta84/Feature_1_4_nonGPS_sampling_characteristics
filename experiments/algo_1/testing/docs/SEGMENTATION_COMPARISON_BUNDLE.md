# Segmentation comparison

Theo yêu cầu ngày 2026-10-14, hai lượt nguồn và hình tổng hợp được gom vào một folder:

```text
testing/phase_03_compact_sets/runs/segmentation_comparison/
  README.md
  figures/                         hình tổng quan, hình 4 ô, input
  metrics/                         bảng so sánh và provenance
  logs/
  summary.md
  sources/
    baseline/                      run_20261011_114057_5157
    hsv_crowns/                    run_20261014_220330_693067_hsv_crowns
```

Các folder cũ bên ngoài đã được bỏ bằng cách di chuyển vào bundle, không bỏ dữ liệu. Cả 41 file giữ nguyên SHA-256; xem [manifest](SEGMENTATION_BUNDLE_RELOCATION.json). Đường dẫn trong execution logs/provenance lịch sử giữ nguyên để phản ánh thời điểm thực thi. Các script và link hiện tại được cập nhật sang vị trí mới. Tên ngắn trong `sources/` tránh giới hạn đường dẫn Windows.

- [Tổng quan: input + bốn phương pháp + số liệu](../phase_03_compact_sets/runs/trials/segmentation_comparison/figures/segmentation_overview.png)
- [Hình so sánh 4 ô](../phase_03_compact_sets/runs/trials/segmentation_comparison/figures/four_segmentations_comparison.png)
- [HSV crowns summary](../phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/summary.md)

## Câu hỏi: Vì sao HSV + crowns bị FAIL ở Phase 02 dù tạo được 99 vùng?

Kiểm tra Phase 02 yêu cầu `canopy_mask == (instance_labels > 0)` trên toàn ảnh. Mask có **562288 pixels**, nhưng chỉ **562086 pixels** được gán label; **202 pixels** vẫn có label 0 nên check `canopy_equals_positive_labels` là false. Do đó Phase 02 FAIL, không phải chương trình crash hoặc trường Φ/g không hợp lệ.

Đọc NPZ đã lưu cho thấy 202 pixels thuộc hai thành phần canopy theo **4-connectivity**, kích thước **18 và 184 pixels**, đều không nhận label. Watershed hiện dùng 4-connectivity, còn cleaning/component reporting dùng 8-connectivity. Marker generation không bảo đảm seed còn lại trong mọi thành phần mà watershed cần phủ; một phần mask có thể không được watershed gán label. Chưa thay thuật toán hoặc điều chỉnh mask để ép PASS.

Các checks kích thước, Φ hữu hạn trong [0,1], g hữu hạn và không âm đều PASS. Phase 03 PASS: 99 compact sets nonempty, valid, closed và pairwise disjoint, giữ original IDs. Compact sets hợp lệ không tự đảm bảo toàn bộ canopy mask đã được gán label.

Đây là tiêu chí kiểm tra coverage của experiment; không có ground truth để kết luận semantic segmentation sai ở các pixels đó. Không đổi kết quả lịch sử khi gom folder.
