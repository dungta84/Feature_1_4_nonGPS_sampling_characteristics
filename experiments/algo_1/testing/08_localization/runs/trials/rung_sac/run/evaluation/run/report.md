# Rừng Sác — matching Feature 4 với R = 80 px

Hai cặp đồng ngưỡng dùng cùng 48 ảnh DJI, bốn hướng xoay CCW và khoảng cách Euclidean có trọng số 1 / 0,5. Sai số proxy là khoảng cách ngang từ đỉnh tham chiếu được chọn đến GPS camera. Tỉ lệ query ước tính từ cao độ tương đối và góc nhìn. Tâm ảnh hiệu chỉnh chưa được xác định.

| τ_s | Vị trí hợp lệ | Success@10 m | Success@20 m | Success@50 m | Median / P90 mọi ảnh (m) |
|---:|---:|---:|---:|---:|---:|
| 20 px | 48/48 | 1/48 | 6/48 | 16/48 | 95.23 / 399.48 |
| 40 px | 48/48 | 0/48 | 2/48 | 7/48 | 234.83 / 561.54 |

| τ_s | Lỗi | Median / P90 hữu hạn (m) | Xếp hạng median / P90 (ms/query) |
|---:|---:|---:|---:|
| 20 px | 0 | 95.23 / 399.48 | 36.62 / 54.95 |
| 40 px | 0 | 234.83 / 561.54 | 0.83 / 1.06 |

Thời gian chạy hai cấu hình chung là 127.2 giây. Các lượt không có vị trí hợp lệ tính sai số ∞ trong bảng mọi ảnh. DEM dùng để hiển thị vị trí qua WGS 84.
