# Phase 08 — Map position và evaluation

Paper steps: **9, 10**. Implementation-plan mapping: **B5 (position), B6**.

Input: Matched reference candidate và justified map position; ground truth dùng sau inference.

Output: Returned candidate map position, predictions, evaluation figures, per-stage timing/failure logs.

Acceptance: Truy vết query candidate → reference candidate → map position; image-center pose là extension riêng; same-image crop không chứng minh flight accuracy.

Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.

Các module sẽ triển khai trong experiment sau khi chốt contract: `code/localization.py`, `code/evaluation.py`, `code/run_algorithm_1.py`.

## Production sources hiện tại

- [reference_map.py](../../../../python/gvd_uav/reference_map.py): `ReferenceMap.localize; ReferenceMap.overlay; LocalizationResult`.
- [uav_localization.py](../../../../python/gvd_uav/uav_localization.py): `localize`.
- [pose.py](../../../../python/gvd_uav/pose.py): `match_pose`.

Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.

## Authorized single-crop experiment — 2026-10-19

The owner approved the Phase 07 tau60/R60 pixel database (41 entries), a separate
233x299 PNG query, fixed weights lambda_g=1/lambda_a=0.5, independent RGB candidate
detection and raw two-block integration. Exhaustive Phase 07 matching feeds
`localization.py`; Algorithm 1 returns the matched reference candidate pixel
coordinate. `image_center_extension` separately assumes equal scale/zero rotation.
`evaluation.py` reads crop ground truth only after prediction is frozen on disk.
Both coordinate conventions, candidate/centre errors in pixels, Top-k, global
runner-up/ties, empty outcomes, timings and hashes are exported.

No GPS/map transform is invented, no production/native geometry is changed,
and the approved tau80/R80 bundles remain unchanged. The historical status above
describes the earlier baseline organization. This subset is a numerical pixel
experiment, not full georeferenced Algorithm 1 or independent flight validation.
See [commands, outputs and measured results](SINGLE_CROP_LOCALIZATION.md).

## Fresh reference/query integration ? 2026-10-19

run_end_to_end nh?n reference RGB v? crop-size/crop/query ri?ng; d?ng database m?i, g?i independent query localization r?i evaluation. Ch? c? pixel coordinates, ch?a map georeference.

Xem [pipeline hi?n t?i](../../docs/END_TO_END_PIPELINE.md) v? [audit code/paper](../../docs/PIPELINE_CODE_AUDIT.md). C?c ghi nh?n l?ch s? ? tr?n gi? nguy?n.
