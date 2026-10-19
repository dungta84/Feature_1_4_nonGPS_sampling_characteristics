# Phase 07 — Reference database và matching

Paper steps: **8**. Implementation-plan mapping: **B5 (database/matching)**.

Input: Query/reference two-block descriptors, candidate IDs, reference positions/transforms, fixed positive λg, λa.

Output: Versioned reference database, all-pairs/argmin match records, winner/runner-up diagnostics.

Acceptance: Weighted Euclidean; weights cố định trước evaluation; raw two-block vectors; empty/ambiguous outcomes rõ ràng.

Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.

Các module sẽ triển khai trong experiment sau khi chốt contract: `code/reference_database.py`, `code/weighted_matching.py`.

## Production sources hiện tại

- [uav_localization.py](../../../../python/gvd_uav/uav_localization.py): `build_reference_database; match_descriptors`.
- [reference_map.py](../../../../python/gvd_uav/reference_map.py): `ReferenceMap.build; ReferenceMap.save; ReferenceMap.load`.

Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.

## Authorized controlled subset — 2026-10-18

The owner requested a tau60/R60 reference database and exactly one same-source
crop containing three retained centers with full descriptor disks. This subset
is implemented in the Phase 07 experiment source package; the historical status
above records the earlier organization work. Database vectors reuse Phase 06;
query fields and integrals are independently computed on the lossless crop.
All outputs are fresh trials. No Phase 08 work or production algorithm change.
Weights are caller-required in the distance interface; no ranking is executed.
See [current guide](../README.md) for coordinates, selection and validation.

## Authorized exhaustive ranking — 2026-10-19

`rank_candidates()` implements all-pairs weighted Euclidean retrieval on raw
64+64 vectors, per-query Top-k and the global argmin. Weights are supplied before
evaluation. IDs remain mapped to original NPZ rows. Exact minimum ties are flagged;
the representative is ordered by query ID, then reference ID. Empty inputs have
explicit outcomes. Runner-up means the second globally ranked pair.
No ratio/distance acceptance threshold or confidence calibration is added.
The Phase 08 caller uses the existing tau60/R60 database and independently
detected RGB crop candidates; see its [guide](../../phase_08_localization/docs/SINGLE_CROP_LOCALIZATION.md).
The dated sections above retain their earlier scope; production is unchanged.

## Fresh reference/query integration ? 2026-10-19

Reference database ???c d?ng t? RGB trong c?ng run, kh?ng historical cache; exhaustive ranking gi? metric v? tie policy hi?n c?.

Xem [pipeline hi?n t?i](../../docs/END_TO_END_PIPELINE.md) v? [audit code/paper](../../docs/PIPELINE_CODE_AUDIT.md). C?c ghi nh?n l?ch s? ? tr?n gi? nguy?n.
