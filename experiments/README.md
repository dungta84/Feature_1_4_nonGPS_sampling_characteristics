# Experiments

Quy ước được chủ repository chốt ngày **2026-10-11**: mọi thử nghiệm mới, code thử nghiệm và output đều nằm trong `experiments/`. Thử nghiệm và so sánh ở đây trước; chỉ sửa thuật toán hoặc reorganize production khi chủ repository xác nhận phương án.

| Nhóm | Nội dung |
|---|---|
| [Reference / crop workspace](reference_query_workspace/README.md) | Mỗi ảnh lớn có nhiều crop theo tọa độ; dùng chung database và lưu output riêng cho từng crop |
| [Algorithm 1 ? 8 phase](algorithm_1/README.md) | Input ? fields ? C_k ? GVD ? candidates ? descriptor ? matching ? position |
| [Phase 02 ? segmentation](algorithm_1/phase_02_segmentation/README.md) | HSV + Components, Lab + Components, Lab + Watershed; overlay trên ảnh gốc |
| [Phase 03 ? compact sets](algorithm_1/phase_03_compact_sets/README.md) | Audit compact sets, figures, geometry, metrics và script/log của lượt cũ |
| [polygon_boundary_preprocessing](polygon_boundary_preprocessing/docs/README.md) | Thử Convex Hull và RDP độc lập |
| [overlap_resolution](overlap_resolution/) | Các thử nghiệm xử lý overlap đã có |
| [convex_partition](convex_partition/README.md) | Classification, Greene/Hertel–Mehlhorn, benchmark, validation và controls |
| [Phase 08 ? localization/evaluation](algorithm_1/phase_08_localization/README.md) | Script thử pipeline/UAV, các output cũ và báo cáo LaTeX |
| [build_diagnostics/logs](build_diagnostics/logs/) | Log build/environment cũ |
| [reorganization](reorganization/README.md) | Bảng đường dẫn trước/sau, hash và kiểm tra lần gom output này |
| `regression/runs/` | Log pytest, JUnit XML, cache và file tạm theo từng lượt |

Mỗi lượt thử dùng tên thư mục mới, ví dụ `runs/run_YYYYMMDD_HHMMSS_microseconds/`; không ghi đè kết quả cũ. Với experiment mới, dùng `code/`, `configs/`, `docs/` và `runs/<run_id>/{figures,metrics,geometry,logs}/`. Các archive cũ giữ nguyên bố cục bên trong và thông số đã ghi nhận.

Dữ liệu ảnh đầu vào vẫn ở `examples/`, dataset ở `data/`, fixtures chuẩn ở `tests/fixtures/`; production ở `python/gvd_uav/` và `cpp/`. Tài liệu giám sát vẫn ở `docs/`. Log/JSON lịch sử giữ đường dẫn lúc chạy; dùng [bảng di chuyển](reorganization/README.md) để tìm vị trí hiện tại.

## Chạy test và thử segmentation

Chạy từ repository root bằng môi trường đã kiểm chứng:

```powershell
.\.venv312\Scripts\python.exe -B experiments/run_tests.py
.\.venv312\Scripts\python.exe -B experiments/run_tests.py tests/test_fixed_heading.py
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/phase_02_segmentation/code/compare_segmentations.py
```

`run_tests.py` tạo lượt mới với ID ngắn `run_<id>` để các đường dẫn lồng sâu không vượt giới hạn Windows, rồi truyền `--basetemp`, `--junitxml`, `cache_dir` cho pytest. Mọi output do bộ test sinh qua pytest nằm trong lượt đó; không thay `TEMP`/`TMP`, `PYTHONPATH` hoặc import path. Với CLI yêu cầu `--out`, luôn truyền đường dẫn mới dưới `experiments/`.

Lượt so sánh segmentation hiện có: [ảnh segmentation trên ảnh gốc](algorithm_1/testing/phase_02_segmentation/runs/run_20261011_120015_004940/comparison/segmentation_comparison.png) và [compact sets trên ảnh gốc](algorithm_1/testing/phase_02_segmentation/runs/run_20261011_120015_004940/comparison/compact_set_comparison.png).


Algorithm 1 (2026-10-14): all phase outputs are centralized in [testing](algorithm_1/testing/README.md), under `testing/<phase>/runs/` and `testing/<phase>/results/`. Open the [run index](algorithm_1/testing/RUN_INDEX.md). Code/config/contracts remain in their phase folders.
