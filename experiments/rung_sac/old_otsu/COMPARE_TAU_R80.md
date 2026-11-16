# Rừng Sác — so sánh τ_s khi giữ R = 80 px

Ba lượt dùng cùng orthomosaic, lưới khoảng 0,20 m/pixel và đĩa descriptor bán kính 80 px, tương đương 16 m. Cả ba có 331 hull tán cây và 555 đỉnh GVD thô. Sau kiểm tra vùng tính descriptor, còn 365 đỉnh đầu vào cho CC medoid.

| τ_s | Descriptor 128D khác 0 | Cụm lớn nhất (đỉnh) | Pixel hợp lệ cách đại diện gần nhất ≤ 16 m | P90 khoảng cách đến đại diện gần nhất |
|---:|---:|---:|---:|---:|
| 20 px (~4 m) | 217 | 8 | 76,0% | 21,5 m |
| 40 px (~8 m) | 124 | 20 | 72,2% | 22,8 m |
| 80 px (~16 m) | 9 | 178 | 11,4% | 61,0 m |

Tỷ lệ độ phủ tính trên 1.593.768 tâm pixel hợp lệ của orthomosaic ở lưới làm việc. Với mọi ID được giữ ở cả hai cấu hình, tâm và vector 128D trùng nhau. Có 117 ID chung giữa 20 và 40 px, 6 giữa 20 và 80 px, và 5 giữa 40 và 80 px. Các chỉ số trên mô tả sự phân bố điểm tham chiếu trước khi matching.

## Tệp database

Các đường dẫn dưới đây tính từ `experiments/algo_1/testing/06_descriptor/runs/trials/rung_sac/`. Ba database đã được đọc lại, kiểm tra hash, ID và phép đổi tọa độ.

| Cặp tham số | Lượt chạy | SHA-256 của `reference_descriptors.npz` |
|---|---|---|
| [τ_s = 20 px, R = 80 px](../tau_s_20px_R_80px/config.json) | `tau_s_20px_R_80px/run/` | `6e2fa79549792945214944b76383913297bb2545d3344349b32439696069234f` |
| [τ_s = 40 px, R = 80 px](../tau_s_40px_R_80px/config.json) | `tau_s_40px_R_80px/run/` | `6f1cf73fb8d539b069cff9ef86580ee19d40ac375299f5a4c963ca553f746b46` |
| [τ_s = R = 80 px](tau_s_80px_R_80px/REPORT.md) | `tau_s_80px_R_80px/run_2/` | `7f970df93e88aa67cf03a0b7d5115c2ae661b79ff653d7dd0037c17ceaae2f6c` |

Hình phân bố điểm và thống kê độ phủ nằm trong `compare_tau_s_R_80px/run/`.

## Kích thước và số đỉnh trên 48 ảnh query

Tất cả ảnh `DJI_0282.JPG` đến `DJI_0329.JPG` có kích thước gốc **4000 × 3000 px** (W × L). Từ góc nhìn ngang `73,74°` do ExifTool tính và cao độ tương đối `69,9–70,0 m`, mô hình camera gần thẳng xuống cho vùng phủ ước tính **104,85–105,00 m × 78,64–78,75 m**. Phép tính lấy cao độ tương đối làm xấp xỉ cho khoảng cách đến bề mặt ảnh. Kích thước trên lưới 0,20 m/pixel là `524 × 393` hoặc `525 × 394 px`. [Định nghĩa Composite FOV của ExifTool](https://exiftool.org/TagNames/Composite.html)

Tâm của một đĩa bán kính 80 px phải cách mỗi mép ảnh ít nhất 80 px. Vùng đặt tâm còn `364 × 233` hoặc `365 × 234 px`. Có thể có nhiều đỉnh trong vùng đó vì các đĩa descriptor được phép chồng lên nhau. Các số dưới đây được đếm sau khi chạy pipeline tán cây và GVD trên từng query ở kích thước ước tính.

| Bước | Min–max mỗi ảnh | Trung vị mỗi ảnh | Tổng lượt đếm qua 48 ảnh |
|---|---:|---:|---:|
| Đỉnh GVD thô | 493–592 | 541,5 | 26.043 |
| Đỉnh đủ đĩa 80 px trước CC medoid | 199–268 | 244 | 11.514 |
| Descriptor khác 0 sau CC medoid, τ_s = 20 px | 16–40 | 29,5 | 1.401 |
| Descriptor khác 0 sau CC medoid, τ_s = 40 px | 1–2 | 1 | 52 |
| Descriptor khác 0 sau CC medoid, τ_s = 80 px | 1 | 1 | 48 |

Ví dụ, `DJI_0282.JPG` có 542 đỉnh thô và 224 đỉnh đủ đĩa 80 px. Sau CC medoid, ảnh này còn 33, 1 và 1 điểm lần lượt với `τ_s = 20, 40, 80 px`. Các ảnh liên tiếp có vùng phủ chồng lấn, nên tổng là số đỉnh đếm theo ảnh và có thể lặp cùng một vị trí thực địa. Chưa chạy matching với database.

CSV từng ảnh nằm trong `query_support_R_80px/run/query_support.csv` với SHA-256 `fe768e8af5b25b5b453594e6cd3368a12611fde32dacb3fe41684f9946420244`. Có 57 test đạt trên checkout sạch, gồm test Rừng Sác và các kernel Algorithm 1 liên quan.
