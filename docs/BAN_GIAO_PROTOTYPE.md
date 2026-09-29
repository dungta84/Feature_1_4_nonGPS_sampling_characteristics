# Bàn giao prototype định vị UAV theo bài Feature 4 (SABD + Voronoi vùng tán)

Người giao: Trần Anh Dũng. Người nhận: Trần Tuấn Nghĩa. Thời hạn dự kiến: 2 tuần.

Bài báo làm căn cứ: `Feature4_leaf_tree_non_GPS202609010_1.pdf`. Repo của bài Feature 1 dùng cách vector hóa khác (đa giác nhà, hàm trọng số f), không dùng chung được cho bài này.

## 1. Đầu vào và đầu ra

| | Nội dung |
|---|---|
| Input | Bản đồ tham chiếu (ảnh trực giao của khu vực, biết GSD) và một ảnh chụp từ drone, kèm thông số vận hành (độ cao, tiêu cự, cảm biến; hướng bay nếu có) |
| Output | Vị trí tâm ảnh trên bản đồ (mét và pixel), góc xoay của ảnh so với bản đồ, GSD đã dùng, độ tin cậy (tỉ số khoảng cách descriptor với điểm tốt thứ hai) |
| Nền tảng | Windows trước (MSVC 2022 + vcpkg CGAL, xem `README.md`) |

## 2. Pipeline đã tách thành các bước

Bản đồ tham chiếu có hai lớp.

| Bước | Việc làm | Mục trong bài | Code |
|---|---|---|---|
| 0 | Phân đoạn vùng cây bằng HSV: cửa sổ màu H ∈ [55°, 170°], độ bão hòa S ≥ 0,30; Φ mềm bằng hàm logistic. Nước R: vùng liên thông lớn nhất có ExG thấp, S thấp | §3, §5.2, §11.5 | `image_io.segment_rgb` với `SegmentationParams(veg_feature="hsv", region_mode="components")` |
| 1 | Tập C_k = các thành phần liên thông của mặt nạ tán, là đa giác đóng; kiểm tra hợp lệ, rời nhau từng đôi, K ≥ 3 | §5.4, Đ/n 9.1 | `canopy_regions.find_canopy_regions` |
| 2 | Sơ đồ Voronoi của các tập C_k bằng CGAL (`Segment_Delaunay_graph_2`): cạnh phân giác giữa hai vùng, đỉnh bậc 3, ô V_k | §5.4, Đ/n 9.1 | `region_voronoi.generalized_voronoi_of_regions` (C++: `cpp/generalized_voronoi_engine.cpp`) |
| 3a | Lớp Canopy: đỉnh bậc 3 x*, lọc ổn định κ > 0,1 và m > 0,5 m (Hệ quả 9.9) | §9, Đ/lý 9.6 | `uav_localization.extract_candidates` |
| 3b | Lớp River: điểm trên ranh giới tán–sông, lấy mẫu trong dải 1 m quanh ∂R ∩ ∂C, NMS 2,5 m | Đ/n 9.2 | `uav_localization.interface_candidates` |
| 4 | Descriptor SABD tại mỗi x*: R = 6 m, 4 vòng × 16 cung, chuẩn hóa ℓ1; bỏ descriptor có entropy < 0,3 | §4, §5.1, (8.8) | `uav_localization.sabd`, `pose.sabd_headings` |
| 5 | Ảnh drone: lặp lại bước 0–4 trên ảnh (GSD tính từ thông số drone); chỉ giữ x* có dist(x*, mép ảnh) ≥ ρ* + 1 m (bổ đề cửa sổ, mục 4) | §12 | `reference_map.ReferenceMap.localize` |
| 6 | Khớp: tìm góc xoay α bằng cách xoay phân hoạch θ_i → θ_i + α (lưới 5°, tinh chỉnh 0,5°), lấy điểm bản đồ có ‖Ŵ_q − Ŵ_ref‖₂ nhỏ nhất, suy ra vị trí tâm ảnh | §12, Prop. 9.5 | `pose.match_pose` |

