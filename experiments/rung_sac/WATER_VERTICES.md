# Rừng Sác demo 2: đỉnh Voronoi rơi vào sông (2026-11-19)

Dữ liệu `../Dataset/Rung_sac_demo2/`: ảnh R `Rung_Sac_demo_2.png` (10142 × 7725 px, RGBA, lưới làm việc 1108 × 844 px ở 0,20 m/px, 460 419 pixel hợp lệ) có một con sông nâu cắt ngang dải rừng; 14 ảnh query `Rung_Sac_Demo_2/DJI_0027–0040.JPG`. Script chẩn đoán: [water_vertex_audit.py](water_vertex_audit.py), không đổi thuật toán. Hình và bảng dùng tiếng Anh.

## Cách đo

- Đỉnh thô: đúng `build_database --valid-otsu` (Otsu trên pixel hợp lệ, hull tán cây, đỉnh GVD bậc ba). Lọc đĩa R = 80 px và CC medoid τ_s = 20 px như database Rừng Sác.
- Nước = pixel hợp lệ không phải tán cây. Lòng sông = `extract_main_river` của [river_tree_research](../algo_1/river_tree_research/docs/MAIN_RIVER.md): lõi EDT bán kính 20 px (4 m), dải bờ 10 px (2 m) được giữ là bờ.

## Kết quả ([hình](figures/water_audit/water_vertices.png), [số liệu](figures/water_audit/counts.json))

| Vertices | River interior | Shore band (≤ 2 m) | Land | Total |
|---|---:|---:|---:|---:|
| Raw order-three | 23 | 1 | 108 | 132 |
| Disk R = 80 px fully valid | 14 | 0 | 56 | 70 |
| CC medoids (database) | 9 | 0 | 33 | 42 |

- **9/42 đỉnh database (21 %) nằm giữa lòng sông**, xếp gần như dọc đường giữa sông: đỉnh cách đều ba hull ở hai bờ đối diện thì rơi vào nước. Gần như không có đỉnh nào ở bờ (0 medoid trong dải 2 m).
- **Otsu bị nước kéo lệch:** ngưỡng 9,64 (ảnh R cũ 12,99) và chỉ 87 hull tán cây trên 460 nghìn pixel (ảnh R cũ 2398 hull trên 1,59 triệu). Có vẻ Otsu tách nước khỏi rừng thay vì tách tán cây khỏi khe tán, nên tán cây dính thành vài vùng lớn và rừng có ít đỉnh. Chưa kiểm chứng bằng cách tính lại Otsu không có nước.

## Hướng xử lý đề xuất (chưa làm; đổi bước sinh ứng viên cần chủ repo duyệt)

1. **Lọc:** bỏ đỉnh trong lòng sông. Đơn giản, nhưng mất thông tin bờ sông.
2. **Sông là một tập C_k:** thêm vùng sông (không lồi, chia mảnh lồi giữ cùng ID như Task02) vào GVD. Không đỉnh nào nằm trong một C_k, và đỉnh bậc ba có sông là một trong ba tập sẽ nằm giữa sông và hull ven bờ. Khớp với bản thảo (C_k là tập compact bất kỳ).
3. **Đỉnh trên bờ (bản thảo, ví dụ Cần Giờ):** điểm b trên đường bờ Γ_R mà hull gần nhất đổi từ C_i sang C_j, tức b ∈ Γ_R ∩ B_ij.
4. **Otsu bỏ nước:** tính ngưỡng tán cây trên pixel hợp lệ không phải nước, như đã làm với NoData.

## Lọc đỉnh trong sông và thêm đỉnh bờ ([river_bank_vertices.py](river_bank_vertices.py), [hình](figures/water_audit/river_bank_vertices.png), [số liệu](figures/water_audit/summary.json))

Theo yêu cầu của chủ repo: bỏ đỉnh trong lòng sông, giữ nguyên cách làm trên đất rừng, rồi thêm đỉnh quanh bờ sông.

