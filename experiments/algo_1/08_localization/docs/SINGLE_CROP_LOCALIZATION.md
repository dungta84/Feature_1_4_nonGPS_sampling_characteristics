# Localization một crop độc lập — 2026-10-19

[Output chuẩn và vị trí mới](../../testing/docs/CURRENT_OUTPUTS.md): baseline
đã chuyển từ trials ra trực tiếp `runs/`, không thay bytes trong run.

## Paper và phạm vi

Bản thảo chính [Generalized Voronoi–Integral Descriptors](../../../../Feature4_leaf_tree_non_GPS-2026100615h.pdf),
Algorithm 1, trang vật lý 8–11, dùng descriptor thô
`S=[W_geom,W_app]` và khoảng cách
`sqrt(lambda_g * ||delta W_geom||² + lambda_a * ||delta W_app||²)`.
Không normalize. So sánh mọi cặp query–reference và chọn minimum toàn cục;
bước 9–10 trả **tọa độ candidate reference thắng**, không phải tâm ảnh query.
Ví dụ trang 11 dùng trọng số 1 và 0.5, rồi tra map coordinate (110,209) m.

Database georeferenced cần transformation reference được xác lập độc lập
(trang 3, 10, 18). Database Phase 07 hiện chỉ có pixel, `georeferenced=false`;
runner này trả pixel trên ảnh reference. Không tạo GPS, CRS hoặc metre accuracy.
Các định lý trang 9 là kết quả có điều kiện exact-match/injectivity.
Trang 15–18 yêu cầu dữ liệu bay/ground truth độc lập để đánh giá thực tế.

## Chạy lại

Từ repository root, sau khi setup theo [Windows guide](../../../../docs/WINDOWS_SETUP_NGHIA.md):

```powershell
.\.venv312\Scripts\python.exe -B -m experiments.algorithm_1.phase_08_localization.code.run_algorithm_1 --config experiments/algorithm_1/phase_08_localization/configs/single_crop_tau60_R60.json
```

Hoặc qua registry:

```powershell
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/run_phase.py --phase 8 --task single_crop_algorithm_1 -- --config experiments/algorithm_1/phase_08_localization/configs/single_crop_tau60_R60.json
```

Config chọn bundle Phase 07 `run_20261018_121325_448783/tau_60_R60`:
41 reference candidates, crop PNG 233×299, tau=60 px, R=60 px,
lambda_g=1, lambda_a=0.5, top_k=5, GSD giả định 0.1 m/px.
Crop SHA256: `e5eefb1b8198d39b68a8c7f68f8f257b8cfe0dfbf11d6abe015af53df9e9588d`.
Các bundles đầu vào là generated local runs, không được đóng gói vào Git;
chỉ dùng config này khi các đường dẫn đó có sẵn.

Runner cũng nhận `--database`, `--query`, `--lambda-g`, `--lambda-a`,
`--ground-truth` (tùy chọn), `--gsd`, `--tau-s`, `--top-k`, `--out`.
Trọng số bắt buộc từ caller/config, không chọn lại theo ground truth.
R/fields/bins/units lấy từ database; tau có thể khác vì chỉ điều khiển selection.
Mặc định tạo fresh run dưới `testing/phase_08_localization/runs/`;
CLI chỉ chấp nhận `--out` là subdirectory mới tại đó.

## Luồng và giao diện

- `run_candidates(image=...)` chỉ nhận RGB crop độc lập, segmentation parameters,
  GSD, tau và output. Không truyền reference centers, reference labels hay offset.
  Lab/Otsu + watershed → hulls → numerical nearest-hull candidates không EDT →
  CC original medoids. Giữ nguyên thuật toán hiện có.
- Phase 06 tính lại Phi/g từ RGB, 4 rings × 16 sectors, float64, pixel area=1,
  descriptor 64+64, disk intersect image; audit trực tiếp với tổng bin
  dùng rtol=1e-12, atol=1e-9. Không loại thêm clipped disks.
- Phase 07 `rank_candidates()` trả ma trận distances cùng row/ID mapping,
  mọi cặp xếp hạng, Top-k từng query, global winner/runner-up và exact ties.
  Runner-up là **cặp đứng thứ hai toàn cục**, có thể thuộc query khác.
- `localize_match()` tra tọa độ reference từ row thắng; không nhận ground truth.
  Prediction được ghi ra disk trước khi mở/hash sidecar evaluation.
