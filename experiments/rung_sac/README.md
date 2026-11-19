# Rừng Sác — database tham chiếu Feature 4

Mỗi cặp tham số có một thư mục riêng. `tau_s_px` là ngưỡng nối hai ứng viên khi gom cụm CC medoid. `radius_px` là bán kính tính descriptor quanh điểm đại diện. Cả hai tính theo **pixel trên lưới làm việc khoảng 0,20 m/pixel**. Cặp [`tau_s_80px_R_80px`](tau_s_80px_R_80px/) tương đương khoảng 16 m cho mỗi tham số. [Báo cáo lượt 80 px](old_otsu/tau_s_80px_R_80px/REPORT.md)

## Build

Chạy từ gốc repo bằng môi trường Python 3.12 của dự án. Đổi `--reference` nếu bộ dữ liệu nằm ở vị trí khác.

```powershell
.venv312/Scripts/python.exe -B -m experiments.rung_sac.build_database --reference ../Dataset/Rung_Sac/Rung_Sac_demo.png --config experiments/rung_sac/tau_s_80px_R_80px/config.json
```

Để giữ `R = 80 px` và thử ngưỡng gom cụm khác, đổi `--config` sang [cấu hình 20 px](tau_s_20px_R_80px/config.json) hoặc [cấu hình 40 px](tau_s_40px_R_80px/config.json). Hai tham số nhận số nguyên dương và có thể khác nhau. Mỗi lượt chạy ghi vào thư mục mới như `experiments/rung_sac/runs/database/tau_s_80px_R_80px/run/` hoặc `run_2/`. [Báo cáo so sánh ngưỡng gom cụm](old_otsu/COMPARE_TAU_R80.md)

Bước tìm hull và đỉnh GVD thô không phụ thuộc `τ_s` hay `R`. Lần build đầu lưu kết quả bước này vào `raw_vertices/` cạnh các thư mục database; các lần build sau trên cùng ảnh tham chiếu dùng lại nó và ghi `raw_vertices_reused: true` trong `summary.json`. Khoá lưu gồm hash ảnh, bước lưới và hash của mọi file code chạy trong bước này, nên đổi một trong số đó sẽ tính lại. Xoá file trong `raw_vertices/` để ép tính lại.

## Kiểm tra kích thước và vùng tính descriptor của query

Lệnh sau cần ExifTool trong PATH. Nó đưa mỗi JPG về lưới ước tính 0,20 m/pixel và ghi số đỉnh đủ bán kính 80 px vào CSV, kèm số descriptor khác 0 ứng với từng ngưỡng gom cụm. Kích thước theo mét dùng góc nhìn dài và cao độ tương đối trong metadata, với giả định camera gần thẳng xuống và cao độ tương đối xấp xỉ độ cao trên bề mặt ảnh.

```powershell
.venv312/Scripts/python.exe -B -m experiments.rung_sac.audit_query_support --queries ../Dataset/Rung_Sac/Rung_Sac_Demo
```

## Dữ liệu và kết quả

Lệnh giảm mẫu toàn orthomosaic bằng BOX và giữ các pixel làm việc có alpha sau giảm mẫu bằng 255. RGB ngoài vùng hợp lệ được đặt thành trắng khi chạy Lab/Otsu. Nhãn tán cây ngoài vùng hợp lệ được xóa trước khi tạo convex hull. Chỉ các đỉnh GVD có đủ pixel hợp lệ trong đĩa descriptor được đưa vào CC medoid. Backend GVD dùng lấy mẫu số ở `2 / 1 / 0,5 px` rồi tinh chỉnh nghiệm khoảng cách tới hull. Đường kính cụm CC có thể vượt `τ_s` do các điểm nối tiếp nhau.

- `database/` chứa database Algorithm 1. Tọa độ descriptor dùng gốc dưới trái của lưới làm việc. Vector thô 128D gồm hai khối hình học và diện mạo, mỗi khối 64 chiều.
- `candidate_coordinates.csv` nối `candidate_id` với tọa độ pixel gốc trên trái và kinh độ, vĩ độ WGS 84. Tọa độ pixel liên tục theo mép pixel, với tâm pixel đầu tiên ở `(0.5, 0.5)`.
- `summary.json` ghi thông số, số ứng viên theo từng bước và SHA-256. Đây là dấu hiệu hoàn thành toàn bộ lượt build.

Git lưu mã, cấu hình, báo cáo và bản chụp output Rừng Sác đã xuất. Xem [database và audit](../algo_1/testing/06_descriptor/runs/trials/rung_sac/) hoặc [matching, đánh giá và hình vùng phủ](../algo_1/testing/08_localization/runs/trials/rung_sac/). Từ 2026-11-12, lượt chạy mới ghi vào `experiments/rung_sac/runs/` (`database/` và `localization/`, Git bỏ qua); các lượt cũ ở hai đường dẫn trên được giữ nguyên.

