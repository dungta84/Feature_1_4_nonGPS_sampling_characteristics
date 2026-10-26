# Output relocation — 2026-10-11

## Retired per-gallery HCMUT experiment — 2026-10-26

The owner requested removal of `experiments/hcmut_v2_feature4/`. Its code remains
recoverable from Git revision `28c2a512d41eb9b256b6be7c23d3d44599cc6c1d`.
All original run contents are preserved under
[`retired_hcmut_v2_feature4_20261026/historical_runs/`](runs/retired_hcmut_v2_feature4_20261026/historical_runs/),
with a [before/after hash verification](runs/retired_hcmut_v2_feature4_20261026/verification.json).
Archived paths inside these frozen files describe their creation-time locations.

The full-reference workspace remains `hcmut_feature 4/`. Its query adapter uses
the existing byte-preserved `src/compat/preprocessing.py` and `georeference.py`.
Historical source paths still resolve through `m2_io.source_file()` with the
recorded SHA-256 check; geometry, descriptors and matching are unchanged.

Verification preserved all 1,619 files in 11 historical runs byte for byte.
Six compatibility checks and 122 current M2/M3 regression checks passed. One
optional historical M3 prediction/evaluation replay was skipped because no
benchmark/evaluation arguments were supplied; localization was not rerun.

## Earlier relocation records

Theo yêu cầu của chủ repository, chuyển output và script thử nghiệm vào `experiments/` trước khi chốt thay đổi production. Không chạy lại segmentation để thay thế kết quả cũ.

| Đường dẫn trước | Đường dẫn hiện tại |
|---|---|
| `results/compact_set_audit/` | `experiments/compact_set_audit/` |
| `results/convex_partition/` | `experiments/convex_partition/` |
| `results/fixed_heading*/` | `experiments/uav_localization/results/fixed_heading*/` |
| `examples/output*/` | `experiments/uav_localization/results/output*/` |
| `examples/benchmark_convex_partition.py`, `generate_partition_fixtures.py`, `plot_convexity_fixture.py` | `experiments/convex_partition/code/` |
| Các script `.py` thử UAV/query còn lại trong `examples/` | `experiments/uav_localization/code/` |
| `tex-examples/` | `experiments/uav_localization/tex-examples/` |
| `build*.log` ở root | `experiments/build_diagnostics/logs/` |

Lượt di chuyển: [run_20261011_120631_295716](runs/run_20261011_120631_295716/).

- [Manifest](runs/run_20261011_120631_295716/metrics/relocation_manifest.json): 27 lần di chuyển, 287 file; SHA-256 khớp ngay sau khi chuyển.
- [Sửa đường dẫn](runs/run_20261011_120631_295716/metrics/path_repairs.json): các chỉnh sửa riêng cho script, config, test references, navigation và link targets. Số liệu, hình học và log lịch sử không được viết lại.
- Dữ liệu đầu vào và thuật toán production giữ nguyên. Trong production chỉ sửa một hằng đường dẫn `DEFAULT_GEOJSON` để CLI tìm được file đã chuyển; README fixture cũng chỉ sửa link generator. Branch/HEAD không đổi.

Đường dẫn nằm bên trong JSON/log và prose lịch sử mô tả vị trí tại thời điểm chạy. Không dùng chúng làm vị trí hiện tại nếu không tra bảng trên. Những tài liệu/output đã được chủ repository xóa trước đây không được phục hồi.

`verify_results.py` lịch sử của convex partition còn phụ thuộc các cleanup manifest đã vắng mặt trước lần di chuyển này. Không tái tạo chúng và không dùng script đó để ghi lại manifest lịch sử; dùng regression runner cho kiểm tra hiện tại.

## Algorithm 1 phase organization ? 2026-10-11

B?ng tr?n gi? l?i v? tr? sau l??t gom ??u ti?n. V? tr? m?i nh?t n?m trong [Algorithm 1 phase index](../algorithm_1/README.md).

| T? sau l??t gom ??u | Hi?n t?i |
|---|---|
| `experiments/segmentation_comparison/` | `experiments/algorithm_1/phase_02_segmentation/` |
| `experiments/compact_set_audit/` | `experiments/algorithm_1/phase_03_compact_sets/runs/` |
| `experiments/uav_localization/` | `experiments/algorithm_1/phase_08_localization/` |
| `experiments/uav_localization/code/generate_query.py` | `experiments/algorithm_1/phase_01_input/code/generate_query.py` |

[Manifest l??t chia phase](runs/run_20261011_122742_404340/metrics/phase_relocation.json): 209 file ???c chuy?n, ki?m tra SHA-256 kh?p tr??c khi s?a ???ng d?n.