- `evaluate_crop()` chỉ đọc offset sau inference, trả sai số candidate và tâm
  bằng pixel. Không có distance/ratio threshold tuyên bố match đúng.

Trạng thái `matched` là minimum duy nhất về số học, không phải chứng nhận đúng.
`ambiguous` khi nhiều cặp có distance bằng minimum chính xác; vẫn lưu
prediction đại diện theo query ID, rồi reference ID, kèm toàn bộ tied minima.
`no_query_candidates` / `empty_reference` trả prediction=null.
Database loader hiện yêu cầu database không rỗng; empty-reference được hỗ trợ
ở API ranking. CLI exit 0 cho matched, 2 cho ambiguous/no-query; đầu vào hỏng
raise error và không tạo completion manifest.

## Hai loại vị trí

Tất cả tọa độ dùng cạnh pixel: góc trái dưới, +y lên.
Đổi sang góc trái trên bằng `(x, H-y)`, không cộng/trừ 0.5.

1. **Algorithm 1:** trả vị trí candidate reference.
2. **Extension riêng:** `center_ref = candidate_ref + [w/2,h/2] - candidate_query`.
   Giả định cùng scale, không xoay; không phải phần của Algorithm 1.
   Footprint dự đoán có lower-left = `candidate_ref - candidate_query`.

Không dùng crop offset trong hai phép suy luận trên. Offset chỉ dùng để biết
vị trí thật của query candidate và tâm crop khi đánh giá.
Distance descriptor không phải sai số vị trí: W_geom có đơn vị px²,
W_app là grayscale chuẩn hóa nhân px²; không gọi score matching là pixel error.

## Output và kết quả đã chạy

[Run 2026-10-19](../../testing/phase_08_localization/runs/run_20261019_092237_463424_single_crop/)
có `summary.json/.md`, `prediction.json`, config, input PNG,
query candidates/geometry/labels, descriptors/fields, all-pairs CSV,
Top-5 CSV, winner/runner-up CSV, distance NPZ + ID mapping,
evaluation, hình localization, logs, timings và completion manifest/hash.

| Query ID | Reference Top-1 | Weighted distance |
|---|---|---|
| 1 | 164 | 663.733548 |
| 2 | 105 | 134.855782 |
| 3 | 115 | 130.721037 |

Query phát hiện lại 7 hulls, 4 raw candidates, giữ 3 candidates; một descriptor
có disk bị cắt ở biên. Có 123 cặp so sánh. Global winner là query 3 →
reference 115, runner-up là query 2 → reference 105. Minimum duy nhất;
gap = 4.134745. Không phải tất cả Top-1 đều biểu diễn vị trí crop đúng.

| Đại lượng | Kết quả |
|---|---|
| Candidate reference trả về, góc trái dưới | (609.662566, 593.326348) px |
| Candidate reference trả về, góc trái trên | (609.662566, 501.673652) px |
| Tâm crop dự đoán, góc trái trên | (576.961917, 573.105530) px |
| Tâm crop thật, góc trái trên | (574.5, 570.5) px |
| Sai số candidate / tâm extension | 3.584664 px / 3.584664 px |
| Thời gian total trong runner | 2.750533 s, gồm xuất hình/artifacts, chưa gồm Python import |

Sai số hai vị trí bằng nhau vì extension ở đây chỉ dùng tịnh tiến với scale=1.
Không tuning crop, tau, R hay weights sau khi xem kết quả.
Đây là same-image test, không có georeference hoặc chứng nhận completeness GVD.
Approved tau80/R80 bundles và production được giữ nguyên.

## Kiểm chứng

```powershell
.\.venv312\Scripts\python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_05_candidates/tests experiments/algorithm_1/phase_06_descriptor/tests experiments/algorithm_1/phase_07_matching/tests experiments/algorithm_1/phase_08_localization/tests experiments/algorithm_1/testing/code
```

Tests kiểm tra metric/global argmin, Top-k, row/ID mapping, exact ties,
empty/mismatch, pixel coordinate/centre formulas, hashes/CSV/artifacts,
RGB-only query detection, prediction được lưu trước khi đọc GT, và thay GT
không thay prediction. Output regression dùng fresh run do runner quản lý.

Validation 2026-10-19: **199 passed, 2 xfailed**, 39.02 s, 10 warnings từ
scikit-image/NumPy deprecation. Log và JUnit nằm trong
[`experiments/regression/runs/run_f09c349998/`](../../../regression/runs/run_f09c349998/).
31 tests mới riêng ranking/localization cũng đã pass trước lượt hồi quy này.