- **Đỉnh đất:** đỉnh thô như cũ, trừ các đỉnh trong lòng sông.
- **Đỉnh bờ:** điểm b trên mép nước (pixel nước có láng giềng 4 là đất hợp lệ; mép giáp NoData không tính) mà hull gần nhất đổi từ C_i sang C_j, tức b ∈ Γ_R ∩ B_ij với C_i, C_j là hai hull gần nhất. Tìm giữa hai pixel bờ kề nhau có hull gần nhất khác nhau, nội suy tuyến tính d_i − d_j rồi kiểm tra lại khoảng cách chính xác tại điểm đó; các điểm cùng cặp (i, j) cách nhau dưới 3 px gộp làm một.
- Cả hai loại đi qua cùng bước kiểm tra đĩa R = 80 px và gom cụm CC medoid τ_s = 20 px.

| Step | Land | Bank | Total |
|---|---:|---:|---:|
| Raw (23 river-interior vertices removed) | 109 | 23 | 132 |
| Disk R = 80 px fully valid | 56 | 12 | 68 |
| CC medoids (database) | 32 | 4 | 36 |

- Mọi đỉnh bị bỏ đều trong lòng sông; đỉnh bờ nằm đúng mép nước. Database không còn đỉnh nào giữa sông.
- Còn ít đỉnh bờ: 11/23 bị loại vì đĩa 16 m chạm NoData (bờ Bắc nhiều lỗ trắng, đầu Tây sát mép ảnh), và gom cụm τ_s nối các đỉnh bờ gần nhau với nhau và với đỉnh rừng. Nguyên nhân gốc là chỉ có 87 hull: bờ Nam gần như là một hull lớn nên dọc bờ ít chỗ đổi hull gần nhất.

## Otsu có và không có sông ([water_otsu_figure.py](water_otsu_figure.py), [hình](figures/water_audit/water_otsu_comparison.png))

Sông tìm từ ngưỡng thứ nhất như trên; ngưỡng thứ hai là Otsu trên pixel hợp lệ trừ sông.

| Otsu on | Threshold | Canopy share of land pixels | Canopy hulls |
|---|---:|---:|---:|
| Valid pixels, river included | 9.64 | 93.0% | 87 |
| Valid pixels without the river | 15.96 | 56.7% | 379 |

Khi có sông, histogram có hai đỉnh là nước (quanh 0) và rừng (quanh 15–20), nên Otsu cắt giữa nước và rừng: gần như mọi pixel đất thành tán cây và tán dính thành vài mảng lớn. Bỏ sông thì Otsu cắt giữa tán và khe tán; tỷ lệ tán 56,7% gần bằng ảnh R cũ (56,6%). Chưa chạy lại tìm đỉnh Voronoi với ngưỡng mới.

## Lọc sông và thêm đỉnh bờ với Otsu bỏ sông ([hình](figures/water_audit/river_bank_vertices_otsu_without_river.png), [số liệu](figures/water_audit/summary_otsu_without_river.json))

Cùng script, thêm `--otsu-without-river`: sông vẫn là sông tìm từ ngưỡng 9,64; chỉ ngưỡng tán cây đổi thành 15,96 (379 hull).

| Otsu (hulls) | Raw | Removed in river | Bank added | Supported land / bank | Database land / bank / total |
|---|---:|---:|---:|---:|---:|
| Valid pixels (87) | 132 | 23 | 23 | 56 / 12 | 32 / 4 / 36 |
| Valid pixels without the river (379) | 697 | 37 | 45 | 364 / 29 | **81 / 11 / 92** |

- Database tăng từ 36 lên 92 đỉnh, không đỉnh nào trong sông; đỉnh bờ tăng từ 4 lên 11 và nằm trên cả hai bờ.
- Đỉnh rừng phủ đều cả dải rừng phía Nam, trước đây gần như trống.

## Lệnh chạy

```powershell
.venv312/Scripts/python.exe -B -m experiments.rung_sac.water_vertex_audit --reference ../Dataset/Rung_sac_demo2/Rung_Sac_demo_2.png
```

Output (Git bỏ qua): `runs/water_audit/run/` (`water_vertices.png`, `counts.json`); bản sao trong Git: [figures/water_audit/](figures/water_audit/). Đỉnh thô được cache ở `runs/database/raw_vertices/`.

```powershell
.venv312/Scripts/python.exe -B -m experiments.rung_sac.river_bank_vertices --reference ../Dataset/Rung_sac_demo2/Rung_Sac_demo_2.png
```

Output (Git bỏ qua): `runs/river_bank_vertices/run/` (`river_bank_vertices.png`, `summary.json`, `vertices.csv`).
