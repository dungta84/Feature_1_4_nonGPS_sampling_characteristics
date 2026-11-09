# Algorithm 1 — thử nghiệm và output

Code dùng chung (candidate, descriptor, database, matching, localization) nằm ở
[`core/`](../../core/README.md). Thư mục này chỉ giữ script thử nghiệm, config, test
và output. Bố cục 8 phase cũ (`01_input` … `08_localization`, `phases.json`,
`run_phase.py`, `CONTRACT.md`) đã gỡ ngày 2026-11-09; lịch sử có trong git.

| Thư mục | Nội dung |
|---|---|
| `code/` | Script thử nghiệm: segmentation, compact sets, candidates, descriptor preview, single crop, Can Gio, UAV/real-image baseline |
| `configs/` | Config cho các script trên và default của `core.filter`, `core.run_descriptor` |
| `tests/` | Test của các script trong `code/` |
| `docs/` | Báo cáo từng thử nghiệm (candidate clustering, spatial NMS, integral descriptor, single crop, end-to-end) |
| `tex-examples/` | Bảng và hình LaTeX dựng từ kết quả cũ |
| `river_tree_research/` | Nghiên cứu sông/cây (boundary Γ) |
| `testing/` | **Output để kiểm tra sau này**: `testing/<phase>/runs/` và `results/`, [run index](testing/RUN_INDEX.md), [approved flow](testing/docs/APPROVED_FLOW.md) |

Chạy từ repository root, ví dụ:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algo_1.code.run_can_gio_dataset --help
.venv312/Scripts/python.exe -B -m experiments.algo_1.code.run_spatial_nms --help
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algo_1/tests
```

Mỗi lượt chạy tạo thư mục mới dưới `testing/<phase>/runs/trials/`; không ghi đè output cũ.
Sau lượt mới, cập nhật [RUN_INDEX.md](testing/RUN_INDEX.md) bằng `testing/code/index_results.py`.