## Matching và đánh giá 48 query

Giao thức [`localization_R80.json`](old_pipeline/localization_R80.json) dùng hai cặp đồng ngưỡng 20 và 40 px, bốn góc xoay và `R = 80 px`. Chạy từ gốc repo sau khi có hai database và CSV audit.

```powershell
$data = '../Dataset/Rung_Sac'
$refs = 'experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac'
.venv312/Scripts/python.exe -B -m experiments.rung_sac.old_pipeline.localize_queries --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --db20 "$refs/tau_s_20px_R_80px/run" --db40 "$refs/tau_s_40px_R_80px/run" --audit "$refs/query_support_R_80px/run/query_support.csv"
```

Dùng đường dẫn `Frozen predictions` mà lệnh trên in ra. Bước tiếp theo kiểm tra hash dự đoán rồi mới đọc GPS vị trí.

```powershell
$run = 'experiments/algo_1/testing/08_localization/runs/trials/rung_sac/run'
.venv312/Scripts/python.exe -B -m experiments.rung_sac.old_pipeline.evaluate_localization --run $run --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --dem "$data/Rung_Sac_demo_DEM.png"
```

[Báo cáo matching 48 query](old_otsu/LOCALIZATION_R80.md)

Quét tỉ lệ λa / λg với cùng tham số (`--db20`, `--db40`, `--queries`, `--reference`; thêm `--baseline $run/evaluation/run/per_query.csv` để kiểm r = 0,5) bằng `-m experiments.rung_sac.old_pipeline.lambda_sweep`. [Kết quả quét trọng số](old_otsu/LAMBDA_SWEEP.md)

Vẽ cặp query–tham chiếu của một số query dưới sáu cặp (λg, λa) của bảng so sánh bằng `-m experiments.rung_sac.old_pipeline.lambda_query_figures` (`--queries`, `--reference`, `--db20`, `--run $run`, tùy chọn `--images DJI_0287 ...`). Hình và `summary.csv` nằm trong lượt mới dưới `lambda_query_figures/`. Script đọc GPS để ghi sai số lên tiêu đề hình.

## Phác thảo vùng phủ query trên orthomosaic

Dùng lại cặp top 1, hướng xoay và tỉ lệ query đã lưu để đặt bốn góc ảnh lên orthomosaic. Bước này chấm khoảng cách từ tâm khung dự đoán đến GPS camera. Các khung và bảng sai số nằm trong lượt mới dưới `$run/footprints/`.

```powershell
.venv312/Scripts/python.exe -B -m experiments.rung_sac.old_pipeline.plot_query_footprints --run $run --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png"
```

[Kết quả phác thảo và sai số tâm](old_otsu/FOOTPRINT_R80.md)

## Chạy riêng cấu hình τ_s = 20 px, R = 60 px

Dùng [config riêng](tau_s_20px_R_60px/config.json). Database và dự đoán được ghi vào các thư mục theo đúng cặp tham số. Bảng sai số tâm dùng cùng cách chấm như lượt 80 px.

```powershell
$profile = 'experiments/rung_sac/tau_s_20px_R_60px/config.json'
.venv312/Scripts/python.exe -B -m experiments.rung_sac.build_database --reference "$data/Rung_Sac_demo.png" --config $profile
.venv312/Scripts/python.exe -B -m experiments.rung_sac.old_pipeline.localize_queries --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --profile $profile --database "$refs/tau_s_20px_R_60px/run" --audit "$refs/query_support_R_80px/run/query_support.csv"
```

Đặt `$run` theo đường dẫn `Frozen predictions` vừa in ra, rồi dùng hai lệnh đánh giá và phác thảo ở trên. Khi build lại database, dùng đường dẫn lượt mới mà lệnh build in ra cho `--database`. [So sánh 60 px và 80 px](old_otsu/tau_s_20px_R_60px/REPORT.md)

Cặp τ_s = R = 20 px chạy cùng cách với [config 20 px](tau_s_20px_R_20px/config.json) (2026-11-13): 296 descriptor tham chiếu; trên 48 query đạt 0 / 4 / 12 ảnh trong 10 / 20 / 50 m, trung vị 149,42 m, P90 471,53 m, so với 1 / 6 / 16, 95,23 m và 399,48 m ở R = 80 px. Kết quả nằm trong `experiments/rung_sac/runs/localization/tau_s_20px_R_20px/run/`.

## Truy xuất ảnh nhỏ tâm đỉnh Voronoi, chấm bằng R(K) và SDM(K)

