# RDP

Trạng thái: đã chạy đủ 106 vùng với 6 epsilon; 73 tests RDP và 306 tests regression hiện tại đã qua. Số liệu và hình thực đo ở [RESULTS.md](RESULTS.md); đối chiếu hai thuật toán ở [COMPARISON.md](../COMPARISON.md).

- [Code và tests](../../code/RDP/)
- [Kết quả thực hành](../../results/RDP/)
- [Chỉ mục thí nghiệm](../README.md)

## Thuật toán

Dùng OpenCV `cv::approxPolyDP()` với `closed=true` để giảm số đỉnh của đường biên. Epsilon có thể cấu hình; ghi rõ đơn vị và giá trị thực tế cho từng vùng. RDP không bảo đảm đầu ra lồi hoặc bảo toàn topology. Xem [tài liệu OpenCV](https://docs.opencv.org/4.13.0/d3/dc0/group__imgproc__shape.html).

## Thực hành dự kiến

So sánh từng polygon gốc với kết quả ở các epsilon: hình đặt cạnh nhau, đường biên chồng lên nhau và phần diện tích tăng/giảm. Ghi số đỉnh/cạnh, diện tích, IoU, sai lệch biên, thời gian, tính hợp lệ và cặp vùng chồng lấn/tiếp xúc.

Kiểm tra polygon suy biến, tự giao và thay đổi quan hệ giữa các vùng sau đơn giản hóa. Giữ kết quả thô để đánh giá; biến thể có bảo vệ khôi phục vùng gốc bị ảnh hưởng được báo cáo riêng. Lượt này không so sánh candidate Voronoi.

## Tài liệu

- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md): phạm vi, cấu trúc và tiêu chí nghiệm thu.
- [ALGORITHMS.md](ALGORITHMS.md): epsilon, cách xử lý và giới hạn.
- [EXPERIMENT_PROTOCOL.md](EXPERIMENT_PROTOCOL.md): dữ liệu, cấu hình, lệnh build/chạy và tiêu chí kiểm tra.
- [RESULTS.md](RESULTS.md): số liệu thực đo, hình minh họa và kiểm tra artifact.
