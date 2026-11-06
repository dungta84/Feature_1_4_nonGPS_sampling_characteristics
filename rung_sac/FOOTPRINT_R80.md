# Rừng Sác — phác thảo query và đo sai số tâm

Dùng lại 96 cặp top 1 của [lượt matching](LOCALIZATION_R80.md). Với mỗi cặp, giữ góc xoay đã chọn, giữ tỉ lệ ước tính trên lưới khoảng 0,20 m/pixel, rồi tịnh tiến cả hình chữ nhật query để hai đỉnh khớp trùng nhau. Phép tịnh tiến áp dụng cho tâm và bốn góc. Khung có thể đi qua phần trắng ngoài vùng phủ của orthomosaic.

Sai số là khoảng cách ngang từ **tâm khung dự đoán** đến **GPS camera**. Tọa độ khung được lưu và xác minh hash trước khi đọc GPS. GPS camera là mốc thực địa gần đúng cho tâm ở góc chụp gần thẳng xuống. Bộ dữ liệu chưa có bốn góc vùng phủ thực để chấm độ trùng của khung.

| τ_s | Tâm ≤ 10 m | Tâm ≤ 20 m | Tâm ≤ 50 m | Median | P90 |
|---:|---:|---:|---:|---:|---:|
| 20 px | 4/48 (8,3%) | 11/48 (22,9%) | 14/48 (29,2%) | 102,24 m | 415,29 m |
| 40 px | 1/48 (2,1%) | 2/48 (4,2%) | 7/48 (14,6%) | 245,79 m | 562,80 m |

Ví dụ `DJI_0303.JPG` với `τ_s = 20 px` có sai số tâm 3,94 m. `DJI_0288.JPG` ở cùng cấu hình có sai số 485,68 m. Hai khung minh họa trường hợp tâm nằm gần GPS và trường hợp chọn nhầm vùng trên bản đồ.

Lượt có hình hoàn chỉnh nằm tại `experiments/algo_1/testing/08_localization/runs/trials/rung_sac/run/footprints/run_2/`. Thư mục có 96 hình trong `figures/`, bảng `center_errors.csv`, chỉ số `metrics.json` và tọa độ bốn góc trong `footprints.jsonl`. Đã kiểm tra rằng khung của cả 96 dự đoán có đúng kích thước sau xoay và đặt đỉnh query trùng với đỉnh tham chiếu.
