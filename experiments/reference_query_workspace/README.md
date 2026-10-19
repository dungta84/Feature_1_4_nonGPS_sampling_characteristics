# Reference, crop và descriptor database

Mỗi folder `cases/<ten_bo_anh>/` có **một ảnh reference lớn**. Có ba tool độc lập:

| Tool | Công việc | Dựng lại database reference? |
|---|---|---|
| `crop.py` | Cắt ảnh theo tọa độ, xuất PNG, kích thước và vị trí thật | Không |
| `database.py` | Trích xuất candidates và descriptors từ ảnh lớn, lưu database | Có, tạo một phiên bản mới |
| `locate.py` | Truy xuất vị trí ảnh crop trong một database đã chọn | Không |

Cả ba chạy từ repository root bằng `.venv312/Scripts/python.exe -B -m`.
`run.py` vẫn giữ cách chạy gộp nhiều crop trước đây; cách đó dựng database mới
mỗi lượt. Dùng ba tool bên dưới khi muốn lưu database và truy xuất nhiều lần.

## 1. Đặt ảnh reference và cấu hình

Đặt ảnh vào `cases/can_gio/reference.jpg`, hoặc tạo case khác rồi sao chép
`config.json`. Case mẫu chỉ có cấu hình; bạn tự cung cấp ảnh.

```json
{
  "reference": "reference.jpg",
  "parameters": {
    "gsd": 0.1,
    "tau_s": 60,
    "radius": 60,
    "lambda_g": 1.0,
    "lambda_a": 0.5,
    "top_k": 5
  },
  "crops": [
    {"name": "crop_01", "x0": 0, "y0": 0, "width": 256, "height": 256},
    {"name": "crop_02", "x0": 128, "y0": 128, "width": 256, "height": 256}
  ]
}
```

Ảnh phải nằm trong case, ngoài các folder sinh kết quả. Tên case/crop dùng chữ
không dấu, số, `_`, `-`; tên crop không được trùng, kể cả khác chữ hoa/thường.
Database không yêu cầu có `crops` trong config. Khi crop bằng tham số CLI, bạn
cũng không cần khai báo danh sách này; nó chỉ dùng cho `--from-config` và chạy gộp.

## 2. Descriptor thực sự chia như thế nào?

Mặc định `tau_s = 60 px` và `R = radius = 60 px` là **hai tham số khác nhau**:

- `tau_s`: ngưỡng gom/lọc candidates trước khi tính descriptor.
- `R`: bán kính vùng tích phân quanh từng candidate.
- Vùng bán kính R chia thành **4 vành**, biên `[0, 15, 30, 45, 60] px` khi R=60.
- Mỗi vành chia **16 múi góc**, mỗi múi **22,5°**: tổng cộng **4 × 16 = 64 ô**.
- Mỗi ô có một giá trị `W_geom` và một giá trị `W_app`. Ghép hai khối thành
  `S = [W_geom, W_app]`, **128 chiều**, không normalize.

Vì vậy, đây là **16 múi góc trong mỗi vành**, không phải 16 vòng tròn đồng tâm.
Góc trong descriptor đo ngược chiều kim đồng hồ từ +x, với y hướng lên;
các tọa độ crop người dùng nhập và vị trí trong báo cáo dùng gốc trên trái.

## 3. Tool crop ảnh: vị trí và kích thước

Ví dụ tạo một crop 256 × 256 px tại góc trên trái của reference:

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.crop --case can_gio --name crop_01 --x0 0 --y0 0 --width 256 --height 256
```

Hoặc xuất tất cả crop trong `config.json`:

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.crop --case can_gio --from-config
```

Kết quả nằm trong `cases/can_gio/crops/crop_01/input/run/`:

- `query.png`: ảnh crop RGB, không resize hoặc xoay.
- `ground_truth.json`: `x0`, `y0`, `width`, `height`, `center_x`, `center_y`.
- `metadata.json`: kích thước ảnh lớn/nhỏ, hash ảnh và nguồn reference.
- `reference.png`: snapshot RGB của reference dùng để cắt.
- `crop_location.png`: hình chữ nhật crop trên reference, có chú giải tọa độ.
- `manifest.json`: hash các file output.

`x0`, `y0` tính từ **góc trên trái ảnh lớn**; x sang phải, y xuống dưới.
Vùng pixel là `[x0, x0+width) × [y0, y0+height)`; tâm crop là
`(x0+width/2, y0+height/2)`. Tool in kích thước sau khi xuất ảnh.

**Chọn độ lớn:** có thể bắt đầu thử với 256 × 256 hoặc 320 × 320 px, miễn vừa
trong reference. Đây là kích thước thử nghiệm, không bảo đảm retrieval đúng.
Với R=60, đĩa support có đường kính 120 px; crop nhỏ hơn 120 px theo một chiều
không thể chứa trọn đĩa đó. Để một candidate có support đầy đủ, tâm của nó cần
cách mỗi biên ảnh ít nhất 60 px. Crop vẫn được phép nhỏ hơn, nhưng descriptor
sẽ bị giới hạn bởi biên và có thể không còn đủ candidates để matching.
Không cần kích thước là bội số của 60; không phóng lớn crop để đạt kích thước.

Mọi tọa độ/kích thước phải nguyên, kích thước dương và crop phải nằm hoàn toàn
trong ảnh. Config mẫu có crop thứ hai kết thúc tại (384, 384), nên cần reference
ít nhất 384 × 384 px hoặc sửa tọa độ cho phù hợp.