Bốn bước, chạy từ gốc repo, dùng `τ_s = 20 px`, `R = 80 px`, trọng số 1 / 0,5. Các tham số còn lại cố định trong [`crop_retrieval.json`](crop_retrieval.json). Bước 1 và 3 cần ExifTool trong PATH. Chỉ bước 1 đọc GPS, để khoanh vùng so khớp.

```powershell
$data = '../Dataset/Rung_Sac'
$db = 'experiments/rung_sac/runs/database/tau_s_20px_R_80px_valid_otsu/run'  # default database since 2026-11-16 (valid-pixel Otsu)
# 1. So khớp từng query với orthomosaic: hiệu chỉnh tỉ lệ và góc cho cả chuyến bay, vùng thật của từng query
.venv312/Scripts/python.exe -B -m experiments.rung_sac.register_queries --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png"
$reg = 'experiments/rung_sac/runs/localization/query_registration/run'
# 2. Gallery: mỗi đỉnh của database thành một ảnh nhỏ cùng kích thước query, xử lý như query; kèm trường descriptor dày
.venv312/Scripts/python.exe -B -m experiments.rung_sac.crop_gallery --reference "$data/Rung_Sac_demo.png" --database $db --calibration "$reg/calibration.json"
$gallery = 'experiments/rung_sac/runs/database/crop_gallery_tau_s_20px_R_80px/run'
# 3. Matching, không đọc GPS; ma trận tương đồng được đóng băng bằng SHA-256
.venv312/Scripts/python.exe -B -m experiments.rung_sac.crop_retrieval --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --database $db --gallery $gallery --calibration "$reg/calibration.json"
$run = 'experiments/rung_sac/runs/localization/crop_retrieval/run'
# 4. Kiểm hash rồi mới đọc vùng thật; chấm R(K), SDM(K) theo độ chồng lấn
.venv312/Scripts/python.exe -B -m experiments.rung_sac.evaluate_retrieval --run $run --gallery $gallery --registration "$reg/registration.csv"
```

Mỗi lệnh in ra thư mục lượt chạy của nó; dùng đường dẫn đó cho bước sau nếu khác `run`. Thêm `--baseline <lượt cũ>/inference/predictions.jsonl` ở bước 3 để kiểm rằng hàng `legacy` lặp lại đúng đỉnh hạng 1 của lượt matching đầu tiên. [Kết quả, cách chấm và giới hạn](old_otsu/CROP_RETRIEVAL.md)

Vẽ 217 ảnh nhỏ cùng tâm của chúng (bản đồ tổng quan và 6 trang ảnh, mỗi trang 42 ảnh) bằng `-m experiments.rung_sac.crop_gallery_figures --gallery $gallery --reference "$data/Rung_Sac_demo.png"`. Hình nằm trong lượt mới dưới `experiments/rung_sac/runs/database/crop_gallery_figures/`.

Vẽ mọi query sai ở R(1) (hạng 1 có IoU < 0,5) cho từng cách matching bằng `-m experiments.rung_sac.r1_failure_figures --run $run --gallery $gallery --registration "$reg/registration.csv" --reference "$data/Rung_Sac_demo.png" --queries "$data/Rung_Sac_Demo"`. Kết quả nằm trong `$run/r1_failures/run*/`: mỗi cách một thư mục con, kèm `failures.csv` và `index.md`.

## Algorithm 1: ảnh query so với database ảnh R

Build database ảnh R với Otsu trên pixel hợp lệ (`--valid-otsu`, ghi vào `runs/database/tau_s_20px_R_80px_valid_otsu/`), rồi so đỉnh ảnh query với toàn bộ database và chấm theo IoU:

```powershell
.venv312/Scripts/python.exe -B -m experiments.rung_sac.build_database --reference "$data/Rung_Sac_demo.png" --config experiments/rung_sac/tau_s_20px_R_80px/config.json --valid-otsu
.venv312/Scripts/python.exe -B -m experiments.rung_sac.algo1_retrieval --queries "$data/Rung_Sac_Demo" --reference "$data/Rung_Sac_demo.png" --database experiments/rung_sac/runs/database/tau_s_20px_R_80px_valid_otsu/run --calibration "$reg/calibration.json" --registration "$reg/registration.csv"
```

[Kết quả và giới hạn](ALGO1_RETRIEVAL.md)

## So sánh ngưỡng Otsu trên ảnh R

