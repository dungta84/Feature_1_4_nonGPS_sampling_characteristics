# Nghiên cứu phân vùng sông và cây

Thử nghiệm riêng cho `algo_1` trên ảnh
[`rung-ngap-man-can-gio-viviu-14.jpg`](../../../examples/rung-ngap-man-can-gio-viviu-14.jpg),
RGB **876 × 1095 pixel**, không resize. Hai lớp bắt buộc: **sông** và **cây**.
Không có mẫu đánh dấu tay, mô hình tải thêm hoặc thay đổi production.

**Trạng thái 2026-11-01:** đã chạy so sánh và kiểm tra trực quan; chưa chốt
phương pháp để lọc descriptor. Xem [báo cáo nghiên cứu](docs/FIRST_COMPARISON.md)
và [trạng thái chuyển Phase 02](docs/PHASE02_RESULT.md).

**Bổ sung theo yêu cầu chỉ loại sông lớn:** đã thử lọc lõi vùng nước rộng,
giữ các nhánh nước hẹp và dải gần bờ. Xem [phương pháp và kết quả](docs/MAIN_RIVER.md),
[hình 6 cấu hình](outputs/main_river/run/comparison.png). Đây là hậu xử lý
mask để nghiên cứu, chưa áp dụng lên descriptor.

```powershell
.venv312/Scripts/python.exe -B -m experiments.algo_1.river_tree_research.code.main_river
```

Cấu hình riêng `configs/main_river.json` đọc segmentation bundle đã đóng băng;
mọi output mới nằm ở `outputs/main_river/run*`, không chạy lại hoặc sửa run cũ.

## Mở kết quả hiện tại

- [Hình so sánh ảnh gốc / Lab-Otsu / Random Walker / mask nước cũ](outputs/run_4/figures/comparison.png).
- [Phóng to cây xám, bùn, bóng tối, thuyền/vệt sóng, cây nhỏ](outputs/run_4/figures/detail_comparison.png).
- [Mẫu tự sinh, xác suất lan nhãn và vùng khó phân biệt](outputs/run_4/figures/seeds_probability_uncertainty.png).
- [Overlay Random Walker](outputs/run_4/figures/random_walker_overlay.png).
- [Số liệu và thời gian](outputs/run_4/summary.json), [provenance](outputs/run_4/provenance.json),
  [hash artifact](outputs/run_4/manifest.json).

Xanh lam = sông; xanh lá = cây. Pixel ngoài canopy trong baseline **không phải
nước đã được xác minh**. Bùn, thuyền, bóng và cây chết vẫn bị buộc vào hai lớp.
Điểm số Random Walker không phải độ tin cậy ngữ nghĩa đã hiệu chuẩn.

## Tổ chức

```text
river_tree_research/
  code/       thuật toán thử nghiệm, xuất hình, kiểm thử, chuyển kết quả đã chọn
  configs/    initial.json và default.json
  tests/      synthetic controls, lỗi solver, artifact và chuyển run
  docs/       nhận xét trực quan, giới hạn, trạng thái Phase 02
  outputs/    mọi run, mask, array, hình, cache, logs, JUnit và snapshot nguồn
```

Theo chỉ dẫn riêng của chủ repository, nghiên cứu này giữ **mọi output trong
folder này** trước khi chốt phương pháp. Mỗi lượt tạo `run`, `run_2`, …; không
ghi đè. `outputs/` được Git ignore, không đi cùng source checkout.
Mỗi run thành công có bản sao nguồn thực thi, config, phiên bản thư viện,
hash input/output và kiểm tra PNG round-trip. Run lỗi giữ traceback và không
có completion manifest. Không sửa `TEMP`, `TMP`, `PYTHONPATH` hay môi trường Python.

## Chạy lại

Từ repository root, dùng interpreter đã có:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algo_1.river_tree_research.code.run_experiment
.venv312/Scripts/python.exe -B -m experiments.algo_1.river_tree_research.code.run_checks
.venv312/Scripts/python.exe -B -m experiments.algo_1.river_tree_research.code.run_checks --regression
```

Runner checks dùng cùng pytest suite và cách cô lập artifact của repository,
nhưng ghi vào `outputs/tests*` hoặc `outputs/regression*` của nghiên cứu này.
Regression gồm `tests/` hiện có và tests nghiên cứu; không quét các nhánh
thử nghiệm không liên quan. Tạo cấu hình mới và truyền `--config <path>` khi
muốn so sánh tham số; không ghi đè các bundle đã lưu.

`initial.json` giữ tolerance solver `0.001` như kế hoạch ban đầu; cấu hình này
đã phát cảnh báo miền xác suất trên ảnh thật. `default.json` dùng tolerance
**siết xuống `0.000001`**, giữ nguyên beta, tiêu chí màu và ngưỡng kiểm tra
xác suất `0.001`. Không nới tolerance xác suất hoặc bỏ qua cảnh báo để cho pass.

## Chuyển kết quả sau khi chốt

Chỉ khi đã chọn phương pháp và có nhận xét trực quan, gọi riêng:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algo_1.river_tree_research.code.publish_result --run outputs/run_4 --method random_walker --review docs/FIRST_COMPARISON.md
```

Lệnh trên là **ví dụ cho bước sau**, chưa được thực thi trên kết quả thật.
`--method` là lựa chọn tường minh của người chốt, không phải kết luận tự động
từ số pixel. Công cụ chuyển nguyên bundle vào thư mục mới:

```text
experiments/algo_1/testing/02_segmentation/runs/trials/river_tree_segmentation/report*/
  run/                  giữ nguyên mọi byte và provenance của run nguồn
  relocation.json       ánh xạ nguồn/đích, SHA-256 trước và sau
  visual_review.md       bản sao nhận xét, nằm ngoài bundle đã đóng băng
  summary.md            tài liệu báo cáo Phase 02
```

Run có artifact sai hash hoặc chưa hoàn tất sẽ bị từ chối. Khi chuyển xong,
công cụ cập nhật tài liệu trạng thái được liên kết từ README này và tái tạo
`testing/RUN_INDEX.md`. Các run khác ở lại nghiên cứu. Code/công cụ không
được tự động tích hợp vào pipeline và chưa có bước loại descriptor trên sông.
