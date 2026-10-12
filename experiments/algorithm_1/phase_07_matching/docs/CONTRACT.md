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