Vẽ histogram độ xanh (Lab −a\*) với hai ngưỡng Otsu (tính cả pixel trắng NoData so với chỉ pixel hợp lệ), kèm mặt nạ tán cây và hull của một cửa sổ 600 × 600 px, và hai hình toàn ảnh R `otsu_old.png`, `otsu_new.png`: `-m experiments.rung_sac.otsu_comparison_figure --reference "$data/Rung_Sac_demo.png"`. Hình nằm trong lượt mới dưới `experiments/rung_sac/runs/database/otsu_comparison/`.

Vẽ đĩa descriptor (bán kính R) quanh mọi đỉnh của một database trên ảnh R (tâm đen viền trắng, vòng trắng): `-m experiments.rung_sac.reference_descriptor_regions_figure --database experiments/rung_sac/runs/database/tau_s_20px_R_80px_valid_otsu/run_2 --reference "$data/Rung_Sac_demo.png"`. Hình nằm trong lượt mới dưới `experiments/rung_sac/runs/database/reference_descriptor_regions/`.

## Output dùng ngưỡng Otsu cũ

Ngày 2026-11-16 database mặc định đổi sang `runs/database/tau_s_20px_R_80px_valid_otsu/run`. Các báo cáo dựng trên Otsu cũ được chuyển vào [old_otsu/](old_otsu/README.md), và mọi lượt chạy dưới `runs/` phụ thuộc ngưỡng Otsu tính trên cả ảnh R (gồm pixel NoData, ngưỡng 6,94) được chuyển vào `runs/old_otsu/`, giữ nguyên cấu trúc thư mục: database `tau_s_20px_R_20px` và `tau_s_20px_R_80px`, gallery 217 ảnh nhỏ và hình của nó, `crop_retrieval`, `lambda_sweep`, `lambda_query_figures`, `localization/tau_s_20px_R_20px`, `algo1_retrieval/run_2` và `run_4`, các hình `reference_descriptor_regions` trừ `run_4`. Ở lại `runs/`: database `tau_s_20px_R_80px_valid_otsu`, `algo1_retrieval/run` và `run_3`, `query_registration`, `otsu_comparison`, cache `database/raw_vertices`. Các lượt cũ dưới `experiments/algo_1/testing/` không chuyển. Lệnh ở trên tạo lượt mới tại chỗ cũ.

Cũng ngày 2026-11-16, các script của pipeline định vị đầu tiên (bốn góc, vùng phủ theo EXIF) được chuyển vào [old_pipeline/](old_pipeline/README.md); chạy chúng bằng `-m experiments.rung_sac.old_pipeline.<module>`. Hàm dùng chung nằm trong `common.py`.

Gallery 275 ảnh nhỏ trên database Otsu mới đã cắt nhưng chưa chạy matching; hướng này tạm dừng ngày 2026-11-16: [CROP_GALLERY_VALID_OTSU.md](CROP_GALLERY_VALID_OTSU.md).

## Lưới ảnh nhỏ hướng Bắc (2026-11-16)

Cắt ảnh R thành 24 ảnh nhỏ cỡ ảnh query, một ảnh mỗi hàng, bước 152 px, rồi matching 48 ảnh query với chúng (`tile_gallery`, `tile_retrieval`). Kết quả, lệnh chạy và output: [TILE_RETRIEVAL.md](TILE_RETRIEVAL.md).

Chạy lại 48 ảnh query trên database Otsu mới theo cách tính sai số mét của pipeline đầu tiên, thêm hai cách đặt vị trí sau hiệu chỉnh (đỉnh database, tâm ảnh ước lượng): [VERTEX_LOCALIZATION.md](VERTEX_LOCALIZATION.md).

Thay góc và tỉ lệ hiệu chỉnh có GPS bằng flight yaw, gimbal yaw và vùng phủ từ EXIF (`exif_calibration`): [EXIF_CALIBRATION.md](EXIF_CALIBRATION.md).

Định vị không dùng GPS: góc từ la bàn (flight yaw) và dò 15 tỉ lệ khi matching (`scale_search`): [SCALE_SEARCH.md](SCALE_SEARCH.md).

Chạy trên workspace Linux: `-m experiments.rung_sac.workspace.make_bundle` đóng gói `code_and_runs.zip` (mã nguồn cần cho `scale_search`, database 275 đỉnh, registration) và `dataset.zip` (48 ảnh query, ảnh R) vào `runs/workspace_bundle/`. Trên workspace, giải nén cả hai vào cùng một thư mục (`python3 -m zipfile -e <zip> .`), rồi từ thư mục repo chạy `bash experiments/rung_sac/workspace/setup.sh` (cài CGAL, exiftool, môi trường `.venv`, build `gvd_uav`).

Đỉnh Voronoi rơi vào sông trên ảnh R thứ hai (`Rung_sac_demo2`), chẩn đoán và hướng xử lý: [WATER_VERTICES.md](WATER_VERTICES.md).
