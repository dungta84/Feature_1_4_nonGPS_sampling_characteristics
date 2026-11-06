# Rừng Sác — database tham chiếu Feature 4

Mỗi cặp tham số có một thư mục riêng. `tau_s_px` là ngưỡng nối hai ứng viên khi gom cụm CC medoid. `radius_px` là bán kính tính descriptor quanh điểm đại diện. Cả hai tính theo **pixel trên lưới làm việc khoảng 0,20 m/pixel**. Cặp [`tau_s_80px_R_80px`](tau_s_80px_R_80px/) tương đương khoảng 16 m cho mỗi tham số. [Báo cáo lượt 80 px](tau_s_80px_R_80px/REPORT.md)

## Build

Chạy từ gốc repo bằng môi trường Python 3.12 của dự án. Đổi `--reference` nếu bộ dữ liệu nằm ở vị trí khác.

```powershell
.venv312/Scripts/python.exe -B -m rung_sac.build_database --reference ../Dataset/Rung_Sac/Rung_Sac_demo.png --config rung_sac/tau_s_80px_R_80px/config.json
```

Để thử cặp 40 px, tạo `rung_sac/tau_s_40px_R_40px/config.json` với `{"tau_s_px": 40, "radius_px": 40}` rồi đổi đường dẫn `--config`. Hai tham số nhận số nguyên dương và có thể khác nhau. Mỗi lượt chạy ghi vào thư mục mới như `experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/tau_s_80px_R_80px/run/` hoặc `run_2/`.

## Dữ liệu và kết quả

Lệnh giảm mẫu toàn orthomosaic bằng BOX và giữ các pixel làm việc có alpha sau giảm mẫu bằng 255. RGB ngoài vùng hợp lệ được đặt thành trắng khi chạy Lab/Otsu. Nhãn tán cây ngoài vùng hợp lệ được xóa trước khi tạo convex hull. Chỉ các đỉnh GVD có đủ pixel hợp lệ trong đĩa descriptor được đưa vào CC medoid. Backend GVD dùng lấy mẫu số ở `2 / 1 / 0,5 px` rồi tinh chỉnh nghiệm khoảng cách tới hull. Đường kính cụm CC có thể vượt `τ_s` do các điểm nối tiếp nhau.

- `database/` chứa database Algorithm 1. Tọa độ descriptor dùng gốc dưới trái của lưới làm việc. Vector thô 128D gồm hai khối hình học và diện mạo, mỗi khối 64 chiều.
- `candidate_coordinates.csv` nối `candidate_id` với tọa độ pixel gốc trên trái và kinh độ, vĩ độ WGS 84. Tọa độ pixel liên tục theo mép pixel, với tâm pixel đầu tiên ở `(0.5, 0.5)`.
- `summary.json` ghi thông số, số ứng viên theo từng bước và SHA-256. Đây là dấu hiệu hoàn thành toàn bộ lượt build.

Git lưu cấu hình, mã và báo cáo cho từng cặp. Ảnh, database và tệp kết quả trung gian nằm ngoài commit. Mốc này xây database tham chiếu, trước bước chạy query DJI và đánh giá sai số định vị.
