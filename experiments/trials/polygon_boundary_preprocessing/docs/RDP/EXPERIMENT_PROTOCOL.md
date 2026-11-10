# Quy trình thí nghiệm RDP

Các lệnh là quy trình triển khai/tái lập. Chỉ công bố số liệu và trạng thái kiểm thử sau khi build, chạy và đọc lại artifact.

## Dữ liệu và tham số

Chạy từ repository `Feature_1_4_nonGPS_sampling_characteristics`. Đọc cùng bản nguồn `examples/output_steps/C_k_crowns.geojson` và ảnh `examples/rung-ngap-man-can-gio-viviu-14.jpg` như ConvexHull: 106 vùng, 8.205 đỉnh không kể điểm đóng vòng. Tọa độ polygon là mét, gốc dưới trái và y hướng lên. GSD 0,10 m/pixel là giả định hiện tại; thay GSD không scale GeoJSON đã có.

Mỗi epsilon xử lý trực tiếp polygon gốc. Không dùng hull hoặc kết quả epsilon trước làm đầu vào, không chạy segmentation/Voronoi. Pipeline nguồn đã được xem qua `examples/run_pipeline_steps.py`; phần đang đánh giá chỉ nằm giữa polygon xuất sẵn và engine Voronoi.

| Tham số | Mặc định/quy tắc |
|---|---|
| Config | `experiments/polygon_boundary_preprocessing/code/RDP/configs/default.json` |
| Epsilon | `0, 0.5, 1, 2, 3, 5` |
| Epsilon mode | `pixels`; có `metres`, `perimeter_ratio` |
| GSD | 0,10 m/pixel |
| Warmup/mẫu | 5 / 31; median/P90 |
| Block tối thiểu | 10 ms, chuẩn hóa theo số lần gọi |
| Hausdorff | Rời rạc với densify mặc định 0,25; lưu cấu hình |
| Vùng/output | Toàn bộ / thư mục lượt mới không ghi đè |

Pixel epsilon nhân GSD để ra mét; `perimeter_ratio=0.01` nghĩa là 1% chu vi gốc của từng vùng. Lưu giá trị mét riêng cho mọi vùng. Epsilon 0 vẫn gọi OpenCV và có thể bỏ đỉnh thẳng hàng; so sánh với polygon gốc được giữ riêng.

## Build trên Windows

Sử dụng `.venv312`, MSVC x64 và vcpkg hiện có. Interpreter hoạt động khi khởi chạy ngoài sandbox hạn chế mới; không tái tạo/xóa môi trường để xử lý lỗi truy cập sandbox. Xem [Windows setup](../../../../../docs/WINDOWS_SETUP_NGHIA.md).

Chạy trong PowerShell từ repository:

```powershell
& .\.venv312\Scripts\python.exe --version
& .\.tools\vcpkg\vcpkg.exe install 'opencv4[core]:x64-windows-static-md' --recurse
& .\.tools\vcpkg\vcpkg.exe list opencv4
& $env:COMSPEC /d /c experiments\polygon_boundary_preprocessing\code\RDP\build_windows.cmd
& .\.venv312\Scripts\python.exe -m pip check
```

Vcpkg `[core]` yêu cầu port không bật default features; package OpenCV lõi vẫn có `core` và `imgproc` cần cho `approxPolyDP`. CMake thí nghiệm chỉ link các component này. Không dùng `cv2` Python thay cho hàm C++ đã yêu cầu. Cài từ cache vcpkg khi có; lưu phiên bản opencv4/backend thực tế trong manifest. Nếu cache/mạng thiếu dependency, ghi lỗi build rõ ràng, không đổi thuật toán ngầm.

`build_windows.cmd` tìm repository từ script, gọi MSVC x64, dùng generator Ninja và pip editable với toolchain/triplet vcpkg. Build isolation cài scikit-build-core, pybind11 và `ninja>=1.11` theo `pyproject.toml`. Cache build riêng, cố ý ngắn là `code/RDP/b/`, dành cho Python 3.12 và tránh MAX_PATH trên Windows. Cache dài từng thất bại vẫn được giữ/Git ignore. Không đổi build gốc `gvd_uav`, `PYTHONPATH`, `sys.path`, `TEMP`, `TMP`, hay đặt `SKBUILD_BUILD_DIR` thủ công. Backend đã build thành công với OpenCV `4.12.0`, MSVC `19.51.36260.0`.

## Chạy và kiểm thử

```bat
.venv312\Scripts\python.exe -B -m uav_rdp_experiment.cli ^
  --config experiments\polygon_boundary_preprocessing\code\RDP\configs\default.json ^
  --out experiments\polygon_boundary_preprocessing\results\RDP\can_gio_default_20261009
.venv312\Scripts\python.exe -B -m pytest -v experiments\polygon_boundary_preprocessing\code\RDP\tests
.venv312\Scripts\python.exe -B -m pytest -v
```