Kết quả hiện có với đúng cấu hình trên (`run_crop_rotate_scale.py --veg hsv --regions components`, 12 mảnh cắt 30 m × 9 biến thể xoay/resize/nhiễu, mỗi ảnh phân đoạn lại độc lập, thành công khi sai số vị trí ≤ 2 m và sai số góc ≤ 10°):

| Cấu hình | Biết GSD (108 ảnh) | Không biết GSD (24 ảnh) |
|---|---|---|
| Theo bài báo | 84,3%, trung vị 0,20 m, P90 1,12 m | 70,8%, P90 38,45 m |
| + lọc entropy 0,3 | 85,2%, 0,20 m, 1,00 m | 83,3%, P90 1,17 m |
| + lọc entropy + lọc biên 1 m (mặc định prototype) | 85,2%, 0,18 m, 1,00 m | 83,3%, P90 1,17 m |

Cùng bộ ảnh test nhưng phân đoạn theo Lab (−a*, Otsu) và tách từng tán bằng watershed (`--veg lab --regions crowns`):

| Cấu hình | Biết GSD (108 ảnh) | Không biết GSD (24 ảnh) |
|---|---|---|
| Theo bài báo | 98,1%, 0,13 m, 0,56 m | 83,3%, P90 20,79 m |
| + lọc entropy 0,3 | 99,1%, 0,14 m, 0,60 m | 95,8%, P90 1,10 m |
| + lọc entropy + lọc biên 1 m | 100%, 0,14 m, 0,52 m | 100%, P90 0,95 m |

Trên ảnh Cần Giờ này, cách tách từng tán cho kết quả tốt hơn thành phần liên thông khoảng 15 điểm phần trăm: rừng khép tán làm mặt nạ HSV dính thành ít mảng lớn, nên số đỉnh Voronoi ít và thưa. Prototype vẫn để mặc định HSV + thành phần liên thông theo trao đổi ngày 29/09; đổi sang cách kia chỉ cần sửa `SegmentationParams` trong `reference_map.py`. Cần thống nhất lại ở mục 6.1.

Đây là ảnh cắt từ chính bản đồ, chưa phải ảnh bay thật, nên con số là cận trên.

Các lựa chọn bài báo chưa quy định (C_k là mảng tán hay từng tán, bộ lọc entropy, bộ lọc biên ảnh, ngưỡng HSV) đều nằm trong `README.md`, bảng "Assumptions".

## 3. Chạy thử

```bat
:: dựng bản đồ tham chiếu 2 lớp (một lần)
gvd-uav build-map --image examples\rung-ngap-man-can-gio-viviu-14.jpg --gsd 0.10 --out map_cangio

:: định vị một ảnh, GSD tính từ độ cao + tiêu cự + bề rộng cảm biến
gvd-uav localize --map map_cangio --image anh_drone.jpg --altitude 85 --focal-mm 4.386 --sensor-width-mm 6.17 --out ketqua.json --overlay ketqua.png

:: ảnh DJI: đọc RelativeAltitude và FocalLength từ XMP/EXIF
gvd-uav localize --map map_cangio --image DJI_0001.JPG --dji --canopy-height 14 --sensor-width-mm 6.17 --out ketqua.json
```

Mã thoát: 0 nếu định vị thành công, 2 nếu không có ứng viên hoặc khớp không phân biệt được (tỉ số > 0,6).

Hai điểm cần kiểm lại ở lần bay đầu:
- `RelativeAltitude` của DJI tính từ điểm cất cánh, không phải từ ngọn cây. GSD của tán = (độ cao − chiều cao cây) × bề rộng cảm biến / (tiêu cự × bề rộng ảnh). Đước ở Cần Giờ cao trung bình khoảng 14 m (Lap et al., 2021).
- Góc α trong code là góc xoay ngược chiều kim đồng hồ của ảnh so với bản đồ. Với bản đồ hướng bắc lên trên và camera nhìn thẳng xuống, đầu ảnh hướng về mũi drone, α dự kiến bằng yaw tính theo chiều kim đồng hồ từ hướng bắc. Kết quả JSON có lưu `dji_metadata` để đối chiếu dấu và độ lệch.

