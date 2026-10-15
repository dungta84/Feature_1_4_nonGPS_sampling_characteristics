# Kế hoạch triển khai ConvexHull

Ngày: 2026-10-09. Kế hoạch đã được người dùng chấp thuận; tiến độ build, tests và kết quả thực đo được ghi riêng, không suy ra từ tài liệu này.

## Mục tiêu

Thay từng polygon đơn bằng bao lồi bằng đúng `CGAL::ch_melkman()` và so sánh hình dạng với đầu vào. Chạy độc lập với RDP trên bộ 106 vùng, 8.205 đỉnh; giữ `region_id`, dữ liệu nguồn và commit mốc `ab0d932`. Không phân mảnh vùng, không chạy segmentation hoặc Voronoi.

## Cấu trúc và giao diện

- Mọi source, native extension, cấu hình và tests thuộc `code/ConvexHull/`; distribution `uav-convex-hull-experiment`, module `uav_convex_hull_experiment`, extension `_convex_hull`.
- Build C++17/Release, CGAL EPECK và pybind11 bằng MSVC/Ninja; cache ngắn riêng `code/ConvexHull/b/` cho Python 3.12 để tránh MAX_PATH trên Windows. Đọc classifier của `gvd_uav`; không sửa engine hiện tại.
- API nhận đường biên Nx2 cùng ID, trả tọa độ kết quả, trạng thái hợp lệ, lý do lỗi và timing. Đầu vào không bị sửa. Polygon không hợp lệ không được tự sửa hoặc thay bằng hull theo thuật toán khác.
- CLI `python -m uav_convex_hull_experiment.cli --config PATH --out PATH`; cấu hình dữ liệu, ảnh, GSD, ID, warmup và số mẫu. Chi tiết ở [quy trình](EXPERIMENT_PROTOCOL.md).

## Các bước triển khai

1. Kiểm tra `.venv312`, MSVC x64 và CGAL vcpkg hiện có; build package riêng.
2. Kiểm tra đầu vào, giữ thứ tự contour và chỉ gọi Melkman cho đường biên đơn. Kiểm tra đầu ra lồi, hợp lệ, bao phủ polygon gốc và các đỉnh thuộc đầu vào. Chuẩn hóa CCW và điểm bắt đầu cố định.
3. Đo số vùng/đỉnh/cạnh, diện tích, IoU, phần thêm/mất, sai lệch biên và timing. Phát hiện overlap có diện tích, containment và tiếp xúc.
4. Xuất kết quả thô và biến thể có bảo vệ; khôi phục vùng gốc trong các cặp xung đột đến điểm cố định, giữ lịch sử và xung đột đầu vào còn lại.
5. Sinh ảnh toàn cảnh, ảnh riêng từng vùng và hình chồng biên; lưu cấu hình, hash, môi trường, log và kết quả dưới lượt chạy mới.
6. Sau tests và đọc lại artifacts, viết `RESULTS.md`; đối chiếu hai nhánh ở `docs/COMPARISON.md`.

## Kiểm thử và nghiệm thu

- Polygon lõm/lồi, CW/CCW, điểm đầu dịch vòng, đỉnh thẳng hàng, vòng đóng; hull đối chiếu độc lập bằng Shapely.
- Tự giao, lặp đỉnh, thiếu đỉnh, NaN/Inf, diện tích bằng 0, holes/MultiPolygon phải có diagnostic.
- Giao nhau, tiếp xúc, containment và tình huống khôi phục gây xung đột mới; không khẳng định disjoint nếu đầu vào đã xung đột.
- CLI cấu hình sai, chọn ID, không ghi đè, giữ ID và GeoJSON đóng vòng. Chạy cùng cấu hình cho hình học/hash nhất quán, timing được phép khác.
- Chạy tests package cùng toàn bộ regression hiện có bằng Python 3.12. Hoàn thành khi mọi vùng có kết quả hoặc lỗi giải thích được, số liệu khớp artifact và lệnh chạy lại được ghi.

## Giới hạn

Melkman tuyến tính về phép toán hình học trên contour đơn; validation, exact arithmetic, kiểm tra quan hệ nhiều vùng, metrics và xuất hình được đo riêng. Lượt này chưa có kết luận về số candidate, độ ổn định Voronoi hoặc độ chính xác định vị.
