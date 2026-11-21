# Rừng Sác demo 2 — database tham chiếu có xử lý sông (2026-11-20)

Dữ liệu: ảnh R `Dataset/Rung_Sac_demo_2.png` (lưới làm việc 1108 × 844 px ở 0,20 m/px, 460 419 pixel hợp lệ) và 14 ảnh query `Dataset/Rung_Sac_Demo_2/DJI_0027–0040.JPG`. Thư mục này kiểm thử lại pipeline Rừng Sác trên bộ dữ liệu mới; mã dùng lại hàm của [`rung_sac`](../rung_sac/README.md) và không đổi thuật toán ở đó.

## Build database ([build_database.py](build_database.py), cấu hình [configs/pairs.json](configs/pairs.json))

1. **Sông:** nước là pixel hợp lệ không phải tán cây ở ngưỡng Otsu trên pixel hợp lệ; sông chính là `extract_main_river` (lõi EDT 20 px = 4 m, dải bờ 10 px = 2 m), như [WATER_VERTICES.md](../rung_sac/WATER_VERTICES.md).
2. **Ngưỡng tán cây:** Otsu trên pixel hợp lệ trừ sông (`otsu_without_river`), để sông không kéo ngưỡng về ranh giới nước–rừng.
3. **Đỉnh đất** (`land_order_three`): đỉnh GVD bậc ba như `rung_sac.build_database`, **bỏ mọi đỉnh trong lòng sông**.
4. **Đỉnh bờ** (`riverbank_two_way`): điểm b trên mép sông Γ_R mà hull gần nhất đổi từ C_i sang C_j, b ∈ Γ_R ∩ B_ij (`rung_sac.river_bank_vertices.bank_vertices`). Mép sông là pixel sông có láng giềng 4 là pixel hợp lệ **không phải nước**; nước ngoài mặt nạ sông không được tính là bờ (bản cũ tính, nên sinh "đỉnh bờ" giữa mặt nước nơi mặt nạ sông dừng lại).
5. Mỗi cặp (τ_s, R): kiểm tra đĩa R nằm trọn trên pixel hợp lệ, gom cụm CC medoid **riêng từng loại** (`cluster_types_separately`) để đỉnh bờ không bị đỉnh rừng nuốt, descriptor thô 128D, ghi database cùng định dạng `rung_sac.build_database`.

```bash
. /workspace/Feature4/.tools/activate.sh
python -B -m experiments.rung_sac_2.build_database --reference ../Dataset/Rung_Sac_demo_2.png
```

Output (Git bỏ qua): `runs/database/run*/` gồm một thư mục `tau_s_<t>px_R_<r>px/` cho mỗi cặp (`database/`, `candidate_coordinates.csv`, `summary.json`), `figures/` (`candidates_before_support.png`, một hình mỗi cặp có đĩa R, `all_pairs.png`), `report.md`, `summary.json`. Đỉnh thô được cache ở `runs/database/raw_vertices/`.

## Kết quả lượt đầu (`runs/database/run`)

Otsu trên pixel hợp lệ 9,64; Otsu bỏ sông 15,96; 379 hull. 697 đỉnh thô, bỏ 37 đỉnh trong lòng sông, giữ 660 đỉnh đất, thêm 15 đỉnh bờ (từ 478 pixel bờ).

| τ_s (px) | R = 40 px (8 m) | R = 60 px (12 m) | R = 80 px (16 m) |
|---:|---:|---:|---:|
| 20 | 110 đất + 13 bờ | 102 + 12 | 87 + 11 |
| 40 | 7 + 10 | 7 + 9 | 7 + 8 |
| 80 | 2 + 5 | 2 + 5 | 2 + 5 |

- Không đỉnh database nào trong lòng sông; đỉnh bờ nằm trên cả hai bờ.
- τ_s ≥ 40 px làm gom cụm CC nối chuỗi gần như toàn bộ đỉnh rừng thành vài cụm (đỉnh thô dày, cách nhau dưới 8 m), nên chỉ còn 7 hoặc 2 đỉnh đất. Với ảnh R này chỉ τ_s = 20 px giữ được độ phủ.
- Đỉnh bờ ít vì dọc bờ ít chỗ đổi hull gần nhất, và bờ Bắc có bãi bùn và lỗ NoData.

## Định vị 14 ảnh query, dò tỉ lệ, không dùng GPS (2026-11-21)

Script [scale_search.py](scale_search.py) gọi đúng `search_one` của [`rung_sac.scale_search`](../rung_sac/SCALE_SEARCH.md), không đổi phương pháp: xoay mỗi ảnh query 360 − `FlightYawDegree`, thử 15 bội số 0,65–1,00 của vùng phủ EXIF (rộng 104,55 m), giữ cặp (bội số, đỉnh query, đỉnh database) có D_W nhỏ nhất. Database `runs/database/run/tau_s_20px_R_80px` (98 đỉnh: 87 đất + 11 bờ), λg = 1, λa = 0,5. Khác bản 48 ảnh: số ảnh lấy từ thư mục, output ở `runs/localization/`, chỉ chấm so với GPS camera vì demo 2 chưa có registration NCC.