## 4. Ảnh test có chia Voronoi giống ảnh gốc không?

Trả lời bằng bổ đề cửa sổ (chứng minh trong `tex-examples`, mục "Does a test image carry the Voronoi diagram of the map?"):

- Đỉnh x* của bản đồ mà đĩa rỗng B̄(x*, ρ*) nằm trọn trong khung ảnh test vẫn là đỉnh của sơ đồ trên ảnh test, với cùng ρ*, cùng κ, và margin không giảm.
- Phép xoay và đổi tỉ lệ không làm thay đổi sơ đồ (Voronoi bất biến qua phép đồng dạng).
- Đỉnh mới chỉ xuất hiện ở gần mép khung, hoặc khi khung cắt một vùng thành nhiều mảnh.
- Phần sai lệch còn lại đến từ việc phân đoạn lại ảnh test, và Định lý 9.6 chặn độ dịch bởi 16√2·δ/(3κ).

Kiểm chứng trên ảnh Cần Giờ (`examples/run_voronoi_consistency.py`):
- Cắt hình học chính xác: 1219/1219 đỉnh thỏa điều kiện được tìm lại đúng.
- Ảnh test thật (xoay, resize, phân đoạn lại): 83,6% đỉnh vùng lõi được tìm lại trong phạm vi 1 m. Ở vùng lõi, 74,5% đỉnh của ảnh test khớp với đỉnh bản đồ; ở sát mép chỉ 35,1%. Đây là lý do có bộ lọc ở bước 5.

## 5. Kế hoạch 2 tuần

| Tuần | Việc | Kết quả cần nộp |
|---|---|---|
| 1 | Build trên Windows theo `README.md`; chạy `pytest` (57 test); đọc §5.4, §9, §12 của bài và đối chiếu với bảng ở mục 2; chạy `run_pipeline_steps.py`, `run_crop_rotate_scale.py --veg hsv --regions components` | Log test và log thí nghiệm trên máy Windows; danh sách chỗ chưa hiểu trong bài |
| 1 | Chỉnh ngưỡng HSV trên ít nhất 3 ảnh khác nhau của Cần Giờ (khác giờ chụp, khác mực nước) | Bảng IoU giữa mặt nạ HSV và mặt nạ vẽ tay |
| 2 | Khi có ảnh bay thật: dựng bản đồ tham chiếu từ orthomosaic, định vị từng ảnh bằng `gvd-uav localize --dji`, so với tọa độ GPS/RTK của ảnh | Bảng MedErr, P90Err, tỉ lệ ≤ 2 m / 5 m / 10 m (§13.5) |
| 2 | Hiệu chỉnh quy ước hướng (α so với yaw) và chiều cao tán từ vài ảnh đầu | Hằng số hiệu chỉnh và cách tính |

## 6. Việc cần thầy An hoặc anh Dũng quyết

1. C_k là mảng tán liền khối (đang dùng theo trao đổi ngày 29/09) hay từng tán. Số liệu ở mục 2 nghiêng về từng tán (100% so với 85,2%). Chú thích 1 của bài ("K … not related to one given in Definition 3.1") nghiêng về mảng tán; trong rừng đước khép tán, cách tách từng tán bằng watershed cho ranh giới giả.
2. Định nghĩa 9.1 nên thêm điều kiện x ∉ ⋃C_k (ρ* > 0) như Định lý 9.6 đã dùng.
3. κ(x*) trong (9.4) phụ thuộc thứ tự bộ ba (i, j, ℓ); code dùng giá trị lớn nhất theo mọi thứ tự.
4. Ký hiệu C đang dùng chung cho vùng tán C_k và ô bán kính–góc C_i(x*).
