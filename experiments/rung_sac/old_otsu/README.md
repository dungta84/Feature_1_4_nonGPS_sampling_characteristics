# Rừng Sác: báo cáo dựng trên ngưỡng Otsu cũ

Chuyển vào đây ngày 2026-11-16. Mọi báo cáo và hình trong thư mục này dựa trên database ảnh R tách tán bằng ngưỡng Otsu tính trên cả ảnh, kể cả pixel trắng NoData (ngưỡng 6,94, 331 hull, 217 đỉnh với τ_s = 20 px, R = 80 px). Số liệu của chúng không dùng lại được với database mặc định hiện nay (Otsu trên pixel hợp lệ, ngưỡng 12,99, 275 đỉnh). Nội dung giữ nguyên làm lịch sử; chỉ đường dẫn liên kết được sửa.

| File | Nội dung |
|---|---|
| [BAO_CAO.md](BAO_CAO.md), [EXPERIMENT_SUMMARY.md](EXPERIMENT_SUMMARY.md) | Báo cáo tổng hợp pipeline định vị đầu tiên |
| [COMPARE_TAU_R80.md](COMPARE_TAU_R80.md), [tau_s_80px_R_80px/REPORT.md](tau_s_80px_R_80px/REPORT.md), [tau_s_20px_R_60px/REPORT.md](tau_s_20px_R_60px/REPORT.md) | So sánh các cặp τ_s, R |
| [LOCALIZATION_R80.md](LOCALIZATION_R80.md), [FOOTPRINT_R80.md](FOOTPRINT_R80.md) | Matching và sai số tâm khung, R = 80 px |
| [LAMBDA_SWEEP.md](LAMBDA_SWEEP.md) | Quét λa / λg; quyết định giữ λg = 1, λa = 0,5 vẫn là quy tắc mặc định |
| [CROP_RETRIEVAL.md](CROP_RETRIEVAL.md), [figures/crop_retrieval_curves.png](figures/crop_retrieval_curves.png) | Truy xuất 217 ảnh nhỏ đặt tâm tại đỉnh của database cũ |

Các lượt chạy tương ứng nằm trong `experiments/rung_sac/runs/old_otsu/` (Git bỏ qua) và trong `experiments/algo_1/testing/` (giữ nguyên chỗ theo AGENTS.md). Mã và cấu hình trong `experiments/rung_sac/` vẫn dùng được: database là tham số dòng lệnh.
