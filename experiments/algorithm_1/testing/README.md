# Testing Algorithm 1

Thư mục này ngang cấp với `phase_03_compact_sets/`, tách output kiểm thử khỏi code phase theo yêu cầu ngày 2026-10-14.

- `code/`: regression tests Phase 01-03.
- `docs/`: [báo cáo validation Phase 01-03](docs/PHASE_01_03_VALIDATION.md).
- `runs/`: output từng lượt chạy, gồm hình so sánh, masks, fields, labels, metrics, GeoJSON và logs. Các output này được Git ignore.

Lượt vừa chạy đã chuyển nguyên vẹn vào `runs/run_20261014_213914_123480/`:

- [Hình so sánh segmentation](runs/run_20261014_213914_123480/segmentation_comparison.png)
- [Hình so sánh compact sets](runs/run_20261014_213914_123480/compact_sets_comparison.png)
- [Summary](runs/run_20261014_213914_123480/summary.md)

Mỗi mode `crowns/` và `components/` chứa mask, hình Phi/g/labels, segmentation overlay và dữ liệu NPZ. Toàn bộ output giữ nguyên nội dung; đường dẫn trong execution evidence vẫn là đường dẫn ở thời điểm chạy. Các archive lịch sử khác không di chuyển.

Code chạy experiment vẫn ở [phase 03](../phase_03_compact_sets/code/validate_phase_01_03.py), nhưng những lượt mới ghi vào `testing/runs/`:

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_03_compact_sets/code/validate_phase_01_03.py
.venv312/Scripts/python.exe -B experiments/run_tests.py tests/test_query_generation.py experiments/algorithm_1/testing/code/test_phase_01_03.py
```

Kết quả validation không thay đổi: components PASS; crowns FAIL Phase 02 do 1158 canopy pixels không có instance label. Không chạy GVD hoặc các phase sau.

Kiểm tra sau di chuyển: 27 output files khớp SHA-256 với manifest cũ; regression **31 passed, 1 xfailed**, không có unexpected failure. Logs ở `experiments/regression/runs/run_1a49aac40c/`; đường dẫn output mới và các link tài liệu đã được kiểm tra.
