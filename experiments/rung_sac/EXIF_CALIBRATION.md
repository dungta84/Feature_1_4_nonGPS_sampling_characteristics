# Rừng Sác: thay hiệu chỉnh có GPS bằng góc và tỉ lệ từ EXIF (2026-11-16)

τ_s = 20 px, R = 80 px, λg = 1, λa = 0,5, database Otsu trên pixel hợp lệ (275 đỉnh). Cùng script và cùng cách chấm với [VERTEX_LOCALIZATION.md](VERTEX_LOCALIZATION.md); chỉ đổi file hiệu chỉnh mà bước định vị đọc (`angle_ccw_deg`, `px_per_native_px`). Hình và bảng dùng tiếng Anh.

## 1. Câu hỏi

Hiệu chỉnh hiện tại (tỉ lệ 0,775, góc 190,95°) lấy từ so khớp NCC quanh GPS camera của 8 ảnh ([register_queries.py](register_queries.py)). Nếu thay bằng giá trị đọc từ EXIF của DJI thì kết quả còn bao nhiêu?

## 2. EXIF của 48 ảnh query

| Field | Min | Median | Max |
|---|---:|---:|---:|
| `FlightYawDegree` (compass/IMU heading) | 171.0 | 171.1 | 171.2 |
| `GimbalYawDegree` | 173.3 | 173.3 | 173.3 |
| Heading from NCC registration (360 − angle) | 168.8 | 169.3 | 169.3 |
| `RelativeAltitude` (m) | 69.9 | 69.9 | 70.0 |
| Registered scale relative to the EXIF footprint | 0.72 | 0.78 | 0.81 |

- Yaw của DJI tính theo chiều kim đồng hồ từ hướng Bắc; ảnh được xoay ngược chiều kim đồng hồ 360 − yaw để hướng Bắc lên trên. Flight yaw lệch khoảng 2° so với góc hiệu chỉnh, gimbal yaw lệch khoảng 4°. Gimbal yaw bằng nhau ở cả 48 ảnh, có vẻ là giá trị đặt chứ không phải đo.
- Tỉ lệ EXIF (cao độ tương đối 70 m, FOV 73,74°) cho vùng phủ 104,85 m, lớn hơn vùng phủ đo được khoảng 29 %. Cao độ gần như không đổi trong khi tỉ lệ đo được trôi 0,81 → 0,72 dọc tuyến, nên EXIF không giải thích được tỉ lệ thật.

## 3. Kết quả, 48 ảnh query

Vị trí = tâm ảnh ước lượng; sai số so với GPS camera. Mỗi góc EXIF là trung vị trên 48 ảnh (dao động ≤ 0,2°).

| Rotation (CCW) | Scale (px per native px) | GPS used | <= 10 m | <= 20 m | <= 50 m | Median (m) | P90 (m) |
|---|---|---|---:|---:|---:|---:|---:|
| Registered 190.95° | registered 0.1016 (0.775 × EXIF) | yes, both | 45/48 | 47/48 | 47/48 | 5.17 | 9.39 |
| **Flight yaw 188.90°** | registered 0.1016 | scale only | **40/48** | **44/48** | **44/48** | **5.14** | 10.78 |
| Registered 190.95° | EXIF 0.1311 | angle only | 21/48 | 25/48 | 32/48 | 14.36 | 326.98 |
| Gimbal yaw 186.70° | EXIF 0.1311 | no | 17/48 | 22/48 | 27/48 | 28.48 | 466.42 |
| Flight yaw 188.90° | EXIF 0.1311 | no | 16/48 | 19/48 | 25/48 | 42.89 | 549.39 |
| First pipeline (EXIF scale, 4 rotations), matched vertex | EXIF 0.1311 | no | 1/48 | 4/48 | 12/48 | 200.26 | 545.43 |

Trên 40 ảnh không dùng để hiệu chỉnh: flight yaw + tỉ lệ hiệu chỉnh đạt 33/40 trong 10 m (trung vị 5,14 m); flight yaw + tỉ lệ EXIF đạt 14/40 (trung vị 41,27 m).

Report đầy đủ từng biến thể (cả hai mốc chấm, cả cách lấy đỉnh): [figures/exif_calibration/](figures/exif_calibration/).

## 4. Nhận xét

- **Hướng lấy được từ la bàn.** Đổi góc hiệu chỉnh sang flight yaw (lệch khoảng 2°) chỉ làm giảm từ 45/48 xuống 40/48 trong 10 m; trung vị gần như không đổi. Ca sai xa tăng từ 1 lên 4 ảnh.
- **Tỉ lệ là bước còn phụ thuộc GPS.** Giữ góc hiệu chỉnh nhưng dùng tỉ lệ EXIF thì chỉ còn 21/48 trong 10 m; không dùng GPS ở cả hai (flight yaw + tỉ lệ EXIF) còn 16/48, tuy vẫn hơn hẳn pipeline đầu tiên (1/48).
- Với tỉ lệ EXIF, flight yaw không tốt hơn gimbal yaw (16 so với 17/48): khi tỉ lệ sai 29 %, sai khác 2° về góc không còn quyết định.

## 5. Giới hạn

- Một chuyến bay; ảnh R nhiều khả năng ghép từ chính các ảnh này.
- Tỉ lệ hiệu chỉnh 0,775 vẫn từ so khớp NCC có GPS khoanh vùng; cửa sổ dò góc của phép so khớp đó đặt quanh gimbal yaw.
- Chưa đo độ chịu sai theo góc và tỉ lệ một cách có hệ thống; chưa dò nhiều tỉ lệ khi matching.

## 6. Lệnh chạy và output

```powershell
$data = '../Dataset/Rung_Sac'
$reg = 'experiments/rung_sac/runs/localization/query_registration/run'
.venv312/Scripts/python.exe -B -m experiments.rung_sac.exif_calibration --queries "$data/Rung_Sac_Demo" --calibration "$reg/calibration.json"
# then, for each of the four JSON files written under runs/localization/exif_calibration/run/:
.venv312/Scripts/python.exe -B -m experiments.rung_sac.vertex_localization --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --calibration <variant>.json --registration "$reg/registration.csv"
```

| Variant | Run (under `runs/localization/vertex_localization_tau_s_20px_R_80px_valid_otsu/`, ignored by Git) |
|---|---|
| `exif_flight_yaw_exif_scale` | `run_2` |
| `exif_gimbal_yaw_exif_scale` | `run_3` |
| `exif_flight_yaw_calib_scale` | `run_4` |
| `calib_angle_exif_scale` | `run_5` |
