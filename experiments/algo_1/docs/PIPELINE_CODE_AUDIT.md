# Audit Phase 01–08 và source inventory — 2026-10-19

Sau snapshot integration bên dưới, owner yêu cầu đưa
[output chuẩn ra ngoài trials](../testing/docs/CURRENT_OUTPUTS.md).
Inventory được giữ như snapshot source tại thời điểm audit, không viết lại
hash/counts lịch sử cho thay đổi tổ chức output sau đó.

## Kết luận

Đã nối một pipeline **numerical pixel localization** chạy từ reference RGB và
query/crop riêng, dựng reference database trong chính lượt chạy. Chưa đủ cơ sở
gọi đây là hệ thống định vị địa lý hoàn chỉnh/đã validation theo paper.
Xem [lệnh chạy và output](END_TO_END_PIPELINE.md).

Baseline audit là commit `f2e4e5c`. Toàn repository lúc đó có 143 file nguồn
Python/C++/header, 19.406 dòng vật lý; 130 file Python parse được bằng AST.
Không tính environments, build artifacts, ignored runs hoặc bản nguồn `.py.txt`.
Dòng vật lý gồm comment, docstring và dòng trống; không phải complexity metric.

## Thống kê từng phase tại baseline

| Phase | Code files | Code lines | Test files | Test lines |
|---|---:|---:|---:|---:|
| 01 | 1 | 27 | 0 | 0 |
| 02 | 1 | 172 | 0 | 0 |
| 03 | 3 | 695 | 0 | 0 |
| 04 | 2 | 178 | 0 | 0 |
| 05 | 7 | 1359 | 6 | 509 |
| 06 | 4 | 566 | 2 | 227 |
| 07 | 5 | 561 | 2 | 275 |
| 08 | 10 | 1654 | 1 | 173 |
| **Tổng phase code/tests** | **33** | **5212** | **11** | **1184** |

Ngoài bảng: common + hai entrypoints cũ = 3 file/295 dòng; testing/code =
7 file/904 dòng; legacy report generator = 1 file/381 dòng. Phase 01–03 không có
tests folder riêng nhưng có regression trong testing/code và suite chính.
Production dependency `python/gvd_uav`: 14 file/2664 dòng;
`cpp/`: 7 file/1295 dòng. Không cộng các dependency này lần nữa vào tổng repo.

## Inventory đầy đủ trước/sau

- [Bảng từng file sau thay đổi](code_audit/inventory.md).
- [CSV trước](code_audit/inventory_before.csv) / [CSV sau](code_audit/inventory_after.csv).
- [JSON trước](code_audit/inventory_before.json) / [JSON sau](code_audit/inventory_after.json).
- [Tổng và file thay đổi](code_audit/summary.json).

Mỗi record có path, phase, role, language, dòng tổng/không trống, số function/class,
dependencies, tests liên quan và phạm vi paper. Dependencies/tests là static
import graph cộng explicit native/runpy associations, **không phải đo coverage**.
C++ được thống kê text/includes, không tuyên bố AST C++ hay complexity proof.
Scanner không import các file đang audit; `audit_compact_sets.py` có top-level
execution nên không được bulk-import để đếm code.

Lệnh tạo fresh inventory:

```powershell
.\.venv312\Scripts\python.exe -B -m experiments.algorithm_1.testing.code.audit_sources --baseline f2e4e5c
```

## Phase → implementation → paper coverage

| Phase | Luồng đang dùng | Đánh giá |
|---|---|---|
| 01 | RGB input, independent PNG crop/file, explicit pixel frame | Đã nối; chưa có map registration |
| 02 | `image_io.segment_rgb`; Phi/g của descriptor từ `common.paper_example_fields` | Có fields hữu hạn và cùng công thức; watershed coverage có defect được ghi nhận |
| 03 | `find_canopy_regions`, convex hull giữ original IDs | Compact polygon/hull application model; khác ten manual disks trong ví dụ paper |
| 04 | Sampled nearest-hull ownership, continuous distance equations, geometry validation | Khoảng cách tới sets; chưa certified complete GVD/cells |
| 05 | Multigrid numerical interior ties, revalidation, CC original medoid | Có subset interior candidates; prescribed Gamma chưa triển khai |
| 06 | Half-open radial/angular bins, clipped ROI, float64 raw two-block quadrature | Đã triển khai 64+64, không normalize; numerical approximation và units rõ |
| 07 | Versioned pixel database, hash/row checks, all-pairs weighted argmin/Top-k | Đã triển khai retrieval; không calibrated correctness/rejection threshold |
| 08 | Reference-candidate pixel lookup, separate centre extension, GT after prediction | Đã nối end-to-end theo pixel; chưa georeferenced localization/flight validation |

