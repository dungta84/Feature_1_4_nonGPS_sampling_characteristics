# So sánh sông / cây lần đầu — 2026-11-01

## Kết luận hiện tại

Đã hoàn tất so sánh tự động hai lớp ở độ phân giải gốc. Random Walker giảm
các khoảng rỗng bị coi là sông trong tán xanh đậm và cho vùng phân lớp liên
tục hơn Lab/Otsu. Tuy nhiên, **chưa đủ cơ sở chốt mask để loại descriptor**:
cây xám/thưa vẫn có vùng bị gán sông; biên được làm trơn có thể tràn qua mép
tán hoặc ăn vào mặt nước. Không có ground truth để xác nhận phương pháp tốt
hơn về độ chính xác ngữ nghĩa.

Kết quả hiện tại giữ ở nghiên cứu, chưa chuyển vào Phase 02 báo cáo chính.

## Input, cấu hình và nguồn

- Ảnh: `examples/rung-ngap-man-can-gio-viviu-14.jpg`, RGB 876 × 1095, 959.220 pixel.
- SHA-256: `a887e13365ee9d3366bf62581de5f28232bd6be6414cb72556c2a3646b349589`.
- Tọa độ: gốc trên trái, x = cột, y = hàng. Mask cùng lưới với ảnh; không resize.
- Diện tích báo cáo bằng pixel hoặc %, không phải diện tích khảo sát địa lý.
  GSD 0,1 m/px chỉ là giả định để gọi baseline hiện có với cùng tham số vật lý.
- Môi trường: Python 3.12.13, NumPy 2.5.3, SciPy 1.18.1, scikit-image 0.26.0,
  Pillow 12.3.0, Matplotlib 3.11.2; không cài thêm package.
- Các seed được sinh theo tiêu chí màu đã khai báo, không chọn tay vị trí trên ảnh.
  Hộp phóng to chỉ dùng để xem kết quả, không tham gia suy luận.

