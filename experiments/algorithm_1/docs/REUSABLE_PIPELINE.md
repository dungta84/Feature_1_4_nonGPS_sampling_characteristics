# Luồng dùng lại Phase 01–07 — 2026-10-18

Chạy từ repository root bằng `.venv312/Scripts/python.exe -B -m ...`.
Điểm vào chính là `experiments.algorithm_1.run_pipeline`; không tạo script riêng
cho từng τ_s hoặc R. Phase 08 và các output lịch sử giữ nguyên.

## Quét τ_s và R từ 20 đến 120

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.run_pipeline --config experiments/algorithm_1/phase_07_matching/configs/parameter_sweep.json
```

Config mẫu dùng lại 171 candidate thô no-EDT, lọc lần lượt
`[20,40,60,80,100,120]` px và tính descriptor tại sáu R tương ứng: 36 tổ hợp.
Không chạy lại segmentation/hull/GVD khi dùng `raw_cache`.
Danh sách tham số có thể là bất kỳ số dương hữu hạn, không trùng nhau.

Chạy một hoặc vài tổ hợp:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.run_pipeline --raw-cache experiments/algorithm_1/testing/phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt --tau-s 40 60 80 --radii 20 60 120 --no-figures
```

## Ảnh hoặc crop tùy chỉnh rộng/cao

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.run_pipeline --image examples/rung-ngap-man-can-gio-viviu-14.jpg --crop 458 421 233 299 --tau-s 20 60 120 --radii 20 60 120
```

`--crop LEFT TOP WIDTH HEIGHT` dùng tọa độ cạnh pixel từ góc trái trên.
WIDTH và HEIGHT độc lập; không resize. Bỏ `--crop` để xử lý cả ảnh.
Khi dùng ảnh/crop, pipeline chạy lại Lab/Otsu + watershed, compact sets,
convex hull và numerical no-EDT từ RGB, không lấy đỉnh reference làm đầu vào.
GSD mặc định 0.1 m/px là giả định kỹ thuật, không phải georeference.
`--gsd` thay đổi scale và ảnh hưởng segmentation; phải ghi rõ khi so sánh.

Chỉ tạo crop, không chạy các phase sau:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_01_input.code.generate_query --reference examples/rung-ngap-man-can-gio-viviu-14.jpg --x0 458 --y0 421 --width 233 --height 299 --out experiments/algorithm_1/testing/phase_01_input/runs/trials/ten_run_moi/crop.png
```

## Vai trò code sau khi gộp

| Phase | Code chính | Nhiệm vụ |
|---|---|---|
| 01 | `phase_01_input/code/generate_query.py` | Crop PNG lossless với rộng/cao độc lập và JSON offset. |
| 02 | `python/gvd_uav/image_io.py`, gọi qua runner | Lab/Otsu, watershed; giữ nguyên thuật toán. Các field tích phân Φ/g cố định lấy từ RGB qua `common.py`. |
| 03 | `find_canopy_regions()` và `.convex_hull` | Tạo C_k, giữ ID và hull. Audit/so sánh vẫn ở Phase 03. |
| 04 | `phase_04_gvd/code/geometry.py` | Chuyển polygon thành Region và kiểm tra candidate; giữ nguyên validator cũ. Nhánh numerical dùng khoảng cách tới hull, không xuất GVD đầy đủ được chứng nhận. |
| 05 | `hull_distance_candidates.py`, `filter_candidates.py` | Tìm đỉnh, gộp nghiệm qua lưới, lọc CC + original medoid theo từng τ_s. |
| 05 runner | `run_hull_distance_candidates.py` | Một runner cho RGB, hull có sẵn hoặc raw cache; thay runner crop riêng. |
| 06 | `bins.py`, `descriptor.py`, `run_integral_descriptor.py` | Một bộ tính partition và hai tích phân cho nhiều R, nhiều bộ candidate τ_s. |
| 07 | `reference_database.py`, `query_crop.py`, `weighted_matching.py` | Database có cấu hình, query crop và khoảng cách hai khối với trọng số do caller cung cấp. |
| Chung | `common.py`, `run_pipeline.py` | I/O/hash/cấu hình/fields dùng chung và điều phối các phase. |

Các runner EDT/CGAL, Spatial NMS, audit và preview có mục đích so sánh riêng,
không xóa chỉ vì chúng không nằm trong luồng no-EDT chính.

## File đã gộp

- `run_tau60_R60.py` → `run_integral_descriptor.py`: bỏ khóa 60/60 và assertions
  theo một dataset cố định; giữ kiểm tra số học trong tests/audit.
