# Phase 06 — Radial–angular descriptor

Paper steps: **4, 5, 6, 7**. Implementation-plan mapping: **B4**.

Input: Candidates, Φ, g, radius, radial/angular bins và pixel-area weights.

Output: W_geom, W_app, S=W_geom⊕W_app, bin metadata và descriptor figures.

Acceptance: Ví dụ paper: 4 rings ×16 sectors → N=64, S=128D; finite/nonnegative; disk∩Ω; không tự normalize.

Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.

Các module sẽ triển khai trong experiment sau khi chốt contract: `code/bins.py`, `code/integral_blocks.py`, `code/descriptor.py`.

## Production sources hiện tại

- [uav_localization.py](../../../../python/gvd_uav/uav_localization.py): `cell_index; sabd; normalize`.
- [data_types.py](../../../../python/gvd_uav/data_types.py): `SABDConfig`.

Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.
