# Chỉ loại lòng sông rộng, giữ nước xen trong rừng — 2026-11-01

## Ý định và phương pháp thử

Chủ repository yêu cầu không loại mọi điểm trên nước: chỉ nhắm tới lòng sông
lớn, giữ các vùng nước đầm lầy có cây cối xen kẽ. Đề xuất thử là **lọc hình
thái theo độ rộng và lõi vùng nước**, làm hậu xử lý mask, không thay segmentation
hay engine GVD. EDT ở đây chỉ đo trên mask ảnh, không đổi backend candidate no-EDT.

Quy trình trên mỗi mask nước `W`:

1. Tính `D(p)`, khoảng cách Euclid tới pixel không-nước gần nhất.
2. Tạo lõi `D > r`: chỉ giữ vị trí có khoảng trống đủ lớn quanh tâm.
3. Chọn component **lõi** lớn nhất, 4-connected, để đại diện phần nước rộng chính.
4. Mở rộng lõi **một lần, tối đa r pixel**, rồi giao lại với `W`.
5. Chỉ đánh dấu loại tại vị trí có `D > 10 px`; giữ dải gần bờ và quanh đảo cây.

Đây là cách ghép các phép xử lý cho mục tiêu hiện tại, chưa phải thuật toán
phân loại sinh thái đã được xác nhận. [SciPy EDT](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html)
trả khoảng cách từ foreground tới background. Ngưỡng `r` biểu diễn clearance
của lõi; `2r` chỉ là trực giác về kích thước đĩa có thể đặt trong nước, không
phải phép đo chính xác bề rộng lòng sông hoặc độ sâu nước.

Không dùng toàn bộ component nước lớn nhất hoặc phục hồi liên thông không
giới hạn: một nhánh đầm hẹp có thể nối với sông, làm cả đầm bị chọn theo.
[Morphological reconstruction](https://scikit-image.org/docs/stable/api/skimage.morphology.html#skimage.morphology.reconstruction)
có thể lan nhãn qua các pixel liên thông trong mask; thử nghiệm này chủ động
giới hạn khoảng lan bằng `r`, thay vì phục hồi toàn vùng liên thông.

## Kết quả đầu tiên

Đã chạy `outputs/main_river/run` với bán kính lõi **20 / 30 / 40 px**, giữ
dải gần bờ **10 px** trên hai input từ segmentation run_4 đã đóng băng:

- `legacy_without_canopy`: mask nước cũ trừ canopy cũ, bỏ 1.515 pixel chồng lớp.
- `random_walker`: mask nước Random Walker nguyên trạng.

Không chạy lại segmentation, không sửa input hoặc nội dung run_4.

[Hình so sánh 6 cấu hình](../outputs/main_river/run/comparison.png)
và [bảng metrics](../outputs/main_river/run/summary.json).
**Đỏ = vùng đề xuất loại; cyan = nước giữ lại; ảnh RGB còn lại cũng giữ lại.**

| Input | Bán kính lõi (px) | Pixel đề xuất loại | Pixel nước giữ lại |
|---|---:|---:|---:|
| Legacy trừ canopy | 20 | 70.968 | 149.326 |
| Legacy trừ canopy | 30 | 70.134 | 150.160 |
| Legacy trừ canopy | 40 | 63.233 | 157.061 |
| Random Walker | 20 | 237.025 | 117.276 |
| Random Walker | 30 | 100.593 | 253.708 |
| Random Walker | 40 | 98.257 | 256.044 |

Đã mở trực tiếp hình so sánh. Với `r=30/40`, vùng đỏ tập trung ở lòng sông
rộng bên phải có thuyền/vệt sóng, giữ nhiều vùng nước giữa các cụm cây ở phía
trong. Trên Random Walker, `r=20` vẫn nối qua nhiều vùng nước phía trong nên
vùng loại rộng hơn nhiều. **30 px là mức khởi đầu đáng xem tiếp trên ảnh này**,
không phải tham số đã chốt hoặc đã chứng minh tối ưu.

## Kiểm tra và giới hạn

Các test mới kiểm tra sông rộng nối với mạng đầm hẹp, ao riêng, đảo cây và
dải bờ, mask không có lõi rộng, toàn ảnh là nước, cùng input/tham số lỗi.
Khi không có lõi rộng, kết quả là giữ toàn ảnh, không tạo vùng loại giả.
Hai phần nước giữ/loại không giao nhau và hợp lại bằng đúng input nước.

Bộ nghiên cứu pass **39/39** tests (`outputs/tests_5/`, 2,80 s); có một cảnh
báo deprecation của baseline NumPy/scikit-image hiện có.
Regression (`outputs/regression_3/`) có **342 pass, 3 lỗi cũ do đường dẫn
Phase 01/08 đã thiếu**, 34,22 s; vẫn đúng ba lỗi đã tái hiện độc lập trước đó.
Audit `outputs/main_river_verification/verification.json` xác minh **44 hash
artifact, 6 mask gốc độ phân giải và PNG round-trip**, input segmentation
bundle giữ nguyên hash.
Mỗi run giữ cấu hình, nguồn đóng băng, source-input hashes, PNG/NPZ, metrics
và completion manifest. Kiểm thử và output đều ở trong folder nghiên cứu.

Các giới hạn chưa giải quyết:

- Chỉ dựa trên độ rộng hình học, không đo được độ sâu hay phân loại sinh thái
  sông/đầm lầy. Đầm rộng vẫn có thể bị chọn; một đoạn sông hẹp có thể được giữ.
- Sai mask cây/nước đầu vào vẫn tác động đến kết quả; xử lý độ rộng không sửa
  hoàn toàn cây xám bị gán thành nước.
- Lòng sông bị thắt hẹp có thể tách lõi thành nhiều phần; chọn lõi lớn nhất
  sẽ giữ lại một số đoạn sông khác. Nếu cần phân biệt nhiều nhánh, phải thử
  quy tắc chọn lõi khác trong một run riêng.
- Một đoạn nhánh gần miệng sông vẫn có thể nằm trong khoảng mở rộng `r` và
  bị chọn; không bảo đảm giữ mọi pixel của tất cả nhánh hẹp.
- Không suy luận ngoài biên ảnh. Viền ngoài được đệm không-nước, nên một
  dải sát mép ảnh được giữ một cách bảo thủ; không coi mép ảnh là bờ địa lý thật.
- Mọi ngưỡng tính bằng pixel trên ảnh hiện tại, chưa quy đổi thành mét đo thực.

Đây chỉ là **mask preview**: chưa loại candidate/descriptor, chưa đánh giá
retrieval và chưa chuyển bundle vào báo cáo Phase 02 vì phương pháp chưa chốt.
