# Testing Algorithm 1

## Output chuẩn — cập nhật 2026-10-19

[Mở các bộ output chuẩn hiện tại](docs/CURRENT_OUTPUTS.md) ·
[Manifest vị trí](CURRENT_OUTPUTS.json) · [Mục lục](RUN_INDEX.md).
Output chính đã hoàn thành để trực tiếp dưới `runs/`; comparisons, previews,
debug và audits ở `runs/trials/`. Phase 07 tau60/R60 và hai output Phase 08
vừa hoàn thành đã đưa ra ngoài trials, giữ nguyên toàn bộ bytes.
Hai runner localization/pipeline chính cũng ghi trực tiếp vào `runs/` mặc định.
Kết quả end-to-end vẫn sai 193.398 px; vị trí thư mục không chứng nhận accuracy.
Ghi nhận flow 2026-10-16 bên dưới được giữ nguyên như lịch sử.

## Flow chính hiện tại — 2026-10-16

**[Mở flow và output đã duyệt](docs/APPROVED_FLOW.md)** ·
[Manifest](APPROVED_FLOW.json) · [Mục lục](RUN_INDEX.md).

Lab/Otsu crowns → 106 convex hulls không EDT → 171 candidate → CC medoid
tau_s=80 px → 21 điểm → tính W_geom, W_app và S=128D tại R=80 px.
Chỉ ba bộ `run_20261016_105021_979654_approved_flow` của Phase 03/05/06 nằm
trực tiếp dưới `runs/`. Mọi lần thử mới mặc định vào `runs/trials/`.
Legacy Phase 08 nằm trong `results/trials/`. Không xóa hoặc sửa bytes run cũ.
Các mục lịch sử bên dưới được giữ để truy xuất; quy tắc chính/trials ở đây
supersede bố cục đầu ra cũ. Matching chưa nối vào flow này.

Từ 2026-10-15, xác nhận lại: tất cả run Algorithm 1, kể cả preview/debug,
phải nằm trong `testing/<phase>/runs/`. Không tạo `runs/` tại thư mục phase
chứa code. Code/config/docs vẫn giữ ở thư mục phase tương ứng.

Mở **[RUN_INDEX.md](RUN_INDEX.md)** để kiểm tra tất cả lượt chạy, báo cáo, metrics và hình ảnh.

## So sánh cả 4 phương pháp

Đã gom các lượt nguồn và hình tổng hợp vào một folder `phase_03_compact_sets/runs/segmentation_comparison/`.
Xem [cấu trúc bundle và giải thích HSV Phase 02 FAIL](docs/SEGMENTATION_COMPARISON_BUNDLE.md).

[Hình tổng quan có input và bảng số liệu](phase_03_compact_sets/runs/trials/segmentation_comparison/figures/segmentation_overview.png) ·
[Hình đối chiếu 4 ô](phase_03_compact_sets/runs/trials/segmentation_comparison/figures/four_segmentations_comparison.png) ·
[Ghi chú báo cáo](docs/FOUR_SEGMENTATIONS_COMPARISON.md).

## HSV + crowns vừa chạy

[Báo cáo](docs/HSV_CROWNS_VALIDATION.md) ·
[Hình so sánh](phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/figures/hsv_crowns_comparison.png) ·
[Input gốc](phase_03_compact_sets/runs/trials/segmentation_comparison/sources/hsv_crowns/figures/input.jpg).
Input và toàn bộ hình kết quả cùng nằm trong `figures/`. Có 99 compact sets hợp lệ; Phase 02 FAIL vì 202 canopy pixels chưa có label.

## Lượt Phase 01-03 vừa kiểm tra

- [Báo cáo kỹ thuật](docs/PHASE_01_03_VALIDATION.md)
- [Summary](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/summary.md)
- [So sánh segmentation](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/segmentation_comparison.png)
- [So sánh compact sets](phase_03_compact_sets/runs/trials/run_20261014_213914_123480/compact_sets_comparison.png)

Components PASS; crowns FAIL Phase 02 vì 1158 canopy pixels chưa có label. Kết quả không thay đổi khi sắp xếp thư mục.

## Cấu trúc

```text
testing/
  README.md                         hướng dẫn
  RUN_INDEX.md                      mục lục kết quả
  code/                             tests, công cụ cập nhật mục lục
  docs/                             báo cáo, manifest di chuyển
  phase_01_input/runs/
  phase_02_segmentation/runs/
  phase_03_compact_sets/runs/
  phase_04_gvd/runs/
  phase_05_candidates/runs/
  phase_06_descriptor/runs/
  phase_07_matching/runs/
  phase_08_localization/
    runs/<experiment>/<run_id>/
    results/<historical_result>/
```

Code, configs và contracts giữ ở các phase ngang cấp. Output phân theo phase gốc; mỗi lượt giữ hình ảnh, geometry, metrics và logs cùng nhau. Run Phase 01-03 đặt dưới phase 03 vì đây là bước xuất compact sets cuối cùng.

`runs/` luôn dùng thư mục mới, không ghi đè. `results/` giữ nguyên tên và nội dung kết quả lịch sử. Đường dẫn trong log/JSON lịch sử vẫn phản ánh vị trí lúc thực thi. Generated runs được Git ignore; artifact lịch sử đã tracked vẫn được Git theo dõi.

## Sử dụng

Từ repository root:

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/run_phase.py --list
.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_03_compact_sets/code/validate_phase_01_03.py
.venv312/Scripts/python.exe -B experiments/run_tests.py tests/test_query_generation.py experiments/algorithm_1/testing/code/test_phase_01_03.py
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
```

Scripts phase 02, 03 và 08 ghi output mặc định vào `testing/<phase>/runs/`. Phase 01 yêu cầu `--out`: dùng `testing/phase_01_input/runs/<run_id>/query.png`. Phase 04-07 chưa có task standalone. Regression logs vẫn ở `experiments/regression/runs/`.

## Kiểm tra di chuyển

Ngày 2026-10-14: chuyển 14 thư mục/lượt, **205 file**; tất cả SHA-256 khớp. Có 58 artifact lịch sử đã tracked. [OUTPUT_RELOCATION.json](docs/OUTPUT_RELOCATION.json) ghi đường dẫn cũ → mới, kích thước, hash và kết quả kiểm tra.

Regression repository: **306 passed** (`experiments/regression/runs/run_2809f0ecb8/`). Tests Phase 01-03: **9 passed, 1 xfailed** (`experiments/regression/runs/run_e21b6f5b3b/`), giữ nguyên lỗi crown coverage đã biết. Links, syntax và việc không còn output folders trong các phase đã được kiểm tra.
