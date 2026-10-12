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
