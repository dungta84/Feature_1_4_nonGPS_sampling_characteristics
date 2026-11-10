# core — hướng dẫn sử dụng

Code dùng chung của Algorithm 1 (định vị UAV bằng GVD + descriptor tích phân 128D).
Chuyển ra khỏi `experiments/algo_1/` ngày 2026-11-09. Mọi lệnh chạy **từ repository root**
bằng `.venv312/Scripts/python.exe`; không đặt `PYTHONPATH`.

## 1. Pipeline trong một lệnh

Một ảnh reference R và một ảnh query:

```powershell
.venv312/Scripts/python.exe -B -m core.run_end_to_end --reference examples/R.png --query data/q001.png --tau-s 80 --radius 80
```

Không có query thật thì cắt query từ R (có sẵn ground truth):

```powershell
.venv312/Scripts/python.exe -B -m core.run_end_to_end --reference examples/R.png --crop 400 300 512 512
```

Tham số: `--tau-s` (ngưỡng gộp candidate, px), `--radius` (bán kính descriptor R, px),
`--lambda-g 1 --lambda-a 0.5` (trọng số khối hình học / màu), `--top-k`, `--gsd` (m/px, chỉ ghi lại).
Mặc định `tau_s = R = 60`. Output: `experiments/algo_1/testing/08_localization/runs/run_end_to_end*/`.

## 2. Một ảnh R lớn + nhiều query nhỏ

Dựng database của R **một lần**, rồi định vị từng query:

```powershell
.venv312/Scripts/python.exe -B -m core.run_pipeline --image examples/R.png --tau-s 80 --radii 80
```

Database nằm ở `<run>/06_descriptor/tau_80/R_80/database/` (in ra cuối lệnh).

```python
from pathlib import Path
from core.common import read_json
from core.run_localization import run_localization

db = 'experiments/algo_1/testing/07_matching/runs/trials/<run>/06_descriptor/tau_80/R_80/database'
for q in sorted(Path('data/queries').glob('*.png')):
    gt = q.with_suffix('.json')  # tùy chọn: {"x0": 120, "y0": 340, "width": 233, "height": 299}
    out = run_localization(database=db, query=q, lambda_g=1.0, lambda_a=0.5,
                           drop_zero_descriptors=True,
                           ground_truth=gt if gt.exists() else None)
    s = read_json(out/'summary.json')
    p = s['prediction']
    print(q.name, s['status'],
          p and p['image_center_extension']['reference_px_upper_left'],
          s['evaluation'].get('image_center_error_px'))
```

`drop_zero_descriptors=True` (CLI `--drop-zero-descriptors`) bỏ các descriptor toàn 0 — đĩa bán kính R
không có pixel cây (đường, mái nhà, nước) — ở **cả reference và query** trước khi khớp. Các vector 0 giống hệt
nhau nên khoảng cách 0 và gây hòa tuyệt đối. Số dòng bị bỏ ghi trong `summary.json` → `zero_descriptors_dropped`.
Mặc định tắt. Nên bật khi R nhỏ (ví dụ 20 px).

Batch có sẵn cho dataset dạng Can Gio (CSV `metadata/queries.csv`):
`experiments/algo_1/code/run_can_gio_dataset.py`.

## 3. Đọc kết quả (`summary.json`)

| Trường | Ý nghĩa |
|---|---|
| `status` | `matched`, hoặc lỗi như `no_query_candidates` |
| `prediction.candidate` | Cặp candidate query ↔ reference thắng, `distance` |
| `prediction.image_center_extension.reference_px_upper_left` | **Vị trí tâm ảnh query trên R** (px, gốc trên-trái) |
| `evaluation.image_center_error_px` | Sai số tâm ảnh so với ground truth (px); × GSD để ra mét |
| `evaluation.candidate_error_px` | Sai số riêng của candidate được khớp |

Ground truth chỉ được đọc **sau khi** prediction đã lưu; nó không tham gia suy luận.

## 4. Gọi từng bước trong Python

| Bước (paper) | Hàm |
|---|---|
| Ảnh → crown → GVD candidates → gộp tau_s | `core.run_candidates.run_candidates` |
| Descriptor S = W_geom ⊕ W_app (4 vòng × 16 sector) | `core.descriptor.compute_integral_descriptor`, `core.run_descriptor.run_sweep` |
| Lưu / đọc database | `core.database.write_database`, `load_database` |
| argmin D_W | `core.matching.rank_candidates(query, reference, query_ids=..., reference_ids=..., lambda_g=..., lambda_a=..., query_config=..., reference_config=...)` |
| Top-K cho database lớn | `core.recall.top_matches(query, reference, lambda_g=..., lambda_a=..., query_config=..., reference_config=..., top_k=5)` trả `(reference_rows, distances)`; khoảng cách trùng với `weighted_distances`, không dựng bảng mọi cặp |
| K vị trí khác nhau của một ảnh | `core.recall.distinct_ranked(positions, distances, min_separation, limit)` |
| Recall@K mức ảnh | `core.recall.recall_at_k(errors, ks=(1, 5, 10), thresholds=(10, 20, 50))`; `errors` là sai số của các dự đoán đã xếp hạng cho từng ảnh |
| Vị trí | `core.localization.localize_match(winner, query_centers, reference_centers, query_size_wh, reference_size_wh)` |
| Sai số | `core.evaluation.evaluate_crop(prediction, ground_truth, query_size_wh, reference_size_wh)` |

## 5. Giới hạn cần nhớ

- Kết quả là **pixel trên R**, chưa có biến đổi bản đồ T_j (GPS/UTM).
- Giả định query **cùng scale, không xoay** so với R. Query khác GSD/heading cho sai số lớn.
- Chỉ có candidate order-3 bên trong; candidate trên biên Γ (bờ sông) chưa nằm trong pipeline.
- Query cắt từ chính R không chứng minh độ chính xác bay thật.

## 6. Thêm code vào core

Chỉ thêm module được ít nhất 2 project import (`experiments/algo_1`, `experiments/ref_query`,
`experiments/rung_sac`, `experiments/hcmut_feature 4`) và có test. Test nằm ở `core/tests/` và `experiments/algo_1/tests/`:

```powershell
.venv312/Scripts/python.exe -B experiments/run_tests.py core/tests experiments/algo_1/tests
```

Phụ thuộc: `gvd_uav` (production) và `experiments.trials.overlap_resolution`
(`load_geometries`, `family_report`, dùng trong `filter`, `run_candidates`).
Sửa module mà HCMUT dùng thì phải cập nhật `experiments/hcmut_feature 4/configs/algo_1_relocation.json`.
