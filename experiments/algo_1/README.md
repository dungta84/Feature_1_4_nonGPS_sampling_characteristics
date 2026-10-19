# Algorithm 1 — quản lý theo phase

## Tên thư mục và lượt chạy hiện tại

Code/config dùng `experiments/algo_1/01_input` đến `08_localization`;
output nằm trong `testing/01_input` đến `testing/08_localization`.
Tên lượt chạy dùng mô tả như `run_candidates`, `run_descriptor_sweep`;
nếu đã tồn tại thì thêm `_2`, `_3`, ...; không thêm timestamp hay ghi thời điểm
bắt đầu/kết thúc. Thời gian xử lý (`elapsed_seconds`) vẫn được đo.
`--out` chỉ định một thư mục mới và không ghi đè kết quả cũ.

Chạy từ repository root:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algo_1.run_phase --list
.venv312/Scripts/python.exe -B -m experiments.algo_1.run_end_to_end --help
```

Các thư mục bắt đầu bằng số được import qua `importlib.import_module`.
`common.long_path` đọc được đường dẫn trước khi đổi tên trong provenance cũ;
không sửa nội dung hoặc SHA-256 của các output đã lưu.


2026-10-19: [Pipeline reference → query chạy từ đầu tới cuối](docs/END_TO_END_PIPELINE.md)
tự dựng reference database từ RGB, hỗ trợ crop giữa ảnh/crop chỉ định/query riêng.
Xem [audit từng file và mức đáp ứng paper](docs/PIPELINE_CODE_AUDIT.md).
Ví dụ crop giữa ảnh retrieval sai 193.398 px; chưa có georeferenced/flight validation.

2026-10-19: [Single-crop pixel localization](phase_08_localization/docs/SINGLE_CROP_LOCALIZATION.md)
nối raw-128D exhaustive ranking với candidate lookup và centre extension riêng.
Query phát hiện candidates độc lập; chưa có georeference/flight validation.

2026-10-18: [Reusable phases 01-07, tau/R sweeps and configurable crop](docs/REUSABLE_PIPELINE.md).

2026-10-14: [Testing](testing/README.md) chứa output so sánh và báo cáo của lượt
validation và kết quả mọi phase; code giữ ở phase tương ứng, output ghi vào `testing/<phase>/runs/`.

Sắp xếp ngày **2026-10-11** theo yêu cầu chủ repository. Tám phase dưới đây là cách chia công việc/code; manuscript có **10 bước Algorithm 1**, không có tám phase được đánh số như ở đây. Đối chiếu paper steps và implementation plan nằm trong từng `configs/phase.json` và `docs/CONTRACT.md`.

| Phase | Nhiệm vụ | Paper steps | Code thử nghiệm hiện có |
|---|---|---|---|
| [01 — Input](phase_01_input/README.md) | RGB, reference/query, tọa độ và ground truth | Chuẩn bị B0 | `code/generate_query.py` |
| [02 — Segmentation](phase_02_segmentation/README.md) | Masks, labels, occupancy Φ và appearance g | 1 | `code/compare_segmentations.py` |
| [03 — Compact sets](phase_03_compact_sets/README.md) | C_k, ID, contours/topology và validation | 1 | `code/audit_compact_sets.py` |
| [04 — GVD](phase_04_gvd/README.md) | Khoảng cách tới sets, V_k và lower envelope | 2 | Contract + mapping tới engine hiện tại |
| [05 — Candidates](phase_05_candidates/README.md) | Interior order-three và pairwise ties trên Γ | 3 | Contract + mapping tới extractor hiện tại |
| [06 — Descriptor](phase_06_descriptor/README.md) | Bins A_i, W_geom, W_app, S | 4–7 | Contract + mapping tới SABD legacy |
| [07 — Matching](phase_07_matching/README.md) | Reference database và weighted matching | 8 | Contract + mapping tới matcher legacy |
| [08 — Localization](phase_08_localization/README.md) | Reference candidate map position và evaluation | 9–10, B6 | `code/evaluate_fixed_heading.py` và các script toàn pipeline |

Mỗi phase giữ `code/`, `configs/`, `docs/`. Theo yêu cầu ngày 2026-10-14, output tập trung ở `testing/<phase>/runs/`, archive ở `testing/<phase>/results/`; xem [mục lục testing](testing/RUN_INDEX.md). Nội dung archive giữ nguyên. Scripts chạy nhiều phase đặt ở phase 08, không nhân bản sang từng phase.

[FILE_MAP.md](docs/FILE_MAP.md) liệt kê **file → hàm hiện tại → phase**, cùng tên module dự kiến cho triển khai Algorithm 1. [phases.json](phases.json) là registry quản lý và task baseline, không phải cấu hình một pipeline Algorithm 1 đã hoàn thành.

## Chạy task hiện có

Chạy từ repository root:

```powershell
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/run_phase.py --list
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/run_phase.py --phase 2 --task compare_segmentations
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/run_phase.py --phase 8 --task fixed_heading
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/run_phase.py --phase 1 --task generate_query -- --help
```

Đây là các baseline/audit hiện có. Các phase chưa có task độc lập được ghi rõ trong registry; chưa triển khai hai integral blocks, prescribed Γ pairwise ties và weighted matching theo manuscript trong lần sắp xếp này. Production chỉ đổi đường dẫn dữ liệu cần thiết sau khi chuyển folder; các thuật toán giữ nguyên.

Convex Hull/RDP và convex partition là các nhánh khảo sát riêng, được liên kết từ [phase 03](phase_03_compact_sets/README.md). EDT/BFS/overlap nằm ở nhóm [overlap_resolution](../overlap_resolution/README.md), được liên kết từ [phase 04](phase_04_gvd/README.md). Pieces vẫn giữ ID cha; C_k, V_k và A_i là ba đối tượng khác nhau.

Overlay segmentation đã có: [HSV / Lab Components / Lab Watershed](testing/phase_02_segmentation/runs/run_20261011_120015_004940/comparison/segmentation_comparison.png) và [compact sets trên ảnh gốc](testing/phase_02_segmentation/runs/run_20261011_120015_004940/comparison/compact_set_comparison.png).
