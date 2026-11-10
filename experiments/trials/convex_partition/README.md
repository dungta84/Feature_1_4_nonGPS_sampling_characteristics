# Kết quả kiểm tra mới — 2026-10-09

Lượt đã xác minh: **run_2026_10_09_01**. Hướng dẫn dùng để chạy:
[check_convex](../../../docs/Task01_Convex_and_Algo1/convex/check_convex/CLI_DEMO.md)
và [partition](../../../docs/Task01_Convex_and_Algo1/convex/partition/CLI_DEMO.md).

Đã xóa **28 file log cũ** trong hai nhánh check_convex và partition.
[Danh sách đã xóa](cleanup_old_logs_2026_10_09.json) ghi đường dẫn và SHA-256.
Sau đó đã xóa **9 thư mục kết quả trước khi đổi nhãn trắng–đen**, gồm 251 tệp,
theo yêu cầu. Xem [danh sách thư mục đã xóa](cleanup_pre_black_white_2026_10_09.json).
Giữ lại bốn nhóm test mới và hai thư mục label_colors_2026_10_09;
94 tệp trong các nhóm này đã được đối chiếu SHA-256, không đổi.
Các log mới nằm riêng trong logs/ của từng lượt.

| Kiểm tra | Dữ liệu | Thư mục | Kết quả |
|---|---|---|---|
| check_convex | 106 vùng rừng | [check_convex_non_convex](check_convex/check_convex_non_convex/README.md) | 106 hợp lệ, 106 không lồi, 0 lỗi |
| check_convex | 20 hình tự sinh | [check_convex_convex](check_convex/check_convex_convex/README.md) | 20 hợp lệ, 20 lồi, 0 lỗi |
| partition | 106 vùng rừng | [partition_non_convex](partition/partition_non_convex/README.md) | Greene: 4.115 mảnh; Hertel–Mehlhorn: 4.417 mảnh; 106/106 vùng đạt mỗi thuật toán |
| partition | 20 hình tự sinh | [partition_convex](partition/partition_convex/README.md) | Mỗi thuật toán: 20 mảnh; mỗi đa giác giữ một mảnh; 0 lỗi |

```text
results/convex_partition/
├── check_convex/
│   ├── check_convex_non_convex/run_2026_10_09_01/
│   │   └── figures/, metrics/, logs/
│   └── check_convex_convex/run_2026_10_09_01/
│       └── figures/, metrics/, geometry/, logs/
└── partition/
    ├── partition_non_convex/run_2026_10_09_01/
    │   ├── greene/             # figures/, metrics/, geometry/
    │   ├── hertel_mehlhorn/    # figures/, metrics/, geometry/
    │   └── logs/, metrics/    # log mới và pytest.xml
    └── partition_convex/run_2026_10_09_01/
        ├── greene/             # figures/, metrics/, geometry/
        ├── hertel_mehlhorn/    # figures/, metrics/, geometry/
        └── logs/
```

Tập rừng là [C_k_crowns.geojson](../../algo_1/testing/08_localization/results/trials/output_steps/C_k_crowns.geojson),
106 đa giác, ID 1–106, 8.205 đỉnh; nền ảnh là
[rừng Cần Giờ](../../../examples/rung-ngap-man-can-gio-viviu-14.jpg).
Tập lồi có 20 đa giác, ID 1–20, 420 đỉnh, gồm CW, CCW và đỉnh thẳng hàng.
Đã sinh lại GeoJSON/canvas bằng generator và xác nhận khớp byte với
[mẫu được chứng nhận độc lập](../../../tests/fixtures/convexity/README.md).
Hai phép kiểm tra đọc cùng tập tự sinh mới trong geometry/ của check_convex_convex.
Dữ liệu nguồn giữ nguyên; không chạy lại segmentation.

Classification dùng 5 warmup, 100 lần đo/đa giác. Partition chạy tuần tự
Greene và Hertel–Mehlhorn, 5 warmup, 31 mẫu, block tối thiểu 10 ms.
Tập lồi là dữ liệu nhân tạo: dùng hình overview synthetic để xem đúng tiêu đề
và đơn vị; hình classification tổng hợp vẫn dùng mẫu tiêu đề canopy/GSD cũ.
Nhãn ID lồi: chữ trắng/nền đen; ID không lồi: chữ đen/nền trắng.

Hồi quy: **306 passed, 8 warnings, 34.40 s**.
[Log pytest](partition/partition_non_convex/run_2026_10_09_01/logs/full_pytest.log) ·
[JUnit XML](partition/partition_non_convex/run_2026_10_09_01/metrics/pytest.xml).
Đã đọc lại **8.572 mảnh** xuất ra: tất cả lồi, vòng đóng đúng, giữ đỉnh và ID cha,
đạt kiểm tra diện tích, chồng lấn, độ phủ và biên. Symmetric difference và
sai lệch biên lớn nhất bằng 0; sai số chồng lấn số học trong tolerance.
Xem [manifest xác minh](verification_run_2026_10_09_01.json) để đọc lệnh, exit code,
thời gian, SHA-256 và kiểm tra hình học.

