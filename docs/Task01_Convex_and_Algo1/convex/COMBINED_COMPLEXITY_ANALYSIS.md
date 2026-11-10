# Độ phức tạp tổng của check_convex và partition

Nghiên cứu ngày 2026-10-09, dựa trên mã đang dùng, header CGAL cài đặt,
tài liệu CGAL 6.2.1 và mã GEOS 3.13.1. Không sửa thuật toán hoặc dữ liệu nguồn.

## Kết luận

Có thể chứng minh **kiểm tra hợp lệ + kiểm tra lồi + tạo partition bằng Greene**
là **O(n log n) phép toán hình học**, cho đa giác đơn, không lỗ, có n đỉnh.

**Chưa thể khẳng định toàn bộ hàm Python/CLI hiện tại là O(n log n).**
Hàm Python luôn gọi GEOS Hausdorff để kiểm tra đường biên; mã của phiên bản
đang dùng có bước duyệt đỉnh × cạnh bậc hai. Ngoài ra, cần kiểm tra cách
triển khai bộ xác nhận partition CGAL, không chỉ dẫn lại cận trong tài liệu.

Nếu muốn cả tính toán lẫn kiểm tra đầu ra có cận O(n log n), hướng phù hợp
là Greene kết hợp một chứng nhận partition theo các cạnh có hướng, có cận
được phân tích rõ. Đây là đề xuất; chưa thay thế các kiểm tra đang dùng.

## 1. Định nghĩa đầu vào và phạm vi cận

- n là **số đỉnh của một đa giác**, bỏ điểm đóng vòng lặp lại.
- Với r vùng, đặt n_i là số đỉnh vùng i và N = sum(n_i).
- 106 vùng rừng đang dùng có **N = 8.205**, không phải n = 106.
- Đầu vào là các tọa độ biên đã có thứ tự, không phải ảnh raster.
- Đa giác đơn, không lỗ; các mảnh phân hoạch không có đỉnh Steiner mới.
- Mỗi phép so sánh, orientation và phép toán tọa độ được tính là O(1).
  Đây là cận theo phép toán hình học; chi phí bit của số học chính xác
  EPECK không được mặc nhiên xem là hằng số trong phân tích bit.

Nếu tính thêm đọc file B byte, ảnh I pixel, benchmark lặp và xuất báo cáo,
phải đưa các tham số này vào. Không gắn một cận chỉ theo n cho mọi công việc.

## 2. Chứng minh cho hai thuật toán chính

| Bước | Cận | Bằng chứng |
|---|---|---|
| Sao chép tọa độ, bỏ closure, kiểm tra hữu hạn | O(n) | Một số lượt duyệt mảng |
| Kiểm tra đỉnh trùng bằng std::set | O(n log n) | n lần chèn vào cây cân bằng |
| Kiểm tra đa giác đơn bằng CGAL is_simple | O(n log n) | Plane sweep |
| Diện tích, chuẩn hóa CCW, đếm đỉnh lõm | O(n) | Duyệt các cạnh/đỉnh |
| Kiểm tra lồi bằng CGAL is_convex | O(n) | Số lượt duyệt đỉnh hữu hạn |
| Greene approximate convex partition | O(n log n) | Monotone partition và bước Greene |
| Chuyển đổi các mảnh ra danh sách tọa độ | O(m) | m là tổng số đỉnh xuất ra |

