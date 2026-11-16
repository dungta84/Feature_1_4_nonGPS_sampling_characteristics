# Rừng Sác — quét tỉ lệ trọng số λa / λg của D_W

Chạy ngày 2026-11-12 trên 48 ảnh DJI, R = 80 px, hai database τ_s = 20 px (217 điểm) và 40 px (124 điểm), bốn hướng xoay. Script: [lambda_sweep.py](../old_pipeline/lambda_sweep.py).

Chỉ tỉ lệ r = λa / λg ảnh hưởng tới argmin D_W. Nhân cả hai trọng số với cùng một hằng số không đổi kết quả, nên giữ λg = 1 và quét r trên 33 giá trị log từ 10⁻⁴ đến 10⁴, thêm r = 0 (chỉ hình học), r = ∞ (chỉ bề ngoài) và r = 0,5 (hiện tại). Descriptor query được tính một lần. Ở r = 0,5 script tái tạo đúng sai số từng ảnh của lượt `08_localization/runs/trials/rung_sac/run` (sai lệch ≤ 1e-6 m).

**Lưu ý phương pháp.** Sweep đọc GPS cho mọi giá trị r, nên dòng "tốt nhất trong mẫu" là lạc quan. Có hai ước lượng không dùng nhãn của ảnh đang chấm:

- **Leave-one-out**: chọn r trên 47 ảnh còn lại (ưu tiên Success@50, rồi @20, @10, rồi median), chấm ảnh bị giữ lại.
- **Cân bằng không dùng GPS**: r = median‖ΔW_geom‖² / median‖ΔW_app‖² trên mọi cặp query–reference.

## Kết quả (số ảnh trên 48, sai số proxy đến GPS camera)

| τ_s | Cấu hình | r | @10 m | @20 m | @50 m | Median (m) | P90 (m) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 20 px | chỉ hình học | 0 | 0 | 4 | 10 | 186,4 | 399,5 |
| 20 px | **hiện tại** | 0,5 | 1 | 6 | 16 | 95,2 | 399,5 |
| 20 px | tốt nhất trong mẫu | 0,56 | 2 | 8 | 18 | 89,8 | 395,4 |
| 20 px | cân bằng không GPS | 1,21 | 1 | 7 | 18 | 98,7 | 399,5 |
| 20 px | leave-one-out | 0,56–1 | 2 | 7 | 16 | 95,2 | 395,4 |
| 20 px | chỉ bề ngoài | ∞ | 0 | 1 | 11 | 233,0 | 554,7 |
| 40 px | chỉ hình học | 0 | 0 | 2 | 7 | 261,8 | 561,5 |
| 40 px | **hiện tại** | 0,5 | 0 | 2 | 7 | 234,8 | 561,5 |
| 40 px | tốt nhất trong mẫu | 1,78 | 1 | 2 | 10 | 219,7 | 512,2 |
| 40 px | cân bằng không GPS | 1,20 | 1 | 3 | 10 | 224,9 | 512,2 |
| 40 px | leave-one-out | 1–1,78 | 0 | 1 | 9 | 224,9 | 529,5 |
| 40 px | chỉ bề ngoài | ∞ | 0 | 0 | 4 | 240,5 | 525,5 |

**Quyết định (2026-11-12):** giữ λg = 1, λa = 0,5 trong `localization_R80.json`. Các tỉ lệ khác không vượt rõ cấu hình này khi chọn bằng leave-one-out.

## So sánh đầy đủ ở τ_s = 20 px, R = 80 px

Bảng kết quả của lượt `08_localization/runs/trials/rung_sac/run` (ghi `weights = [1.0, 0.5]` theo thứ tự `[λg, λa]`) trùng với dòng r = 0,5. Dòng r = 2 là trọng số đảo ngược λg = 0,5, λa = 1. Sai số tính bằng mét.

| Cấu hình | r | ≤10 m | ≤20 m | ≤50 m | Trung bình | Trung vị | P90 | Nhỏ nhất | Lớn nhất |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Chỉ hình học | 0 | 0 | 4 | 10 | 204,14 | 186,43 | 399,48 | 11,25 (DJI_0284) | 576,74 (DJI_0282) |
| **λg = 1, λa = 0,5 (hiện tại)** | 0,5 | 1 | 6 | 16 | 155,29 | 95,23 | 399,48 | 5,71 (DJI_0287) | 499,06 (DJI_0288) |
| Tốt nhất trong mẫu | 0,56 | 2 | 8 | 18 | 146,34 | 89,84 | 395,42 | 5,71 (DJI_0287) | 499,06 (DJI_0288) |
| λg = λa | 1 | 2 | 7 | 18 | 156,72 | 93,98 | 395,12 | 5,71 (DJI_0287) | 525,91 (DJI_0290) |
| Cân bằng không GPS | 1,21 | 1 | 7 | 18 | 160,14 | 98,72 | 399,48 | 5,71 (DJI_0287) | 525,91 (DJI_0290) |
| **λg = 0,5, λa = 1 (đảo ngược)** | 2 | 0 | 6 | 15 | 183,62 | 122,33 | 410,29 | 10,07 (DJI_0304) | 549,21 (DJI_0318) |
| Leave-one-out | 0,56–1 | 2 | 7 | 16 | 152,15 | 95,23 | 395,42 | 5,71 (DJI_0287) | 499,06 (DJI_0288) |
| Chỉ bề ngoài | ∞ | 0 | 1 | 11 | 261,79 | 233,01 | 554,69 | 14,94 (DJI_0286) | 600,35 (DJI_0329) |

Đảo ngược trọng số làm kết quả kém hơn cấu hình hiện tại: mất ảnh duy nhất dưới 10 m, giảm một ảnh ở 50 m, trung vị tăng từ 95,23 m lên 122,33 m.

## Nhận xét

- Kết hợp hai khối tốt hơn rõ so với chỉ dùng một khối: với τ_s = 20 px, Success@50 là 10 (chỉ hình học) và 11 (chỉ bề ngoài) so với 16–18 khi kết hợp.
- Hai khối có độ lớn gần nhau trên dữ liệu này (median bình phương khoảng cách 137 352 với hình học và 113 122 với bề ngoài khi τ_s = 20 px). Vì vậy r = 0,5 thực sự nghiêng về hình học khoảng 2 : 1.
- Vùng tốt nằm khoảng r ≈ 0,5–1,8. Mức cải thiện tối đa là 2–3 ảnh trên 48. Leave-one-out cho τ_s = 20 px gần như bằng hiện tại (16/48 @50 m), nên mức tăng trong mẫu chưa vượt nhiễu của 48 ảnh.
- Tỉ lệ cân bằng không dùng GPS (r ≈ 1,2) là lựa chọn có cơ sở, không phụ thuộc nhãn test. Nó cho 18/48 và 10/48 @50 m, ngang mức tốt nhất trong mẫu.
- Trọng số không phải nút thắt chính: kể cả ở r tốt nhất, median sai số vẫn ~90 m với τ_s = 20 px. Muốn tăng độ chính xác đáng kể cần xem phần ứng viên, descriptor hoặc tỉ lệ query.

## Đầu ra

`experiments/algo_1/testing/08_localization/runs/trials/rung_sac/lambda_sweep/run_3/` chứa `sweep.csv` (mọi r, kèm trung bình, nhỏ nhất, lớn nhất), `per_query.csv` (sai số từng ảnh ở r hiện tại, đảo ngược, cân bằng, tốt nhất và leave-one-out), `summary.json` và `success_vs_ratio.png`.