- `run_independent_crop.py` → `run_hull_distance_candidates.py` và
  `run_pipeline.py`; logic `union_candidates()` chuyển vào lõi
  `hull_distance_candidates.py` để dùng chung với ảnh lớn.
- `run_lab_hull_no_edt.py` → giữ hàm chẩn đoán `attempt_candidates()` trong
  `phase_04_gvd/code/geometry.py`, dùng chung với tests. Không còn runner riêng.
- `to_regions()` và `validate_vertices()` được chuyển nguyên logic từ runner
  EDT sang `geometry.py`; bộ sinh numerical không còn phụ thuộc runner EDT.

Nguồn cũ của ba runner nằm dưới `docs/source_history_20261018/*.py.txt` để truy
vết các lệnh đã ghi trong run lịch sử; đây không phải code đang thực thi.

## Quy tắc tái sử dụng

1. Cùng ảnh, segmentation, hull và thuật toán → dùng lại candidate thô.
2. Đổi τ_s → chỉ đổi selection CC + medoid; ID gốc không đổi.
3. Đổi R → chỉ tính lại descriptor tại các candidate cần thiết.
4. Trong một sweep, mỗi `(candidate ID, R)` chỉ tính một lần rồi lấy các tập con
   theo τ_s. Không dùng cache của ảnh/crop khác chỉ vì tọa độ hoặc tên giống nhau.
5. Giữ 4 vòng, 16 sector, ring-major, CCW từ +x, tâm pixel
   `(col+.5,H-row-.5)`, area=1 px², float64 và không normalize.
6. Ring edges = `[0,R/4,R/2,3R/4,R]`; boundary policy là disk giao ảnh.
7. τ_s là provenance của selection, không là thành phần công thức descriptor.
   Matching cho phép khác τ_s nếu R, fields, bins, units và thứ tự trùng nhau.
   Khác R không được so sánh như cùng cấu hình.
8. Trường hợp không đủ vùng/không có candidate được ghi rõ; lưu descriptor rỗng
   đúng shape, không tạo database có entry giả.

## Output

Mỗi lần chạy tạo thư mục mới:

```text
testing/phase_07_matching/runs/trials/run_<timestamp>_parameter_sweep/
  config.json
  phase_01_input/crop.png + crop.json       # nếu yêu cầu crop
  phase_05_candidates/
    geometry/                             # hull, labels/ownership
    metrics/candidates.json               # candidate thô
    metrics/tau_20.json ... tau_120.json    # selection, assignments, clusters
    figures/
  phase_06_descriptor/
    fields.npz
    tau_20/R_20/
      candidates.csv
      descriptors.npz
      metadata.json
      database/                           # NPZ, CSV, metadata
    ...
  summary.json
  manifest.json
```

`--no-figures` bỏ hình descriptor; hình candidate vẫn được xuất.
`--audit` bật đối chiếu từng descriptor với tổng bin trên toàn ảnh.
Database và output bundle đều có kiểm tra hash/row mapping. Không ghi đè run cũ.

Có thể chạy riêng từng bước:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_05_candidates.code.run_hull_distance_candidates --image duong_dan_anh.png --tau-s 20 60 120
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_06_descriptor.code.run_integral_descriptor --source-run duong_dan_candidate_bundle --tau-s 20 60 120 --radii 20 60 120 --databases
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_07_matching.code.run_single_crop --cache duong_dan_tau_R_bundle --crop 458 421 233 299
```

`run_single_crop` là thí nghiệm descriptor ở các tọa độ reference đã biết,
khác với `run_pipeline --image ... --crop ...` tự phát hiện đỉnh trên crop.
Crop của thí nghiệm descriptor yêu cầu đủ toàn bộ disk cho các điểm nằm trong
crop; runner độc lập vẫn giữ các điểm có disk bị cắt và ghi nhận boundary.

## Kiểm chứng

```powershell
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_05_candidates/tests experiments/algorithm_1/phase_06_descriptor/tests experiments/algorithm_1/phase_07_matching/tests experiments/algorithm_1/testing/code
```

Tests đối chiếu chính xác IDs và W/S với bộ 60/60 và 80/80 đã lưu; kiểm tra
36 tổ hợp, số lần gọi descriptor, không tìm lại candidate khi có cache,
database serialization, tọa độ crop, ảnh rỗng và cấu hình không tương thích.
Kết quả trên cùng ảnh không chứng minh độ chính xác bay. Matching chỉ cung cấp
hàm khoảng cách với trọng số tường minh; runner chưa chọn trọng số hay định vị.