CGAL mô tả simplicity bằng plane sweep trong
[Polygon functions](https://doc.cgal.org/latest/Polygon/group__PkgPolygon2Functions.html).
Vòng duyệt convexity được đối chiếu với
[mã CGAL 6.2.1](https://raw.githubusercontent.com/CGAL/cgal/v6.2.1/Polygon/include/CGAL/Polygon_2/Polygon_2_algorithms_impl.h).
Các cận Greene và monotone partition được nêu tại
[Partition reference](https://doc.cgal.org/latest/Partition_2/group__PkgPartition2Ref.html).

Với đầu vào đã biết hợp lệ:

\[
T_{\text{check+generate}}(n)
=O(n)+O(n\log n)=O(n\log n).
\]

Với việc kiểm tra hợp lệ hiện tại:

\[
T_{\text{validate+check+generate}}(n)
=O(n\log n)+O(n)+O(n\log n)+O(m).
\]

Hai bước chạy nối tiếp nên **cộng**, không nhân hai cận. Việc kiểm tra lại
hợp lệ một số lần cố định chỉ tăng hệ số, không đổi bậc.

### Vì sao m = O(n)?

Đây là suy luận từ cấu trúc phân hoạch, không suy từ số mảnh quan sát được.
Một phân hoạch không giao nội thất, không đỉnh mới có thể được hoàn thiện
thành một triangulation của đa giác đơn. Các giao tiếp thẳng hàng phải được
chia ở đỉnh hiện có để tạo đồ thị cạnh đúng.

Với n đỉnh biên, có tối đa n−3 đường chéo bên trong trong triangulation.
Nếu phân hoạch dùng d đường chéo, tổng số lần xuất hiện cạnh/đỉnh ở các
mảnh là m = n + 2d ≤ 3n−6. Vì vậy số mảnh và kích thước đầu ra đều O(n).
Các đỉnh thẳng hàng và cách biểu diễn T-junction cần được xử lý nhất quán;
không được suy rằng mỗi mảnh có n đỉnh rồi nhân với n mảnh.

Thay m = O(n) vào công thức trên thu được O(n log n).

### Nhiều vùng

Xử lý từng vùng độc lập cho:

\[
T(N)=O\!\left(\sum_{i=1}^{r} n_i\log n_i\right)
\le O(N\log N).
\]

Đây là cận trên, không phải khẳng định Theta(N log N) hay cận dưới tối ưu.

## 3. Đối chiếu với code hiện tại

Các vị trí chính:

- [classify_polygon](../../../cpp/polygon_convexity.cpp): validation,
  is_simple, is_convex, đếm reflex.
- [generate và partition_polygon](../../../cpp/polygon_partition.cpp):
  Greene/HM, xác nhận CGAL, T-junction, xuất và sắp xếp mảnh.
- [verify_partition và _finish](../../../python/gvd_uav/polygon_partition.py):
  GEOS union, symmetric difference, Hausdorff; gọi tự động trong hàm Python.
- [partition_geojson](../../../python/gvd_uav/polygon_partition.py):
  classify toàn bộ dữ liệu rồi gọi partition, có validation lặp trong native.

Không dùng Hertel–Mehlhorn để suy ra cận tổng từ bước hậu xử lý O(n).
Cận đó được phát biểu **sau khi đã có triangulation**; chi phí tạo triangulation
của lời gọi CGAL phải phân tích riêng.
[CGAL user manual](https://doc.cgal.org/latest/Partition_2/index.html).
Phân hoạch tối ưu của Greene cũng là hàm khác, có cận O(n^4), không phải
greene_approx_convex_partition_2 đang chọn.

### 3.1. Hausdorff là một trở ngại cụ thể

Ở Python, lời gọi hiện tại là:

```python
boundary_error = original.boundary.hausdorff_distance(union.boundary)
```

Shapely 2.1.2 đang dùng GEOS 3.13.1. C API chuyển lời gọi đến
[DiscreteHausdorffDistance](https://raw.githubusercontent.com/libgeos/geos/3.13.1/capi/geos_ts_c.cpp).
[Bộ lọc đỉnh](https://raw.githubusercontent.com/libgeos/geos/3.13.1/include/geos/algorithm/distance/DiscreteHausdorffDistance.h)
gọi DistanceToPoint cho từng đỉnh; [DistanceToPoint](https://raw.githubusercontent.com/libgeos/geos/3.13.1/src/algorithm/distance/DistanceToPoint.cpp)
quét toàn bộ các đoạn của đường còn lại. Mã không dừng khi đã tìm được
khoảng cách 0.

**Suy luận từ mã nguồn:** với hai đường biên có a và b cạnh, bước này có
Theta(ab) phép tính khoảng cách điểm–đoạn ở đường thực thi đang xét.
Khi a,b cùng Theta(n), đó là Theta(n²), kể cả hai biên giống hệt nhau.
Ví dụ đa giác lồi n đỉnh vẫn trả một mảnh n đỉnh: biên nguồn và biên union
trùng nhau nhưng bước Hausdorff vẫn thực hiện các vòng duyệt bậc hai.

Chỉ riêng bước này đã ngăn cận O(n log n) cho toàn bộ hàm Python hiện tại.
Đây là phản ví dụ về chi phí kiểm tra; không phải lỗi hình học của partition.

### 3.2. Bộ xác nhận CGAL cần audit thêm

Tài liệu phát biểu convex_partition_is_valid_2 có cận
O(m log m + e log e) theo kích thước đầu ra.
Tuy nhiên, [Partition_vertex_map.h](https://raw.githubusercontent.com/CGAL/cgal/v6.2.1/Partition_2/include/CGAL/Partition_2/Partition_vertex_map.h)
và header cài đặt có insert_next/insert_prev tìm tuyến tính trong danh sách cạnh
của một đỉnh. Phân tích các lần chèn cho chi phí có thể phụ thuộc sum(d_v²).
Một phân hoạch tam giác kiểu quạt có một đỉnh bậc Theta(n), nên đường xây
adjacency này có thể bậc hai. Chưa chứng minh Greene đang dùng tạo trường hợp
quạt đó. Vì vậy đây là khoảng trống khi suy cận toàn bộ native wrapper từ
cận trong tài liệu, không phải kết luận rằng mọi đầu ra Greene đều bậc hai.

Các bước khác cũng phải được kiểm tra: tổng kiểm tra simplicity của mảnh,
tra cứu đỉnh gốc, chia T-junction và comparator sắp xếp vector đỉnh. Chứng minh
cho generate không tự động chứng minh cho mọi thao tác của wrapper.

## 4. Hướng đạt O(n log n) cả tạo mảnh và xác nhận

Có hai phạm vi công bố:

1. **Ngay hiện tại:** công bố cận của validation + convexity + Greene generation,
   và ghi riêng chi phí xác nhận độc lập/benchmark/rendering.
2. **Muốn tính cả kiểm tra đầu ra:** thiết kế và triển khai certificate có cận
   O(n log n), rồi audit toàn bộ đường gọi. Không bỏ kiểm tra an toàn để đạt cận.

Một certificate khả thi cho dữ liệu đang hỗ trợ:

- Xác nhận từng mảnh đơn, CCW, lồi, diện tích dương; kiểm tra mọi đỉnh thuộc
  tập đỉnh nguồn. Với m = O(n), tổng chi phí O(n log n).
- Chuẩn hóa các cạnh vào các nhóm đường thẳng hỗ trợ chính xác.
- Trên mỗi đường, sắp xếp sự kiện hai đầu của đoạn; cộng hệ số có dấu
  theo hướng cạnh. Cạnh output cộng, cạnh nguồn trừ.
- Kiểm tra hệ số tổng bằng 0 trên mọi khoảng giữa hai sự kiện liên tiếp.
  Việc này cho phép cùng một đoạn được chia thành nhiều đoạn nhỏ khác nhau,
  xử lý collinear/T-junction bằng sự kiện, không quét mọi đỉnh × mọi cạnh.
- Giữ các phép kiểm tra exact area và ID cha; mỗi parent có certificate riêng.

**Lý do certificate đủ:** tổng biên có hướng của các mảnh bằng biên nguồn.
Với một điểm không nằm trên biên, winding number của nguồn bằng tổng winding
number của các mảnh. Vì nguồn và mỗi mảnh đều đơn/CCW, các số này là 0 hoặc 1.
Do đó sum(indicator_piece) = indicator_parent: trong nguồn có đúng một mảnh,
ngoài nguồn không có mảnh. Điều này chứng nhận độ phủ và không chồng nội thất.
So sánh tổng diện tích một mình không đủ, nhưng so sánh chuỗi biên có hướng
kèm điều kiện đơn/CCW đủ cho lập luận này.

Có O(n+m) sự kiện; ordered maps và sort cho O((n+m) log(n+m)) phép toán.
Với m = O(n), certificate là O(n log n). Phân tích bit vẫn phải tách riêng.
GEOS union/Hausdorff có thể giữ làm audit độc lập và regression ngoài phạm vi
thời gian thuật toán chính. Nếu tiếp tục chạy chúng trong mỗi lời gọi sản xuất,
phải tính chi phí của chúng vào cận lời gọi đó.

Thiết kế này chưa triển khai hoặc test. Cần kiểm thử winding ngược, collinear,
T-junction, narrow neck, sliver, độ phủ thiếu, chồng lấn bằng diện tích bù nhau,
đỉnh mới và ID cha trước khi thay đường kiểm tra hiện tại.

## 5. Thực nghiệm bổ trợ mới

Đã đo riêng Hausdorff trên biên của đa giác lồi tự sinh với chính nó:
1 warmup, 7 mẫu, lấy median; không tính tạo đa giác, union hoặc rendering.

| n | Median Hausdorff (ms) | T(n)/T(n/2) |
|---:|---:|---:|
| 128 | 0.145500 | — |
| 256 | 0.530200 | 3.644 |
| 512 | 2.042200 | 3.852 |
| 1024 | 8.129300 | 3.981 |
| 2048 | 33.139400 | 4.077 |
| 4096 | 130.784700 | 3.947 |
| 8192 | 577.450400 | 4.415 |

Khoảng cách đều bằng 0. Tỷ lệ gần 4 khi gấp đôi n hỗ trợ phân tích mã bậc hai;
kết quả hữu hạn này không chứng minh Big-O. Chứng cứ quyết định là các vòng
duyệt đỉnh–cạnh trong mã đúng phiên bản đang dùng.

Chứng cứ mới:
[JSON](../../../experiments/trials/convex_partition/partition/complexity_audit/run_2026_10_09_01/metrics/hausdorff_scaling.json),
[CSV](../../../experiments/trials/convex_partition/partition/complexity_audit/run_2026_10_09_01/metrics/hausdorff_scaling.csv),
[script](../../../experiments/trials/convex_partition/partition/complexity_audit/run_2026_10_09_01/probe_verification.py),
[log](../../../experiments/trials/convex_partition/partition/complexity_audit/run_2026_10_09_01/logs/hausdorff_probe.log).

Để đo tiếp phần check + Greene, tăng n theo các family độc lập, đo riêng
validation/convexity/generation/certificate và tổng cùng phạm vi; ghi
T/(n log2 n), T/n², median/P90, số đỉnh output, bậc đỉnh và số incidence.
Benchmark hiện có chỉ lặp generate trên polygon đã chuẩn bị; không lấy
median đó cộng nhầm với thời gian toàn CLI và gọi là chứng minh tổng.
Các tập 106 vùng và 20 hình lồi kiểm tra tính đúng, không tự chứng minh cận
worst case theo n.

## Câu phù hợp để đưa vào báo cáo

> Với đa giác đơn không lỗ có n đỉnh, trong mô hình phép toán hình học chi phí
> hằng số, kiểm tra hợp lệ, kiểm tra tính lồi và phân hoạch xấp xỉ bằng Greene
> có tổng độ phức tạp O(n log n). Với nhiều vùng có tổng N đỉnh, tổng chi phí
> là O(sum n_i log n_i), không vượt O(N log N). Cận này chưa bao gồm kiểm tra
> độc lập GEOS, benchmark lặp, xử lý ảnh và xuất báo cáo.

Chỉ mở rộng câu trên thành cận của toàn bộ pipeline sau khi triển khai và
xác nhận cận của tất cả bước thực thi, đặc biệt phần xác nhận partition.