Chạy lại từ repository với tên lượt chưa tồn tại:

```powershell
.\.venv312\Scripts\python.exe -B results/convex_partition/rerun_tests.py --run-name run_2026_10_09_02
.\.venv312\Scripts\python.exe -B results/convex_partition/verify_results.py --run-name run_2026_10_09_02
.\.venv312\Scripts\python.exe -B results/convex_partition/write_index.py --run-name run_2026_10_09_02
```

Script chạy lại từ chối output đã tồn tại và không tự xóa log/kết quả cũ.

<details>
<summary>Chỉ mục lịch sử — các thư mục trước lần đổi nhãn trắng–đen đã bị xóa</summary>

# Convex processing output index

Reorganized **2026-10-09**. These two stage directories mirror
[the Task02 documentation](../../../docs/Task01_Convex_and_Algo1/README.md).

| Stage | Output directory | Guides |
|---|---|---|
| Step A: validate/classify convex or nonconvex | [check_convex](check_convex/) | [CLI](../../../docs/Task01_Convex_and_Algo1/convex/check_convex/CLI_DEMO.md), [data](../../../docs/Task01_Convex_and_Algo1/convex/check_convex/DATA_PIPELINE.md), [report](../../../docs/Task01_Convex_and_Algo1/convex/check_convex/TECHNICAL_REPORT.md) |
| Step B: convex partition, piece validation and benchmarking | [partition](partition/) | [CLI](../../../docs/Task01_Convex_and_Algo1/convex/partition/CLI_DEMO.md), [data](../../../docs/Task01_Convex_and_Algo1/convex/partition/DATA_PIPELINE.md), [report](../../../docs/Task01_Convex_and_Algo1/convex/partition/TECHNICAL_REPORT.md) |

Within check_convex:

- demo_run_convex/synthetic (`check_convex/demo_run_convex/synthetic/`; đã xóa): 20 convex controls.
- demo_run_non_convex/real (`check_convex/demo_run_non_convex/real/`; đã xóa): 106 nonconvex crowns.
- documentation_audit_2026_10_09 (`check_convex/documentation_audit_2026_10_09/`; đã xóa): dated real/synthetic audit and logs.
- metrics (`check_convex/metrics/`; đã xóa): original classification CSV/JSON.
- reorganization_demo_2026_10_09 (`check_convex/reorganization_demo_2026_10_09/`; đã xóa): fresh real/synthetic CLI replay after migration.

Within partition:

- step_b_2026_10_09 (`partition/step_b_2026_10_09/`; đã xóa): teaching L/U, individual crowns,
  all crowns, convex partition controls, scaling, logs and validation evidence.
- preparation/metrics (`partition/preparation/metrics/`; đã xóa): dated environment/build,
  header probe and paper review; these are preparation records, not benchmarks.
- reorganization_verification_2026_10_09 (`partition/reorganization_verification_2026_10_09/`; đã xóa):
  migration snapshot, before/after hashes, file mapping and link/test checks.
- reorganization_demo_2026_10_09 (`partition/reorganization_demo_2026_10_09/`; đã xóa): fresh L/U CLI replay with both backends.

**Partition convex_controls belongs under partition**, because it tests the
partition API's unchanged-convex behavior. It is distinct from classification
of the same source fixture under check_convex.

## Migration table

All paths below are relative to this directory.

| Old location | Current location |
|---|---|
| demo_run_convex/ | check_convex/demo_run_convex/ |
| demo_run_non_convex/ | check_convex/demo_run_non_convex/ |
| documentation_audit_2026_10_09/ | check_convex/documentation_audit_2026_10_09/ |
| metrics/convexity_classification.csv | check_convex/metrics/convexity_classification.csv |
| metrics/convexity_summary.json | check_convex/metrics/convexity_summary.json |
| Remaining preparation files in metrics/ | partition/preparation/metrics/ |
| step_b_2026_10_09/ | partition/step_b_2026_10_09/ |

Artifacts were moved, not regenerated or rewritten. Paths recorded inside
historical logs, summaries and execution handoffs identify their original
execution locations; use this mapping to locate them now. Original counts,
dates, provenance and benchmark measurements remain intact.

Twelve historical Step A artifacts were already missing before this operation;
they were not recreated. Their documentation references are now plain text,
with the absence noted. Existing source datasets/images remain unchanged.
Choose a fresh per-run output directory in the appropriate stage.

Verification: all 243 moved artifacts retain their original SHA-256 values.
The focused output/CLI regression passed 39 tests in 7.03 s. The new-path
classification replay confirmed 106 valid nonconvex crowns and 20 valid
convex controls; the partition replay accepted both L/U parents, yielding
7 Greene pieces or 5 HM pieces. An existing destination correctly returned
exit 2. These replays do not replace the original full-suite or benchmark
records. Branch, HEAD and the empty staging index remain unchanged.

</details>