```bash
python -B -m experiments.rung_sac_2.scale_search --queries ../Dataset/Rung_Sac_Demo_2 --reference ../Dataset/Rung_Sac_demo_2.png
```

Lượt `runs/localization/scale_search_tau_s_20px_R_80px/run` (631 s, 8 tiến trình):

| Vị trí | ≤ 10 m | ≤ 20 m | ≤ 50 m | Trung bình (m) | Trung vị (m) | P90 (m) | Max (m) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tâm ảnh ước lượng, dò tỉ lệ | 6/14 | 14/14 | 14/14 | 10,08 | 10,39 | 12,42 | 12,80 |
| Đỉnh database khớp, dò tỉ lệ | 5/14 | 9/14 | 14/14 | 14,92 | 16,75 | 23,26 | 40,28 |

- Mọi ảnh khớp với đỉnh đất; không ảnh nào chọn đỉnh bờ.
- Sai số tâm đều 7–13 m và lệch có hệ thống khoảng (−5,7 m Đông, +6,9 m Bắc). Trừ độ lệch trung bình (ước lượng từ chính GPS, chỉ để chẩn đoán) thì trung vị còn 2,45 m, 11/14 trong 5 m. Có thể GPS camera và georeference của ảnh R lệch nhau; cần registration NCC để kiểm.
- Tỉ lệ cố định tốt nhất ở đây là 0,80 (7/14 trong 10 m, 14/14 trong 20 m); chọn theo bảng này là dùng đáp án.
- Ảnh query vẫn xử lý như bản 48 ảnh (Otsu trên pixel hợp lệ, không lọc sông), còn database dùng Otsu bỏ sông và lọc đỉnh trong lòng sông: hai phía không hoàn toàn đối xứng.

### Cả 9 cặp (τ_s, R)

Chạy cặp khác bằng `--tau <t> --radius <r>` (database mặc định `runs/database/run/tau_s_<t>px_R_<r>px`; τ_s và R cũng dùng cho gom cụm và kiểm tra đĩa của ảnh query). Bảng gộp: `python -B -m experiments.rung_sac_2.compare_pairs` → `runs/localization/pairs_comparison/run/`. Sai số so với GPS camera, 14 ảnh query.

| τ_s (px) | R (px) | Đỉnh DB | Tâm ≤ 10 / 20 / 50 m | Tâm trung vị (m) | Tâm P90 (m) | Tâm max (m) | Đỉnh ≤ 10 / 20 / 50 m | Đỉnh trung vị (m) |
|---:|---:|---:|---|---:|---:|---:|---|---:|
| 20 | 40 | 123 | 7 / 12 / 12 | 10,11 | 50,11 | 80,21 | 5 / 8 / 12 | 13,78 |
| 20 | 60 | 114 | 7 / 13 / 13 | 9,51 | 15,14 | 151,28 | 5 / 8 / 13 | 16,75 |
| **20** | **80** | **98** | **6 / 14 / 14** | **10,39** | **12,42** | **12,80** | **5 / 9 / 14** | **16,75** |
| 40 | 40 | 17 | 2 / 6 / 7 | 58,34 | 140,32 | 173,15 | 1 / 2 / 7 | 49,87 |
| 40 | 60 | 16 | 2 / 9 / 12 | 14,48 | 113,22 | 149,32 | 1 / 4 / 11 | 29,84 |
| 40 | 80 | 15 | 3 / 6 / 12 | 28,00 | 112,60 | 172,59 | 1 / 5 / 11 | 26,03 |
| 80 | 40 | 7 | 0 / 2 / 8 | 48,47 | 141,26 | 161,76 | 3 / 4 / 7 | 46,75 |
| 80 | 60 | 7 | 3 / 4 / 5 | 71,10 | 143,65 | 161,15 | 4 / 4 / 6 | 62,97 |
| 80 | 80 | 7 | 2 / 5 / 12 | 28,96 | 113,59 | 158,18 | 2 / 6 / 12 | 25,24 |

- Chỉ τ_s = 20 px dùng được; τ_s ≥ 40 px còn 7–17 đỉnh database nên trung vị tâm 14–71 m.
- Với τ_s = 20 px, R nhỏ hơn cho nhiều ảnh trong 10 m hơn một chút (7 so với 6) nhưng có ca sai xa (R = 40: 2 ảnh > 50 m; R = 60: 1 ảnh 151 m). R = 80 px là cặp duy nhất 14/14 trong 20 m.
- Chỉ τ_s = 80 px có ảnh khớp với đỉnh bờ (2 ảnh ở R = 40, 1 ảnh ở R = 60).
