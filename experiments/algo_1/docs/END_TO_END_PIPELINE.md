# Reference RGB → crop/query → localization — 2026-10-19

Pipeline numerical theo pixel đã nối từ Phase 01 đến Phase 08. Một lần chạy
tự dựng database reference từ RGB và phát hiện query candidates độc lập.
Không cần historical runs/cache. Đây chưa phải hệ thống định vị địa lý hoàn chỉnh
theo manuscript: xem [audit code và mức đáp ứng paper](PIPELINE_CODE_AUDIT.md).

Theo [quy tắc output chuẩn mới](../testing/docs/CURRENT_OUTPUTS.md), run chính
nằm trực tiếp dưới Phase 08 `runs/`; trials dành cho so sánh/debug/audit.
Các paths đã đóng băng trong output cũ được giữ và có relocation aliases.

## Setup và một lệnh chạy

Dùng Python 3.12 và editable native package theo
[Windows setup](../../../docs/WINDOWS_SETUP_NGHIA.md). Chạy từ repository root:

```powershell
.\.venv312\Scripts\python.exe -B -m experiments.algorithm_1.run_end_to_end --reference examples/rung-ngap-man-can-gio-viviu-14.jpg --crop-size 233 299
```

`--crop-size WIDTH HEIGHT` tự cắt giữa reference:
`LEFT=(W-WIDTH)//2`, `TOP=(H-HEIGHT)//2`. Crop dùng tọa độ cạnh pixel;
khi hiệu kích thước lẻ, LEFT/TOP làm tròn xuống. Không resize/xoay hoặc thử lại
crop khác. Chiều rộng/cao bắt buộc dương và không vượt reference.

Hai chế độ còn lại:

```powershell
.\.venv312\Scripts\python.exe -B -m experiments.algorithm_1.run_end_to_end --reference reference.jpg --query query.png
.\.venv312\Scripts\python.exe -B -m experiments.algorithm_1.run_end_to_end --reference reference.jpg --crop 458 421 233 299
```

Ba chế độ `--query`, `--crop-size`, `--crop` loại trừ nhau. Query có sẵn
được đọc kích thước từ file, giả định cùng scale và không xoay so với reference.
Không tự tìm crop offsets từ nội dung RGB.

## Cấu hình

| Tham số | Mặc định | Ý nghĩa |
|---|---|---|
| `--gsd` | 0.1 m/px, giả định | Scale dùng cho segmentation; không thiết lập georeference |
| `--tau-s` | 60 px | CC + original medoid cho cả reference/query |
| `--radius` | 60 px | 4 rings bằng nhau, 16 sectors, raw 128D |
| `--lambda-g` | 1 | Trọng số block hình học |
| `--lambda-a` | 0.5 | Trọng số block appearance |
| `--top-k` | 5 | Số reference matches xuất cho từng query |
| `--ground-truth` | Không có | Sidecar evaluation chỉ cho query có sẵn |
| `--out` | Fresh timestamp run | Chỉ subdirectory mới dưới Phase 08 testing/runs |

JSON config tương đương:

```powershell
.\.venv312\Scripts\python.exe -B -m experiments.algorithm_1.run_end_to_end --config experiments/algorithm_1/phase_08_localization/configs/end_to_end_center_crop.json
```

CLI explicit ghi đè JSON, rồi mới dùng defaults. Khi CLI đổi chế độ query,
chế độ query cũ trong JSON được bỏ. Paths input/config là paths cung cấp bởi
người chạy; relative image paths resolve từ repository root.
Trọng số cố định trước evaluation; không normalize hoặc tune trên crop thử.

Query có sẵn có thể thêm `--ground-truth query.json`, với các trường
`x0,y0,width,height`, và `center_x,center_y` tùy chọn (góc trái trên).
Không có ground truth thì `evaluation.status=not_provided`, không có error=0 giả.
Crop tự sinh có sidecar riêng dưới `evaluation/`; không đọc nó trước prediction.

## Luồng thực thi

