# BÁO CÁO TIẾN ĐỘ FEATURE 4 — ĐỊNH VỊ UAV TRONG MÔI TRƯỜNG KHÔNG CÓ GNSS

**Người thực hiện:** Trần Tuấn Nghĩa  
**Dự án:** UAV — IVS  
**Nội dung:** Prototype định vị ảnh UAV trên bản đồ rừng/tán cây bằng SABD và các điểm ứng viên hình học  
**Thời gian báo cáo:** Từ khi clone repository ngày **30/09/2026** đến hết các thay đổi và kiểm tra ghi nhận ngày **06/10/2026**  
**Phục vụ cuộc họp:** Sáng **07/10/2026**  
**Mốc hoàn thành dự kiến theo kế hoạch cá nhân:** **11/10/2026**  
**Múi giờ các mốc Git:** UTC+7 — Việt Nam  
**Repository đang làm việc:** `Feature_1_4_nonGPS_sampling_characteristics`  
**Nhánh hiện tại khi chốt mã nguồn:** `main`  
**Commit mã nguồn được đối chiếu:** `b5f95ef`

> Đến thời điểm báo cáo, em đã dựng và kiểm tra được môi trường Windows, bổ sung bộ tạo ảnh query RGB có ground truth, triển khai luồng định vị với góc cố định 0°, trả về điểm query được chọn và Top-5 điểm tham chiếu, đồng thời tích hợp đánh giá sai số và hình ảnh chẩn đoán. Luồng đã chạy xuyên suốt trên bốn crop thử nghiệm. Hai crop có kết quả tốt; một crop bị đánh dấu khớp mơ hồ và một crop không có ứng viên. Bộ kiểm thử hiện tại chạy lại đạt **93/93 test**. Phần đánh giá trên 10–20 crop và kiểm tra độ bền vẫn cần hoàn thiện trong sprint. Xác nhận trên ảnh bay thật là giai đoạn tiếp theo, nằm ngoài phạm vi prototype 10 ngày đang theo dõi.

## Mục lục

