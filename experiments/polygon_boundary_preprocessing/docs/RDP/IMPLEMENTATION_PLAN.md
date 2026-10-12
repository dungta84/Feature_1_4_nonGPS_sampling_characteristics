# Kế hoạch triển khai RDP

Ngày: 2026-10-09. Kế hoạch đã được người dùng chấp thuận; kết quả build/tests/thực nghiệm được ghi riêng.

## Mục tiêu

Dùng đúng C++ `cv::approxPolyDP(..., closed=true)` để giảm số đỉnh polygon trong khi giữ hình dạng gần đầu vào. Chạy các epsilon độc lập trên cùng bộ 106 vùng, 8.205 đỉnh; không nhận kết quả ConvexHull làm đầu vào. Giữ ID và dữ liệu nguồn; không gọi segmentation/Voronoi.

## Cấu trúc và giao diện

- Source, native extension, cấu hình và tests thuộc `code/RDP/`; distribution `uav-rdp-experiment`, module `uav_rdp_experiment`, extension `_rdp`.
- Build C++17/Release/pybind11, OpenCV `core`/`imgproc` bằng MSVC/Ninja; cache ngắn riêng `code/RDP/b/` cho Python 3.12 để tránh MAX_PATH trên Windows. Dùng vcpkg `x64-windows-static-md`, lưu phiên bản backend thực tế.
- API nhận tọa độ Nx2, ID, epsilon, mode và GSD; trả kết quả, epsilon thực tế theo mét, trạng thái, lý do lỗi và timing. Dùng classifier CGAL hiện có qua `gvd_uav`; không sửa engine.
- CLI `python -m uav_rdp_experiment.cli --config PATH --out PATH`, có epsilon lặp lại và mode `pixels|metres|perimeter_ratio`. Các tùy chọn khác ở [quy trình](EXPERIMENT_PROTOCOL.md).

## Các bước triển khai

1. Kiểm tra interpreter Python 3.12 và bộ compiler x64; cài/build OpenCV vcpkg, rồi build package riêng.
2. Validate đầu vào, chuẩn hóa CCW và điểm bắt đầu. Đổi epsilon sang mét bằng GSD hoặc chu vi polygon gốc.
3. Dịch tọa độ về hệ cục bộ trước khi chuyển float32. Từ chối va chạm giữa các đỉnh float32; gọi `approxPolyDP` với vòng kín, ánh xạ các đỉnh được chọn về double gốc.
4. Validate đầu ra; giữ dữ liệu suy biến dưới diagnostic. Phát hiện overlap/containment/contact cho từng epsilon và tạo biến thể có bảo vệ đến điểm cố định.
5. Chạy epsilon mặc định `0, 0.5, 1, 2, 3, 5` pixel. Lưu mọi metrics, ảnh từng vùng/từng epsilon, hash, cấu hình, phiên bản và log vào lượt chạy riêng.
6. Chạy tests và regression hiện có, đọc lại artifacts rồi viết báo cáo thực đo; so sánh với ConvexHull sau khi cả hai có kết quả.

## Kiểm thử và nghiệm thu

- Các epsilon mặc định, epsilon âm/NaN/Inf, mode sai, GSD sai, suy biến với epsilon lớn và epsilon 0 có đỉnh thẳng hàng.
- CW/CCW, dịch điểm đầu, độ lệch tọa độ lớn, va chạm float32; mọi đỉnh giữ lại phải thuộc đúng đầu vào double.
- Các đầu vào không hợp lệ và không hỗ trợ có diagnostic, không tự sửa; test giao nhau/contact/containment và khôi phục nhiều lượt.
- CLI/config sai, chọn ID, xuất GeoJSON đúng vòng, không ghi đè, hình học tái lập và giữ ID; tests cả package lẫn regression Python 3.12.
- Mỗi vùng và mỗi epsilon có kết quả hoặc lỗi có lý do; CSV/JSON/GeoJSON khớp nhau và có lệnh tái lập. Không yêu cầu epsilon 0 giữ nguyên số đỉnh.

## Giới hạn

RDP không bảo đảm lồi, không bảo toàn topology của một họ polygon và có thể làm mất diện tích hoặc làm vùng giao nhau. Native timing chỉ tính `approxPolyDP`; chuyển float32, mapping, validation và toàn bộ tiền xử lý có timing riêng. Chưa có kết luận candidate/ổn định Voronoi ở lượt này.
