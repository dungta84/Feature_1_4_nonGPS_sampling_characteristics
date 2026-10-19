# Phase 04 — Generalized Voronoi

Paper steps: **2**. Implementation-plan mapping: **B2**.

Input: C_k và Ω; các pieces phải được nhóm theo ID cha.

Output: Distances/lower envelope, V_k, bisectors, ownership-consistency figures/metrics.

Acceptance: Khoảng cách tới set, không tới centroid; convex pieces không thành sites độc lập; tolerances được ghi rõ.

Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.

Các module sẽ triển khai trong experiment sau khi chốt contract: `code/generalized_voronoi.py`, `code/validate_ownership.py`.

## Production sources hiện tại

- [region_voronoi.py](../../../../python/gvd_uav/region_voronoi.py): `generalized_voronoi_of_regions; RegionVoronoiDiagram`.
- [voronoi_wrapper.py](../../../../python/gvd_uav/voronoi_wrapper.py): `region_voronoi_vertices`.

Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.

## Fresh reference/query integration ? 2026-10-19

Lu?ng pixel d?ng sampled nearest-hull ownership v? continuous distance refinement. Ch?a certified complete GVD/cells; kh?ng ??i native geometry.

Xem [pipeline hi?n t?i](../../docs/END_TO_END_PIPELINE.md) v? [audit code/paper](../../docs/PIPELINE_CODE_AUDIT.md). C?c ghi nh?n l?ch s? ? tr?n gi? nguy?n.
