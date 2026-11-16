# Kết quả database Rừng Sác với τ_s = R = 80 px

Lượt `run_2` ngày 2026-11-06 dùng toàn bộ `Rung_Sac_demo.png` kích thước `11183 × 36644`. Lưới làm việc `1159 × 3798` có 1.593.768 pixel hợp lệ và khoảng cách lấy mẫu khoảng 0,20 m/pixel. Mỗi tham số 80 px tương đương khoảng 16 m. Build mất 159,6 giây trên checkout sạch của `f1b31cef` với Python 3.12.

| Bước | Số lượng |
|---|---:|
| Convex hull tán cây | 331 |
| Đỉnh GVD bậc ba sau hợp nhất ba lưới | 555 |
| Đỉnh bị loại do đĩa descriptor chạm NoData | 168 |
| Đỉnh bị loại do đĩa descriptor vượt mép ảnh | 22 |
| Đỉnh đủ vùng tính descriptor trước khi gom cụm | 365 |
| Điểm đại diện CC medoid | 9 |
| Descriptor 128D khác 0 | 9 |

Ngưỡng gom cụm 80 px giảm 365 ứng viên hợp lệ xuống 9 điểm đại diện. Cụm lớn nhất có 178 đỉnh. Có 5 cụm có đường kính vượt ngưỡng do các đỉnh nối tiếp nhau qua nhiều cặp lân cận. Đây là số lượng đại diện của cấu hình này trên bản đồ tham chiếu.

Database được đọc lại bằng bộ nạp Algorithm 1. ID trong NPZ khớp với bảng tọa độ WGS 84. Sai số số học khi đổi qua lại giữa pixel gốc và WGS 84 tối đa `3,53 × 10⁻⁸` pixel. Chạy 56 test trên checkout sạch, gồm test Rừng Sác và các hàm Algorithm 1 được tái sử dụng.

Lượt chạy nằm tại `experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/tau_s_80px_R_80px/run_2/`. Tệp `summary.json` ghi thời gian từng bước và phiên bản thư viện.

| Tệp | SHA-256 |
|---|---|
| `Rung_Sac_demo.png` | `214f2c04cdd1427552d2b88688379e6ba7942e3bd93f58b33c73e6b316b571f5` |
| `database/reference_descriptors.npz` | `7f970df93e88aa67cf03a0b7d5115c2ae661b79ff653d7dd0037c17ceaae2f6c` |
| `database/reference_candidates.csv` | `93b5082d2266ef63c103f3624102d02963cd1e8279c918a8e578c0235641b216` |
| `database/metadata.json` | `3467234cdd18fbc610b4b691dbb6586537b9bc84cee5859f0d45fea94e919390` |
| `candidate_coordinates.csv` | `b772db81399d18c3e5c42e62cad158a8a1c0eea06db2997fe8b8d07dbe2f59a0` |
