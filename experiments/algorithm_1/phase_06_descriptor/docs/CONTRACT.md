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

## Authorized partition preview — 2026-10-15

Only A_i construction is implemented in experiment code; the full descriptor
contract above remains future work. Use retained tau_s=60 px Phase 05 candidates,
radial edges [0,40,80,120,160] px and 16 CCW sectors, ring-major IDs 0–63.
Half-open cells cover every sampled pixel center with r<160 exactly once;
r>=160 has label -1. The center uses theta=0. Border handling is disk intersect
the rectangular RGB extent. See [preview usage](../README.md) for frame and outputs.

No Phi/g integration, W_geom, W_app, S or production/earlier-phase logic changes.
Output location reaffirmed 2026-10-15: `experiments/algorithm_1/testing/phase_06_descriptor/runs/`, using a fresh timestamp, including preview/debug runs. This supersedes the earlier phase-local output request.

### Radius adjustment — 2026-10-15

The owner requested a 40 px outer radius for previews on tau_s=60 px candidates.
The runner defaults to `[0,10,20,30,40]` px with 16 sectors, preserving 64 cells.
It accepts `--radius-px` for four equal-width rings; `--radius-px 160` retains
the manuscript example. All validation and outside=-1 semantics use the chosen
radius. This changes experiment preview configuration only; no field integration.
