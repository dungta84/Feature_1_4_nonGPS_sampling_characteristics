# Experiments

Quy ước được chủ repository chốt ngày **2026-10-11**: mọi thử nghiệm mới, code thử nghiệm và output đều nằm trong `experiments/`. Thử nghiệm và so sánh ở đây trước; chỉ sửa thuật toán hoặc reorganize production khi chủ repository xác nhận phương án.

| Nhóm | Nội dung |
|---|---|
| [Reference / crop workspace](ref_query/README.md) | Mỗi ảnh lớn có nhiều crop theo tọa độ; dùng chung database và lưu output riêng cho từng crop |
| [Algorithm 1](algo_1/README.md) | Script thử nghiệm, config, test và output (`testing/`) của Algorithm 1 |
| [polygon_boundary_preprocessing](trials/polygon_boundary_preprocessing/docs/README.md) | Thử Convex Hull và RDP độc lập |
| [overlap_resolution](trials/overlap_resolution/) | Các thử nghiệm xử lý overlap đã có |
| [convex_partition](trials/convex_partition/README.md) | Classification, Greene/Hertel–Mehlhorn, benchmark, validation và controls |
| [rung_sac](rung_sac/README.md), [rungvivu](rungvivu/README.md), [hcmut_feature 4](<hcmut_feature 4/README.md>) | Thử nghiệm định vị trên từng bộ dữ liệu UAV |
| [denseUAV](denseUAV/README.md) | So sánh Feature 4 với DenseUAV (ViT-S tự huấn luyện) trên Rừng Sác demo 1 và demo 2 |
| [core/](../core/README.md) | Code dùng chung cho Algorithm 1, chuyển ra khỏi `algo_1/` ngày 2026-11-09 |
| `regression/runs/` | Log pytest, JUnit XML, cache và file tạm theo từng lượt |

Mỗi lượt thử dùng tên thư mục mới, ví dụ `runs/run_YYYYMMDD_HHMMSS_microseconds/`; không ghi đè kết quả cũ. Với experiment mới, dùng `code/`, `configs/`, `docs/` và `runs/<run_id>/{figures,metrics,geometry,logs}/`. Các archive cũ giữ nguyên bố cục bên trong và thông số đã ghi nhận.

Dữ liệu ảnh đầu vào vẫn ở `examples/`, dataset ở `data/`, fixtures chuẩn ở `tests/fixtures/`; production ở `python/gvd_uav/` và `cpp/`. Tài liệu giám sát vẫn ở `docs/`. Log/JSON lịch sử giữ đường dẫn lúc chạy; dùng bảng di chuyển để tìm vị trí hiện tại.

## Chạy test và thử segmentation

Chạy từ repository root bằng môi trường đã kiểm chứng:

```powershell
.\.venv312\Scripts\python.exe -B experiments/run_tests.py
.\.venv312\Scripts\python.exe -B experiments/run_tests.py tests/test_fixed_heading.py
.\.venv312\Scripts\python.exe -B experiments/algo_1/code/compare_segmentations.py
```

`run_tests.py` tạo lượt mới với ID ngắn `run_<id>` để các đường dẫn lồng sâu không vượt giới hạn Windows, rồi truyền `--basetemp`, `--junitxml`, `cache_dir` cho pytest. Mọi output do bộ test sinh qua pytest nằm trong lượt đó; không thay `TEMP`/`TMP`, `PYTHONPATH` hoặc import path. Với CLI yêu cầu `--out`, luôn truyền đường dẫn mới dưới `experiments/`.

Lượt so sánh segmentation hiện có: [ảnh segmentation trên ảnh gốc](algo_1/testing/02_segmentation/runs/trials/run/comparison/segmentation_comparison.png) và [compact sets trên ảnh gốc](algo_1/testing/02_segmentation/runs/trials/run/comparison/compact_set_comparison.png).


Algorithm 1 (2026-10-14): all phase outputs are centralized in [testing](algo_1/testing/README.md), under `testing/<phase>/runs/` and `testing/<phase>/results/`. Open the [run index](algo_1/testing/RUN_INDEX.md). Code and configs are in `algo_1/code/`, `algo_1/configs/` and `core/`; the phase folders were removed on 2026-11-09.
