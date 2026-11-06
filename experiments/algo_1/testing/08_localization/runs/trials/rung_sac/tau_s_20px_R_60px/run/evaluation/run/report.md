# Rừng Sác — matching Feature 4 với R = 60 px

Matching trên 48 ảnh DJI dùng bốn hướng xoay CCW và khoảng cách Euclidean có trọng số 1 / 0,5. Sai số proxy là khoảng cách ngang từ đỉnh tham chiếu được chọn đến GPS camera. Tỉ lệ query ước tính từ cao độ tương đối và góc nhìn. Tâm ảnh hiệu chỉnh chưa được xác định.

| τ_s | Vị trí hợp lệ | Success@10 m | Success@20 m | Success@50 m | Median / P90 mọi ảnh (m) |
|---:|---:|---:|---:|---:|---:|
| 20 px | 48/48 | 0/48 | 2/48 | 7/48 | 200.80 / 511.29 |

| τ_s | Lỗi | Median / P90 hữu hạn (m) | Xếp hạng median / P90 (ms/query) |
|---:|---:|---:|---:|
| 20 px | 0 | 200.80 / 511.29 | 50.88 / 71.68 |

Thời gian suy luận là 127.0 giây. Các lượt không có vị trí hợp lệ tính sai số ∞ trong bảng mọi ảnh. DEM dùng để hiển thị vị trí qua WGS 84.