## 4. Tool tạo database descriptors

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.database --case can_gio
```

Tool chỉ xử lý ảnh lớn, không tạo hoặc xử lý các crop. Với mặc định, nó dùng
Lab/Otsu crowns, convex hulls, numerical candidates không EDT, CC medoids tại
tau_s=60, rồi tạo raw descriptors tại R=60.

```text
cases/can_gio/database/run/
├── input/reference.png
├── descriptors/
│   ├── reference_descriptors.npz     candidate_ids, centers_px, W_geom, W_app, S
│   ├── reference_candidates.csv      ID và tọa độ từng candidate
│   └── metadata.json                 cấu hình, ảnh reference, hash và ánh xạ ID
├── pipeline/                         segmentation, hulls, candidates, descriptors và figures
├── summary.json                      số descriptors, R, tau_s, 4 vành × 16 múi
└── manifest.json
```

Database được giữ nguyên để dùng nhiều lần. Tạo lại sẽ ra `database/run_2`,
`run_3`, ... Nếu không có candidates, `summary.json` ghi
`no_reference_candidates`; không tạo một database descriptors giả.

## 5. Tool truy xuất vị trí crop từ database có sẵn

Dùng crop đã xuất ở bước 3 và database ở bước 4:

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.locate --case can_gio --database-run run --crop crop_01 --crop-run run
```

Muốn đo thêm sai số so với vị trí crop thật, thêm `--evaluate`:

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.locate --case can_gio --database-run run --crop crop_01 --crop-run run --evaluate
```

Tool cũng nhận ảnh crop RGB có sẵn, không cần tạo bằng tool crop:

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.locate --case can_gio --database-run run --query path/to/query.png --name query_external
```

Đường dẫn `--query` tính từ nơi chạy lệnh; đường dẫn tuyệt đối cũng được chấp nhận.
Có thể thêm `--ground-truth path/to/ground_truth.json` để đánh giá ảnh ngoài.
Mặc định **không đọc ground truth**. `--evaluate` chỉ dùng với crop có tên;
nội dung ground truth được mở sau khi đã ghi `pipeline/prediction.json`.

Tool không dựng lại database. Nó segmentation, phát hiện candidates và tính
descriptor của query độc lập, rồi matching với database đã chọn. Dùng tham số
lưu cùng database, kể cả tau_s, R, trọng số và top_k; sửa config chỉ có hiệu lực
khi tạo một database mới. `--database-run` bắt buộc để tránh chọn nhầm phiên bản.
Nếu crop đã xuất bằng tool, hash nguồn phải khớp reference của database;
reference thay đổi thì cần tạo database/crop mới.

Kết quả cho crop có tên nằm ở `crops/crop_01/output/run/`; ảnh ngoài nằm ở
`queries/query_external/output/run/`. Trong đó:

- `summary.json`: database đã dùng, kích thước query, candidate khớp, vị trí tâm
  dự đoán và sai số nếu có ground truth; `database_rebuilt=false`.
- `pipeline/prediction.json`: dự đoán trước đánh giá, gồm candidate và tâm/footprint ảnh.
- `pipeline/metrics/`: bảng matching, top matches, khoảng cách và evaluation.
- `pipeline/figures/localization.png`: hình định vị query trên reference.
- `evaluation/ground_truth.json`: bản ground truth nếu có đánh giá.

Tool in vị trí tâm dự đoán với tọa độ pixel gốc trên trái. JSON pipeline còn giữ
các trường gốc dưới trái có tên chỉ rõ quy ước. Candidate khớp và ước lượng tâm
ảnh là hai kết quả riêng, không gộp chúng thành một tọa độ.

## 6. Chạy gộp, trạng thái và giới hạn

Cách chạy gộp cũ vẫn dùng được:

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.run --case can_gio
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.run --all
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.run --case can_gio --prepare-only
```

Chạy gộp lưu reference mới trong `output/run/reference`, không dùng database
riêng ở `database/run`. Crop của chạy gộp nằm trong output của lượt chạy đó;
`locate --crop` nhận crop được xuất bằng `crop.py`. Nếu muốn dùng ảnh từ output
chạy gộp hoặc ảnh bất kỳ khác, truyền đường dẫn ảnh bằng `--query`.

Các tool hỗ trợ `--cases-root <folder>` để chọn một nơi chứa case khác.
Mọi nơi sinh kết quả dùng `run`, `run_2`, ...; không timestamp và không ghi đè.
Folder `output`, `crops`, `database`, `queries` sinh trong mỗi case được ignore;
ảnh gốc không bị tự thay đổi hoặc di chuyển.

`matched` chỉ có nghĩa tìm được cặp candidate, không bảo đảm đúng vị trí.
`ambiguous`, `no_query_candidates`, `no_reference_candidates` được ghi rõ;
không sinh vị trí giả. Reference và query được giả định cùng tỉ lệ, không xoay.
GSD mặc định 0.1 m/pixel là giả định; vị trí/sai số báo cáo bằng pixel, không
phải tọa độ GPS. Các crop cùng ảnh không xác nhận độ chính xác ngoài thực địa.

Các tool độc lập trả `0` khi hoàn tất thành công (`locate`: trạng thái matched),
`2` khi không có candidates/matching duy nhất hoặc CLI/config không hợp lệ.
Chạy gộp tiếp tục các crop còn lại khi một crop lỗi; lỗi xử lý trả `1`.

## Kiểm tra

```powershell
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/reference_query_workspace/tests
```
