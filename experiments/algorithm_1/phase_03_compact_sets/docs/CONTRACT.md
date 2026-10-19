# Phase 03 — Compact sets C_k

Paper steps: **1**. Implementation-plan mapping: **B1 (regions)**.

Input: Labels/masks từ phase 02 và observation domain Ω.

Output: C_k theo ID gốc, labels sau xử lý, compact-set GeoJSON và topology report.

Acceptance: Nonempty compact sets; ID gốc được giữ; báo cáo holes/components/separation và diện tích bị đổi.

Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.

Các module sẽ triển khai trong experiment sau khi chốt contract: `code/compact_sets.py`, `code/validate_regions.py`.

## Production sources hiện tại

- [canopy_regions.py](../../../../python/gvd_uav/canopy_regions.py): `find_canopy_regions; region_geometry; CanopyRegions`.
- [uav_localization.py](../../../../python/gvd_uav/uav_localization.py): `separate_touching; masks_to_regions`.

Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.

## Fresh reference/query integration ? 2026-10-19

Lu?ng pixel d?ng validated compact polygons v? hulls gi? ID qua runner hi?n c?; audit scripts v?n t?ch ri?ng.

Xem [pipeline hi?n t?i](../../docs/END_TO_END_PIPELINE.md) v? [audit code/paper](../../docs/PIPELINE_CODE_AUDIT.md). C?c ghi nh?n l?ch s? ? tr?n gi? nguy?n.
