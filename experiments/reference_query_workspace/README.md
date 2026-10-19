# Reference / crop workspace

Mỗi case chứa **một ảnh reference lớn** và danh sách nhiều vùng crop. Script chung
nằm ngay tại folder này; thuật toán được gọi lại từ `experiments/algo_1`.

## Chuẩn bị ảnh

1. Tạo folder `cases/<ten_bo_anh>/`, hoặc dùng `cases/can_gio/` đã có config mẫu.
2. Đặt ảnh lớn vào đó, ví dụ `reference.jpg`. Không có ảnh giả hoặc ảnh tự sao chép
   vào case mẫu; bạn tự cung cấp ảnh.
3. Sửa `config.json`: tên ảnh, các vùng crop và thông số nếu cần.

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

`x0`, `y0` là góc **trên trái** vùng crop trong ảnh lớn; x tăng sang phải, y tăng
xuống dưới. `width`, `height` tính bằng pixel. Vùng lấy pixel là
`[x0, x0+width) × [y0, y0+height)`; tâm là `(x0+width/2, y0+height/2)`.

Config mẫu cần ảnh ít nhất 384 × 384 px; hãy sửa các vùng cho phù hợp ảnh của bạn.
Tên case/crop dùng chữ không dấu, số, `_`, `-`; tên crop phải khác nhau, kể cả
khi chỉ khác chữ hoa/thường. Crop không được vượt biên, có kích thước bằng 0,
hoặc dùng tọa độ không nguyên. Reference phải ở trong case và ngoài các folder
output/crops được sinh ra. Script kiểm tra tất cả case được chọn trước khi tạo output.

## Chạy từ repository root

Chỉ tạo ảnh crop, kích thước, ground truth và hình vẽ vị trí, chưa chạy thuật toán:

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.run --case can_gio --prepare-only
```

Chạy toàn bộ pipeline cho một case hoặc tất cả case có `config.json`:

```powershell
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.run --case can_gio
.venv312/Scripts/python.exe -B -m experiments.reference_query_workspace.run --all
```

Có thể dùng `--cases-root <folder>` để chọn nơi chứa các case khác. Mỗi lần chạy
đều tạo lượt mới; lượt prepare-only cũng chiếm một số lượt. Ví dụ prepare tạo
`run`, lần chạy thuật toán sau đó tạo `run_2`. Không tự tái sử dụng kết quả cũ.

## Folder kết quả

```text
cases/can_gio/
├── reference.jpg                         ảnh gốc, không sửa
├── config.json
├── output/run/
│   ├── input/reference.png               bản RGB dùng cho lượt chạy, giữ kích thước
│   ├── reference/                        pipeline reference, chỉ dựng một lần
│   ├── figures/crops_overview.png         vị trí tất cả crop trên ảnh lớn
│   ├── config.json                       cấu hình đã chốt cho lượt chạy
│   ├── summary.json / summary.csv         vị trí, dự đoán, sai số, trạng thái từng crop
│   ├── summary.md
│   └── manifest.json                     hash các file và báo cáo tổng hợp
└── crops/
    ├── crop_01/output/run/
    │   ├── input/query.png                RGB crop không resize hoặc xoay
    │   ├── evaluation/ground_truth.json    x0, y0, width, height, center_x, center_y
    │   ├── figures/crop_location.png      vị trí thật trên ảnh reference
    │   ├── pipeline/                      xử lý và định vị query độc lập
    │   ├── summary.json                   kích thước, matching, dự đoán, đánh giá
    │   └── manifest.json
    └── crop_02/output/run/                 cấu trúc tương tự
```

Trong mỗi lượt có đủ reference candidates, các crop dùng **chung database của
lượt đó**. Mỗi query được segmentation và phát hiện candidates từ chính ảnh RGB
nhỏ; không lấy candidates hoặc offsets từ reference để dựng query.

`pipeline/figures/localization.png` thể hiện matching và vị trí dự đoán trên ảnh
lớn. `pipeline/prediction.json` lưu dự đoán trước khi đọc ground truth.
Kết quả trung gian segmentation, hulls, candidates, descriptor, bảng matching
và tọa độ được giữ trong `pipeline/` và `reference/`.

Các cột vị trí trong CSV dùng pixel-edge, gốc trên trái; sai số cũng tính bằng
pixel. JSON pipeline còn giữ tọa độ gốc dưới trái và tên trường chỉ rõ quy ước.
Tọa độ candidate khớp và ước lượng tâm ảnh là hai kết quả được ghi riêng.
`gsd=0.1 m/pixel` là **giả định**, không phải số đo địa lý; crops cùng ảnh không
xác nhận độ chính xác ngoài thực địa. Reference và query được giả định cùng tỉ
lệ, không có góc xoay tương đối.

## Trạng thái và chạy lại

- `prepared`: đã xuất crop và vị trí, chưa inference.
- `matched`: đã tìm được cặp candidate; không đồng nghĩa định vị chắc chắn đúng.
- `ambiguous`, `no_query_candidates`, `no_reference_candidates`: ghi trạng thái
  và dữ liệu sẵn có, không tạo một vị trí giả. Khi reference không có candidates,
  query vẫn được segmentation, tạo candidates và descriptors; matching bỏ qua.
- `error` hoặc `reference_error`: ghi lỗi vào báo cáo. Lỗi một crop không ngăn
  các crop sau; lỗi reference vẫn cho phép xuất ảnh/metadata của tất cả crop.

Exit code: `0` khi prepare thành công hoặc tất cả crop có trạng thái `matched`;
`2` khi còn trường hợp không có matching duy nhất; `1` khi có lỗi xử lý.
Lỗi cú pháp/config của CLI trả `2` và không bắt đầu chạy.

Tên lượt là `run`, `run_2`, `run_3`, ... trên cả output case và output crop.
Một thư mục crop đã tồn tại từ lượt chưa hoàn tất cũng không bị ghi đè.
Không ghi timestamp; pipeline vẫn đo thời gian xử lý. Các folder output/crops
được `.gitignore` cục bộ giữ ngoài commit; config mẫu, code và hướng dẫn được
version control. File ảnh gốc không bị đổi hoặc tự di chuyển.

## Kiểm tra

```powershell
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/reference_query_workspace/tests
```
