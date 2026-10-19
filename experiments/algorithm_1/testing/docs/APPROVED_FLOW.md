# Flow đã duyệt — 2026-10-16

2026-10-19: [Output chuẩn mới của Phase 07/08](CURRENT_OUTPUTS.md) đã đưa ra ngoài
trials theo yêu cầu owner. Approved tau80/R80 descriptor bundles trong tài liệu
này giữ nguyên; các ghi nhận và kết quả ngày 2026-10-16 bên dưới không bị viết lại.

Ảnh Can Gio → Lab/Otsu → watershed crowns → 106 vùng → convex hull giữ ID →
171 candidate không EDT → CC + medoid tau_s=80 px → 21 điểm x* →
4 vòng × 16 sector tại R=80 px → W_geom, W_app → descriptor S=128D.

## Output chính

Cùng mã `run_20261016_105021_979654_approved_flow`:

- [Phase 03](../phase_03_compact_sets/runs/run_20261016_105021_979654_approved_flow/summary.md): original regions,
  106 hulls trước EDT, original/separated labels và ảnh nguồn. Không giữ EDT labels.
- [Phase 05](../phase_05_candidates/runs/run_20261016_105021_979654_approved_flow/summary.md): 171 raw candidates,
  21 medoid tau=80, geometry, metrics, CSV và hình raw/retained.
- [Phase 06](../phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/summary.md): Phi/g, IDs,
  [từng ô và giá trị W/S](../phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/descriptors/R80/cells_and_integrals.json),
  [NPZ hai khối](../phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/descriptors/R80/blocks.npz),
  [hình tổng quan R80](../phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/figures/overview_R80.png)
  và 21 hình chi tiết. Chỉ giữ R=80 trong bộ chính.

[APPROVED_FLOW.json](../APPROVED_FLOW.json) là manifest chọn flow;
[APPROVED_FLOW_RELOCATION.json](APPROVED_FLOW_RELOCATION.json) ghi hash và vị trí
trước/sau của từng file. Mỗi bộ chính có thêm `manifest.json` riêng.

Phase 01/02 chưa có output riêng: nguồn ảnh là
`examples/rung-ngap-man-can-gio-viviu-14.jpg`, 876×1095, không resize;
Lab/Otsu và watershed crowns lấy từ nguồn đã lưu, thông số trong Phase 03.
GSD 0.1 m/px là giả định. Phase 04 chưa có output GVD đầy đủ riêng: nhánh
Phase 05 lấy khoảng cách liên tục tới hull và refine nghiệm số đồng khoảng
cách ba vùng. Các hull có giao nhau; đây không phải GVD được CGAL chứng nhận.
Phase 07/08 chưa có output thuộc flow mới; các kết quả định vị cũ là legacy.

## Tính W(x*) đã nằm trong flow

Với mỗi điểm x*, cạnh vòng `[0,20,40,60,80]` px và 16 sector:

```text
W_geom[i] = sum(Phi[p] * pixel_area)          với p thuộc A_i(x*)
W_app[i]  = sum(g[p] * Phi[p] * pixel_area)
S(x*)     = concat(W_geom, W_app)
```

`W_geom.shape=(21,64)`, `W_app.shape=(21,64)`, `S.shape=(21,128)`.
Phi mềm = `clip((2G-R-B-5)/87,0,1)` từ RGB gốc;
g = `(.299R+.587G+.114B)/255`. Các field này khác field Lab/ExG legacy của
segmentation. Pixel area=1 px², float64, không normalize. Gốc trái dưới,
y hướng lên, góc CCW từ +x, cell=`ring*16+sector`; disk giao ảnh, khoảng nửa mở.
Đây là bộ đã tính, không chỉ hình chia ô. Chưa thực hiện matching/đánh giá bay.

## Trials và bảo toàn lịch sử

- Chuyển 16 thư mục, tổng 317 file, giữ nguyên toàn bộ hash; không xóa dữ liệu.
- 39 artifact chính được sao chép/chọn từ nguồn. Chỉ NPZ labels được chọn lại
  hai mảng trước EDT; kiểm tra mảng bằng nhau với nguồn. Không chạy lại thuật toán.
- So sánh segmentation, EDT, NMS, tau khác, preview và cả hai integral sweep
  cũ nằm dưới `testing/<phase>/runs/trials/`.
- 11 thư mục legacy Phase 08 nằm dưới `results/trials/`, giữ nguyên tên/nội dung.
- Công cụ, tài liệu và manifest giữ nguyên nhóm chức năng. Chỉ sửa đích liên kết
  trong báo cáo lịch sử; các run và JSON/log lịch sử giữ nguyên bytes.
- Script thử nghiệm mặc định ghi vào `runs/trials/`, thư mục mới mỗi lần.
  Config descriptor mặc định hiện chỉ tính tau=80, R=80 từ bộ Phase 05 chính.

## Kiểm tra

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.testing.code.validate_approved_flow
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_06_descriptor/tests experiments/algorithm_1/testing/code/test_output_organization.py
```

Audit xác nhận hash của 317 file đã chuyển và 39 artifact chính; IDs/vị trí
khớp nguồn, concatenation đúng, và đối chiếu cả 21 bộ W với tổng trực tiếp
trên Phi/g, rtol=1e-12, atol=1e-9. Sai lệch tối đa 1.0801e-12.
Audit logs được lưu trong `phase_06_descriptor/runs/trials/`, không lẫn bộ chính.
Các lỗi import `experiments.overlap_resolution` và script fixture ở đường dẫn
cũ đã tồn tại trước lần sắp xếp này; không sửa geometry để che các lỗi đó.

Kết quả kiểm tra sau khi sắp xếp:

- Suite liên quan: **58 passed, 2 xfailed, 6 warnings**;
  `experiments/regression/runs/run_d699cf21e9/`.
- Suite mở rộng cuối: **363 passed, 1 failed, 2 xfailed, 14 warnings**;
  `experiments/regression/runs/run_345b3e8bb1/`. Lỗi còn lại là
  `test_fixture_generator_reproducible` gọi script ở vị trí cũ, đã có trước task.
  Đường dẫn dữ liệu geometry mặc định và test lịch sử đã được sửa theo vị trí
  `results/trials/output_steps/`; không thay dữ liệu hoặc thuật toán geometry.
- CLI descriptor mặc định đã chạy từ bộ Phase 05 chính, chỉ R=80, ghi vào trials:
  `phase_06_descriptor/runs/trials/run_20261016_105429_716834_integral_tau80/`.
  Tất cả mảng NPZ bằng chính xác từng giá trị với bộ W/S chính.
- Audit cuối tại `phase_06_descriptor/runs/trials/run_20261016_105520_533456_flow_audit/`:
  317 file di chuyển, 39 artifact chọn và cả 21 tích phân đều PASS.
- Git nhận 58 file lịch sử là đổi đường dẫn R100, không có file bị xóa.
  333 liên kết trong tài liệu hiện hành đã thay đổi đều tồn tại; các liên kết
  bên trong run lưu trữ giữ nguyên như lịch sử để bảo toàn bytes.
