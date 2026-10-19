> **Phase 08: Map position và evaluation.** 2026-10-19: [raw-128D single-crop pixel localization](docs/SINGLE_CROP_LOCALIZATION.md) đã triển khai và chạy với query candidates phát hiện độc lập. Xem [contract](docs/CONTRACT.md), [code](code/), [config](configs/phase.json) và [phase index](../README.md). Chưa có georeferenced/flight validation.

Để bắt đầu bằng reference RGB và crop/query thay vì database có sẵn, dùng
[end-to-end pipeline](../docs/END_TO_END_PIPELINE.md). Crop giữa ảnh 233×299
đã chạy với database mới từ RGB; sai số thực tế 193.398 px được giữ trong báo cáo.

Runner mới: `code/run_algorithm_1.py`; config:
`configs/single_crop_tau60_R60.json`. Luồng trả candidate reference theo paper
và tâm ảnh như extension riêng. Các script trong bảng bên dưới là baseline legacy.

# UAV / pipeline experiments

`code/` chứa các script thử nghiệm trước đây nằm trong `examples/`. Ảnh nguồn vẫn ở `../../../examples/`.

| Script | Output mới mặc định |
|---|---|
| `code/evaluate_fixed_heading.py` | `../testing/phase_08_localization/runs/fixed_heading/<run_id>/` |
| `code/run_pipeline_steps.py` | `../testing/phase_08_localization/runs/pipeline_steps/<run_id>/` |
| `code/run_real_image.py` | `../testing/phase_08_localization/runs/real_image/<run_id>/` |
| `code/run_crop_rotate_scale.py` | `../testing/phase_08_localization/runs/crop_rotate_scale[_<veg>_<regions>]/<run_id>/` |
| `code/run_uav_localization.py` | `../testing/phase_08_localization/runs/synthetic_localization/<run_id>/` |
| `code/run_voronoi_consistency.py` | `../testing/phase_08_localization/runs/voronoi_consistency/<run_id>/` |
| `code/generate_query.py` | Đường dẫn `--out` do người chạy chọn dưới `experiments/` |

Ví dụ từ repository root:

```powershell
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/phase_08_localization/code/evaluate_fixed_heading.py
.\.venv312\Scripts\python.exe -B experiments/algorithm_1/phase_08_localization/code/run_pipeline_steps.py
```

Các kết quả đã có được chuyển nguyên nội dung vào [results](../testing/phase_08_localization/results): `output*` và `fixed_heading*`. Bộ LaTeX gồm nguồn, bảng, hình và PDF nằm ở [tex-examples](tex-examples/README.md); generator đọc archive trong `results/`. Không chạy generator vào báo cáo lịch sử để ghi đè: nếu cần báo cáo mới, sao chép bộ nguồn vào một lượt mới rồi cập nhật nguồn dữ liệu cho lượt đó.

Đây là các thử nghiệm trên dữ liệu hiện có, gồm cả same-image crops; kết quả không thiết lập độ chính xác bay thực tế. Thuật toán production giữ nguyên trong lần gom thư mục này.

Query preparation script: [phase 01/generate_query.py](../phase_01_input/code/generate_query.py). To?n b? script hi?n c? ? ??y l? baseline/evaluation xuy?n nhi?u phase.
