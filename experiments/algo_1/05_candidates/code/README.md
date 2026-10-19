# Code — phase 05

Xem [contract](../docs/CONTRACT.md) và [config](../configs/phase.json).

Chưa có script độc lập thực thi Algorithm 1 cho phase này.

Tên file dự kiến: `interior_candidates.py`, `boundary_candidates.py`, `candidate_validation.py`. Đây là vị trí triển khai tiếp, không phải file đã hoàn thành.

## Experimental Spatial NMS (2026-10-15)

`spatial_nms.py` implements deterministic geometric priority and greedy spatial
suppression without a dense distance matrix. `run_spatial_nms.py` compares it
against the unchanged `filter_candidates.py` CC + medoid baseline.

Run from the repository root:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_05_candidates.code.run_spatial_nms
```

See [SPATIAL_NMS.md](../docs/SPATIAL_NMS.md) for measured results, tolerances,
tests, exact output links and limitations. No production or Phase 06 changes.

## Reusable flow (2026-10-18)

Use `run_hull_distance_candidates.py` for RGB, saved hulls or cached raw vertices.
`hull_distance_candidates.union_candidates()` is shared by full-image and crop runs.
Use `experiments.algorithm_1.run_pipeline` to sweep tau/R and build databases.
Geometry validation now lives in Phase04 `code/geometry.py`.
[Commands and migration](../../docs/REUSABLE_PIPELINE.md).
