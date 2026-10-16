# ConvexHull

Trạng thái: đã chạy đủ 106 vùng; 63 tests ConvexHull và 306 tests regression hiện tại đã qua. Số liệu và hình thực đo ở [RESULTS.md](RESULTS.md); đối chiếu hai thuật toán ở [COMPARISON.md](../COMPARISON.md).

- [Code và tests](../../code/ConvexHull/)
- [Kết quả thực hành](../../results/ConvexHull/)
- [Chỉ mục thí nghiệm](../README.md)

## Thuật toán

Dùng CGAL `ch_melkman()` cho contour đáp ứng yêu cầu simple polyline. Kiểm tra đầu vào trước khi gọi; không tự sửa contour không hợp lệ. Giữ `region_id` khi xuất bao lồi. Xem [tài liệu CGAL](https://doc.cgal.org/latest/Convex_hull_2/group__PkgConvexHull2Functions.html).

## Thực hành dự kiến

So sánh polygon gốc và hull của từng vùng: hình đặt cạnh nhau, đường biên chồng lên nhau và phần diện tích được bổ sung. Ghi số đỉnh/cạnh, diện tích, IoU, sai lệch biên, thời gian, tính hợp lệ và cặp vùng chồng lấn/tiếp xúc.

Convex hull có thể mở rộng vùng vào các vùng lân cận. Giữ kết quả thô để đánh giá và báo cáo riêng biến thể có bảo vệ khôi phục vùng gốc bị ảnh hưởng. Lượt này không gọi engine Voronoi; chỉ kiểm tra điều kiện hình học để chuẩn bị đánh giá sau.

## Tài liệu

- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md): phạm vi, cấu trúc và tiêu chí nghiệm thu.
- [ALGORITHMS.md](ALGORITHMS.md): tiền điều kiện, cách xử lý và giới hạn.
- [EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md): dữ liệu, cấu hình, lệnh build/chạy và tiêu chí kiểm tra.
- [RESULTS.md](RESULTS.md): số liệu thực đo, hình minh họa và kiểm tra artifact.
