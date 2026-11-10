# Quy trình thí nghiệm ConvexHull

Các lệnh bên dưới là quy trình triển khai/tái lập. Kết quả thực đo và trạng thái kiểm thử được ghi trong báo cáo sau khi chạy, không mặc định suy ra từ lệnh.

## Dữ liệu và tham số

Chạy từ repository `Feature_1_4_nonGPS_sampling_characteristics`, không từ workspace cha. Mặc định đọc `examples/output_steps/C_k_crowns.geojson` (106 vùng, 8.205 đỉnh không kể điểm đóng vòng) và `examples/rung-ngap-man-can-gio-viviu-14.jpg`. Tọa độ là mét, gốc góc dưới trái, x sang phải/y lên trên; GSD mặc định 0,10 m/pixel. Đổi GSD chỉ đổi cách hiểu epsilon pixel và extent ảnh, không scale tọa độ GeoJSON đã có.

Pipeline hiện tại được đọc qua `examples/run_pipeline_steps.py`: segmentation → tập vùng `C_k` → generalized Voronoi → candidate/filter/descriptor. Thí nghiệm chỉ đọc bản xuất `C_k` và thay từng đường biên trên bản sao. Không chạy lại segmentation, không thay `C_k` nguồn và không tạo candidate mới.

| Tham số | Mặc định/quy tắc |
|---|---|
| Config | `experiments/polygon_boundary_preprocessing/code/ConvexHull/configs/default.json` |
| GSD | 0,10 m/pixel, hữu hạn và dương |
| Chọn vùng | Toàn bộ; `--region-id` lặp lại để chọn nhiều ID |
| Warmup | 5 |
| Mẫu đo | 31, báo median/P90 |
| Block tối thiểu | 10 ms; chuẩn hóa timing theo số lần gọi trong block |
| Hausdorff | Xấp xỉ rời rạc, densify mặc định 0,25; lưu cấu hình thực tế |
| Output | Lượt chạy mới, từ chối ghi đè thư mục đã tồn tại |

## Build trên Windows

Môi trường chuẩn là `.venv312` và bộ MSVC x64 hiện có. Interpreter này hoạt động khi được khởi chạy ngoài sandbox hạn chế mới; lỗi sandbox truy cập executable không phải bằng chứng môi trường bị hỏng. Giữ cả `.venv312` và `.venv` hiện có. Chi tiết nền tảng ở [Windows setup](../../../../../docs/WINDOWS_SETUP_NGHIA.md).

Chạy trong PowerShell từ repository:

```powershell
& .\.venv312\Scripts\python.exe --version
& .\.tools\vcpkg\vcpkg.exe list cgal
& $env:COMSPEC /d /c experiments\polygon_boundary_preprocessing\code\ConvexHull\build_windows.cmd
& .\.venv312\Scripts\python.exe -m pip check
```

`build_windows.cmd` xác định repository từ vị trí script, gọi MSVC `VsDevCmd.bat` x64, đặt generator Ninja trong tiến trình build và chạy pip editable với vcpkg toolchain/triplet `x64-windows-static-md`. Build isolation lấy scikit-build-core, pybind11 và `ninja>=1.11` theo `pyproject.toml`. CGAL dùng vcpkg hiện có; không build lại engine gốc.

Package quản lý cache ngắn `code/ConvexHull/b/` để tránh lỗi MAX_PATH do MSBuild/đường dẫn đối tượng dài. Cache này dành riêng interpreter Python 3.12; các cache build dài từng thất bại được giữ nguyên và Git ignore. Không tái dùng cache đã di chuyển, sửa `PYTHONPATH`, `sys.path`, `TEMP`, `TMP` hoặc đặt `SKBUILD_BUILD_DIR` thủ công để làm import qua. Build đã thành công với CGAL `6.2.1-I-900`, MSVC `19.51.36260.0`.

## Chạy và kiểm thử

```bat
.venv312\Scripts\python.exe -B -m uav_convex_hull_experiment.cli ^
  --config experiments\polygon_boundary_preprocessing\code\ConvexHull\configs\default.json ^
  --out experiments\polygon_boundary_preprocessing\results\ConvexHull\can_gio_default_20261009
.venv312\Scripts\python.exe -B -m pytest -v experiments\polygon_boundary_preprocessing\code\ConvexHull\tests
.venv312\Scripts\python.exe -B -m pytest -v
```