1. **Phase 01:** decode RGB và lưu PNG có cùng pixel values, không resize.
   Tạo crop hoặc nhận query riêng; giữ hashes của file nguồn.
2. **Reference Phase 02–05:** Lab/Otsu + watershed → compact polygons → hulls
   giữ ID → sampled nearest-hull distance/refinement, không EDT ở bước candidate
   → revalidation → CC original medoids.
3. **Reference Phase 06–07:** tính Phi/g trực tiếp từ RGB, tích phân raw 64+64,
   audit bin sums, tạo database mới có reference-image SHA256.
4. **Query Phase 02–06:** runner Phase 08 nhận đúng một RGB query, không nhận
   reference centers/labels/offsets; tính candidates và descriptor lại độc lập.
5. **Phase 07–08:** all-pairs weighted distance → global argmin → tra candidate
   reference pixel coordinate; image-centre estimate là extension riêng.
6. Ghi prediction trước khi mở/hash GT, sau đó tính error, vẽ hình và ghi manifest.

Phases là trách nhiệm logic, không phải tám bản sao code. Segmentation/compact-set
primitives dùng package Python hiện có. Numerical candidates gọi helper ở Phase 04;
pipeline không dùng các runner normalized SABD legacy để thay thế raw 128D.
Watershed segmentation vẫn dùng EDT nội bộ; tên no-EDT chỉ áp dụng backend
nearest-hull candidates. Không thay native geometry/segmentation trong integration này.

## Output và trạng thái

Mỗi run nằm dưới `testing/phase_08_localization/runs/`:

```text
run_<timestamp>_end_to_end/
  input/reference.png, query.png
  evaluation/ground_truth.json       # chỉ khi có GT
  evaluation/result.json
  reference/phase_05_candidates/     # labels, hulls, ownership, candidates
  reference/phase_06_descriptor/     # fields, raw blocks, reference database
  query/                            # candidates, descriptors, Top-k, all pairs
  prediction.json
  figures/localization.png
  config.json, summary.json, summary.md, manifest.json, logs/
```

- `matched`: có minimum duy nhất về số học, **không đồng nghĩa định vị đúng**.
- `ambiguous`: nhiều exact minima; vẫn lưu representative theo query ID rồi reference ID.
- `no_query_candidates`: prediction=null; reference database vẫn có.
- `no_reference_candidates`: không tạo database giả; bỏ qua query inference,
  lưu prediction=null, evaluation/figure và completion manifest.
- CLI exit 0 cho matched, 2 cho các outcome không matched; input/runtime errors
  không có completion manifest. Không ghi đè run cũ.

Vị trí là pixel trên reference, không GPS. Candidate output theo Algorithm 1;
tâm/footprint dùng extension `reference_candidate + query_center - query_candidate`.
Sai số báo bằng px; distance descriptor không phải spatial error.

## Ví dụ crop giữa ảnh đã chạy

[Run mới từ RGB](../testing/phase_08_localization/runs/run_20261019_094527_842778_end_to_end/)
dùng reference 876×1095 và crop `[321,398,233,299]`, đúng cấu hình mặc định.
Reference mới có 41 candidates; query có 3 candidates (123 cặp so sánh).

| Output | Kết quả |
|---|---|
| Global winner | Query 5 → reference 26 |
| Weighted distance | 13.256080786 |
| Tâm dự đoán, góc trái trên | (251.003923, 598.705872) px |
| Tâm thật, góc trái trên | (437.5, 547.5) px |
| Sai số candidate / tâm extension | 193.398107 px / 193.398107 px |
| Runner timing trước final reports | 48.099504 s; reference pipeline 44.617837 s |

**Ví dụ này retrieval sai vị trí**, mặc dù status là matched. Không đổi crop,
tau, R hay weights sau khi xem kết quả. Crop chọn trước đây có sai số 3.585 px
không chứng minh khả năng tổng quát hóa sang crop giữa ảnh.

Chưa có calibrated rejection threshold; reference georeference, certified GVD,
prescribed Gamma và independent flight evaluation vẫn chưa hoàn tất.
