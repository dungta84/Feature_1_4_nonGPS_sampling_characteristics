# Output chuẩn hiện tại — 2026-10-19

Theo yêu cầu mới của owner, output chính đã hoàn thành nằm trực tiếp dưới
`testing/<phase>/runs/`. `runs/trials/` giữ comparisons, previews, debug và audits.
Quy tắc này supersedes việc mặc định đưa mọi run mới vào trials trong ghi nhận
2026-10-16, đối với hai runner localization/pipeline chính.

## Các bộ được đưa ra ngoài trials

| Bộ | Vị trí hiện tại | Nội dung |
|---|---|---|
| Phase 07 tau60/R60 | [Database và crop](../phase_07_matching/runs/run_20261018_121325_448783/tau_60_R60/) | 41 reference descriptors và crop baseline 233×299 |
| Phase 08 baseline | [Single crop](../phase_08_localization/runs/run_20261019_092237_463424_single_crop/summary.md) | Independent query candidates; sai số tâm 3.584664 px |
| Phase 08 pipeline | [End-to-end](../phase_08_localization/runs/run_20261019_094527_842778_end_to_end/summary.md) | Fresh reference database + crop giữa ảnh; sai số tâm 193.398107 px |

**Output chuẩn là artifact chính để sử dụng và tra cứu, không chứng nhận
localization đúng.** Kết quả end-to-end vẫn là retrieval sai vị trí.
Không chọn lại tham số hoặc chạy lại thuật toán trong lần tổ chức này.
Approved descriptor flow tau80/R80 của Phase 03/05/06 giữ nguyên.
PDF review và source-audit snapshots vẫn ở trials.

## Bảo toàn dữ liệu và provenance

Di chuyển nguyên 3 thư mục, **146 file**; SHA-256 trước/sau đều khớp.
Không sửa JSON, logs, PNG, NPZ hoặc completion manifests bên trong run.
Các paths đóng băng trong run vẫn thể hiện nơi chúng được tạo.

[CURRENT_OUTPUTS.json](../CURRENT_OUTPUTS.json) ghi vị trí chuẩn và aliases
source → target. `common.long_path` giải quyết các paths cũ khi đọc metadata,
nguồn ảnh hoặc input hashes. Alias chỉ nằm trong testing; paths đang tồn tại
được ưu tiên. Không tạo bản sao hoặc symlink trong trials.
[Manifest di chuyển](CURRENT_OUTPUT_RELOCATION_20261019.json) chứa hash và kích
thước từng file để kiểm tra độc lập.

## Run mới

`run_end_to_end` và `phase_08_localization.code.run_algorithm_1` mặc định tạo
fresh folder trực tiếp dưới `testing/phase_08_localization/runs/`.
`--out` vẫn có thể chỉ định một subdirectory mới trong `runs/trials/`
khi chủ động chạy so sánh/debug. Các runner comparison và audit giữ defaults trials.
Không ghi đè run đã có.
