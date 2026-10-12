# Thí nghiệm tiền xử lý biên polygon

Cấu trúc được tạo ngày 2026-10-09, sau commit mốc `ab0d932`.
Hai native package đã build thành công; ConvexHull và RDP đã chạy độc lập trên toàn bộ 106 vùng. Hai package có 136 tests thí nghiệm đã qua; regression hiện tại có 306 tests passed. Kết quả hình dạng và đối chiếu đã được xuất; candidate và độ ổn định Voronoi chưa thuộc lượt này.

| Thuật toán | Code và tests | Kết quả thực hành | Ghi chú |
|---|---|---|---|
| Convex Hull | [code/ConvexHull](../code/ConvexHull/) | [results/ConvexHull](../results/ConvexHull/) | [docs/ConvexHull](ConvexHull/README.md) |
| RDP | [code/RDP](../code/RDP/) | [results/RDP](../results/RDP/) | [docs/RDP](RDP/README.md) |

## Quy ước tổ chức

- Giữ đúng tên thư mục `ConvexHull` và `RDP` ở cả ba nhóm.
- Mã nguồn native/Python, cấu hình, fixtures và test scripts nằm trong nhánh `code` tương ứng.
- Mỗi lượt thực hành tạo `results/<thuật toán>/<run_id>/`, gồm `figures/`, `geometry/`, `metrics/`, `logs/`; không ghi đè lượt cũ.
- Các hướng dẫn thuật toán, cấu hình, quy trình và báo cáo Markdown nằm trong nhánh `docs` tương ứng.
- File `.gitkeep` chỉ giữ các thư mục chưa có nội dung trong Git.
- Khi cần báo cáo đối chiếu hai thuật toán, dùng `docs/COMPARISON.md`; các bảng/hình đối chiếu dùng `results/Comparison/<run_id>/`. Bảng và hình đối chiếu được lưu trong [run_2026_10_09_02](../results/Comparison/run_2026_10_09_02/); tóm tắt phương pháp và kết quả ở [COMPARISON.md](COMPARISON.md).

## Phạm vi thực hiện

Hai phương pháp nhận cùng polygon gốc và chạy độc lập. Lượt này so sánh hình dạng, số đỉnh/cạnh, diện tích, tính hợp lệ, giao nhau và thời gian. Convex Hull tạo bao lồi; RDP đơn giản hóa đường biên và không bảo đảm tính lồi. Đánh giá candidate và độ ổn định Voronoi thuộc lượt tiếp theo; không gọi engine Voronoi hoặc chạy lại segmentation trong thí nghiệm hiện tại.

Dữ liệu mặc định là `examples/output_steps/C_k_crowns.geojson` (106 vùng, 8.205 đỉnh không kể tọa độ đóng vòng) và ảnh `examples/rung-ngap-man-can-gio-viviu-14.jpg`. Tọa độ polygon thuộc hệ phẳng cục bộ, đơn vị mét; GSD 0,10 m/pixel là giả định của dữ liệu hiện tại, không phải phép đo địa lý độc lập.

Đọc dữ liệu nguồn, giữ `region_id` và không sửa pipeline hiện tại. Lưu cấu hình thực tế, hash dữ liệu/artifact, phiên bản thư viện, đơn vị và lỗi để tái lập. Chỉ hỗ trợ Polygon một đường biên ngoài; holes và MultiPolygon được ghi là chưa hỗ trợ, không thay bằng exterior một cách im lặng.

## Package và điểm vào

| Nhánh | Distribution | Module CLI | Native extension |
|---|---|---|---|
| ConvexHull | `uav-convex-hull-experiment` | `python -m uav_convex_hull_experiment.cli` | `_convex_hull` |
| RDP | `uav-rdp-experiment` | `python -m uav_rdp_experiment.cli` | `_rdp` |

Hai distribution được cài vào `.venv312`, dùng C++17/Release/pybind11, MSVC với generator Ninja và cache ngắn `code/<thuật toán>/b/` riêng cho từng package. Cấu hình ngắn tránh giới hạn độ dài đường dẫn Windows; cache chỉ dành cho interpreter Python 3.12 đã kiểm chứng. Package hiện có `gvd_uav` chỉ cung cấp classifier CGAL để kiểm tra chính xác; không thay đổi source hoặc cấu hình build của nó. Xem hướng dẫn build và lệnh chạy trong [ConvexHull](ConvexHull/EXPERIMENT_PROTOCOL.md) và [RDP](RDP/EXPERIMENT_PROTOCOL.md).

Backend đã build: CGAL `6.2.1-I-900`, OpenCV `4.12.0`, MSVC `19.51.36260.0`. Phiên bản thực tế cùng runtime/GEOS và các thư viện Python được ghi lại trong manifest của mỗi lượt chạy, thay vì chỉ dựa vào các giá trị này.

## Kết quả thô và biến thể có bảo vệ

Kết quả thô dùng để đánh giá đúng tác động thuật toán. Biến thể có bảo vệ khôi phục polygon gốc cho vùng có đầu ra lỗi hoặc liên quan đến cặp giao nhau, rồi kiểm tra lại đến khi không còn vùng đã biến đổi gây xung đột. Khôi phục có thể làm xuất hiện xung đột mới với vùng khác nên không dừng sau một lượt. Ghi rõ ID, lý do và số lượt khôi phục. Nếu chính họ polygon gốc đã giao nhau, ghi `invalid_original_family` và không tạo guarded geometry; không khẳng định đã tạo được họ polygon rời nhau.

Không xem các polygon đã khôi phục là đầu ra thuần ConvexHull/RDP. Điều kiện hình học phù hợp hơn cho Voronoi là một kết quả kiểm tra đầu vào; chưa chứng minh candidate ổn định hoặc định vị chính xác hơn.
