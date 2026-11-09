# Rừng Sác — so sánh R = 60 px và R = 80 px

Hai lượt dùng cùng 48 ảnh, `τ_s = 20 px`, lưới khoảng 0,20 m/pixel, bốn góc xoay và trọng số khoảng cách `1 / 0,5`. Chỉ đổi bán kính descriptor trên cả query và tham chiếu. Bán kính 60 px tương đương khoảng 12 m. Sai số tâm là khoảng cách ngang từ tâm khung dự đoán đến GPS camera. Ngưỡng đánh giá chính là **20 m**.

| Chỉ số | R = 60 px | R = 80 px |
|---|---:|---:|
| Đỉnh tham chiếu đủ đĩa trước CC medoid | 411 | 365 |
| Descriptor tham chiếu khác 0 | 244 | 217 |
| Descriptor query khác 0, min–max (trung vị) | 22–50 (36,5) | 16–40 (29,5) |
| Tâm ≤ 10 m | 0/48 (0%) | 4/48 (8,3%) |
| **Tâm ≤ 20 m** | **6/48 (12,5%)** | **11/48 (22,9%)** |
| Tâm ≤ 50 m | 9/48 (18,8%) | 14/48 (29,2%) |
| Sai số trung bình | 242,49 m | 154,10 m |
| Sai số trung vị | 214,61 m | 102,24 m |
| P90 sai số | 514,99 m | 415,29 m |

Ở ngưỡng 20 m, R = 60 px đưa thêm 3 ảnh vào nhóm thành công và làm 8 ảnh rời nhóm này. Xét từng ảnh, sai số giảm ở 14 ảnh, bằng nhau ở 1 ảnh và tăng ở 33 ảnh. Cả 48 ảnh đều có dự đoán duy nhất. Kết quả trên bộ này ưu tiên R = 80 px theo tiêu chí sai số tâm. Ở R = 60 px, ảnh có sai số thấp nhất là `DJI_0322.JPG` (10,61 m).

## Tệp và kiểm chứng

- Database ở `experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/tau_s_20px_R_60px/run/`. Có 331 hull, 555 đỉnh thô và 244 descriptor 128D khác 0. SHA-256 của NPZ là `d1b21eae25f17c422ece523de88aefd6bf95e32320f7074b1f44fd7ea0c817ab`.
- Matching và kết quả ở `experiments/algo_1/testing/08_localization/runs/trials/rung_sac/tau_s_20px_R_60px/run/`. Bảng từng ảnh và 48 hình khung nằm dưới `footprints/run/`, cùng biểu đồ `radius_comparison.png`. SHA-256 của `center_errors.csv` là `d19772beeeba8b255aa4da7fd55ec031941c0faad36b4a09258e3c9c51fb7300`.
- Xác minh 48 dự đoán trước khi đọc GPS. Hash các ảnh query, geotag bản đồ và cấu hình matching khớp lượt 80 px. Kiểm tra hash đầu ra và ID các match. Có 88 test đạt trên checkout sạch.