Đổi tên output cho mỗi lần chạy; nếu bỏ `--out`, CLI tạo run ID theo giờ UTC+7. CLI hỗ trợ `--geojson PATH`, `--image PATH`, `--gsd FLOAT`, `--region-id INTEGER` lặp lại, `--warmups INTEGER`, `--samples INTEGER`, `--min-sample-ms FLOAT`. `--no-image` bỏ nền ảnh nhưng vẫn tạo hình polygon; `--no-figures` bỏ rendering cho lượt kiểm tra nhanh. Đường dẫn input/config có thể tuyệt đối; đường dẫn dữ liệu tương đối được resolve từ repository. Các override được lưu vào `metrics/config.json`; ID không tồn tại hoặc cấu hình sai gây lỗi rõ ràng.

Config JSON còn có `hausdorff_densify` (0,25), `dpi` (110), `area_abs_tol_m2` (1e-9), `area_rel_tol` (1e-10) và `figures` (true). Tolerance diện tích dùng kiểm tra hull không mất diện tích khi đo bằng Shapely, không làm bỏ qua overlap/contact. `epsilons`/`epsilon_mode` có trong config mirror, nhưng ConvexHull luôn chạy một biến thể không epsilon và từ chối `--epsilon`.

## Artifact và cách kiểm tra

Mọi kết quả thuộc `results/ConvexHull/<run_id>/`: `figures/` (toàn cảnh, từng vùng, hình chồng biên/phần thêm-mất), `geometry/` (bản sao nguồn, raw và guarded GeoJSON, diagnostic suy biến), `metrics/` (CSV, summary JSON, config, manifest/hash) và `logs/` (lệnh, môi trường, lỗi, tests). Markdown thuộc nhánh `docs/ConvexHull/`.

Các file kiểm tra chính là `metrics/regions.csv`, `metrics/regions.json`, `metrics/summary.json`, `metrics/native_timing_samples.json` và `metrics/manifest.json`. Summary nhóm theo khóa `variants`; ConvexHull có `convex_hull`, chứa aggregate, `raw_family`, `guarded_family`. Bảng từng vùng có `n_vertices_before/after/guarded` và `n_edges_before/after/guarded`; aggregate có `edges_before`, `edges_after_valid`, `edges_guarded`. Với polygon vòng kín hợp lệ, số cạnh bằng số đỉnh không kể điểm đóng. `geometry/convex_hull_raw.geojson` chỉ chứa đầu ra hợp lệ; lỗi được giữ tại `geometry/convex_hull_diagnostics.json`, không mất ID khỏi bảng metrics.

Mã thoát CLI: 0 nếu mọi đầu ra hợp lệ và guarded status `ok`; 1 nếu đã xuất artifact nhưng có đầu ra lỗi hoặc guarded không đạt; 2 nếu lỗi cấu hình/I/O/runtime. Mã 1 vẫn là lượt thí nghiệm có diagnostic, không được bỏ số liệu lỗi khỏi báo cáo.

Phân biệt các số vùng đầu vào, đầu vào hợp lệ, đầu ra hợp lệ, đầu ra lỗi và khôi phục. Đếm đỉnh/cạnh sau bỏ một điểm đóng vòng. Đọc lại GeoJSON/CSV để kiểm tra ID, số vùng, số đỉnh và diện tích. Báo cáo riêng raw/guarded và overlap/contact trước/sau. Không xem timing native là toàn bộ pipeline: ghi riêng validation, full preprocessing và xuất hình; warmup không nằm trong thống kê mẫu.

Hình toàn cảnh phải cùng hệ mét với nguồn; hình mỗi vùng đặt gốc/hull cạnh nhau và chồng biên, tô diện tích thêm/mất. Kiểm tra trực quan các vùng có biến dạng lớn nhất và các cặp overlap. Không chọn kết luận chỉ từ hình đẹp hoặc chỉ từ số đỉnh giảm.

Run manifest lưu SHA-256 dữ liệu/ảnh và artifact, config, Python/compiler/CGAL, GEOS, NumPy, Shapely, Matplotlib, Pillow, SciPy, scikit-image, pytest, pybind11, scikit-build-core và `gvd-uav`, cùng thời gian/đơn vị. Cùng cấu hình và backend phải tái lập hình học; timing phụ thuộc tải máy nên không yêu cầu giống từng microsecond. Báo cáo cuối chỉ kết luận hình dạng và điều kiện hình học; candidate/ổn định Voronoi được đánh giá ở lượt riêng.