Paper không bắt buộc một segmentation architecture hay hull representation.
Chọn hulls, tau60/R60 và interior-only phải được khai báo; không xem đó là tái tạo
chính xác ví dụ Can Gio ten disks/R160 trong manuscript. Nếu không dùng Gamma,
không gọi các river-interface samples legacy là prescribed pairwise ties.
GSD 0.1 m/px là giả định phục vụ segmentation, không thiết lập CRS hoặc GPS.

## Findings và thay đổi trong lượt này

1. **Thiếu fresh reference-to-query orchestrator:** đã bổ sung `run_end_to_end`,
   dùng lại `run_pipeline` và Phase 08 runner, không copy geometry algorithms.
2. **Thiếu direct reference-image hash trong database sinh bởi generic sweep:**
   metadata mới có `reference_image_sha256`, được kiểm tra trước query inference.
   Database lịch sử giữ nguyên bytes/schema compatibility.
3. **Lỗi relocation:** test fixture generator và README fixture còn trỏ
   `experiments/convex_partition/code/`; sửa link tới `experiments/trials/convex_partition/code/`.
   Không thay fixture data hoặc partition algorithm.
4. **Status/docs cũ:** registry cập nhật theo mức numerical pixel integration,
   FILE_MAP và contracts có ghi nhận mới; các đoạn lịch sử/dates giữ nguyên.
5. **Segmentation defect:** hai strict xfail thể hiện watershed không label hết
   canopy trong Lab/HSV crowns. Không sửa production để làm mất dấu vấn đề này.
6. **Reliability chưa đạt:** crop giữa ảnh cho sai số 193.398107 px dù minimum
   descriptor là duy nhất. `matched` chỉ là retrieval status, không phải đúng GT.

Legacy normalized SABD demos, EDT comparison, spatial NMS, controlled query có
inherited centers và các audit scripts được giữ để đối chiếu. Chúng không được
dùng thay online query detection của pipeline raw-128D mới.

## Validation và giới hạn

Trước integration: **504 passed, 2 xfailed, 1 failed**, 78.36 s; test failed là
đường dẫn generator đã nói ở trên. Logs:
`experiments/regression/runs/run_9dbc2d9421/`.
Kết quả regression sau integration được ghi thêm sau lượt kiểm tra cuối.

Tests mới kiểm tra crop giữa ảnh/kích thước lẻ/out-of-bounds, config precedence,
fresh reference build không cache, query độc lập, generated/external equivalence,
GT thay đổi không thay prediction, missing GT, reference/query rỗng, hashes,
row mappings, manifests và không overwrite. Inventory tests chứng minh text/AST
inspection không chạy top-level code và kiểm tra cách đếm/link tests.

Georeference, completeness GVD, Gamma candidates, descriptor discriminability,
scale/viewpoint robustness và đánh giá bay độc lập vẫn cần công việc riêng.
Không suy ra các điều đó từ số lượng dòng code hoặc số test đã pass.

## K?t qu? sau integration

Current snapshot: **147 source files / 20,078 d?ng v?t l?**, 134 file Python ?? parse AST. Snapshot tr??c/sau c? hashes c?a normalized source text v? diff line counts t?ng file.

Full regression: **534 passed, 2 xfailed**, 86.78 s, 26 warnings t? scikit-image/NumPy deprecation. Log/JUnit: `experiments/regression/runs/run_ae59861e44/`. Sau ch?nh s?a cu?i ? CLI output path v? native inventory metadata, focused checks: **4 passed**, 0.97 s; `experiments/regression/runs/run_e4c32b960a/`.

Source inventory snapshot: `experiments/algorithm_1/testing/phase_08_localization/runs/trials/run_20261019_094900_350336_source_audit/`. Source counts kh?ng ??i khi copy snapshots CSV/JSON/Markdown sang docs v? ch?ng kh?ng ph?i source extensions ???c ??m.
