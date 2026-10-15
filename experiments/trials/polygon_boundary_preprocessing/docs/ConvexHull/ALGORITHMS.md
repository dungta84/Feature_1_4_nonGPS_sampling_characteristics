# ConvexHull: thuật toán và hợp đồng hình học

## Melkman và điều kiện sử dụng

Bao lồi là polygon lồi nhỏ nhất bao phủ polygon gốc. Vùng lõm bị lấp; số vùng và ID không đổi, số đỉnh thường giảm và diện tích có thể tăng. CGAL `ch_melkman()` nhận các điểm theo thứ tự một simple polyline và trả chuỗi điểm cực biên CCW. Điều kiện này phải được xác nhận trước khi gọi, không áp dụng hàm trực tiếp cho đám điểm tùy thứ tự hoặc contour tự giao. CGAL mô tả thuật toán Melkman tuyến tính. [Tài liệu CGAL](https://doc.cgal.org/latest/Convex_hull_2/group__PkgConvexHull2Functions.html).

Native backend dùng `CGAL::Exact_predicates_exact_constructions_kernel` (EPECK). Exact predicates áp dụng cho các số double đầu vào; chúng không làm dữ liệu ảnh hoặc GSD trở thành phép đo chính xác ngoài thực địa. Python sử dụng classifier CGAL hiện có để kiểm tra vòng trên bản sao. Không gọi thuật toán partition hoặc sửa pipeline Voronoi.

## Đầu vào và chuẩn hóa

- API nhận Nx2 tọa độ hữu hạn; một tọa độ đóng vòng trùng chính xác được bỏ trên bản sao. Các đỉnh lặp còn lại, ít hơn ba đỉnh phân biệt, tự giao/tự tiếp xúc hoặc diện tích bằng 0 bị từ chối.
- GeoJSON phải là FeatureCollection, mỗi feature là Polygon một ring đóng hợp lệ và `region_id` nguyên duy nhất. Holes/MultiPolygon có diagnostic riêng, không lấy exterior thay thế.
- Không sắp xếp toàn bộ điểm vì sẽ phá thứ tự contour. Sau khi kiểm tra, đường biên được đưa vào native backend theo thứ tự vòng của nó.
- Đầu ra được xác nhận simple, lồi, bao phủ vùng gốc và dùng các đỉnh đầu vào. Chuẩn hóa CCW; bắt đầu ở đỉnh nhỏ nhất theo thứ tự `(x,y)` để hình học xuất nhất quán. GeoJSON thêm lại tọa độ đầu ở cuối; số đỉnh/cạnh không đếm tọa độ đóng này.

## Quan hệ giữa các vùng

Kiểm tra bằng Shapely trên các polygon hợp lệ: phần giao có diện tích dương là overlap, kể cả containment; giao chỉ ở biên được ghi là contact. Một hull đúng cho từng vùng vẫn có thể giao với hull hoặc polygon gốc của vùng khác.

Giữ nguyên kết quả thô. Biến thể có bảo vệ kiểm tra họ polygon gốc hợp lệ trước: nếu chúng giao nhau, ghi `invalid_original_family` và không tạo guarded geometry. Với họ gốc rời nhau, khôi phục đầu ra lỗi về polygon gốc. Với mỗi cặp giao nhau sau biến đổi, khôi phục tất cả vùng đã biến đổi có liên quan. Kiểm tra lại cho đến khi rời nhau hoặc không khôi phục thêm được vùng nào; trường hợp sau ghi `unresolved_conflict`. Không sửa/xóa polygon nguồn. ID, nguyên nhân và số lượt khôi phục có trong artifact; các feature đầu vào không hợp lệ vẫn có diagnostic riêng.

## Metrics

Với diện tích gốc `A0`, diện tích mới `A1`: chênh lệch có dấu `A1 - A0`, thay đổi phần trăm `100*(A1-A0)/A0`. Diện tích thêm là `new \ original`; diện tích mất là `original \ new`; symmetric difference là tổng hai phần. IoU bằng diện tích intersection chia union. Đầu ra lỗi có diagnostic thay vì metrics hình dạng giả tạo.

Hausdorff biên xấp xỉ dùng `shapely.hausdorff_distance()` trên hai boundary: khoảng cách Hausdorff rời rạc GEOS với densification của mỗi đoạn biên. `hausdorff_densify=0.25` là mặc định; điểm được thêm theo từng đoạn, không phải lấy mẫu đều theo toàn bộ chu vi. Lưu tỷ lệ này trong config và summary; giá trị rời rạc không phải chứng minh Hausdorff liên tục chính xác. [Tài liệu Shapely](https://shapely.readthedocs.io/en/stable/reference/shapely.hausdorff_distance.html).

## Timing và giới hạn

Thời gian native đo riêng phần gọi Melkman; validation và thời gian tiền xử lý đầy đủ được ghi riêng. Không lấy độ phức tạp tuyến tính của Melkman để mô tả toàn bộ package: số thao tác và chi phí exact arithmetic, classifier, quan hệ giữa vùng, metric và rendering khác nhau. Lấp lõm có thể tăng quá nhiều diện tích hoặc giảm khoảng cách giữa vùng; vì vậy chỉ báo cáo suitability hình học, chưa kết luận ổn định Voronoi.
