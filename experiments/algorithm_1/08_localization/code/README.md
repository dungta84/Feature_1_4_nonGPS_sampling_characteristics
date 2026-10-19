# Code — phase 08

Fresh reference + query entrypoint: `experiments/algorithm_1/run_end_to_end.py`,
reusing `run_localization`. See [guide](../../docs/END_TO_END_PIPELINE.md).

Xem [contract](../docs/CONTRACT.md) và [config](../configs/phase.json).

Script baseline hiện có: `evaluate_fixed_heading.py`, `run_pipeline_steps.py`, `run_real_image.py`, `run_crop_rotate_scale.py`, `run_uav_localization.py`, `run_voronoi_consistency.py`.

2026-10-19: `localization.py`, `evaluation.py`, `run_algorithm_1.py` và
`visualization.py` đã triển khai cho raw-128D pixel localization.
Xem [hướng dẫn và kết quả](../docs/SINGLE_CROP_LOCALIZATION.md).
Chưa có georeference; image-centre estimate được ghi rõ là extension.
