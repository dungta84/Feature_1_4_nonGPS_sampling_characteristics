# Phase 05 — Candidate extraction

Paper steps: **3**. Implementation-plan mapping: **B3**.

Input: GVD/distance fields, C_k, optional prescribed boundary Γ.

Output: Candidates với x,y,type,active_region_ids,tie_residual; candidate overlay.

Acceptance: Interior ties có 3 ID gốc khác nhau, ngoài union; Γ candidates là nearest pairwise ties; kiểm tra residual và degeneracies.

Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.

Các module sẽ triển khai trong experiment sau khi chốt contract: `code/interior_candidates.py`, `code/boundary_candidates.py`, `code/candidate_validation.py`.

## Production sources hiện tại

- [uav_localization.py](../../../../python/gvd_uav/uav_localization.py): `extract_candidates; interface_candidates; stability_filter; inside_domain`.
- [voronoi_wrapper.py](../../../../python/gvd_uav/voronoi_wrapper.py): `region_voronoi_vertices`.

Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.

## Fresh reference/query integration ? 2026-10-19

Interior numerical candidates, geometric revalidation v? CC original medoids ?? n?i cho hai ?nh. Prescribed Gamma ch?a tri?n khai.

Xem [pipeline hi?n t?i](../../docs/END_TO_END_PIPELINE.md) v? [audit code/paper](../../docs/PIPELINE_CODE_AUDIT.md). C?c ghi nh?n l?ch s? ? tr?n gi? nguy?n.
