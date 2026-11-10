# Chứng minh O(n log n) cho flow is_simple + check_convex + Greene partition

Ngày tổng hợp: **2026-10-09 (Asia/Saigon)**. Lượt dữ liệu: **run_2026_10_09_01**.

**Flow được phân tích: `is_simple → check_convex → Greene tạo mảnh`. Cận trên của flow là O(n log n) phép toán hình học.**

Báo cáo chứng minh cận bằng phân tích từng thuật toán, sau đó dùng benchmark đã lưu để bổ trợ. Phạm vi bắt đầu từ đường biên đa giác đã có thứ tự và kết thúc khi tạo xong các mảnh lồi trong `generate()`. Các bước xác nhận đầu ra, sắp xếp thứ tự và đặt ID khi xuất, đọc file và vẽ hình nằm ngoài flow này.

Trên **106 vùng rừng**, Greene có median tạo mảnh thấp hơn Hertel–Mehlhorn ở **106/106 vùng**. Tỷ số giữa tổng median Hertel–Mehlhorn và Greene là **2.55 lần**. Greene tạo **4115 mảnh**, Hertel–Mehlhorn tạo **4417 mảnh**. Các bảng chi tiết ghép theo `region_id` và đối chiếu số đỉnh, số đỉnh lõm, diện tích, SHA-256 đầu vào. Không chạy lại thuật toán khi sửa báo cáo.

## 1. Chứng minh độ phức tạp của flow

### 1.1. Đầu vào và mô hình tính toán

Cho đường biên một đa giác có **n đỉnh**, bỏ điểm đóng vòng lặp lại đỉnh đầu. Đầu vào có tọa độ hữu hạn, ít nhất ba đỉnh khác nhau, diện tích khác 0 và không có lỗ. `is_simple` kiểm tra điều kiện đa giác đơn trước khi xét lồi hoặc phân hoạch. Hình vượt qua kiểm tra được chuẩn hóa theo chiều ngược kim đồng hồ (CCW).

Mỗi phép so sánh tọa độ, xét hướng ba điểm và phép toán hình học cơ bản được tính là O(1). Do đó kết luận là **cận theo số phép toán hình học**. Chi phí bit của số học chính xác là một mô hình phân tích riêng.

### 1.2. Bước is_simple: O(n log n)

`polygon.is_simple()` kiểm tra các cạnh biên có giao nhau ngoài các đỉnh chung của hai cạnh liên tiếp hay không. CGAL triển khai bằng **plane sweep**: quét đường biên và dùng cấu trúc có thứ tự để kiểm tra quan hệ giữa các cạnh, thay vì so sánh mọi cặp cạnh.

Cận của phép kiểm tra là:

$$
T_{\mathrm{simple}}(n)=O(n\log n).
$$