[Random Walker trong tài liệu scikit-image](https://scikit-image.org/docs/0.26.x/api/skimage.segmentation.html#skimage.segmentation.random_walker)
hỗ trợ phân vùng ảnh nhiều kênh từ các marker. Ở đây marker tự sinh: cây nằm
trong canopy và độ xanh Lab > Otsu + 2, co 2 px; nước ngoài canopy, ExG < 0,05,
S < 0,45, V > 0,25, co 3 px. ExG dùng trường chromatic ExG đã làm mượt của
baseline; HSV lấy từ RGB gốc. Giữ seed ở mọi component, không chỉ component lớn nhất.

Lab làm mượt sigma 1 px, chia kênh theo `[100,128,128]`, beta 130, solver `cg_j`.
Ngưỡng điểm nước 0,5. Giá trị 0,4–0,6 được đánh dấu vàng trong hình chẩn đoán,
không tạo lớp thứ ba. Điểm lan nhãn không phải xác suất ngữ nghĩa đã hiệu chuẩn.

## Lịch sử thử và điều chỉnh số học

| Run | Trạng thái | Ghi chú |
|---|---|---|
| `outputs/run` | Thất bại được giữ lại | Tolerance solver 0,001 phát cảnh báo xác suất ngoài `[0,1]`; không tạo completion manifest |
| `outputs/run_2` | Tính toán thành công | Siết tolerance solver xuống 0,000001; kiểm tra mask và PNG thành công |
| `outputs/run_3` | Tính toán thành công | Cùng tham số và kết quả pixel như run_2; bổ sung snapshot nguồn để bảo toàn khả năng truy vết |
| `outputs/run_4` | Bundle hiện tại | Giữ nguyên segmentation, đóng băng phiên bản công cụ chuyển run có cập nhật link README; kết quả array giống run_2/run_3 |

Ngưỡng kiểm tra sai số xác suất vẫn là 0,001; các lệch nhỏ trong miền tolerance
được giới hạn về `[0,1]`, còn cảnh báo solver hoặc xác suất ngoài tolerance làm
run thất bại. Không có fallback âm thầm sang baseline.

Các run thành công chưa được chọn làm phương pháp chính. Snapshot nguồn,
config, manifest và trạng thái worktree có thay đổi được lưu cùng bundle;
Git HEAD lúc chạy là `8b831a51`, không phải tuyên bố các source mới đã nằm trong HEAD đó.

## Số liệu quan sát

| Phương pháp | Pixel sông | Pixel cây | Sông (%) | Cây (%) |
|---|---:|---:|---:|---:|
| Lab/Otsu, nền còn lại ép thành sông | 452.441 | 506.779 | 47,168 | 52,832 |
| Random Walker, seed tự sinh | 354.301 | 604.919 | 36,936 | 63,064 |

- Hai phương pháp khác nhãn tại **99.366 pixel**; đây không phải số pixel sửa đúng.
- Seed sông: **234.705**; seed cây: **431.424**. Điểm số 0,4–0,6: **32.179 pixel**.
- Mask nước legacy: **221.809 pixel**, chồng với canopy tại **1.515 pixel** sau
  bước lấp lỗ; **232.147 pixel** không thuộc canopy hoặc nước legacy. Vì vậy,
  không dùng hai mask legacy như thể đã là phân lớp hai lớp hoàn chỉnh.
- Run_4: baseline **0,906 s**, tạo marker **0,358 s**, Random Walker **3,367 s**;
  tổng segmentation **4,631 s** và toàn lượt gồm xuất hình/kiểm tra **8,673 s**.
  Đây là thời gian một lượt trên máy hiện tại, không phải benchmark hiệu năng.

## Kiểm tra hình

Đã mở trực tiếp bộ hình run_2; các array của run_3/run_4 được xác minh giống hệt.
Các liên kết sau trỏ đến bundle hiện tại: [hình so sánh](../outputs/run_4/figures/comparison.png),
[các vùng phóng to](../outputs/run_4/figures/detail_comparison.png) và
[seed / score / vùng khó phân biệt](../outputs/run_4/figures/seeds_probability_uncertainty.png).

| Vùng | Nhận xét trực quan |
|---|---|
| Tán xanh đậm, bóng tối | Random Walker lấp phần lớn lỗ nhỏ mà baseline gán sông; một số lỗ có thể là khe thực nên không mặc định mọi thay đổi đều đúng |
| Cây xám/thưa phía trên giữa | Cả hai còn gán nhiều tán xám thành sông; Random Walker nối các cụm theo màu nhưng bỏ sót cây có màu giống nước |
| Bùn và bờ phía dưới phải | Bùn trống vẫn mang nhãn sông theo ràng buộc hai lớp; không thể coi đây là mask chỉ chứa mặt nước |
| Thuyền, vệt sóng, mép sông phải | Thuyền/vệt sóng chủ yếu đi vào lớp sông; một dải mặt nước sát mép phải bị Random Walker lan nhãn cây |
| Cây nhỏ, kênh hẹp phía dưới | Có giữ được các cụm cây xanh nhỏ; một số cụm bị nối và kênh hẹp bị thu hẹp do lan nhãn |

Chất lượng hai lớp trên RGB còn bị giới hạn ở cây chết/xám, vùng tán lẫn nước
và vật thể ngoài hai lớp. Chưa đo IoU, precision/recall hay độ chính xác định vị.
Chưa dùng mask để sửa compact sets, GVD, candidate, descriptor hoặc matching.

## Validation và bước sau

Tests tập trung bao phủ cảnh cây xanh trên nước nâu có đảo cây nhỏ, seed ở
nhiều component, thiếu seed, ảnh/config lỗi, solver cảnh báo/xác suất sai,
ảnh đã có seed kín, xuất PNG gốc độ phân giải, snapshot nguồn, không ghi đè,
bảo toàn byte khi chuyển run và từ chối artifact bị sửa.

Run regression cuối (`outputs/regression_2/`) chạy **335 tests: 332 pass,
3 fail**, 39,33 giây. Toàn bộ **29 tests nghiên cứu đều pass**; ba lỗi đều
thuộc suite gốc. Có 9 cảnh báo deprecation NumPy/scikit-image từ baseline
hiện có, không có cảnh báo solver trong các run ảnh thật thành công. Lượt
kiểm thử tập trung cuối (`outputs/tests_4/`) pass **29/29**, 2,94 giây, sau
khi kiểm tra thêm việc cập nhật README khi chuyển kết quả.

Audit độc lập cuối (`outputs/verification_2/verification.json`) xác minh **32 hash
artifact, 7 hash nguồn thực thi**, snapshot nguồn, hash ảnh gốc và toàn bộ
array của run_2/run_3/run_4 giống nhau bit-for-bit. Điều này xác nhận khả năng
tái lập trên môi trường hiện tại, không xác nhận nhãn ngữ nghĩa đúng.

Regression của repository còn ba lỗi do đường dẫn cũ đã thiếu trước nhiệm vụ:
hai test fixed-heading cần `08_localization/code/evaluate_fixed_heading.py`,
một test query CLI cần `01_input/code/generate_query.py`. Chạy riêng ba test
gốc, không import nghiên cứu mới, vẫn tái hiện ba `FileNotFoundError`.
Giữ nguyên thay đổi tổ chức workspace có sẵn; không sửa các test/đường dẫn đó
trong nhiệm vụ segmentation. Log đầy đủ nằm trong `outputs/regression*` và
`outputs/baseline_confirmation/`.

Trước khi chốt, cần xem lại nhãn cây xám và biên nước; nếu mở rộng nghiên cứu,
có thể thử đặc trưng texture hoặc một phương pháp khác trong run riêng. Đây
là đề xuất nghiên cứu tiếp, chưa được thêm vào pipeline trong lần triển khai này.
Chỉ chuyển bundle đã được chốt bằng `publish_result`; tách việc chọn kết quả
báo cáo khỏi việc tích hợp bộ lọc descriptor vào pipeline.