Ví dụ chạy tỷ lệ chu vi, chọn hai vùng, không nền ảnh:

```bat
.venv312\Scripts\python.exe -B -m uav_rdp_experiment.cli ^
  --config experiments\polygon_boundary_preprocessing\code\RDP\configs\default.json ^
  --epsilon 0.005 --epsilon 0.01 --epsilon-mode perimeter_ratio ^
  --region-id 1 --region-id 2 --no-image ^
  --out experiments\polygon_boundary_preprocessing\results\RDP\selected_ratio_example
```

CLI cũng hỗ trợ `--geojson`, `--image`, `--gsd`, `--warmups`, `--samples`, `--min-sample-ms`. `--epsilon` lặp lại thay tập epsilon config; mỗi lần chạy lưu effective config. `--no-image` vẫn sinh hình polygon; `--no-figures` bỏ rendering cho lượt kiểm tra nhanh. Input tương đối resolve từ repository; nếu bỏ `--out`, CLI tạo run ID theo giờ UTC+7. Chọn ID không tồn tại, epsilon âm/không hữu hạn, epsilon trùng, tỷ lệ chu vi ngoài `[0,1]`, GSD không dương hoặc mode sai phải báo lỗi.

Config JSON còn có `hausdorff_densify` (0,25), `dpi` (110), `area_abs_tol_m2` (1e-9), `area_rel_tol` (1e-10) và `figures` (true). Các tolerance diện tích được giữ trong config mirror để đồng nhất đối chiếu nhưng không thay epsilon RDP hoặc bỏ qua giao nhau.

## Artifact và kiểm tra

Mọi output thuộc `results/RDP/<run_id>/` với `figures/`, `geometry/`, `metrics/`, `logs/`. Mỗi epsilon có raw/guarded GeoJSON và báo cáo family riêng; ảnh toàn cảnh và từng vùng chỉ rõ epsilon/đơn vị. Giữ nguồn GeoJSON, dữ liệu đầu ra suy biến, lý do lỗi và lịch sử khôi phục. Markdown thuộc `docs/RDP/`.

`metrics/regions.csv` và `metrics/regions.json` chứa tất cả vùng/tất cả biến thể. `metrics/summary.json` có khóa `variants`, mỗi biến thể chứa aggregate, `raw_family`, `guarded_family`. Bảng từng vùng có số đỉnh và số cạnh trước/sau/guarded; aggregate ghi `edges_before`, `edges_after_valid`, `edges_guarded`. Đầu ra suy biến có số đỉnh chẩn đoán nhưng không có số cạnh polygon hợp lệ. Ví dụ epsilon 0,5 pixel dùng nhãn `epsilon_0p5_pixels`. `geometry/<variant>_raw.geojson` chỉ chứa đầu ra hợp lệ; lỗi/suy biến giữ trong `<variant>_diagnostics.json`. Mẫu native nằm ở `metrics/native_timing_samples.json`; config/manifest lần lượt là `metrics/config.json`, `metrics/manifest.json`.

Mã thoát CLI: 0 khi mọi raw output hợp lệ và guarded status `ok`; 1 khi đã xuất artifacts nhưng còn đầu ra lỗi hoặc guarded không đạt; 2 khi lỗi cấu hình/I/O/runtime. Mã 1 giữ đầy đủ dữ liệu lỗi và không phải lý do bỏ epsilon khỏi báo cáo.

Đọc lại CSV/GeoJSON để đối chiếu ID, số vùng/đỉnh, diện tích, số lỗi/khôi phục và các cặp giao nhau. Mọi đỉnh được giữ phải thuộc tọa độ double gốc; không xuất float32 đã dịch ngược. So sánh phần thêm/mất, IoU và Hausdorff cùng giảm đỉnh. Kiểm tra hình các vùng thay đổi nhiều nhất và cặp overlap, không chỉ ảnh trung bình.

Timing native chỉ đo `approxPolyDP`; validation, full preprocessing và rendering được báo riêng. Block timing dùng warmup và nhiều mẫu chuẩn hóa theo số lần gọi, không trộn log/rendering vào mẫu native. Manifest lưu config, SHA-256 dữ liệu/ảnh/artifact, Python/compiler/CGAL/OpenCV, GEOS, NumPy, Shapely, Matplotlib, Pillow, SciPy, scikit-image, pytest, pybind11, scikit-build-core và `gvd-uav`, cùng đơn vị/log kiểm thử. Hình học có thể tái lập trong cùng backend/config; timing phụ thuộc môi trường máy.

Guarded output phải được phân biệt với raw RDP: vùng khôi phục không còn đại diện cho epsilon đó. Nếu đầu vào đã giao nhau, báo lỗi họ polygon gốc; không ép guarded kết quả rời nhau bằng xóa vùng. Lượt này chưa kiểm tra candidate hoặc stability Voronoi nên khuyến nghị chỉ dựa trên khả năng giữ hình dạng và điều kiện đầu vào.
