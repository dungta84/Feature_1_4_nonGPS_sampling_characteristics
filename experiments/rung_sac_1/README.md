# Rừng Sác demo 1 — 48 ảnh query trên server Linux (2026-11-21)

Dữ liệu: ảnh R `Dataset/Rung_Sac_1/Rung_Sac_demo.png` (dải hẹp, lưới làm việc 1159 × 3798 px ở 0,20 m/px, 1 593 768 pixel hợp lệ; 63,8 % lưới là NoData trắng) và 48 ảnh query `Dataset/Rung_Sac_1/Rung_Sac_Demo_1/DJI_0282–0329.JPG`. Đây là cùng bộ dữ liệu với [`rung_sac`](../rung_sac/README.md) (cùng SHA-256 ảnh R); thư mục này chạy lại pipeline của [`rung_sac_2`](../rung_sac_2/README.md) trên server Linux. Mã dùng lại hàm của `rung_sac` và `rung_sac_2`, không đổi thuật toán.

## Build database ([build_database.py](build_database.py), cấu hình [configs/pairs.json](configs/pairs.json))

Các bước như `rung_sac_2.build_database`, thêm bước 0:

0. **Pixel dùng được** = pixel hợp lệ theo alpha và không trắng (mọi kênh RGB ≥ 245). Bỏ trắng trước mọi ngưỡng Otsu, hull, sông, bờ và kiểm tra đĩa R. Với ảnh này không có pixel trắng nào trong mặt nạ alpha, nên bước 0 không đổi gì.
1. Ngưỡng tán cây Otsu Lab trên pixel dùng được: 12,99 (Otsu cả ảnh kể cả trắng là 6,94, không dùng); 2398 hull.
2. Đỉnh GVD bậc ba: 4625 đỉnh thô.
3. **Tắt xử lý sông** (`"river": false`). Lượt bật sông ([runs/logs/build_database.log](runs/logs/build_database.log)) tìm được 12 lõi rộng, bỏ 15 đỉnh trong lòng sông và không sinh đỉnh bờ nào (83 pixel bờ); database vẫn là 275 đỉnh đất. Database đang dùng `runs/database/run` là lượt tắt sông (`river_status: disabled_no_river`).
4. τ_s = 20 px, R = 80 px: 2686 đỉnh có đĩa R nằm trọn trên pixel dùng được, gom cụm CC medoid còn **275 đỉnh** (275 đất + 0 bờ), descriptor thô 128D, λg = 1, λa = 0,5. Cùng số đỉnh với database mặc định của `rung_sac` (Otsu trên pixel hợp lệ).

```bash
. /workspace/Feature4/.tools/activate.sh
python -B -m experiments.rung_sac_1.build_database --reference ../Dataset/Rung_Sac_1/Rung_Sac_demo.png
python -B -m experiments.rung_sac_1.vertex_figure     # hình mọi đỉnh Voronoi + cửa sổ phóng to
```

Output (Git bỏ qua): `runs/database/run/` với `tau_s_20px_R_80px/`, `figures/` (`candidates_before_support.png`, `tau_s_20px_R_80px.png`), `report.md`, `summary.json`. Đỉnh thô cache ở `runs/database/raw_vertices/`.

## Định vị 48 ảnh query, dò tỉ lệ, không dùng GPS (2026-11-21)

**Ground truth (quyết định của owner, 2026-11-21):** vị trí thật của mỗi ảnh query là GPS camera trong EXIF (`GPSLatitude`/`GPSLongitude`), đổi sang lưới ảnh R bằng georeference của ảnh R. Không dùng registration NCC cho Rừng Sác demo 1 và demo 2; các số so với tâm NCC trong [rung_sac](../rung_sac/SCALE_SEARCH.md) là lịch sử. GPS chỉ được đọc khi chấm, sau khi dự đoán đã khoá SHA-256.