1. [Mục tiêu và phạm vi công việc](#1-mục-tiêu-và-phạm-vi-công-việc)
2. [Nền tảng được bàn giao và phần em bổ sung](#2-nền-tảng-được-bàn-giao-và-phần-em-bổ-sung)
3. [Diễn biến từ lúc clone đến thời điểm báo cáo](#3-diễn-biến-từ-lúc-clone-đến-thời-điểm-báo-cáo)
4. [Chi tiết công việc đã thực hiện](#4-chi-tiết-công-việc-đã-thực-hiện)
5. [Cấu hình thực nghiệm và quy ước kỹ thuật](#5-cấu-hình-thực-nghiệm-và-quy-ước-kỹ-thuật)
6. [Kết quả thực nghiệm và phân tích từng trường hợp](#6-kết-quả-thực-nghiệm-và-phân-tích-từng-trường-hợp)
7. [Kiểm thử và xác nhận chất lượng](#7-kiểm-thử-và-xác-nhận-chất-lượng)
8. [Vấn đề đã gặp, cách xử lý và vấn đề còn mở](#8-vấn-đề-đã-gặp-cách-xử-lý-và-vấn-đề-còn-mở)
9. [Đối chiếu với kế hoạch 10 ngày](#9-đối-chiếu-với-kế-hoạch-10-ngày)
10. [Sản phẩm đã có và khả năng tái hiện](#10-sản-phẩm-đã-có-và-khả-năng-tái-hiện)
11. [Kế hoạch tiếp theo và tiêu chí hoàn thành](#11-kế-hoạch-tiếp-theo-và-tiêu-chí-hoàn-thành)
12. [Nội dung cần thống nhất với người phụ trách](#12-nội-dung-cần-thống-nhất-với-người-phụ-trách)
13. [Đoạn trình bày ngắn cho cuộc họp](#13-đoạn-trình-bày-ngắn-cho-cuộc-họp)
14. [Phụ lục bằng chứng và thuật ngữ](#14-phụ-lục-bằng-chứng-và-thuật-ngữ)

## 1. Mục tiêu và phạm vi công việc

### 1.1. Bài toán cần giải quyết

Mục tiêu của prototype là nhận một ảnh tham chiếu lớn của khu vực rừng và một ảnh query nhỏ, sau đó ước lượng vị trí tâm ảnh query trên ảnh tham chiếu. Trong giai đoạn hiện tại, ảnh query được tạo bằng cách cắt trực tiếp từ ảnh tham chiếu để có vị trí đúng đã biết, phục vụ kiểm chứng luồng xử lý.

Đầu vào của bộ định vị gồm ảnh query RGB, bản đồ tham chiếu đã xử lý và thông tin tỉ lệ ảnh. Tọa độ crop và vị trí đúng được giữ riêng để đánh giá sau khi bộ định vị tạo ra kết quả.

Các đầu ra cần thể hiện được gồm:

| Đầu ra | Ý nghĩa | Tình trạng hiện tại |
|---|---|---|
| `x_q*` | Điểm ứng viên được chọn bên trong ảnh query | Đã trả về ID, loại điểm và tọa độ cục bộ |
| `x_ref*` | Điểm trên bản đồ khớp tốt nhất với `x_q*` | Đã trả về tọa độ và thông tin khớp |
| Top-5 điểm tham chiếu | Các ứng viên tham chiếu gần nhất theo descriptor của điểm query đã chọn | Đã có; trả ít hơn 5 nếu database không đủ |
| Tâm query dự đoán | Vị trí tâm ảnh query trên bản đồ | Đã có trong đơn vị mét và pixel |
| Góc và tỉ lệ đã dùng | Giả thiết hình học của phép định vị | Mốc thử nghiệm dùng góc 0° và GSD đã cho |
| Trạng thái chấp nhận | Bộ khớp có đủ phân biệt và vị trí có nằm trong bản đồ hay không | Đã có `success` và thông báo |
| Sai số so với ground truth | Khoảng cách giữa tâm dự đoán và tâm đúng | Đã có ở chương trình đánh giá |
| Hình ảnh kết quả | Điểm query, Top-5, tâm và khung ảnh đúng/dự đoán | Đã xuất PNG |

### 1.2. Phạm vi đã kiểm chứng

Mốc đã kiểm chứng là **định vị bằng phép tịnh tiến, góc cố định 0°, tỉ lệ ảnh đã cho**, trên các crop RGB từ một ảnh tham chiếu Cần Giờ. Phân đoạn của ảnh tham chiếu và query được thực hiện độc lập.

Repository đã có khả năng tìm kiếm góc và thử các giả thuyết tỉ lệ ảnh từ trước. Phần em bổ sung cung cấp chế độ cố định góc để kiểm tra rõ ràng bài toán tịnh tiến và đầu ra ở cấp điểm ứng viên. Kết quả trong báo cáo này được đo trong cấu hình cố định đó.

Tài liệu bàn giao gốc nêu lộ trình dự kiến **hai tuần**, gồm build/chạy lại thí nghiệm trên Windows, đánh giá mặt nạ HSV trên ít nhất ba ảnh khác nhau bằng IoU với mặt nạ vẽ tay, rồi định vị ảnh bay thật với orthomosaic và GPS/RTK khi có dữ liệu. Kế hoạch cá nhân hiện theo dõi **sprint 10 ngày**, ưu tiên prototype reference–crop. Đến thời điểm báo cáo, chưa có bằng chứng hoàn thành bộ ba ảnh/IoU, đánh giá bay thật hay hiệu chỉnh yaw và chiều cao tán. Các nhiệm vụ này cần tiếp tục được theo dõi trong phạm vi bàn giao rộng hơn.

### 1.3. Cơ sở chốt báo cáo

Báo cáo được đối chiếu với lịch sử Git/reflog, mã nguồn hiện tại, báo cáo ngày 02/10 và 04/10, JSON thực nghiệm đã lưu và lần chạy lại bộ test ngày 06/10. Những mục chưa có bằng chứng hoàn thành được ghi rõ là cần tiếp tục hoặc cần xác minh.

Ngày 04/10 là ngày ghi nhận trong báo cáo thực nghiệm. Đợt mã nguồn chứa mốc này được commit ngày 06/10. Không có nhật ký đủ chi tiết để phân bổ thêm công việc riêng cho từng ngày 01/10, 03/10 hoặc 05/10; báo cáo sử dụng các mốc có bằng chứng thay vì suy đoán số giờ/ngày đã làm.

## 2. Nền tảng được bàn giao và phần em bổ sung

### 2.1. Nền tảng khi tiếp nhận repository

Repository được clone từ `github.com:dungta84/Feature_1_4_nonGPS_sampling_characteristics.git` lúc **09:04:19 ngày 30/09/2026**. Commit đầu tiên `0aae321` do anh Trần Anh Dũng tạo lúc **23:12:39 ngày 29/09/2026**.

Khi tiếp nhận, package `gvd_uav` đã có các phần sau:

| Thành phần sẵn có | Vai trò trong pipeline | Hướng sử dụng trong công việc của em |
|---|---|---|
| Đọc ảnh và phân đoạn tán cây/sông | Tạo các trường ảnh và mặt nạ phục vụ hình học/descriptor | Tái sử dụng, lựa chọn cấu hình rõ ràng trong chương trình thử nghiệm |
| Dựng vùng tán cây và đa giác | Chuyển kết quả phân đoạn thành các vùng hình học | Tái sử dụng |
| C++ CGAL và pybind11 | Tính generalized Voronoi của các vùng | Build và kiểm tra hoạt động trên Windows |
| Điểm Voronoi và điểm giao diện tán–sông | Tạo các điểm ứng viên `x*` | Tái sử dụng và xuất chẩn đoán |
| SABD, chuẩn hóa và lọc/ranking | Tạo vector đặc trưng cho từng ứng viên | Tái sử dụng |
| Bộ khớp pose | Khớp descriptor, tìm góc và suy ra tâm ảnh | Mở rộng chế độ góc cố định và đầu ra Top-5 |
| `ReferenceMap` | Dựng, lưu, nạp và sử dụng database bản đồ | Mở rộng tham số và kết quả định vị |
| CLI, đọc thông số drone/DJI | Giao diện vận hành prototype | Bổ sung cờ chọn chế độ góc cố định |
| Ví dụ, số liệu và hình thực nghiệm | Tài liệu tham khảo của bản bàn giao | Dùng để hiểu kiến trúc; không tính là kết quả mới của em |
| 57 test | Kiểm tra nền tảng hiện có | Chạy làm baseline trước khi sửa code |

Tài liệu bàn giao là BAN_GIAO_PROTOTYPE.md. Tài liệu này đã ghi nhận các thực nghiệm crop/xoay/tỉ lệ và các câu hỏi về mô hình. Các số liệu như 108 ảnh biến thể, các kết quả HSV/Lab và kiểm chứng bổ đề cửa sổ thuộc **bản bàn giao**, chưa được tính là bộ thực nghiệm mới em hoàn thành trong đợt báo cáo này.

### 2.2. Phần đóng góp trong giai đoạn báo cáo

Phần em bổ sung tập trung vào việc đưa nền tảng được bàn giao thành một luồng thử nghiệm có đầu vào, đầu ra và bằng chứng kiểm tra rõ ràng:

1. Dựng môi trường cá nhân trên Windows, build được package và extension CGAL, xác nhận baseline test.
2. Ghi lại cấu hình môi trường, dependency và cách xử lý lỗi build để có thể tái hiện.
3. Tạo nhánh làm việc và quy tắc loại trừ môi trường/build/kết quả sinh ra khỏi Git.
4. Viết bộ tạo query RGB, metadata ground truth, CLI và các test liên quan.
5. Bổ sung chế độ cố định góc 0° thực sự trong bộ khớp.
6. Bổ sung đầu ra điểm query được chọn và Top-5 điểm tham chiếu ở cấp candidate.
7. Tích hợp định vị, đánh giá ground truth, kiểm tra tọa độ và hình minh họa vào một chương trình chạy thử.
8. Lưu chẩn đoán phân đoạn, số ứng viên, các trường hợp thành công/thất bại để có dữ liệu phân tích tiếp.
9. Bổ sung kiểm thử, cập nhật README và viết báo cáo tiến độ theo mốc.
10. Commit, hợp nhất mã nguồn và đồng bộ nhánh chính.

## 3. Diễn biến từ lúc clone đến thời điểm báo cáo

| Mốc thời gian | Công việc/kết quả có bằng chứng | Bằng chứng |
|---|---|---|
| 29/09, 23:12 | Repository được khởi tạo bởi anh Dũng, có sẵn nền tảng Feature 4 | Commit `0aae321` |
| 30/09, 09:04 | Clone repository về máy cá nhân | Reflog ghi `clone: from github.com:dungta84/...` |
| Mốc báo cáo 02/10 | Rà soát kiến trúc và phần có thể tái sử dụng; đọc và đưa kế hoạch 10 ngày vào `tracker_task/` | `REPORT_2_OCTOBER.md` |
| Mốc báo cáo 02/10 | Hoàn tất cấu hình Python/MSVC/vcpkg/CGAL, build và xác nhận 57 test nền tảng | Báo cáo và `WINDOWS_SETUP_NGHIA.md` |
| 02/10, 10:56 | Tạo/chuyển sang nhánh `nghia/feature4-localization` | Reflog |
| Mốc báo cáo 02/10 | Viết bộ crop RGB, ground truth, CLI, tài liệu môi trường và `.gitignore`; tổng 79 test đạt | Source/test và báo cáo |
| 02/10, 11:25 | Commit phần crop và setup | `5c2c0aa` — `feat: add RGB query crops and personal setup documentation` |
| Mốc báo cáo 04/10 | Hoàn thành chế độ góc cố định, điểm query, Top-5, đánh giá GT và hình chẩn đoán; đo bốn crop | `REPORT_4_OCTOBER.md` và thư mục kết quả |
| 06/10, 13:26 | Lịch sử ghi nhận merge PR #1 cho phần crop/setup | `6fb3ee3`; commit này chứa `5c2c0aa`, chưa chứa `2c82836` |
| 06/10, 19:39 | Commit đợt cố định góc và đánh giá tích hợp | `2c82836` — `feat: add non-GPS sampling characteristics` |
| 06/10, 19:50 | Merge nhánh triển khai vào `main` cục bộ | `0cf2290` |
| 06/10, 19:54 | Bổ sung `.claude/` vào `.gitignore` | `00700ca` |
| 06/10, 19:54–19:55 | Hợp nhất lịch sử `origin/main` và cập nhật remote | `b5f95ef`; reflog ghi push lúc 19:55:13 |
| Kiểm tra bổ sung 06/10 | Chạy lại toàn bộ test để chốt báo cáo | **93 passed, 8 warnings in 21.14s** |

Trước khi tạo file báo cáo này, working tree sạch và `main` trùng với `origin/main` tại `b5f95ef`. File báo cáo này là tài liệu mới được soạn phục vụ cuộc họp 07/10; chưa nằm trong các commit kể trên.

## 4. Chi tiết công việc đã thực hiện

### 4.1. Rà soát và hiểu luồng xử lý

Em đã xác định các bước xử lý và vị trí code tương ứng, từ đó chọn cách mở rộng package hiện có. Luồng thực nghiệm hiện tại là:

```text
Ảnh tham chiếu RGB
  → phân đoạn tán cây và sông
  → dựng vùng tán và generalized Voronoi
  → tạo/lọc điểm Voronoi và điểm giao diện tán–sông
  → tính SABD và chuẩn hóa L1
  → database điểm tham chiếu
                         ↑
Ảnh query RGB            │
  → phân đoạn độc lập    │
  → tạo/lọc/ranking điểm │
  → tính SABD            │
  → khớp ở góc 0° ───────┘
  → chọn x_q* và Top-5 x_ref*
  → ước lượng tâm query
  → đọc ground truth để đánh giá
  → lưu JSON, mask và hình kết quả
```

Kết quả rà soát giúp xác định rằng các thuật toán nền tảng đã có đủ để thử nghiệm mốc đầu tiên. Công việc mới tập trung vào dữ liệu query, chế độ khớp, định dạng kết quả và đánh giá, tránh triển khai lại CGAL hoặc SABD đã được bàn giao.

### 4.2. Dựng môi trường phát triển Windows

| Hạng mục | Cấu hình đã ghi nhận |
|---|---|
| Python | CPython **3.12.13**, x64 |
| Môi trường ảo | `.venv312` |
| C++ toolchain | MSVC x64 Build Tools và Windows SDK |
| CMake generator trong build thành công | `Visual Studio 18 2026` |
| Quản lý thư viện C++ | vcpkg tại `.tools/vcpkg` |
| CGAL | **6.2.1**, triplet `x64-windows-static-md` |
| Phiên bản CGAL báo qua extension | `6.2.1-I-900` |
| Package Python | `gvd-uav` 0.1.0, cài editable |
| Kiểm tra nền tảng | 57 test gốc đạt trước khi bổ sung bộ crop |

Em đã xử lý được lỗi build liên quan thư mục tạm `WinError 32` bằng cách đặt `SKBUILD_BUILD_DIR` vào thư mục `build_skbuild` trong project. Sau đó package và extension build/import được; công việc triển khai tiếp không còn bị chặn bởi môi trường.

Tài liệu [WINDOWS_SETUP_NGHIA.md](../WINDOWS_SETUP_NGHIA.md) ghi đường dẫn toolchain, cách kích hoạt môi trường, cài vcpkg/CGAL, lệnh build và kiểm tra. [requirements.txt](../../requirements.txt) ghi các dependency trực tiếp của môi trường đã xác nhận, gồm NumPy, SciPy, scikit-image, Shapely, Pillow, pytest và Matplotlib; phần build sử dụng scikit-build-core và pybind11.

Các khai báo build gốc trong `pyproject.toml` và `CMakeLists.txt` không có thay đổi trong diff từ bản ban đầu đến commit chốt báo cáo. Tài liệu môi trường cá nhân và `requirements.txt` bổ sung cách vận hành trên máy em, không thay thế nguồn khai báo dependency của package.

### 4.3. Tổ chức công việc và quản lý Git

Em tạo nhánh `nghia/feature4-localization` để triển khai và review phần thay đổi. Kế hoạch 10 ngày được đưa vào `tracker_task/` cùng các báo cáo tiến độ. Nội dung kế hoạch được giữ theo bản đã nhận, nên việc thêm file kế hoạch vào Git không được tính là viết mới toàn bộ kế hoạch.

Em thêm `.gitignore` để loại trừ môi trường Python, cache, tool cục bộ, build C++/CMake, các bộ dữ liệu/kết quả cá nhân sinh ra và cấu hình editor. Sau đó bổ sung `.claude/` vào danh sách này. Các output lịch sử đã được track từ bản bàn giao vẫn được giữ trong repository.

Hai đợt chức năng chính đã có commit riêng: crop/setup ngày 02/10 và fixed-heading/evaluation ngày 06/10. Nhánh chính hiện chứa cả hai đợt thay đổi.

Repository được clone ban đầu từ tài khoản `dungta84`. Tại thời điểm chốt, remote `origin` trỏ đến repository của `tuannghia2457`; remote `nghia` trỏ đến `evice2457`. Các mốc cập nhật `origin/main` ở trên ghi nhận việc cập nhật repository của Nghĩa; chưa có bằng chứng trong lịch sử đã đọc rằng phần code mới được push trực tiếp vào repository gốc của anh Dũng.

### 4.4. Bộ tạo ảnh query RGB và ground truth

Em bổ sung hàm `image_io.generate_query()` với giao diện:

```python
generate_query(reference_path, x0, y0, width, height, query_path)
```

Hàm sử dụng `load_rgb` hiện có để đọc ảnh, sau đó crop trực tiếp các pixel RGB đã giải mã. Ảnh query được lưu dưới dạng PNG RGB để không thêm mất mát do nén lại. Với ảnh tham chiếu JPEG, PNG giữ các pixel sau khi giải mã JPEG; việc này không khôi phục thông tin đã mất trong JPEG gốc.

Các hành vi đã triển khai và kiểm tra:

| Hành vi | Cách xử lý |
|---|---|
| Khung crop không vuông | Cho phép `width` và `height` khác nhau |
| Crop nguyên ảnh hoặc một pixel sát biên | Cho phép nếu nằm trong kích thước ảnh |
| Offset âm, kích thước bằng 0/âm | Từ chối bằng lỗi |
| Khung vượt ra ngoài ảnh | Từ chối; không tự cắt bớt khung |
| Tham số không phải số nguyên hoặc là boolean | Từ chối |
| Đầu ra khác `.png` | Từ chối để bảo đảm định dạng lossless |
| File ảnh hoặc sidecar đã tồn tại | Từ chối ghi đè |
| Đầu ra trùng ảnh tham chiếu | Từ chối để bảo vệ dữ liệu nguồn |
| Thư mục đầu ra chưa tồn tại | Tạo sau khi kiểm tra tham số hợp lệ |
| Ground truth | Ghi JSON riêng, không nhúng tọa độ vào xử lý RGB |
| Phân đoạn/matching trong bước crop | Không thực hiện; bước crop chỉ tạo dữ liệu |

Metadata gồm đúng các trường cần cho vị trí crop:

```json
{
  "x0": 100,
  "y0": 400,
  "width": 360,
  "height": 240,
  "center_x": 280.0,
  "center_y": 520.0
}
```

Em thêm [examples/generate_query.py](../../examples/generate_query.py) để tạo query qua dòng lệnh và [tests/test_query_generation.py](../../tests/test_query_generation.py) với **22 trường hợp test**, tính cả các trường hợp tham số hóa.

### 4.5. Chế độ định vị góc cố định 0°

Em bổ sung tham số `fixed_heading_zero` trong `match_pose()` và `DroneParams`, mặc định `False`. Mốc thử nghiệm bật `True`, tương ứng cờ CLI `--fixed-heading-zero`.

Khi chế độ này được bật, descriptor query chỉ được tính tại góc 0°, bộ khớp bỏ bước tìm kiếm góc thô và tinh chỉnh góc. Cờ này có ưu tiên cao hơn heading prior. Việc kiểm thử có trường hợp tắt khả năng tìm kiếm bằng `n_coarse=0` nhưng chế độ cố định vẫn chạy và trả góc đúng bằng 0°.

Trong thử nghiệm đã đo, GSD được cung cấp trực tiếp nên không tìm kiếm tỉ lệ ảnh. Cờ cố định góc tự nó không bảo đảm tắt tìm kiếm tỉ lệ: cần truyền GSD nếu muốn giữ đúng phạm vi tịnh tiến đã kiểm chứng.

### 4.6. Chính sách chọn điểm query và Top-5

Chính sách đã triển khai cho mốc thử nghiệm:

1. Bản đồ tham chiếu giữ toàn bộ ứng viên qua các bộ lọc hiện có.
2. Query giữ tối đa 10 ứng viên sau lọc và ranking.
3. Tính khoảng cách L2 giữa descriptor đã chuẩn hóa của từng ứng viên query và từng ứng viên tham chiếu tại góc 0°.
4. Chọn ứng viên query tham gia cặp khớp có khoảng cách nhỏ nhất trong toàn bộ các cặp được xét.
5. Với duy nhất ứng viên query đã chọn, sắp các ứng viên tham chiếu theo khoảng cách và trả tối đa 5 mục đầu tiên.

Nếu khoảng cách bằng nhau, thứ tự chọn query theo ranking đã có; thứ tự reference theo ID rồi thứ tự trong database. Danh sách Top-5 giữ từng bản ghi ứng viên riêng lẻ, kể cả khi có ID lặp trong API cấp thấp; không gộp theo ảnh và không áp dụng loại trừ theo khoảng cách không gian vào danh sách này.

Mỗi điểm query được chọn có `candidate_id`, `candidate_type` và `position_m`. Mỗi mục reference có thêm `distance`. Loại điểm công khai là `voronoi` hoặc `canopy_river`; trong cấu trúc nội bộ, điểm giao diện vẫn có thể dùng tên `interface`.

ID query như `q0003` là vị trí trong danh sách ứng viên query được giữ lại một cách xác định. ID reference là ID bản ghi trong bản đồ đã lưu. Khi thay đổi cấu hình hoặc dựng lại bản đồ, cần dùng ID cùng đúng phiên bản bản đồ thay vì coi ID là định danh của một cây ngoài thực địa.

### 4.7. Ước lượng vị trí tâm query

Em tái sử dụng bộ ước lượng tâm ảnh hiện có, dựa trên độ lệch từ điểm query đến tâm query. Với góc 0°:

```text
tâm dự đoán trên bản đồ = x_ref* + (tâm query cục bộ − x_q*)
```

Như vậy, điểm reference khớp tốt nhất và vị trí tâm ảnh là hai đại lượng khác nhau. Phần đầu ra và hình minh họa thể hiện cả hai để tránh đọc tọa độ điểm khớp thành tọa độ UAV/query.

Nếu không có query candidate hoặc database tham chiếu rỗng, bộ định vị trả trạng thái thất bại và không có ước lượng. Nếu có ước lượng nhưng khớp mơ hồ, kết quả vẫn giữ vị trí dự đoán, điểm query và Top-5 để chẩn đoán, đồng thời đặt `success=false`.

### 4.8. Tích hợp đánh giá và hình ảnh chẩn đoán

Em viết [examples/evaluate_fixed_heading.py](../../examples/evaluate_fixed_heading.py), hỗ trợ tạo/chạy bộ bốn crop mặc định hoặc đánh giá một query đã có kèm sidecar.

Chương trình thực hiện các bước: dựng và lưu bản đồ, tạo hoặc đọc ảnh query, định vị với góc cố định, đọc ground truth sau định vị, tính sai số, xuất thống kê phân đoạn và tạo hình minh họa. Các sidecar được kiểm tra kích thước, khung có nằm trong ảnh tham chiếu và tâm có nhất quán với offset/kích thước hay không.

Các chẩn đoán lưu lại gồm số vùng tán, số ứng viên qua từng bước, ngưỡng Otsu, tỉ lệ pixel tán/sông và gốc tọa độ query. Hình kết quả hiển thị điểm query đã chọn, các điểm Top-5 được đánh số, tâm đúng/dự đoán và hai footprint trên ảnh tham chiếu.

Bước xuất chẩn đoán hiện chạy lại front end phân đoạn/tạo ứng viên để tạo hình và thống kê. Vì vậy, thời gian chạy toàn bộ chương trình bao gồm cả công việc xuất chẩn đoán và vẽ hình; chưa thể dùng trực tiếp làm thời gian định vị của một query trong vận hành.

## 5. Cấu hình thực nghiệm và quy ước kỹ thuật

### 5.1. Cấu hình dùng cho các kết quả trong báo cáo

| Tham số | Giá trị |
|---|---|
| Ảnh tham chiếu | `examples/rung-ngap-man-can-gio-viviu-14.jpg` |
| Kích thước | Rộng **876 px**, cao **1095 px** |
| Query | Crop RGB trực tiếp, lưu PNG |
| GSD | **0,10 m/px**, giả định thực nghiệm |
| Phân đoạn tán | Lab/−a*, Otsu, watershed; `veg_feature="lab"`, `region_mode="crowns"` |
| Ngưỡng vegetation | `veg_threshold=None` cho cả reference và query; mỗi ảnh tự tính Otsu |
| Phân đoạn sông | Tái sử dụng bộ phát hiện sông hiện có |
| Loại điểm | Generalized Voronoi và giao diện tán–sông |
| Bán kính SABD | **6 m** |
| Số vòng/số cung | **4 / 16** |
| Số chiều descriptor | **64** |
| Chuẩn hóa | L1 |
| Khoảng cách matching | L2 |
| Lọc entropy | Giữ descriptor có entropy ≥ **0,3** |
| Điều kiện biên descriptor | Đĩa descriptor bán kính **6 m** phải nằm trọn ảnh, áp dụng cho cả Voronoi và interface |
| Lọc vùng lõi query | Riêng Voronoi query: `dist(x*, biên ảnh) ≥ rho* + 1 m` |
| Số query candidate xét | Tối đa **10** sau lọc/ranking |
| Số reference candidate | Giữ toàn bộ sau lọc; thực nghiệm có **216** |
| Góc | Cố định **0°** |
| Tìm kiếm tỉ lệ | Không thực hiện trong các crop đã đo |
| Ngưỡng chấp nhận ratio | **0,6** |

**Điểm cần lưu ý khi tái hiện:** chương trình đánh giá đặt Lab/Otsu + watershed một cách tường minh. Mặc định chung của `ReferenceMap`/CLI từ bản bàn giao vẫn là HSV + connected components. Chỉ chạy lệnh build-map mặc định rồi localize sẽ không tự tạo đúng cấu hình của các số liệu dưới đây. Có thể dùng chương trình đánh giá hoặc nạp đúng bản đồ Lab đã lưu.

### 5.2. Tọa độ pixel và tọa độ mét

Sidecar sử dụng gốc trên trái, tọa độ theo **mép pixel**. Khung crop có miền `[x0, x0 + width)` và `[y0, y0 + height)`. Tâm crop là:

```text
center_x = x0 + width / 2
center_y = y0 + height / 2
```

Hệ tọa độ bản đồ theo mét có gốc dưới trái, x tăng sang phải, y tăng lên trên. Với chiều cao ảnh tham chiếu `H` và GSD `g`:

```text
tâm đúng theo mét = (center_x × g, (H − center_y) × g)
```

`LocalizationResult.position_px` hiện dùng chỉ số tâm pixel `(col, row)`. Khi so với tâm trong sidecar, chương trình đánh giá cộng **0,5 cho mỗi trục**. Sai số được tính bằng khoảng cách Euclid giữa hai tâm trong cùng hệ tọa độ.

Điểm query có tọa độ trong hệ cục bộ của query, không chứa offset crop trên bản đồ. JSON chẩn đoán các query ghi gốc cục bộ `[0, 0]`.

### 5.3. Ý nghĩa của `success` và ratio

`success=true` hiện có nghĩa là tâm dự đoán nằm trong phạm vi bản đồ theo kiểm tra của bộ định vị và `ratio_to_second ≤ 0,6`. Ground truth không tham gia điều kiện này. Do đó, cần đọc thêm sai số đánh giá để biết vị trí có đúng theo tiêu chí thực nghiệm hay không.

Ratio đo độ phân biệt giữa khoảng cách tốt nhất và khoảng cách tốt nhất tới một reference point **cách điểm khớp hơn 3 m**. Reference point dùng làm mẫu số không nhất thiết là mục đứng thứ hai trong danh sách Top-5. Top-5 vẫn được sắp theo khoảng cách descriptor và giữ các điểm gần nhau về không gian.

Trong API cấp thấp, nếu không có điểm tham chiếu đủ xa hoặc mẫu số không hữu hạn/dương, code trả ratio bằng 0 theo quy tắc hiện có. Vì vậy, khi đánh giá trên database nhỏ, cần xem cả số điểm và điều kiện tính ratio trước khi diễn giải độ tin cậy.

## 6. Kết quả thực nghiệm và phân tích từng trường hợp

### 6.1. Bản đồ tham chiếu sau xử lý

| Chỉ số | Giá trị ghi trong JSON |
|---|---:|
| Vùng tán sau phân đoạn | 106 |
| Sites hình học | 8.203 |
| Faces của cấu trúc SDG | 32.706 |
| Đỉnh order-3 | 180 |
| Đỉnh ổn định | 144 |
| Đỉnh ổn định nằm trong miền đĩa descriptor đầy đủ, trước lọc entropy | 103 |
| Điểm interface | 119 |
| Descriptor loại vì entropy thấp | 6 |
| Tổng ứng viên tham chiếu cuối cùng | **216** |
| Voronoi cuối cùng | **97** |
| Interface cuối cùng | **119** |
| Ngưỡng Otsu reference | 16,1846 |
| Tỉ lệ pixel canopy | 52,83% |
| Tỉ lệ pixel river | 23,12% |

Các số này là chỉ số xử lý ảnh và cấu trúc hình học. Số vùng tán không được coi là số cây được đếm đúng, và tỉ lệ pixel không phải độ chính xác phân đoạn. Chưa có mặt nạ ground truth vẽ tay để đo IoU trên bộ ảnh này.

### 6.2. Bảng kết quả bốn query

Tọa độ khung trong bảng theo `(x0, y0, width, height)`, gốc trên trái.

| Query | Khung crop | Candidate được giữ | Sai số tâm (px) | Sai số theo GSD giả định (m) | Ratio | Trạng thái |
|---|---|---:|---:|---:|---:|---|
| `non_square` | `(100, 400, 360, 240)` | 7 | **0,000** | **0,000** | 0,0123 | Được bộ khớp chấp nhận |
| `river_crop` | `(500, 350, 300, 300)` | 10 | **1,000** | **0,100** | 0,0649 | Được bộ khớp chấp nhận |
| `matching_failure` | `(300, 250, 300, 300)` | 10 | **327,563** | **32,756** | 0,9738 | Khớp mơ hồ, `success=false` |
| `no_candidates` | `(700, 300, 176, 240)` | 0 | Không có ước lượng | Không có ước lượng | Không có | Không có ứng viên khả dụng |

Trong bộ bốn trường hợp chẩn đoán này có hai kết quả được chấp nhận, một kết quả bị từ chối vì mơ hồ và một trường hợp không thể tạo ước lượng. Các crop được chọn để kiểm tra nhiều hành vi, không phải tập mẫu đại diện được thiết kế để suy ra tỉ lệ định vị tổng quát. Vì vậy, chưa báo cáo “độ chính xác 50%” như một chỉ số chất lượng chung của hệ thống.

### 6.3. Trường hợp `non_square`: kiểm tra crop không vuông và độ lệch tâm

Query có kích thước **360 × 240 px**, vị trí trên trái `(100, 400)`, tâm đúng `(280, 520)` theo mép pixel. Với GSD giả định 0,10 m/px, tâm đúng theo mét là `(28, 57,5)`.

Kết quả chọn `q0003`, loại `canopy_river`, tọa độ cục bộ `(16,85; 11,15)` m. Reference tốt nhất là `r0212`, tọa độ `(26,85; 56,65)` m, khoảng cách descriptor `0,0004490079`.

Tâm query cục bộ là `(18, 12)` m; áp dụng công thức:

```text
(26,85; 56,65) + ((18; 12) − (16,85; 11,15)) = (28; 57,5) m
```

`position_px` trả về `(279,5; 519,5)`. Sau khi cộng 0,5 cho mỗi trục, tâm dự đoán là `(280, 520)`, trùng tâm đúng. Sai số pixel được ghi là 0; chênh lệch cực nhỏ trong biểu diễn mét là sai số số thực.

Top-5 của điểm query này:

| Hạng | ID reference | Loại | Tọa độ bản đồ (m), dạng `(x; y)` | Khoảng cách L2 |
|---:|---|---|---|---:|
| 1 | `r0212` | `canopy_river` | `(26,85; 56,65)` | 0,00044901 |
| 2 | `r0211` | `canopy_river` | `(16,45; 51,15)` | 0,03655545 |
| 3 | `r0201` | `canopy_river` | `(24,55; 55,65)` | 0,05354864 |
| 4 | `c0161` | `voronoi` | `(72,22486; 18,24936)` | 0,07259460 |
| 5 | `r0205` | `canopy_river` | `(13,75; 49,05)` | 0,07420545 |

Kết quả này xác nhận luồng crop không vuông, chọn điểm, Top-5, hệ tọa độ và công thức tâm hoạt động trong một ví dụ thực nghiệm. Nó chưa đủ để kết luận mọi query sẽ có sai số bằng 0.

Hình minh họa: [non_square/localization.png](../../results/fixed_heading_2026_10_04_verified/non_square/localization.png).

### 6.4. Trường hợp `river_crop`: kết quả gần đúng trên vùng nhiều sông

Query có kích thước **300 × 300 px**, tâm đúng `(650, 500)` theo mép pixel. Query được chọn là `q0005`, loại `canopy_river`; best reference là `r0083`.

Tâm dự đoán theo mép pixel là `(649, 500)`, lệch 1 px theo x so với ground truth. Sai số là **1 px**, tương đương **0,10 m theo GSD giả định**. Ratio khoảng `0,0649`, dưới ngưỡng 0,6, nên bộ khớp chấp nhận.

Kết quả cho thấy điểm giao diện tán–sông có thể cung cấp thông tin hữu ích cho mốc này. Chưa có thí nghiệm loại bỏ từng lớp candidate để lượng hóa đóng góp riêng của Voronoi so với interface.

Hình minh họa: [river_crop/localization.png](../../results/fixed_heading_2026_10_04_verified/river_crop/localization.png).

### 6.5. Trường hợp `matching_failure`: có ứng viên nhưng khớp không đủ phân biệt

Query có 10 ứng viên sau lọc/ranking. Bộ khớp chọn `q0009`, loại `voronoi`; best reference là `c0171`. Tâm dự đoán theo mép pixel khoảng `(753,6548; 277,1533)`, trong khi tâm đúng là `(450, 400)`.

Sai số là **327,563 px**, tương đương **32,756 m theo GSD giả định**. Khoảng cách descriptor tốt nhất khoảng `0,12723`; ratio khoảng `0,97375`, cao hơn ngưỡng 0,6. Hệ thống giữ kết quả và Top-5 để xem xét nhưng đặt `success=false`, thông báo khớp mơ hồ.

Ngưỡng Otsu query khoảng **8,1180**, khác đáng kể ngưỡng reference **16,1846**. Đây là quan sát chẩn đoán. Cần kiểm tra vị trí các vùng/candidate tương ứng và descriptor để xác định nguyên nhân; hiện chưa có bằng chứng rằng thay đổi ngưỡng Otsu là nguyên nhân duy nhất hay trực tiếp gây thất bại.

Hướng kiểm tra tiếp là xem ứng viên hình học đúng có xuất hiện trong query hay không, có bị lọc/xếp ngoài top 10 hay không, và descriptor của điểm tương ứng thay đổi ở những ô nào.

Hình minh họa: [matching_failure/localization.png](../../results/fixed_heading_2026_10_04_verified/matching_failure/localization.png).

### 6.6. Trường hợp `no_candidates`: thiếu điểm để định vị

Query có kích thước **176 × 240 px**, nằm sát phần phải của ảnh tham chiếu. Chẩn đoán ghi nhận **2 vùng tán**, `num_sites=0`, `num_order3_vertices=0`, `num_interface=0` và tổng ứng viên được giữ bằng 0.

Nhánh tạo Voronoi trong code cần ít nhất ba vùng, nên hai vùng không đủ điều kiện chạy nhánh đó. Không có interface candidate đủ điều kiện trong kết quả extraction sau bộ lọc đĩa descriptor đầy đủ. Counter `num_interface` được ghi sau bộ lọc này; dữ liệu hiện có chưa phân biệt được trường hợp không phát hiện điểm và trường hợp điểm bị bộ lọc loại.

Bộ định vị trả `success=false`, các tọa độ/heading/sai số là `null`, Top-5 rỗng và thông báo không có ứng viên trong query. Việc không có ước lượng được ghi đúng là không có dữ liệu, không được tính thành sai số bằng 0.

Hình minh họa: [no_candidates/segmentation.png](../../results/fixed_heading_2026_10_04_verified/no_candidates/segmentation.png).

### 6.7. So sánh chẩn đoán phân đoạn

| Ảnh | Vùng tán | Ngưỡng Otsu | Pixel canopy | Pixel river | Candidate cuối cùng |
|---|---:|---:|---:|---:|---:|
| Reference | 106 | 16,1846 | 52,83% | 23,12% | 216 |
| `non_square` | 5 | 16,5246 | 40,73% | 42,06% | 7 |
| `river_crop` | 9 | 12,8378 | 17,51% | 76,15% | 10 |
| `matching_failure` | 21 | 8,1180 | 45,49% | 34,55% | 10 |
| `no_candidates` | 2 | 15,8022 | 24,86% | 72,71% | 0 |

Phân rã các ứng viên cuối cùng theo loại:

| Ảnh | Voronoi cuối cùng | Interface cuối cùng | Tổng |
|---|---:|---:|---:|
| Reference | 97 | 119 | 216 |
| `non_square` | 1 | 6 | 7 |
| `river_crop` | 1 | 9 | 10 |
| `matching_failure` | 5 | 5 | 10 |
| `no_candidates` | 0 | 0 | 0 |

Counter `num_interface` trong diagnostics được ghi trước lọc entropy và giới hạn top 10, nên không đồng nghĩa với số interface cuối cùng trong bảng: `river_crop` ghi 12 interface ở bước này nhưng giữ 9 interface; `matching_failure` ghi 16 nhưng giữ 5. Khi phân tích nguyên nhân mất candidate cần phân biệt các mốc đếm này.

Kiểm tra hình cho thấy có phân tách canopy/water và có các điểm interface nhìn thấy được. Một số vùng rừng khép tán vẫn bị gộp thành vùng lớn trong watershed. Đánh giá này mới ở mức quan sát hình; cần mặt nạ vẽ tay nếu muốn báo cáo chất lượng phân đoạn bằng IoU hoặc độ chính xác theo lớp.

## 7. Kiểm thử và xác nhận chất lượng

### 7.1. Các mốc kiểm thử

| Mốc | Tổng số test đạt | Thời gian được ghi nhận | Cảnh báo | Ý nghĩa |
|---|---:|---:|---:|---|
| Baseline trước khi sửa | 57 | Không chốt lại thời gian trong báo cáo này | Không chốt số lượng | Nền tảng được bàn giao chạy trên máy Windows |
| Mốc 02/10 | 79 | 11,88 giây | 6 | Thêm 22 trường hợp bộ tạo query |
| Mốc báo cáo 04/10 | 93 | 14,26 giây | 8 | Kiểm tra mốc fixed-heading và đánh giá tích hợp |
| Chạy lại 06/10 để chốt báo cáo | **93** | **21,14 giây** | **8** | Mã nguồn hiện tại không có test thất bại |

So với baseline, tổng số trường hợp test tăng **36**: 22 trường hợp crop và thêm 14 trường hợp trong đợt fixed-heading/tích hợp, tính theo số test được pytest thu thập sau tham số hóa.

Thời gian trên là thời gian chạy bộ test, phụ thuộc điều kiện máy và lần chạy. Không sử dụng các số này làm runtime của một query hay chỉ số tốc độ thuật toán.

### 7.2. Phạm vi kiểm tra của bộ crop

Các test kiểm tra sự trùng khớp pixel sau crop, metadata và tâm khung, PNG RGB lossless, xử lý JPEG sau giải mã, crop không vuông/nguyên ảnh/một pixel, tham số không hợp lệ, khung vượt biên, không ghi đè file và không sửa dữ liệu tham chiếu. Ngoài ra có test CLI và test chứng minh thay đổi sidecar không làm thay đổi RGB, đồng thời bước crop không gọi phân đoạn.

### 7.3. Phạm vi kiểm tra của chế độ góc cố định và đầu ra

Các test mới và test được mở rộng kiểm tra:

- Góc cố định bằng 0° khi heading prior khác 0 và khi tìm kiếm góc bị vô hiệu hóa.
- Phép tịnh tiến đã biết trong hệ query không vuông, qua đó kiểm tra công thức suy ra tâm.
- Top-5 tính cho query được chọn và giữ từng candidate riêng lẻ.
- Danh sách rút ngắn khi có ít hơn năm reference candidate.
- Thứ tự xác định khi khoảng cách bằng nhau, kể cả khi ID lặp.
- Database/query candidate rỗng và kết quả không có ước lượng.
- Loại điểm query được điền vào đầu ra công khai.
- Cờ CLI cho chế độ cố định góc và hành vi opt-in.
- Quy đổi pixel-centre sang pixel-edge khi đánh giá.
- Ground truth được đọc sau khi gọi định vị.
- Các test xoay có sẵn tiếp tục đạt.

### 7.4. Cảnh báo thư viện

Lần chạy lại có 8 `DeprecationWarning` từ `skimage/morphology/grayreconstruct.py` về thao tác gán `shape` trên NumPy array đã bị đánh dấu deprecated trong NumPy 2.5. Cảnh báo không làm test thất bại.

Đây là nội dung cần theo dõi khi cập nhật dependency. Hiện chưa có lỗi chức năng được chứng minh phát sinh từ cảnh báo này, nên không thay đổi dependency hoặc code thư viện chỉ để làm sạch log trong đợt soạn báo cáo.

### 7.5. Giới hạn của bằng chứng kiểm thử

93 test đạt xác nhận các hành vi được kiểm tra và chưa phát hiện regression trong bộ hiện có. Bằng chứng này không thay thế đánh giá độ chính xác trên nhiều ảnh hay thực địa. Các kết quả crop cung cấp bằng chứng tích hợp; độ tin cậy trên môi trường rừng, thời điểm chụp và điều kiện bay khác cần bộ dữ liệu riêng.

## 8. Vấn đề đã gặp, cách xử lý và vấn đề còn mở

### 8.1. Vấn đề đã xử lý

| Vấn đề | Ảnh hưởng | Cách xử lý | Bằng chứng/trạng thái |
|---|---|---|---|
| Package phụ thuộc C++/CGAL, không thể chỉ cài Python dependency | Chặn build/import trên Windows nếu thiếu toolchain | Cấu hình MSVC x64, SDK, vcpkg và CGAL đúng triplet; build extension | Đã build/import; baseline và test hiện tại đạt |
| `WinError 32` ở thư mục build tạm | Cản trở quá trình build | Đặt `SKBUILD_BUILD_DIR=%CD%\build_skbuild` | Giải pháp và lệnh tái hiện được ghi trong setup note |
| Cần ảnh query không thêm nén/làm biến đổi dữ liệu | Có thể làm sai lệch kiểm tra matching trước khi biết nguyên nhân | Crop RGB đã giải mã, lưu PNG, test pixel lossless | Đã hoàn thành |
| Khung chẩn đoán ban đầu `(700, 300, 320, 240)` vượt chiều rộng ảnh | Crop không hợp lệ vì `700 + 320 > 876` | Bộ crop từ chối; sửa chiều rộng thành `876 − 700 = 176` | Bộ `no_candidates` hiện dùng khung hợp lệ |
| Heading prior 0° vẫn có thể cho phép tìm/tinh chỉnh góc | Không bảo đảm đúng phạm vi tịnh tiến | Thêm chế độ bỏ cả coarse search và refinement | Test góc 0° đạt |
| Đầu ra cũ chưa thể hiện đủ điểm query và các reference candidate riêng lẻ | Khó kiểm tra chính sách matching và giải thích kết quả | Thêm dataclass và các trường selected query/Top-5 | Đã có trong JSON và hình |
| Quy ước tâm pixel khác nhau giữa sidecar và result | Có thể tạo sai số đánh giá 0,5 px mỗi trục | Quy đổi bằng cộng 0,5 trước khi so tâm | Có test và ví dụ kiểm chứng |
| Nguy cơ dùng offset crop khi định vị | Làm kết quả đánh giá thiếu độc lập | GT chỉ được đọc sau định vị; query dùng hệ tọa độ cục bộ | Có test thứ tự đọc GT |
| Môi trường/build/kết quả cá nhân dễ lẫn vào commit | Làm repository khó quản lý/tái hiện | Bổ sung `.gitignore`, tách source/docs khỏi artifact cục bộ | Source đã commit; outputs nằm trong thư mục kết quả |

### 8.2. Vấn đề còn mở và hướng xử lý

| Vấn đề còn mở | Quan sát/bằng chứng hiện có | Ảnh hưởng | Hướng xử lý tiếp |
|---|---|---|---|
| Rừng khép tán còn bị gộp vùng | Hình watershed có một số mảng lớn | Có thể làm giảm/thay đổi cấu trúc điểm Voronoi | Đối chiếu reference/query ở cùng khu vực; kiểm tra marker và hình học vùng trước khi điều chỉnh |
| Phân đoạn độc lập cho kết quả khác nhau | Otsu khác giữa reference và từng crop; crop khó khoảng 8,12 so với 16,18 | Có thể thay đổi vùng, candidate và descriptor | Theo dõi sự tương ứng từng bước; chưa quy kết Otsu là nguyên nhân đã chứng minh |
| Query có nhiều candidate vẫn khớp mơ hồ | `matching_failure` có 10 candidate, ratio 0,9738 và sai số lớn | Giới hạn của chính sách best-pair hiện tại trong trường hợp này | Kiểm tra điểm đúng có tồn tại, bị lọc hay bị xếp ngoài top 10; phân tích descriptor và các cặp gần nhất |
| Query không có ứng viên | `no_candidates` có 2 vùng, không có Voronoi/interface candidate | Không thể tạo ước lượng vị trí | Ghi lý do loại theo từng bước; đánh giá ảnh rộng hơn hoặc khả năng hỗ trợ vùng ít hình học |
| Chưa có tiêu chí retrieval correctness | Top-5 đã trả nhưng chưa có bảng đúng/sai theo tolerance | Chưa báo cáo được Top-1/Top-3/Top-5 accuracy | Định nghĩa điểm/vùng đúng trong cùng hệ tọa độ và ngưỡng sai lệch, rồi đo trên nhiều crop |
| Mẫu thực nghiệm còn ít và chọn có chủ đích | Bộ hiện tại có 4 trường hợp chẩn đoán trên 1 ảnh | Chưa đại diện cho các cảnh/điều kiện | Lập bộ 10–20 crop phủ các vùng và giữ cố định trước khi chỉnh tham số |
| GSD là giả định | 0,10 m/px do cấu hình thử nghiệm | Sai số mét chưa phải sai số định vị đo ngoài thực địa | Báo song song pixel; bổ sung GSD/georeferencing thật khi có dữ liệu |
| Chưa có đánh giá độ bền mới của mốc cá nhân | Chưa có bảng độ sáng/tương phản/mờ/nhiễu Gaussian/JPEG cho luồng mới | Chưa biết chất lượng khi ảnh UAV khác photometric so với bản đồ | Chạy các biến thể được định nghĩa trước, phân đoạn lại độc lập, báo cáo cả thất bại |
| Chưa có runtime theo từng bước | Chương trình hiện xuất chẩn đoán và vẽ hình | Chưa đánh giá được tốc độ vận hành | Đo thời gian xử lý query riêng, tách build-map, diagnostics và plotting |
| Outputs cá nhân chưa đi theo Git | `.gitignore` loại `results/` | Người nhận clone mới không tự có hình/số liệu đã chạy | Tái tạo bằng evaluator hoặc kèm thư mục kết quả khi bàn giao |

### 8.3. Các giới hạn cần trình bày đúng khi báo cáo

Các query hiện được cắt từ cùng ảnh tham chiếu nên chưa thể hiện đầy đủ thay đổi góc nhìn, ánh sáng theo thời gian, bóng đổ, mực nước, độ cao hoặc sai lệch ảnh bay thật. Việc phân đoạn lại query độc lập là điều kiện cần cho kiểm tra, nhưng chưa làm tập dữ liệu trở thành dữ liệu bay thực địa.

Mốc hiện tại cố định góc và biết GSD. Khả năng xoay/tìm tỉ lệ có sẵn và các test liên quan đạt, nhưng các số liệu bốn crop không lượng hóa độ chính xác góc/tỉ lệ của một nhiệm vụ bay tổng quát.

Top-5 hiện là danh sách các điểm theo một descriptor query đã chọn. Đây chưa phải năm giả thuyết vị trí được tổng hợp từ nhiều điểm query, cũng chưa có bước đồng thuận hình học nhiều cặp được bổ sung trong mốc này.

### 8.4. Các câu hỏi mô hình từ bản bàn giao còn liên quan

Tài liệu bàn giao đã nêu việc cần thống nhất vùng `C_k` là mảng tán liên thông hay từng tán được tách bằng watershed. Cấu hình Lab/watershed hiện tại phục vụ thử nghiệm; việc một vùng watershed tương ứng một cây thật chưa được xác nhận.

Các câu hỏi nghiên cứu khác như điều kiện điểm nằm ngoài hợp các vùng tán, cách xử lý hệ số ổn định `κ` khi đổi thứ tự bộ ba vùng và ký hiệu vùng tán/ô SABD cũng đã có trong tài liệu gốc. Em chưa sửa manuscript hoặc tuyên bố đã giải quyết các câu hỏi lý thuyết này trong đợt triển khai hiện tại.

Với dữ liệu bay thật, còn cần xác nhận GSD theo độ cao trên tán cây và quy ước góc ảnh so với yaw drone. Code đọc DJI/thông số drone đã có sẵn; chưa có bằng chứng hiệu chỉnh thực địa trong các kết quả cá nhân của báo cáo này.

## 9. Đối chiếu với kế hoạch 10 ngày

Kế hoạch gốc bắt đầu 02/10 và hướng tới 11/10. Do tận dụng các thuật toán có sẵn, một số phần của những ngày sau đã được tích hợp sớm. Trạng thái dưới đây đánh giá theo đầu ra và bằng chứng, không suy ra từ các checkbox chưa tick trong file kế hoạch.

| Ngày theo kế hoạch | Nội dung | Trạng thái theo bằng chứng | Phần còn thiếu/chưa đủ xác nhận |
|---|---|---|---|
| Ngày 1 — 02/10 | Hiểu pipeline, setup repository/môi trường, branch, I/O | Đã rà soát, dựng môi trường, chạy baseline, tạo branch và tài liệu setup | Chưa có `PIPELINE.md` riêng; bản đồ luồng/code nằm trong README, báo cáo và tài liệu bàn giao; chưa chốt log chạy lại toàn bộ numerical examples trên Windows |
| Ngày 2 — 03/10 | Reference và bộ tạo synthetic query/GT | Bộ crop RGB, sidecar, CLI/test hoàn thành; đã dùng nhiều vị trí và crop không vuông; có footprint GT | Phần tạo crop/GT đã hoàn thành; đánh giá rộng 10–20 crop được theo dõi ở Ngày 8 |
| Ngày 3 — 04/10 | Canopy/river và phân đoạn query độc lập | Đã chạy Lab/Otsu + watershed độc lập, xuất mask/hình/thống kê | Chưa có IoU; chất lượng tách vùng trong rừng khép tán còn cần phân tích |
| Ngày 4 — 05/10 | Dựng candidate hình học | Tái sử dụng CGAL và interface; có 216 candidate reference, hình vị trí và thống kê | Cần điều tra trường hợp query không có candidate; chưa xuất file độc lập theo tất cả tên gợi ý trong kế hoạch |
| Ngày 5 — 06/10 | Database SABD 64 chiều | Đã dùng R=6 m, 4×16, L1; database reference được lưu | Chưa có hình minh họa riêng các vòng/cung; database hiện lưu `W_hat`, chưa lưu toàn bộ descriptor thô `W` |
| Ngày 6 — 07/10 | Query candidate và descriptor độc lập | Đã thực hiện trong mốc tích hợp, giữ top 10 query candidate | Chưa có file `query_features.npz` lưu toàn bộ đặc trưng query cho bộ đánh giá rộng |
| Ngày 7 — 08/10 | Matching và Top-5 | Hoàn thành mốc fixed-heading, best-pair và danh sách candidate Top-5; có test | Chưa đo Top-1/Top-3/Top-5 retrieval correctness với tolerance được chốt |
| Ngày 8 — 09/10 | Tâm query, GT, sai số, visualization | Đã chạy xuyên suốt trên 4 crop; có JSON và hình | Chưa có bảng tổng hợp 10–20 crop và các metric của tập đó |
| Ngày 9 — 10/10 | Độ bền trước nhiễu/biến đổi ảnh | Chưa hoàn thành bộ thực nghiệm mới cho mốc cá nhân | Độ sáng, tương phản, mờ, nhiễu Gaussian, JPEG và các chỉ số so sánh còn cần đo |
| Ngày 10 — 11/10 | Đóng gói demo, tài liệu, bàn giao | Có README, setup note, chương trình tái hiện và báo cáo mốc | Chưa hoàn tất báo cáo cuối, gói artifacts và nghiệm thu phạm vi |

Các tên đầu ra như `reference_features.npz`, CSV hay `PIPELINE.md` trong kế hoạch có thể được thích nghi theo cấu trúc repository hiện có. Đã có các đầu ra tương đương quan trọng như `map/entries.npz`, `map.json`, GeoJSON, `result.json`, `summary.json` và PNG. Tuy nhiên, những nội dung dữ liệu thật sự chưa được lưu/đo vẫn cần ghi rõ để tránh xem tương đương về tên file là hoàn thành mọi yêu cầu.

Không quy đổi tiến độ này thành một phần trăm hoàn thành vì các hạng mục còn lại, nhất là chất lượng phân đoạn và đánh giá định lượng, có độ khó/thời gian chưa được ước lượng đủ. Mốc tích hợp đầu tiên đã đạt; mốc đánh giá và bàn giao cuối còn mở.

## 10. Sản phẩm đã có và khả năng tái hiện

### 10.1. Source, test và tài liệu đã bổ sung/cập nhật

| File | Nội dung công việc |
|---|---|
| [python/gvd_uav/image_io.py](../../python/gvd_uav/image_io.py) | Thêm `generate_query()` |
| [examples/generate_query.py](../../examples/generate_query.py) | CLI tạo crop RGB/GT |
| [python/gvd_uav/pose.py](../../python/gvd_uav/pose.py) | Fixed heading, kiểu dữ liệu candidate, selected query và Top-5; tách nhánh search hiện có |
| [python/gvd_uav/reference_map.py](../../python/gvd_uav/reference_map.py) | Tham số drone và kết quả định vị mang các trường mới |
| [python/gvd_uav/cli.py](../../python/gvd_uav/cli.py) | Cờ `--fixed-heading-zero` |
| [examples/evaluate_fixed_heading.py](../../examples/evaluate_fixed_heading.py) | Chạy thử, đánh giá GT, diagnostics và visualization |
| [tests/test_query_generation.py](../../tests/test_query_generation.py) | Kiểm thử crop/metadata/bảo vệ file/CLI |
| [tests/test_fixed_heading.py](../../tests/test_fixed_heading.py) | Kiểm thử fixed heading, Top-5, tâm, GT và đầu ra |
| [tests/test_prototype.py](../../tests/test_prototype.py) | Mở rộng kiểm thử CLI cùng bộ prototype có sẵn |
| [docs/WINDOWS_SETUP_NGHIA.md](../WINDOWS_SETUP_NGHIA.md) | Setup cá nhân và lệnh build/chạy |
| [requirements.txt](../../requirements.txt) | Dependency trực tiếp cho môi trường đã xác nhận |
| [.gitignore](../../.gitignore) | Loại trừ môi trường/build/artifacts cá nhân |
| [README.md](../../README.md) | Thêm hướng dẫn mốc fixed-heading, đầu ra và tái hiện |
| [REPORT_2_OCTOBER.md](REPORT_2_OCTOBER.md) | Báo cáo môi trường và bộ crop |
| [REPORT_4_OCTOBER.md](REPORT_4_OCTOBER.md) | Báo cáo mốc định vị và bốn crop |
| [UAV_Feature4_10_Day_Plan.md](UAV_Feature4_10_Day_Plan.md) | Kế hoạch đã nhận, được đưa vào thư mục theo dõi |

### 10.2. Kết quả thực nghiệm đã lưu

Thư mục dùng làm nguồn số liệu chính là `results/fixed_heading_2026_10_04_verified/`:

```text
fixed_heading_2026_10_04_verified/
├── summary.json
├── map/
│   ├── map.json
│   ├── entries.npz
│   ├── canopy_regions.geojson
│   ├── canopy_voronoi_edges.geojson
│   └── river.geojson
├── reference/
│   ├── canopy_mask.png
│   ├── river_mask.png
│   ├── segmentation.png
│   └── diagnostics.json
├── queries/
│   └── các query PNG và sidecar JSON
└── non_square/, river_crop/, matching_failure/, no_candidates/
    ├── result.json
    ├── diagnostics.json
    ├── canopy_mask.png
    ├── river_mask.png
    ├── segmentation.png
    └── localization.png
```

`entries.npz` lưu tọa độ `x`, descriptor đã chuẩn hóa `W_hat`, loại `kind` và `ids`. `map.json` lưu cấu hình và metadata của bản đồ. `summary.json` chứa cấu hình, chẩn đoán reference và kết quả của cả bốn query.

Đường chạy query đã có cũng được kiểm tra và lưu trong `results/fixed_heading_single_2026_10_04/`. Thư mục `results/fixed_heading_2026_10_04/` còn tồn tại, nhưng các số liệu chốt trong báo cáo này lấy từ bản `..._verified`.

Các artifact này có trên máy làm việc và bị Git ignore. Khi gửi báo cáo hoặc bàn giao qua repository, cần kèm thư mục kết quả nếu người nhận muốn mở hình/JSON ngay; nếu chỉ có source, người nhận có thể tái tạo bằng lệnh dưới đây.

### 10.3. Lệnh tái hiện

Chạy từ thư mục `Feature_1_4_nonGPS_sampling_characteristics` sau khi môi trường được setup theo tài liệu cá nhân. Đường output phải chưa tồn tại để chương trình không ghi đè kết quả trước.

```powershell
# Chạy bộ bốn crop, dựng map và xuất đánh giá/hình ảnh
.\.venv312\Scripts\python.exe -B examples/evaluate_fixed_heading.py --out results/fixed_heading_report_reproduce

# Chạy toàn bộ test
.\.venv312\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
```

Đánh giá một query đã có:

```powershell
.\.venv312\Scripts\python.exe -B examples/evaluate_fixed_heading.py --query results/fixed_heading_2026_10_04_verified/queries/non_square.png --gt results/fixed_heading_2026_10_04_verified/queries/non_square.json --out results/fixed_heading_existing_query_report
```

Định vị qua CLI bằng đúng bản đồ Lab đã lưu, không đưa GT vào định vị:

```powershell
.\.venv312\Scripts\python.exe -B -m gvd_uav.cli localize --map results/fixed_heading_2026_10_04_verified/map --image results/fixed_heading_2026_10_04_verified/queries/non_square.png --gsd 0.10 --fixed-heading-zero --out results/fixed_heading_cli_report.json
```

Chương trình đánh giá có thể kết thúc bình thường sau khi ghi cả các trường hợp thất bại dự kiến. Cần đọc `success`, `message` và sai số của từng query trong JSON thay vì chỉ nhìn mã thoát của chương trình đánh giá. CLI định vị có quy ước riêng: mã 0 khi được chấp nhận, mã 2 khi không có candidate hoặc kết quả không được chấp nhận.

## 11. Kế hoạch tiếp theo và tiêu chí hoàn thành

### 11.1. Công việc ưu tiên ngay sau cuộc họp 07/10

1. Chốt phạm vi nghiệm thu: prototype crop tịnh tiến hay có yêu cầu thêm xoay/tỉ lệ/dữ liệu bay thật trong mốc 11/10.
2. Chốt tiêu chí định vị đúng và retrieval đúng, gồm ngưỡng sai số và cách xử lý ảnh không có ước lượng.
3. Phân tích hai trường hợp thất bại đang có, ưu tiên xác định mất candidate ở bước nào và điểm tương ứng có tồn tại hay không.
4. Lập danh sách 10–20 crop cố định, bao phủ rừng dày, giao diện tán–sông, vùng nhiều nước, vùng ít candidate và vị trí gần biên; ghi rõ tọa độ và lý do chọn.
5. Chạy đánh giá cùng một cấu hình, lưu toàn bộ kết quả trước khi thay đổi tham số.

### 11.2. Lịch đề xuất đến 11/10

Lịch dưới đây là kế hoạch tiếp tục được đề xuất tại thời điểm báo cáo, chưa phải công việc đã hoàn thành.

| Ngày | Công việc ưu tiên | Đầu ra/điều kiện để chuyển bước |
|---|---|---|
| 07/10 | Chốt tiêu chí, phân tích failure, thiết kế bộ 10–20 crop | Danh sách crop cố định; ghi nhận nguyên nhân đã xác định và giả thuyết còn cần kiểm tra |
| 08/10 | Chạy tập crop, đo localization/retrieval; bổ sung thống kê loại candidate nếu cần | Bảng từng query, tỉ lệ có ước lượng/được chấp nhận/đúng theo tolerance, Top-1/3/5 nếu định nghĩa đã chốt |
| 09/10 | Kiểm tra độ sáng, tương phản, mờ, nhiễu Gaussian và nén JPEG với mức biến đổi được ghi rõ | Bảng so baseline và từng biến thể; giữ cả các trường hợp thất bại |
| 10/10 | Tổng hợp số liệu, đo thời gian từng bước, chuẩn bị demo và gói artifacts | Demo chạy lại được; tài liệu/config và kết quả khớp nhau |
| 11/10 | Kiểm tra cuối và bàn giao theo phạm vi được thống nhất | Source, hướng dẫn, dữ liệu/kết quả, báo cáo cuối và danh sách hạn chế |

Nếu phải sửa đáng kể segmentation hoặc bổ sung dữ liệu bay thật, cần cập nhật lịch dựa trên kết quả chẩn đoán và dữ liệu nhận được. Mốc 11/10 là mục tiêu kế hoạch; hiện chưa có cơ sở xác nhận toàn bộ chất lượng cần nghiệm thu đã đạt.

### 11.3. Metric cần đưa vào báo cáo cuối

| Nhóm | Metric/định nghĩa cần chốt |
|---|---|
| Khả năng xử lý | Tổng query; số có/không có candidate; số có ước lượng; số bị từ chối vì mơ hồ/ngoài map |
| Định vị | Sai số từng query theo pixel; mét theo GSD; median/P90 với tập và mẫu số được ghi rõ |
| Chấp nhận và đúng | Phân biệt `success=true` của bộ khớp với đúng theo GT; ghi cả trường hợp chấp nhận sai và từ chối kết quả |
| Retrieval | Top-1, Top-3, Top-5 theo ngưỡng/cách xác định candidate hoặc vùng đúng đã thống nhất |
| Segmentation/candidate | Số vùng, số điểm từng loại, số bị lọc, ứng viên đúng có được giữ lại hay không |
| Độ bền | Kết quả theo từng mức độ sáng/tương phản/mờ/nhiễu Gaussian/nén JPEG, cùng quy trình phân đoạn độc lập |
| Runtime | Build reference riêng; query segmentation/candidate/descriptor/matching riêng; tách thời gian vẽ hình |

Khi thống kê, query không có ước lượng phải được giữ trong mẫu số của chỉ số khả năng xử lý và tỉ lệ thành công. Sai số `null` không được thay bằng 0. Các thống kê chỉ trên query có ước lượng hoặc chỉ trên query được chấp nhận cần ghi rõ tập được dùng.

### 11.4. Tiêu chí đề xuất cho mốc prototype đầu tiên

- Có thể chạy lại từ ảnh tham chiếu và danh sách query mà không đưa GT vào bộ định vị.
- Cấu hình, GSD giả định/thực đo và quy ước tọa độ được ghi rõ.
- Trả được selected query, best reference, Top-5, tâm dự đoán, khoảng cách và trạng thái cho các trường hợp đủ candidate.
- Xử lý rõ database rỗng, query không có candidate và match mơ hồ.
- Có bảng đánh giá toàn bộ tập crop đã chốt, kể cả failure, với tiêu chí đúng được định nghĩa trước.
- Có ảnh minh họa thành công và thất bại, số liệu retrieval nếu nằm trong phạm vi nghiệm thu.
- Bộ test liên quan và toàn bộ test hiện có đạt sau các thay đổi tiếp theo.
- Có hướng dẫn setup/chạy và gói kết quả để người nhận kiểm tra độc lập.

## 12. Nội dung cần thống nhất với người phụ trách

| Nội dung | Đề xuất cho cuộc họp | Lý do |
|---|---|---|
| Phạm vi mốc 11/10 | Ưu tiên nghiệm thu prototype crop với góc 0°, biết GSD, đánh giá đầy đủ; ghi xoay/tỉ lệ/bay thật theo phạm vi riêng nếu cần | Đây là mốc có luồng đã kiểm chứng và có thể mở rộng đánh giá ngay |
| Cách hiểu vùng `C_k` | Thống nhất dùng mảng tán liên thông hay watershed crowns cho baseline nghiệm thu | Ảnh hưởng trực tiếp số vùng, Voronoi và cách diễn giải mô hình |
| Tolerance định vị | Chốt ngưỡng pixel trên ảnh hiện tại; chỉ diễn giải mét theo GSD giả định cho đến khi có scale thật | Tránh gán chất lượng thực địa cho ảnh chưa georeference |
| Tiêu chí Top-K đúng | Chốt theo điểm tương ứng hoặc theo vùng/tâm dự đoán, kèm ngưỡng không gian | Descriptor rank tự nó chưa xác định retrieval đúng |
| Bộ dữ liệu | Xác định ảnh bổ sung, orthomosaic, GSD và GPS/RTK nếu có mục tiêu bay thật | Cần dữ liệu độc lập để đánh giá khả năng áp dụng |
| Vận hành | Chốt có yêu cầu tốc độ/query hoặc phần cứng đích ở mốc này không | Chưa có benchmark runtime phù hợp để cam kết hiệu năng |

Các câu hỏi chỉnh lý lý thuyết/manuscript từ tài liệu bàn giao nên được trao đổi với anh Dũng/thầy An khi cần; việc triển khai hiện tại chưa thay thế quyết định chuyên môn về mô hình.

## 13. Đoạn trình bày ngắn cho cuộc họp

Từ khi nhận và clone repository ngày 30/09, em đã rà soát pipeline Feature 4 và dựng được môi trường Windows để chạy package cùng extension CGAL. Em xác nhận 57 test nền tảng trước khi mở rộng, ghi lại cách setup và xử lý lỗi build, sau đó bổ sung bộ tạo query RGB có ground truth riêng với 22 trường hợp test.

Ở mốc tiếp theo, em hoàn thành chế độ định vị góc cố định 0°, đầu ra điểm query được chọn và Top-5 điểm tham chiếu, đồng thời tích hợp đánh giá sai số và hình ảnh chẩn đoán. Em dùng lại các thuật toán segmentation, CGAL, SABD và ước lượng tâm được bàn giao, tập trung mở rộng luồng thử nghiệm và cách kiểm chứng. Toàn bộ code đã được hợp nhất vào nhánh chính; lần chạy lại hiện tại có 93 test đạt, không có test thất bại.

Trên bốn crop đã kiểm tra, hai trường hợp được chấp nhận với sai số 0 px và 1 px. Một trường hợp có ứng viên nhưng khớp mơ hồ, sai số khoảng 327,56 px; một trường hợp không có ứng viên nên không thể ước lượng. Em đã giữ lại các kết quả thất bại và thống kê từng bước để phân tích tiếp. Ngưỡng Otsu và cấu trúc vùng khác nhau giữa crop và reference là quan sát cần điều tra thêm, chưa được kết luận là nguyên nhân đầy đủ của failure.

Công việc ưu tiên tiếp theo là chốt tiêu chí đúng, phân tích failure và đánh giá 10–20 crop, sau đó kiểm tra độ bền trước thay đổi độ sáng/tương phản/mờ/nhiễu Gaussian/nén JPEG và hoàn thiện bàn giao. Các số liệu hiện tại dùng ảnh crop từ cùng bản đồ, góc 0° và GSD giả định 0,10 m/px; em chưa dùng chúng để cam kết độ chính xác trên ảnh bay thật. Mốc 11/10 tiếp tục là mục tiêu theo kế hoạch và cần thống nhất phạm vi nghiệm thu trong cuộc họp.

## 14. Phụ lục bằng chứng và thuật ngữ

### 14.1. Nguồn số liệu và tài liệu đối chiếu

| Nguồn | Nội dung được dùng |
|---|---|
| Git log/reflog tại repository cục bộ | Ngày clone, tác giả/commit, ngày merge và cập nhật remote |
| [REPORT_2_OCTOBER.md](REPORT_2_OCTOBER.md) | Môi trường, crop, baseline và kết quả 79 test |
| [REPORT_4_OCTOBER.md](REPORT_4_OCTOBER.md) | Mốc fixed-heading, bốn crop, 93 test và hạn chế |
| [WINDOWS_SETUP_NGHIA.md](../WINDOWS_SETUP_NGHIA.md) | Cấu hình Windows, Python/CGAL, lỗi build và lệnh |
| [UAV_Feature4_10_Day_Plan.md](UAV_Feature4_10_Day_Plan.md) | Mục tiêu, đầu ra, lịch 10 ngày và định nghĩa hoàn thành |
| BAN_GIAO_PROTOTYPE.md | Nền tảng đã có và câu hỏi mô hình từ người bàn giao |
| [summary.json — bản verified](../../results/fixed_heading_2026_10_04_verified/summary.json) | Cấu hình, số vùng/candidate, tâm, sai số, ratio và Top-5 |
| [reference/segmentation.png](../../results/fixed_heading_2026_10_04_verified/reference/segmentation.png) | Quan sát canopy, watershed, river và candidate |
| Source và test được liệt kê ở mục 10 | API, quy tắc matching, GT/tọa độ và phạm vi kiểm thử |
| Lần chạy test bổ sung ngày 06/10 | `93 passed, 8 warnings in 21.14s` |

Báo cáo không sử dụng số liệu mới từ Internet. Các mô tả mô hình và kết quả được giới hạn ở tài liệu, mã nguồn và artifact của project đã đối chiếu. Các hình/JSON được liên kết tương đối từ file báo cáo để có thể mở trong workspace; khi gửi file riêng ra ngoài, cần gửi kèm các đường dẫn artifact liên quan hoặc tái tạo chúng.

### 14.2. Thuật ngữ

| Thuật ngữ | Giải thích trong báo cáo |
|---|---|
| GNSS/GPS-denied | Bối cảnh cần định vị mà không dựa vào tín hiệu định vị vệ tinh |
| Reference map | Ảnh/bản đồ lớn dùng làm cơ sở so khớp |
| Query | Ảnh cần xác định vị trí; hiện là crop RGB từ reference |
| Ground truth/GT | Vị trí đúng đã biết của crop, chỉ dùng để đánh giá |
| Canopy | Vùng tán cây trong ảnh |
| Watershed crowns | Các vùng tán được tách bằng watershed; chưa mặc nhiên là từng cây đúng |
| Generalized Voronoi | Cấu trúc hình học Voronoi của các vùng tán, thay vì chỉ các điểm |
| Candidate/`x*` | Điểm ứng viên dùng để tính descriptor và khớp |
| Interface/`canopy_river` | Điểm tạo từ giao diện giữa tán cây và sông |
| SABD | Descriptor trong Feature 4, tích lũy trường ảnh/tán trên các ô vòng–góc quanh điểm ứng viên |
| L1 normalization | Chuẩn hóa vector theo tổng trị tuyệt đối |
| L2 distance | Khoảng cách Euclid giữa hai descriptor đã chuẩn hóa |
| GSD | Kích thước mặt đất tương ứng một pixel; hiện dùng giả định 0,10 m/px |
| Fixed heading | Chế độ giữ góc đúng bằng 0° trong mốc này |
| Footprint | Khung/vùng ảnh query được đặt trên reference |
| Ratio | Tỉ số độ gần descriptor tốt nhất so với điểm tham chiếu phân biệt đủ xa |
| Top-K retrieval | Danh sách K ứng viên đứng đầu; cần thêm tiêu chí GT để kết luận có chứa ứng viên đúng |
| Regression | Hành vi trước đây bị hỏng sau khi thay đổi code |

### 14.3. Các khẳng định đã có bằng chứng và các khẳng định cần tránh

| Có thể báo cáo từ bằng chứng hiện tại | Nội dung chưa có đủ bằng chứng để khẳng định |
|---|---|
| Môi trường Windows và extension hoạt động; 93 test hiện tại đạt | Hệ thống sẵn sàng vận hành bay thực tế |
| Đã có bộ crop RGB/GT và luồng định vị góc 0° xuyên suốt | Đã hoàn tất toàn bộ kế hoạch 10 ngày |
| Đã có selected query, candidate Top-5 và ước lượng tâm | Đã đo đầy đủ Top-1/Top-3/Top-5 accuracy |
| Hai crop cụ thể có sai số tâm 0 px và 1 px | Độ chính xác tổng quát bằng 0–1 px hoặc 100% |
| Có failure mơ hồ và failure không có candidate được ghi lại | Đã xác định đầy đủ nguyên nhân gốc của tất cả failure |
| GSD giả định cho phép quy đổi sai số pixel sang mét trong thử nghiệm | Các sai số mét đã được xác nhận bằng GPS/RTK ngoài thực địa |
| Code mới được hợp nhất và có lệnh tái hiện | Bộ ảnh/hình cá nhân tự động có sẵn khi người khác clone Git |

