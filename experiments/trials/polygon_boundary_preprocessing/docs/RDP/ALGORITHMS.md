# RDP: epsilon, độ chính xác và kiểm tra hình học

## Thuật toán

OpenCV `cv::approxPolyDP()` thực hiện xấp xỉ đường cong theo Douglas–Peucker với tham số epsilon. `closed=true` xử lý contour như đường biên kín. Nó giữ một tập đỉnh của đầu vào, thay các đoạn biên chi tiết bằng dây nối dài hơn. Polygon có thể vẫn lõm; tính lồi và topology giữa nhiều vùng không được bảo đảm. [Tài liệu OpenCV](https://docs.opencv.org/4.13.0/d3/dc0/group__imgproc__shape.html).

Trong native backend thí nghiệm, contour được truyền bằng float32; OpenCV chấp nhận điểm int32 hoặc float32. Bước làm sạch cuối của implementation có thể loại điểm gần thẳng hàng ngay cả khi epsilon bằng 0. Vì vậy epsilon 0 là một phép chạy thuật toán, không được ghi như bản sao nguyên trạng. [Mã nguồn chính thức OpenCV 4.12.0](https://raw.githubusercontent.com/opencv/opencv/4.12.0/modules/imgproc/src/approx.cpp). Phiên bản được build thực tế được lưu trong manifest; không suy ra từ phiên bản của liên kết tài liệu.

## Epsilon và đơn vị

Tọa độ GeoJSON mặc định là mét trong hệ phẳng cục bộ. Cấu hình hỗ trợ:

| Mode | Epsilon đưa vào native backend |
|---|---|
| `pixels` | `epsilon * gsd_m_per_pixel` |
| `metres` | `epsilon` |
| `perimeter_ratio` | `epsilon * perimeter_original_m` |

Mode tỷ lệ dùng số thập phân: `0.01` nghĩa là 1% chu vi. Epsilon phải hữu hạn và không âm; GSD phải hữu hạn, dương. Chu vi tính trên polygon gốc, không trên đầu ra của lần chạy trước. Ghi cả epsilon cấu hình, mode và epsilon thực tế của từng vùng. Mặc định `0, 0.5, 1, 2, 3, 5` pixel với GSD 0,10 m/pixel, tương ứng `0, 0.05, 0.10, 0.20, 0.30, 0.50` mét.

## Tránh mất tọa độ double đầu vào

1. Validate contour: hữu hạn, một tọa độ đóng vòng trùng chính xác được bỏ, không còn đỉnh lặp, có ít nhất ba đỉnh phân biệt, simple và diện tích dương. GeoJSON chỉ hỗ trợ Polygon một ring đóng; holes/MultiPolygon không bị thay bằng exterior.
2. Chuẩn hóa bản sao thành CCW và bắt đầu ở đỉnh nhỏ nhất `(x,y)`. Điều này giảm phụ thuộc chiều và điểm đầu khi chạy lại.
3. Dịch tọa độ về gốc cục bộ trước khi chuyển float32. Kiểm tra mọi đỉnh khác nhau trong double vẫn phân biệt trong float32; nếu có va chạm, báo lỗi thay vì gán nhầm đỉnh.
4. Gọi native `cv::approxPolyDP` với `closed=true`. Ánh xạ mỗi điểm float32 được chọn về đỉnh double gốc tương ứng; không trả tọa độ bằng cách cộng lại gốc vào float32.
5. Validate và chuẩn hóa đầu ra, ghi diagnostic nếu ít hơn ba đỉnh, diện tích 0 hoặc không simple. Epsilon lớn có thể tạo điểm/đoạn; dữ liệu này không được xuất như Polygon hợp lệ.

Mapping bảo toàn tọa độ double của đỉnh được chọn; việc chọn đỉnh vẫn chịu ảnh hưởng độ chính xác float32. Epsilon không thay thế kiểm tra sai lệch biên độc lập, đặc biệt với contour kín, epsilon 0 và bước làm sạch cuối.

## Overlap và biến thể có bảo vệ

Shapely phân biệt overlap có diện tích dương (bao gồm containment) với contact chỉ ở biên. Mỗi epsilon có tập kết quả riêng. Giữ raw output để thấy ảnh hưởng RDP; không tự giảm epsilon cho vùng khó.

Guarded output kiểm tra họ polygon gốc hợp lệ trước; nếu giao nhau, ghi `invalid_original_family` và không tạo guarded geometry. Với đầu vào rời nhau, khôi phục vùng gốc cho đầu ra lỗi và tất cả vùng đã biến đổi liên quan đến cặp giao nhau. Kiểm tra lại nhiều lượt đến điểm cố định vì khôi phục một vùng có thể tạo giao mới. Ghi ID, lý do và số lượt khôi phục. Ghi `unresolved_conflict` nếu không còn vùng có thể khôi phục mà vẫn giao nhau; không sửa/xóa vùng nguồn. Feature đầu vào không hợp lệ có diagnostic riêng.

## Đánh giá và giới hạn

Báo cáo số đỉnh/cạnh không gồm tọa độ đóng vòng; chênh lệch diện tích có dấu, phần trăm, phần thêm/mất, symmetric difference và IoU so với gốc. Hausdorff biên xấp xỉ dùng `shapely.hausdorff_distance()` trên hai boundary, tức Hausdorff rời rạc GEOS với tỷ lệ densification từng đoạn mặc định 0,25. Không gọi đây là lấy mẫu đều theo chu vi hoặc khoảng cách liên tục chính xác; lưu tỷ lệ trong config/summary. [Tài liệu Shapely](https://shapely.readthedocs.io/en/stable/reference/shapely.hausdorff_distance.html).

Timing native chỉ đo `approxPolyDP`; chuyển hệ tọa độ/float32, mapping, validation, metrics và xuất ảnh được phân biệt với timing này. Số đỉnh thấp hơn có thể thuận lợi cho engine, nhưng sự đơn giản hóa cũng có thể làm mất chi tiết hoặc đổi quan hệ vùng. Chưa đánh giá candidate hoặc độ ổn định Voronoi.