Script [scale_search.py](scale_search.py) gọi đúng `infer` / `evaluate` của [`rung_sac_2.scale_search`](../rung_sac_2/scale_search.py) (tức `search_one` của [`rung_sac.scale_search`](../rung_sac/SCALE_SEARCH.md)): xoay mỗi ảnh query 360 − `FlightYawDegree`, thử 15 bội số 0,65–1,00 của vùng phủ EXIF (rộng 104,85 m), giữ bộ (bội số, đỉnh query, đỉnh database) có D_W nhỏ nhất. Dự đoán khoá SHA-256 trước khi đọc GPS; chấm so với GPS camera. Chạy nền bằng [run_scale_search.sh](run_scale_search.sh) (`setsid nohup`, không phụ thuộc terminal):

```bash
bash experiments/rung_sac_1/run_scale_search.sh          # τ_s = 20, R = 80
tail -f experiments/rung_sac_1/runs/logs/scale_search_tau_s_20px_R_80px_<time>.log
```

Lượt `runs/localization/scale_search_tau_s_20px_R_80px/run` (log [`runs/logs/scale_search_tau_s_20px_R_80px_20261121_103826.log`](runs/logs/), 10:38–11:15, 2235 s, 8 tiến trình, exit code 0):

| Vị trí | ≤ 10 m | ≤ 20 m | ≤ 50 m | Trung bình (m) | Trung vị (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tâm ảnh ước lượng, dò tỉ lệ | **45/48** | **48/48** | 48/48 | 5,32 | **5,33** | 8,87 | 10,92 |
| Đỉnh database khớp, dò tỉ lệ | 12/48 | 27/48 | 48/48 | 16,74 | 17,02 | 25,77 | 30,49 |

- **Tái lập đúng lượt Windows 2026-11-16** ([rung_sac/SCALE_SEARCH.md](../rung_sac/SCALE_SEARCH.md)): cùng 45/48 / 48/48, trung vị 5,33 m, P90 8,87 m, max 10,92 m (DJI_0282), đỉnh 12/48 trong 10 m, trung vị 17,02 m, và cùng phân bố bội số được chọn: 0,80 (14 ảnh), 0,775 (12), 0,825 (10), 0,75 (6), 0,85 (2), 0,725 (2), 0,70 (1), 0,90 (1). Pipeline cho cùng kết quả trên Linux và Windows.
- Mọi ảnh khớp với đỉnh đất (database không có đỉnh bờ); 45 đỉnh database khác nhau cho 48 ảnh. GPS của cả 48 ảnh nằm trong ảnh R; đỉnh database gần GPS nhất cách trung vị 6,13 m (max 14,83 m), và 8/48 ảnh khớp đúng đỉnh gần GPS nhất.
- Tỉ lệ cố định tốt nhất là 0,80 (43/48 trong 10 m, trung vị 5,48 m, nhưng max 215 m); EXIF 1,00 chỉ 19/48. Chọn theo bảng này là dùng đáp án. Bảng đủ 15 bội số: `runs/localization/scale_search_tau_s_20px_R_80px/run/evaluation/run/report.md`.
- Chi phí: trung bình 363 s mỗi ảnh query (8 tiến trình song song), chậm hơn khoảng 2,8 lần so với lượt Windows (130 s mỗi ảnh, 4 tiến trình). Thời gian không ảnh hưởng kết quả.

### Sai số so với GPS là xu hướng dọc tuyến, không phải độ lệch cố định

Script [gps_trend.py](gps_trend.py) đọc lượt đã khoá (không suy luận lại) và tách sai số tâm thành Đông/Bắc. Lượt `runs/localization/gps_trend/run_2` (`summary.json`, `centre_error_trend.png`). Lượt `run` đầu tiên đảo dấu trục Bắc (coi lưới làm việc là y hướng xuống, trong khi lưới có gốc dưới trái, +y hướng Bắc); độ dốc, r và các trung vị không đổi, chỉ sai dấu độ lệch Bắc và hướng trục northing. Không dùng lượt đó.

| Sai số tâm (m) | ≤ 5 m | ≤ 10 m | Trung vị | Trung bình | Max |
|---|---:|---:|---:|---:|---:|
| Thô | 22/48 | 45/48 | 5,33 | 5,32 | 10,92 |
| Trừ độ lệch trung bình (−1,32 m Đông, −2,23 m Bắc) | 26/48 | 47/48 | 4,61 | 4,64 | 10,51 |
| Trừ độ lệch Đông trung bình và xu hướng Bắc tuyến tính | 48/48 | 48/48 | 1,02 | 1,11 | 2,95 |

- Sai số Đông nhỏ và ổn định (trung bình −1,32 m, độ lệch chuẩn 1,01 m). Sai số Bắc giảm tuyến tính dọc dải bay dài 733 m: từ khoảng +7 m ở đầu Nam xuống khoảng −11 m ở đầu Bắc, **−2,42 m mỗi 100 m, r = −0,99**. Đây là sai khác tỉ lệ khoảng 2,4 % theo trục Bắc–Nam giữa GPS camera và georeference của ảnh R, không phải độ lệch hằng như giả định ở demo 2.
- Bỏ xu hướng này thì trung vị còn 1,02 m, 48/48 trong 3 m. Như vậy phần lớn 5 m sai số so với GPS có hệ thống (chênh lệch GPS–ảnh R), không phải sai số ngẫu nhiên của matching.
- Độ lệch và xu hướng được ước lượng từ chính GPS, chỉ để chẩn đoán, không phải kết quả định vị. Chưa xác định bên nào sai (GPS camera, hay ảnh R bị co giãn khi ghép).

```bash
python -B -m experiments.rung_sac_1.gps_trend   # mặc định đọc runs/localization/scale_search_tau_s_20px_R_80px/run
```

### So với demo 2 (14 ảnh query, [rung_sac_2](../rung_sac_2/README.md))

| Bộ dữ liệu | Ảnh query | Đỉnh DB | Tâm ≤ 10 / 20 / 50 m | Tâm trung vị (m) | Tâm P90 (m) | Tâm max (m) | Đỉnh ≤ 10 / 20 / 50 m | Đỉnh trung vị (m) |
|---|---:|---:|---|---:|---:|---:|---|---:|
| Demo 1 (dải hẹp, không sông) | 48 | 275 | 45 / 48 / 48 | 5,33 | 8,87 | 10,92 | 12 / 27 / 48 | 17,02 |
| Demo 2 (có sông) | 14 | 98 | 6 / 14 / 14 | 10,39 | 12,42 | 12,80 | 5 / 9 / 14 | 16,75 |

- Cả hai dùng τ_s = 20 px, R = 80 px và cùng phương pháp. Ở cả hai, sai số so với GPS chủ yếu có hệ thống (demo 2 lệch khoảng 9 m theo một hướng, −5,7 m Đông và +6,9 m Bắc; demo 1 có xu hướng dọc tuyến), nên con số so với GPS là cận trên của sai số phương pháp. So sánh giữa các biến thể (cặp τ_s, R; bội số) vẫn hợp lệ vì độ lệch này chung cho mọi biến thể.
- Ở demo 2, 14 ảnh query chỉ trải 98 m theo hướng Bắc nên không đo được xu hướng dọc tuyến (r = −0,33). Độ lệch hằng giải thích gần hết: trừ đi thì trung vị còn 2,45 m.
- Bội số được chọn: demo 1 tập trung ở 0,70–0,90 (36/48 ảnh trong 0,775–0,825); demo 2 phân tán ở 0,675–1,00.

## Giới hạn

- Một chuyến bay, và ảnh R nhiều khả năng ghép từ chính 48 ảnh này; kết quả không chứng minh độ chính xác bay thực.
- Chỉ chạy một cặp (τ_s = 20 px, R = 80 px), theo quy ước mặc định của Rừng Sác; chưa chạy 9 cặp như demo 2.
- Ảnh query xử lý như bản 48 ảnh (Otsu trên pixel hợp lệ, không lọc sông); database cũng không lọc sông, nên hai phía đối xứng.
