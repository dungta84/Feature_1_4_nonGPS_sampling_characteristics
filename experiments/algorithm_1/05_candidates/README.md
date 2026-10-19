# Phase 05 — Candidate extraction

2026-10-18: [Reusable phases 01-07, tau/R sweeps and configurable crop](../docs/REUSABLE_PIPELINE.md).

> **Phase 05: Candidate extraction.** Xem [contract](docs/CONTRACT.md), [code](code/), [config](configs/phase.json) và [phase index](../README.md). Algorithm 1 chưa được triển khai; script hiện có là baseline legacy.

Mỗi lượt mới vào `../testing/phase_05_candidates/runs/<run_id>/`; không ghi đè archive.

Thử nghiệm được yêu cầu 2026-10-14: [Lab/Otsu crowns → convex hull → EDT → Voronoi](docs/LAB_HULL_EDT.md).

Lọc 173 candidate gốc tại **20/40/60/120 px**: [cách gom cụm, medoid và bảng so sánh](docs/CANDIDATE_CLUSTERING.md).

Thử nghiệm thay thế, giữ nguyên CC + medoid: [Quality-aware Spatial NMS](docs/SPATIAL_NMS.md).
So sánh cùng 173 input hợp lệ: tại 60 px, CC giữ 40 điểm, NMS giữ 70 điểm;
chưa đánh giá descriptor hoặc độ chính xác định vị.

Sinh candidate **giữ convex hull, bỏ EDT, chưa lọc tau_s/NMS**:
[HULL_NO_EDT.md](docs/HULL_NO_EDT.md). Kết quả hiện tại: 171 candidate nghiệm số;
CGAL hiện tại không hỗ trợ trực tiếp các hull còn giao nhau.