Nguồn: [CGAL — is_simple_2, mục Implementation](https://doc.cgal.org/latest/Polygon/group__PkgPolygon2Functions.html). Trong mã dự án, phép gọi nằm ở [classify_polygon() C++](../../../cpp/polygon_convexity.cpp).

Nếu kiểm tra không đạt, flow dừng và trả trạng thái đầu vào không hợp lệ.

### 1.3. Bước check_convex: O(n)

Sau khi biết hình là đa giác đơn, `polygon.is_convex()` xét hướng các bộ ba đỉnh liên tiếp quanh biên. Với chiều CCW, một đỉnh rẽ phải biểu thị góc lõm. Các đỉnh thẳng hàng được phép giữ lại.

Số phép xét hướng tăng nhiều nhất tuyến tính theo số đỉnh. Có thể dừng sớm khi phát hiện không lồi, nhưng cận trường hợp xấu nhất vẫn là:

$$
T_{\mathrm{convex}}(n)=O(n).
$$

Nguồn triển khai: [CGAL 6.2.1 — Polygon_2_algorithms_impl.h](https://raw.githubusercontent.com/CGAL/cgal/v6.2.1/Polygon/include/CGAL/Polygon_2/Polygon_2_algorithms_impl.h).

Ở đây, `check_convex` chỉ là bước xét lồi `is_convex()`. Hàm `classify_polygon()` của dự án bao gồm cả kiểm tra hợp lệ, nên có cận O(n log n).

### 1.4. Bước Greene tạo mảnh: O(n log n)

Nếu hình đã lồi, `generate()` trả lại một mảnh bằng bản sao hình nguồn, chi phí O(n). Nếu hình không lồi, chương trình gọi **`CGAL::greene_approx_convex_partition_2()`**, gồm:

1. Chia thành các đa giác đơn điệu theo trục y: O(n log n).
2. Từ phân hoạch đơn điệu, tạo các mảnh lồi bằng Greene xấp xỉ: O(n log n).

Hai giai đoạn nối tiếp nên:

$$
T_{\mathrm{Greene}}(n)
=O(n\log n)+O(n\log n)
=O(n\log n).
$$

Đây là **Greene xấp xỉ**, không phải hàm tìm phân hoạch có số mảnh tối ưu. Nguồn: [CGAL — Monotone Partitioning và Convex Partitioning](https://doc.cgal.org/latest/Partition_2/index.html). Phép gọi thực tế nằm trong [generate() C++](../../../cpp/polygon_partition.cpp).

### 1.5. Cộng ba bước để có cận tổng

Với hình không lồi hợp lệ, ba bước chạy **nối tiếp**, không phải các vòng lặp lồng nhau:

$$
\begin{aligned}
T_{\mathrm{flow}}(n)
&=T_{\mathrm{simple}}(n)
 +T_{\mathrm{convex}}(n)
 +T_{\mathrm{Greene}}(n)\\
&=O(n\log n)+O(n)+O(n\log n)\\
&=\boxed{O(n\log n)}.
\end{aligned}
$$

Cụ thể, với các hằng số dương a, b, c và n đủ lớn:

$$
T_{\mathrm{flow}}(n)
\le a n\log_2 n+b n+c n\log_2 n
\le(a+b+c)n\log_2 n,
$$

vì $n \le n\log_2 n$ khi $n \ge 2$. Đây là lý do giữ lại bậc n log n sau khi cộng.

Với hình đã lồi, bước cuối là O(n), nên:

$$
T_{\mathrm{flow,convex}}(n)
=O(n\log n)+O(n)+O(n)
=O(n\log n).
$$

Các thao tác chuẩn bị hiện có cũng không làm tăng bậc: duyệt tọa độ, tính diện tích, đảo chiều và đếm đỉnh lõm là O(n); kiểm tra đỉnh trùng bằng `std::set` là O(n log n). Nếu tính cả các thao tác này, cận vẫn O(n log n). Kiểm tra lại đầu vào một số lần cố định chỉ tăng hệ số.

### 1.6. Xử lý nhiều vùng

Với $r$ vùng độc lập, vùng $i$ có $n_i$ đỉnh. Đặt $N = \sum_{i=1}^{r}n_i$. Tồn tại một hằng số $C > 0$ sao cho:

$$
T_{\mathrm{flow}}(N)
=\sum_{i=1}^{r}T_{\mathrm{flow}}(n_i)
\le C\sum_{i=1}^{r}n_i\log_2 n_i
\le C N\log_2 N.
$$

Vì $n_i \le N$ nên $\log_2 n_i \le \log_2 N$. Suy ra $T_{\mathrm{flow}}(N)=O(N\log N)$. Do đó, tập rừng có **106 vùng và N = 8205 đỉnh** được xử lý với cận trên O(N log N) cho flow này. Đây là cận trên Big-O; báo cáo chưa khẳng định cận chặt $\Theta(N\log N)$.

## 2. Đầu vào và môi trường đo

| Tập | Số vùng | Phân loại | Tổng đỉnh N | Số đỉnh/vùng: nhỏ nhất / trung vị / lớn nhất |
| --- | --- | --- | --- | --- |
| Rừng Cần Giờ | 106 | 106 không lồi | 8205 | 12 / 61 / 361 |
| Hình tự sinh | 20 | 20 lồi | 420 | 3 / 6 / 100 |

`n` là số đỉnh của một vùng, bỏ tọa độ đóng vòng lặp lại đỉnh đầu; `N = sum(n_i)` là tổng đỉnh toàn tập. Hai tập chứa đa giác đơn không có lỗ. Số vùng, số đỉnh và số mảnh là ba đại lượng khác nhau.

- Tập rừng: [C_k_crowns.geojson](../../algo_1/testing/08_localization/results/trials/output_steps/C_k_crowns.geojson).
- Tập lồi dùng chung cho các lượt: [synthetic_convex_polygons.geojson](check_convex/check_convex_convex/run_2026_10_09_01/geometry/synthetic_convex_polygons.geojson).
- Python 3.12.13; Windows-11-10.0.26200-SP0.
- Bộ xử lý ghi trong kết quả: `Intel64 Family 6 Model 183 Stepping 1, GenuineIntel`; 28 CPU logic.
- CGAL 6.2.1-I-900; MSVC 195136260; C++17; Release (NDEBUG).
- Kernel: `CGAL::Exact_predicates_exact_constructions_kernel`; đồng hồ native: `std::chrono::steady_clock`.

## 3. Phạm vi benchmark và cách đọc

| Phép đo | Cách đo | Phạm vi |
| --- | --- | --- |
| check_convex: `convexity_time_us` | 5 lượt làm nóng; 100 lần đo/vùng; lấy median | Chỉ `is_convex()` native, sau khi đầu vào đã được xác nhận |
| partition: `partition_median_us`, `partition_p90_us` | 5 lượt làm nóng; 31 mẫu/vùng; mỗi khối đo có mục tiêu tối thiểu 10 ms | Bước tạo mảnh native và tạo/hủy các đối tượng mảnh; hình không lồi dùng Greene hoặc Hertel–Mehlhorn |
| `validation_time_us` của check_convex | Đo ở lượt xử lý đầu | Kiểm tra đầu vào hợp lệ; không có cùng chế độ đo lặp như median xét lồi |

Trong mỗi khối đo partition, chương trình gọi tạo mảnh nhiều lần rồi chia thời gian khối đo cho số lần gọi; số lần gọi được hiệu chỉnh để giảm ảnh hưởng độ phân giải đồng hồ. P90 là phân vị 90% của 31 mẫu đã chuẩn hóa theo số lần gọi.

**Benchmark partition đo riêng bước tạo mảnh**. Kiểm tra đầu vào, xác nhận phân hoạch, chuyển đổi binding, đọc file và xuất hình nằm ngoài khoảng đo. Thuật toán Hertel–Mehlhorn trên hình không lồi có bước tam giác hóa nằm trong lời gọi tạo mảnh.

**Tập đã lồi đi qua cùng một nhánh giữ nguyên một mảnh cho cả hai lựa chọn thuật toán.** Các thời gian ở tập lồi đo việc sao chép/tạo mảnh đó, không thể dùng để xếp hạng hai thuật toán phân hoạch trên hình không lồi.

Bảng dùng dấu chấm cho phần thập phân; `1 ms = 1000 µs`. Các số được làm tròn khi hiển thị.

## 4. Tổng hợp thời gian tạo mảnh

| Tập | Lựa chọn | Tổng median vùng (ms) | Trung bình median vùng (µs) | Median của median vùng (µs) | Median lớn nhất giữa các vùng (µs) | Tổng mảnh | Vùng đạt |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Rừng | Greene | 9.974771 | 94.102 | 72.038 | 450.803 | 4115 | 106/106 |
| Rừng | Hertel–Mehlhorn | 25.412923 | 239.745 | 158.484 | 1819.325 | 4417 | 106/106 |
| Tự sinh lồi | Greene | 0.012886 | 0.644 | 0.236 | 2.807 | 20 | 20/20 |
| Tự sinh lồi | Hertel–Mehlhorn | 0.015294 | 0.765 | 0.315 | 3.360 | 20 | 20/20 |

**Tổng median vùng = sum(median thời gian của từng vùng)**. Đây là số tổng hợp để so sánh trên cùng tập; không phải thời gian wall-clock của một lượt chạy cả tập. “Median của median vùng” mô tả phân bố thời gian giữa các vùng, khác median của một vùng.

- Tập rừng: tỷ số tổng median H/G = 2.548. Thời gian tạo mảnh tổng hợp của Greene thấp hơn 60.75%.
- Greene tạo ít hơn 302 mảnh (6.84% so với Hertel–Mehlhorn). Số mảnh nhỏ dưới 0.1% diện tích vùng gốc: Greene 926, Hertel–Mehlhorn 1082.
- Số mảnh ít hơn không tự động chứng minh chất lượng tốt hơn cho mọi mục đích; cả hai vẫn phải bảo toàn vùng và tạo các mảnh lồi.
- Tập lồi: mỗi lựa chọn trả lại 20 mảnh. Median Greene thấp hơn ở 10 vùng và Hertel–Mehlhorn thấp hơn ở 10 vùng; không diễn giải đây là ưu thế thuật toán vì nhánh xử lý giống nhau.

## 5. Thời gian theo kích thước đầu vào trên tập rừng

| Khoảng n | Số vùng | n trung bình | Greene: trung bình median (µs) | HM: trung bình median (µs) | H/G (tổng median nhóm) |
| --- | --- | --- | --- | --- | --- |
| 12–31 | 20 | 24.3 | 23.791 | 48.280 | 2.029 |
| 32–63 | 34 | 45.5 | 52.801 | 104.654 | 1.982 |
| 64–127 | 38 | 85.9 | 105.973 | 238.142 | 2.247 |
| 128–255 | 10 | 164.7 | 213.210 | 577.169 | 2.707 |
| 256–361 | 4 | 315.3 | 386.162 | 1517.006 | 3.928 |

Các nhóm dùng cùng những vùng cho cả hai thuật toán. Bảng thể hiện thời gian tạo mảnh theo số đỉnh đầu vào trong tập thực tế. Hình dạng, độ lõm và số mảnh cũng ảnh hưởng thời gian. **Chứng minh O(n log n) nằm ở mục 1**; bảng benchmark này cung cấp số liệu thực nghiệm bổ trợ.

## 6. Thời gian check_convex

| Tập | Tổng median xét lồi (µs) | Median giữa các vùng (µs) | Tổng thời gian kiểm tra hợp lệ ở lượt đầu (ms) | Thời gian thực của lượt phân loại đầu (ms) | Vùng có median xét lồi = 0 |
| --- | --- | --- | --- | --- | --- |
| Rừng | 6.550 | 0.100 | 24.878 | 27.707 | 38 |
| Tự sinh lồi | 3.600 | 0.100 | 1.087 | 1.424 | 2 |

Xét lồi có thể dừng ngay khi gặp chỗ lõm, nên hình không lồi nhiều đỉnh vẫn có thể xét rất nhanh. Median 0 µs nghĩa là mẫu nằm dưới khả năng phân giải đồng hồ, không có nghĩa phép kiểm tra miễn phí. Do thời gian xét lồi rất nhỏ, các số này không đủ để suy ra quy luật tăng theo n.

Kiểm tra hợp lệ được đo một lượt; xét lồi được đo lặp rồi lấy median. Không cộng các số này với median partition để gọi đó là benchmark tổng check_convex + partition. Muốn có tổng thời gian đáng tin cậy cần đo cùng phạm vi, cùng cơ chế lặp và cùng lời gọi.

## 7. Đối chiếu flow với mã và số liệu

| Bước của flow | Phép gọi trong code | Cận lý thuyết | Dữ liệu thời gian hiện có |
| --- | --- | --- | --- |
| is_simple | `polygon.is_simple()` trong `classify_polygon()` C++ | O(n log n) | Nằm trong `validation_time_us`; cột này còn gồm các kiểm tra hợp lệ khác |
| check_convex | `polygon.is_convex()` trong `classify_polygon()` C++ | O(n) | `convexity_time_us`: median 100 lần/vùng |
| Greene tạo mảnh | `greene_approx_convex_partition_2()` trong `generate()` | O(n log n) | `partition_median_us`, `partition_p90_us`: 31 mẫu/vùng |

Các file hiện tại không tách riêng thời gian `is_simple`, cũng chưa đo chung ba bước bằng một khối đo lặp. Vì vậy không gắn nhãn các số liệu thành “median toàn flow”. Cận tổng được chứng minh bằng việc cộng cận thuật toán ở mục 1; median/P90 dùng để so sánh bước tạo mảnh trên cùng đầu vào.

Hertel–Mehlhorn được giữ trong bảng làm thuật toán so sánh thực nghiệm. **Kết luận O(n log n) trong báo cáo áp dụng cho flow chọn Greene**, không suy từ tỷ số tốc độ giữa hai thuật toán.

## 8. Kết luận có thể trình bày

> Với một đa giác có n đỉnh, flow của em gồm kiểm tra đa giác đơn bằng is_simple, kiểm tra lồi và tạo phân hoạch bằng Greene xấp xỉ. Ba bước có cận lần lượt O(n log n), O(n) và O(n log n). Chúng chạy nối tiếp nên tổng thời gian là O(n log n). Nếu hình đã lồi thì giữ nguyên một mảnh, nên vẫn thỏa cận trên này. Kết luận tính theo số phép toán hình học, trong phạm vi kiểm tra đầu vào và tạo mảnh. Benchmark trên 106 vùng rừng và 20 hình lồi cung cấp số liệu bổ trợ cho quá trình xử lý.

Trên tập rừng, tỷ số giữa tổng median Hertel–Mehlhorn và Greene là **2.55 lần**. Kết quả đo cho thấy Greene nhanh hơn ở 106/106 vùng trong lượt hiện tại, nhưng **chứng minh Big-O dựa trên cấu trúc thuật toán**, không dựa vào việc Greene nhanh hơn một thuật toán khác.

## 9. Bảng ghép từng vùng

`check` là median của riêng bước xét lồi; `G`, `H` là median tạo mảnh Greene và Hertel–Mehlhorn. `P90 G/H` là P90 riêng từng thuật toán. `H/G > 1` nghĩa median Greene thấp hơn. Các thời gian trong bảng dùng **µs**. Cột mảnh ghi số mảnh Greene/Hertel–Mehlhorn.

### 106 vùng rừng không lồi

| ID | n | Đỉnh lõm | check | G | H | P90 G | P90 H | H/G | Mảnh G/H |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 36 | 14 | 0.100 | 39.948 | 72.316 | 40.623 | 74.282 | 1.810 | 17/16 |
| 2 | 312 | 153 | 0.100 | 336.944 | 1599.662 | 343.650 | 1648.713 | 4.748 | 165/185 |
| 3 | 77 | 35 | 0.100 | 78.468 | 191.655 | 79.965 | 196.733 | 2.442 | 45/41 |
| 4 | 149 | 71 | 0.000 | 169.689 | 422.244 | 173.500 | 435.459 | 2.488 | 82/83 |
| 5 | 168 | 81 | 0.100 | 177.391 | 509.003 | 183.709 | 527.609 | 2.869 | 103/98 |
| 6 | 218 | 106 | 0.100 | 283.509 | 707.069 | 365.208 | 746.606 | 2.494 | 117/114 |
| 7 | 32 | 13 | 0.100 | 40.002 | 63.725 | 54.031 | 66.034 | 1.593 | 15/15 |
| 8 | 361 | 175 | 0.100 | 450.803 | 1819.325 | 572.641 | 1870.125 | 4.036 | 192/194 |
| 9 | 85 | 38 | 0.000 | 104.348 | 255.030 | 146.886 | 265.395 | 2.444 | 38/48 |
| 10 | 118 | 55 | 0.000 | 146.248 | 409.953 | 173.561 | 423.934 | 2.803 | 64/60 |
| 11 | 59 | 26 | 0.000 | 75.577 | 155.696 | 99.673 | 158.416 | 2.060 | 30/31 |
| 12 | 305 | 150 | 0.100 | 404.075 | 1463.850 | 553.834 | 1514.000 | 3.623 | 148/163 |
| 13 | 283 | 141 | 0.100 | 352.827 | 1185.188 | 476.762 | 1201.487 | 3.359 | 147/165 |
| 14 | 152 | 73 | 0.000 | 190.205 | 572.444 | 234.590 | 591.619 | 3.010 | 75/84 |
| 15 | 82 | 38 | 0.100 | 88.245 | 269.881 | 128.178 | 277.297 | 3.058 | 44/45 |
| 16 | 84 | 38 | 0.100 | 112.237 | 286.070 | 145.034 | 292.672 | 2.549 | 37/48 |
| 17 | 184 | 87 | 0.000 | 280.133 | 577.669 | 349.353 | 584.284 | 2.062 | 98/102 |
| 18 | 57 | 25 | 0.100 | 73.699 | 148.307 | 103.985 | 153.389 | 2.012 | 26/30 |
| 19 | 106 | 49 | 0.100 | 162.489 | 269.808 | 193.497 | 273.828 | 1.660 | 42/52 |
| 20 | 35 | 13 | 0.000 | 42.796 | 63.904 | 51.955 | 65.213 | 1.493 | 16/14 |
| 21 | 158 | 76 | 0.000 | 194.008 | 591.197 | 231.591 | 604.794 | 3.047 | 80/97 |
| 22 | 151 | 72 | 0.100 | 190.612 | 649.531 | 233.203 | 673.075 | 3.408 | 74/91 |
| 23 | 30 | 12 | 0.100 | 31.271 | 56.430 | 44.247 | 57.080 | 1.805 | 17/16 |
| 24 | 87 | 40 | 0.000 | 108.359 | 249.178 | 134.453 | 257.100 | 2.300 | 49/45 |
| 25 | 205 | 101 | 0.100 | 318.286 | 865.681 | 389.827 | 896.438 | 2.720 | 99/115 |
| 26 | 54 | 23 | 0.100 | 60.585 | 148.041 | 79.720 | 151.673 | 2.444 | 25/31 |
| 27 | 12 | 2 | 0.100 | 10.226 | 15.637 | 14.063 | 15.900 | 1.529 | 3/3 |
| 28 | 134 | 62 | 0.100 | 164.494 | 424.734 | 198.970 | 435.197 | 2.582 | 63/70 |
| 29 | 43 | 18 | 0.050 | 61.172 | 89.920 | 82.616 | 94.530 | 1.470 | 23/21 |
| 30 | 21 | 7 | 0.000 | 22.829 | 40.958 | 28.176 | 43.032 | 1.794 | 14/11 |
| 31 | 71 | 33 | 0.000 | 78.940 | 198.364 | 103.804 | 201.328 | 2.513 | 34/38 |
| 32 | 57 | 25 | 0.000 | 66.137 | 137.223 | 81.102 | 145.414 | 2.075 | 29/34 |
| 33 | 113 | 52 | 0.050 | 144.286 | 377.869 | 180.284 | 387.325 | 2.619 | 55/60 |
| 34 | 56 | 26 | 0.000 | 58.902 | 138.891 | 81.744 | 141.761 | 2.358 | 26/28 |
| 35 | 45 | 20 | 0.000 | 50.102 | 99.016 | 60.710 | 101.568 | 1.976 | 25/24 |
| 36 | 55 | 25 | 0.050 | 52.564 | 128.111 | 54.056 | 133.551 | 2.437 | 27/30 |
| 37 | 92 | 43 | 0.100 | 90.160 | 229.841 | 93.622 | 234.673 | 2.549 | 47/51 |
| 38 | 29 | 11 | 0.100 | 26.220 | 52.182 | 27.265 | 54.487 | 1.990 | 18/16 |
| 39 | 71 | 32 | 0.100 | 68.964 | 175.025 | 99.248 | 177.650 | 2.538 | 32/37 |
| 40 | 128 | 61 | 0.100 | 163.770 | 452.116 | 214.314 | 462.359 | 2.761 | 61/71 |
| 41 | 91 | 42 | 0.000 | 91.790 | 236.300 | 146.016 | 246.328 | 2.574 | 45/49 |
| 42 | 106 | 50 | 0.000 | 141.744 | 333.572 | 194.753 | 347.294 | 2.353 | 57/61 |
| 43 | 49 | 21 | 0.100 | 52.649 | 121.005 | 72.429 | 123.734 | 2.298 | 24/25 |
| 44 | 82 | 38 | 0.000 | 89.385 | 202.719 | 127.638 | 207.603 | 2.268 | 37/43 |
| 45 | 92 | 42 | 0.100 | 116.209 | 260.581 | 158.167 | 267.705 | 2.242 | 42/54 |
| 46 | 38 | 16 | 0.100 | 44.555 | 75.757 | 60.797 | 77.375 | 1.700 | 23/21 |
| 47 | 80 | 38 | 0.100 | 100.408 | 183.511 | 148.472 | 187.566 | 1.828 | 36/45 |
| 48 | 70 | 33 | 0.000 | 84.343 | 177.881 | 111.192 | 183.477 | 2.109 | 35/34 |
| 49 | 64 | 28 | 0.100 | 69.580 | 165.239 | 99.194 | 168.611 | 2.375 | 31/35 |
| 50 | 105 | 50 | 0.100 | 156.156 | 277.289 | 207.013 | 284.164 | 1.776 | 55/57 |
| 51 | 54 | 23 | 0.100 | 55.489 | 131.991 | 74.133 | 134.434 | 2.379 | 26/28 |
| 52 | 33 | 14 | 0.100 | 34.165 | 66.191 | 41.811 | 67.430 | 1.937 | 15/17 |
| 53 | 43 | 18 | 0.100 | 49.556 | 82.666 | 66.180 | 84.161 | 1.668 | 19/20 |
| 54 | 119 | 57 | 0.100 | 151.063 | 378.050 | 194.023 | 389.347 | 2.503 | 69/75 |
| 55 | 78 | 35 | 0.100 | 90.633 | 176.359 | 110.189 | 178.866 | 1.946 | 39/43 |
| 56 | 67 | 30 | 0.100 | 78.818 | 183.119 | 99.928 | 189.970 | 2.323 | 31/42 |
| 57 | 75 | 33 | 0.100 | 89.987 | 202.533 | 114.849 | 208.066 | 2.251 | 32/41 |
| 58 | 75 | 35 | 0.100 | 91.963 | 230.225 | 118.823 | 236.419 | 2.503 | 42/45 |
| 59 | 29 | 11 | 0.100 | 32.554 | 51.793 | 42.230 | 52.971 | 1.591 | 13/11 |
| 60 | 72 | 33 | 0.100 | 90.861 | 167.623 | 102.364 | 174.217 | 1.845 | 40/40 |
| 61 | 75 | 34 | 0.000 | 93.121 | 192.209 | 144.137 | 196.802 | 2.064 | 38/39 |
| 62 | 44 | 19 | 0.000 | 50.714 | 100.055 | 71.142 | 102.526 | 1.973 | 20/23 |
| 63 | 70 | 31 | 0.050 | 86.365 | 193.786 | 110.627 | 209.436 | 2.244 | 36/33 |
| 64 | 61 | 26 | 0.100 | 70.377 | 166.331 | 104.207 | 171.084 | 2.363 | 27/35 |
| 65 | 30 | 11 | 0.100 | 30.182 | 60.833 | 39.515 | 62.037 | 2.016 | 12/15 |
| 66 | 99 | 46 | 0.000 | 134.461 | 241.839 | 169.071 | 246.158 | 1.799 | 46/52 |
| 67 | 66 | 30 | 0.000 | 93.617 | 150.592 | 115.651 | 152.530 | 1.609 | 35/34 |
| 68 | 94 | 44 | 0.000 | 100.607 | 293.005 | 121.235 | 302.864 | 2.912 | 46/55 |
| 69 | 78 | 34 | 0.100 | 78.691 | 196.922 | 81.050 | 206.700 | 2.502 | 35/41 |
| 70 | 47 | 20 | 0.000 | 49.428 | 102.664 | 51.930 | 106.062 | 2.077 | 20/25 |
| 71 | 37 | 15 | 0.050 | 38.199 | 78.645 | 56.404 | 80.523 | 2.059 | 17/19 |
| 72 | 109 | 49 | 0.100 | 136.724 | 355.772 | 188.266 | 366.072 | 2.602 | 55/62 |
| 73 | 39 | 16 | 0.100 | 42.434 | 87.895 | 58.142 | 93.688 | 2.071 | 22/19 |
| 74 | 48 | 20 | 0.100 | 61.615 | 112.974 | 83.046 | 115.756 | 1.834 | 24/25 |
| 75 | 82 | 38 | 0.100 | 114.245 | 215.591 | 137.643 | 221.311 | 1.887 | 44/40 |
| 76 | 35 | 13 | 0.100 | 45.014 | 59.515 | 58.592 | 60.976 | 1.322 | 20/13 |
| 77 | 61 | 27 | 0.100 | 79.760 | 161.272 | 93.011 | 164.928 | 2.022 | 29/35 |
| 78 | 32 | 13 | 0.000 | 41.313 | 63.014 | 50.219 | 64.503 | 1.525 | 17/14 |
| 79 | 18 | 6 | 0.100 | 17.357 | 33.768 | 21.522 | 34.857 | 1.946 | 10/9 |
| 80 | 49 | 22 | 0.000 | 64.423 | 118.802 | 82.979 | 125.293 | 1.844 | 28/28 |
| 81 | 43 | 18 | 0.000 | 60.320 | 88.514 | 79.584 | 91.216 | 1.467 | 18/20 |
| 82 | 54 | 23 | 0.000 | 61.718 | 120.227 | 79.868 | 123.862 | 1.948 | 21/31 |
| 83 | 42 | 18 | 0.000 | 51.863 | 93.813 | 64.957 | 97.612 | 1.809 | 19/22 |
| 84 | 32 | 12 | 0.100 | 36.009 | 64.455 | 53.858 | 66.979 | 1.790 | 13/15 |
| 85 | 86 | 41 | 0.100 | 117.269 | 226.086 | 170.770 | 235.716 | 1.928 | 43/39 |
| 86 | 75 | 35 | 0.000 | 83.328 | 196.764 | 117.263 | 202.084 | 2.361 | 40/44 |
| 87 | 24 | 9 | 0.000 | 22.472 | 47.573 | 28.090 | 49.104 | 2.117 | 9/9 |
| 88 | 98 | 46 | 0.000 | 125.429 | 243.520 | 186.734 | 250.838 | 1.942 | 51/53 |
| 89 | 17 | 5 | 0.100 | 17.572 | 24.605 | 23.952 | 25.244 | 1.400 | 5/5 |
| 90 | 82 | 39 | 0.100 | 114.208 | 200.920 | 168.149 | 212.516 | 1.759 | 52/45 |
| 91 | 30 | 11 | 0.100 | 31.872 | 61.496 | 47.459 | 62.449 | 1.929 | 12/15 |
| 92 | 33 | 13 | 0.100 | 39.810 | 66.732 | 49.619 | 67.674 | 1.676 | 15/16 |
| 93 | 24 | 8 | 0.100 | 24.101 | 47.416 | 32.095 | 48.613 | 1.967 | 9/10 |
| 94 | 29 | 12 | 0.100 | 36.686 | 52.769 | 45.998 | 54.204 | 1.438 | 13/12 |
| 95 | 23 | 8 | 0.100 | 22.603 | 41.442 | 33.210 | 42.731 | 1.833 | 11/8 |
| 96 | 26 | 9 | 0.100 | 26.224 | 72.014 | 33.722 | 74.034 | 2.746 | 10/12 |
| 97 | 88 | 40 | 0.000 | 123.221 | 254.713 | 158.714 | 259.752 | 2.067 | 46/41 |
| 98 | 21 | 7 | 0.000 | 17.548 | 36.560 | 18.080 | 37.189 | 2.083 | 9/8 |
| 99 | 18 | 5 | 0.100 | 13.714 | 27.667 | 14.191 | 28.387 | 2.017 | 6/6 |
| 100 | 24 | 8 | 0.100 | 21.864 | 51.147 | 23.447 | 52.529 | 2.339 | 11/11 |
| 101 | 52 | 24 | 0.100 | 51.616 | 120.487 | 52.211 | 121.737 | 2.334 | 26/27 |
| 102 | 39 | 17 | 0.000 | 40.016 | 87.973 | 41.327 | 140.261 | 2.198 | 20/20 |
| 103 | 30 | 12 | 0.000 | 25.059 | 70.038 | 25.876 | 91.549 | 2.795 | 13/14 |
| 104 | 53 | 23 | 0.100 | 52.705 | 142.091 | 53.354 | 168.916 | 2.696 | 25/27 |
| 105 | 21 | 7 | 0.000 | 16.775 | 48.893 | 17.024 | 68.688 | 2.915 | 8/12 |
| 106 | 30 | 13 | 0.000 | 28.695 | 72.374 | 29.885 | 105.462 | 2.522 | 16/16 |

### 20 hình tự sinh lồi (nhánh giữ nguyên)

| ID | n | Đỉnh lõm | check | G | H | P90 G | P90 H | H/G | Mảnh G/H |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 0 | 0.000 | 0.149 | 0.321 | 0.150 | 0.325 | 2.160 | 1/1 |
| 2 | 3 | 0 | 0.000 | 0.151 | 0.321 | 0.153 | 0.325 | 2.130 | 1/1 |
| 3 | 4 | 0 | 0.100 | 0.178 | 0.310 | 0.193 | 0.316 | 1.738 | 1/1 |
| 4 | 4 | 0 | 0.100 | 0.179 | 0.309 | 0.181 | 0.313 | 1.731 | 1/1 |
| 5 | 5 | 0 | 0.100 | 0.207 | 0.203 | 0.209 | 0.207 | 0.984 | 1/1 |
| 6 | 5 | 0 | 0.100 | 0.206 | 0.202 | 0.214 | 0.203 | 0.978 | 1/1 |
| 7 | 6 | 0 | 0.100 | 0.234 | 0.230 | 0.239 | 0.232 | 0.981 | 1/1 |
| 8 | 6 | 0 | 0.100 | 0.236 | 0.231 | 0.240 | 0.234 | 0.977 | 1/1 |
| 9 | 5 | 0 | 0.100 | 0.207 | 0.203 | 0.210 | 0.206 | 0.980 | 1/1 |
| 10 | 7 | 0 | 0.100 | 0.263 | 0.261 | 0.266 | 0.265 | 0.991 | 1/1 |
| 11 | 6 | 0 | 0.100 | 0.237 | 0.231 | 0.240 | 0.239 | 0.975 | 1/1 |
| 12 | 6 | 0 | 0.100 | 0.234 | 0.232 | 0.246 | 0.236 | 0.988 | 1/1 |
| 13 | 10 | 0 | 0.100 | 0.349 | 0.343 | 0.357 | 0.351 | 0.986 | 1/1 |
| 14 | 10 | 0 | 0.100 | 0.349 | 0.346 | 0.373 | 0.356 | 0.991 | 1/1 |
| 15 | 20 | 0 | 0.200 | 0.623 | 0.791 | 0.631 | 0.814 | 1.270 | 1/1 |
| 16 | 20 | 0 | 0.200 | 0.622 | 0.789 | 0.629 | 0.811 | 1.268 | 1/1 |
| 17 | 50 | 0 | 0.300 | 1.430 | 1.645 | 1.479 | 1.705 | 1.151 | 1/1 |
| 18 | 50 | 0 | 0.300 | 1.435 | 1.633 | 1.469 | 1.704 | 1.138 | 1/1 |
| 19 | 100 | 0 | 0.700 | 2.790 | 3.333 | 2.907 | 3.459 | 1.195 | 1/1 |
| 20 | 100 | 0 | 0.700 | 2.807 | 3.360 | 2.852 | 3.427 | 1.197 | 1/1 |

## 10. Nguồn số liệu

Các CSV chứa số liệu từng vùng; các tệp JSON tổng hợp chứa thiết lập đo, mẫu thời gian partition, môi trường và nguồn dữ liệu. Dưới đây là đường dẫn tương đối từ báo cáo và SHA-256 tại thời điểm tổng hợp.

- [check_convex/check_convex_non_convex/run_2026_10_09_01/metrics/convexity_summary.json](check_convex/check_convex_non_convex/run_2026_10_09_01/metrics/convexity_summary.json)
  SHA-256: `77e6a126544ebbd5a8677000e56db64dfb62ce5df3463c8a6f8df4228e25a8ce`.
- [check_convex/check_convex_non_convex/run_2026_10_09_01/metrics/convexity_classification.csv](check_convex/check_convex_non_convex/run_2026_10_09_01/metrics/convexity_classification.csv)
  SHA-256: `78d6b73a42829444a208d01a25a518ea4f9e61870d488e776f7cb724a27bd9a5`.
- [partition/partition_non_convex/run_2026_10_09_01/greene/metrics/partition_summary.json](partition/partition_non_convex/run_2026_10_09_01/greene/metrics/partition_summary.json)
  SHA-256: `7dea2d6853b1a167b81740399fd1ad7d9086055c3c58f342c8392319d96da735`.
- [partition/partition_non_convex/run_2026_10_09_01/greene/metrics/partition_regions.csv](partition/partition_non_convex/run_2026_10_09_01/greene/metrics/partition_regions.csv)
  SHA-256: `3ce8e4a32608fa45f1cf880161bd4247685537a64bb934f752f253c2e9abc560`.
- [partition/partition_non_convex/run_2026_10_09_01/hertel_mehlhorn/metrics/partition_summary.json](partition/partition_non_convex/run_2026_10_09_01/hertel_mehlhorn/metrics/partition_summary.json)
  SHA-256: `9bf3e56200ce06ce0117d3cd5b8f290ae2b0f829bfd0c9ce957c0588e2447192`.
- [partition/partition_non_convex/run_2026_10_09_01/hertel_mehlhorn/metrics/partition_regions.csv](partition/partition_non_convex/run_2026_10_09_01/hertel_mehlhorn/metrics/partition_regions.csv)
  SHA-256: `ab71c9b7216a262b1ba841cabb269dc1e58194bb303d49425bdccb6c5f0ebd0c`.
- [check_convex/check_convex_convex/run_2026_10_09_01/metrics/convexity_summary.json](check_convex/check_convex_convex/run_2026_10_09_01/metrics/convexity_summary.json)
  SHA-256: `bf43e4098f2e9dd14424150008f4375fb383a16f94e41bc813a23524b26d38b4`.
- [check_convex/check_convex_convex/run_2026_10_09_01/metrics/convexity_classification.csv](check_convex/check_convex_convex/run_2026_10_09_01/metrics/convexity_classification.csv)
  SHA-256: `6f6de12be2574ae8292c2af49f7857bf2594de635845714b8900bc4e537901d4`.
- [partition/partition_convex/run_2026_10_09_01/greene/metrics/partition_summary.json](partition/partition_convex/run_2026_10_09_01/greene/metrics/partition_summary.json)
  SHA-256: `5ff4bfbd6ed138e94aa01cd04c32143cd19a31f151c99155d9907ce1ead8d23c`.
- [partition/partition_convex/run_2026_10_09_01/greene/metrics/partition_regions.csv](partition/partition_convex/run_2026_10_09_01/greene/metrics/partition_regions.csv)
  SHA-256: `c64261f63eb122c1a642ce1056f561da72ffbc11877634e9f40c9edcabde0d03`.
- [partition/partition_convex/run_2026_10_09_01/hertel_mehlhorn/metrics/partition_summary.json](partition/partition_convex/run_2026_10_09_01/hertel_mehlhorn/metrics/partition_summary.json)
  SHA-256: `11ceae822222d1d5bce05e6eed6bdf7eb0c7b38b877a6b6ad2ab7b40cbb98337`.
- [partition/partition_convex/run_2026_10_09_01/hertel_mehlhorn/metrics/partition_regions.csv](partition/partition_convex/run_2026_10_09_01/hertel_mehlhorn/metrics/partition_regions.csv)
  SHA-256: `f2024241590759b7da7ef98e95f887f2f42980f3cb580d2cfe793c9adb7b82b4`.

Đã kiểm tra: ID duy nhất và khớp giữa ba kết quả trong từng tập; cùng SHA-256 đầu vào; số đỉnh/đỉnh lõm/diện tích khớp; 126 vùng mỗi thuật toán đạt xác nhận; tổng số mảnh khớp summary; median từng vùng khớp median của 31 mẫu native được lưu. Các nguồn được giữ nguyên khi tạo báo cáo.

