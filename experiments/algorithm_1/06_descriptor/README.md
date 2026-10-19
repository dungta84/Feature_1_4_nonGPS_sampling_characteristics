# Phase 06 — Radial–angular descriptor

2026-10-18: [Reusable phases 01-07, tau/R sweeps and configurable crop](../docs/REUSABLE_PIPELINE.md).

**Flow đã duyệt 2026-10-16:** mặc định hiện tính **R=80 px** duy nhất từ bộ
Phase 05 chính, tau_s=80 (21 điểm). Bộ chính đã có W_geom/W_app 21×64 và
S 21×128, fields, counts và hình ảnh. [Mở output chính](../testing/phase_06_descriptor/runs/run_20261016_105021_979654_approved_flow/summary.md)
hoặc [flow đầy đủ](../testing/docs/APPROVED_FLOW.md). Các sweep/preview cũ
đã chuyển nguyên vẹn vào trials; mô tả ngày trước bên dưới là lịch sử.
Script mặc định tạo lượt mới trong `testing/phase_06_descriptor/runs/trials/`.

> **Phase 06: Radial–angular descriptor.** Xem [contract](docs/CONTRACT.md), [code](code/), [config](configs/phase.json) và [phase index](../README.md). Tích phân hai khối đã triển khai trong experiment; toàn bộ Algorithm 1 chưa được tích hợp.

## Integral descriptor — 2026-10-16

`code/descriptor.py` computes raw `W_geom = sum(Phi * pixel_area)` and
`W_app = sum(g * Phi * pixel_area)`, then concatenates them into `S`.
It reuses `bins.py`: lower-left origin, +y up, CCW from +x, ring-major
half-open cells, pixel centers `(col+.5,H-row-.5)`. The API takes a center
in this Cartesian pixel frame, not an array index. Only the clipped local
ROI is converted/validated; callers must validate fields elsewhere if needed.

The runner consumes **21 existing CC medoids at tau_s=80 px**, from
`run_20261015_100607_826001_cc_medoid_convex_hull_no_edt`. It does not generate
candidates or match descriptors. It uses original RGB with explicit fields
`Phi=clip((2G-R-B-5)/87,0,1)` and `g=(.299R+.587G+.114B)/255`; these differ
from the legacy Lab occupancy/chromatic ExG fields used by segmentation.
Convex hulls determine the upstream candidates, not descriptor field masks.

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_06_descriptor.code.run_integral_descriptor
.venv312/Scripts/python.exe -B experiments/run_tests.py tests experiments/algorithm_1/phase_06_descriptor/tests
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
```

The [experiment config](configs/integral_descriptor.json) sweeps R=40/80/120/160 px.
Start with **R=80 px**, edges `[0,20,40,60,80]`, 16 sectors, 64+64=128D.
R=40 produced a zero descriptor for candidate 8; R=80 has none, with 5/21
clipped disks versus 10/21 and 12/21 at R=120 and 160. This is an initial
support/border tradeoff, not a matching-accuracy optimum. The API defaults
remain the manuscript-example R=160; the runner passes each radius explicitly.
See [measured results and validation](docs/INTEGRAL_DESCRIPTOR.md).

Outputs go to `testing/phase_06_descriptor/runs/run_<timestamp>_integral_tau80/`:
NPZ raw blocks with original candidate IDs, per-cell counts/integrals in JSON,
saved Phi/g arrays, four overview images, 21 primary-radius detail figures,
input hashes, command/config, validation metrics and summary. Pixel area is
1 px²; assumed GSD is used for candidate conversion only. No normalization
or rotation alignment is applied. Different R values are separate configurations.

## Partition preview (2026-10-15)

The first experiment-only step is implemented: construct and visualize `A_i(x*)`.
No Phi/g integrals, W_geom, W_app or S are computed. Production and phases 01–05 are unchanged.

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_06_descriptor/code/run_partition_preview.py
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_06_descriptor/tests
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
```

Defaults use `geometry/tau_60px.geojson` from Phase 05 run
`run_20261014_224719_348455_candidate_clustering` (40 retained candidates).
The preview runner now defaults to **R=40 px**, using radial boundaries
`[0,10,20,30,40]` px and 16 sectors (64 cells), per the owner's 2026-10-15 request.
Set `--radius-px 160` to reproduce the manuscript-sized partition. The reusable
`bins.py` API retains its paper-example default edges `[0,40,80,120,160]`;
the runner passes its selected edges explicitly to assignment and validation.

Select 1–3 specific original IDs with `--candidate-ids 30 141 67`, or use
`--count 1` / `2` / `3` for deterministic spatially separated previews, preferring complete disks.
`--source-run` selects another compatible Phase 05 clustering run.

Generate for every retained tau_s=60 px candidate, including border points:

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_06_descriptor/code/run_partition_preview.py --radius-px 40 --all-candidates
```

`--all-candidates`, `--candidate-ids` and `--count` are mutually exclusive.
Each run also includes `figure_partition_overview.png` showing every generated
partition together with original candidate IDs. Border disks are clipped to RGB;
their 64 defined cells may include cells with no sampled pixels.

All Algorithm 1 outputs, including this preview, belong under
`../testing/phase_06_descriptor/runs/run_<timestamp>_partition_preview/`.
The owner reaffirmed this location on 2026-10-15; phase-local `runs/` folders
are no longer used. Runs remain ignored by Git and appear in the testing index.
If using `--out-root`, keep the destination under Algorithm 1 `testing/`.

Each candidate has an RGB overlay (overview + numbered close-up), signed int32
`labels.npy` (0–63; outside=-1), `labels_cell_plus_one.png` (0 outside, 1–64 inside),
and `cells.json` with all 64 cells, interval bounds, pixel counts and validation.
The run includes `summary.md` and `summary.json`, source hashes and command provenance.

Coordinates use the source pipeline's zero lower-left origin, x right and y up.
Candidate metres are divided by the recorded assumed GSD (0.1 m/px here).
Pixel centers are `(col+0.5, H-row-0.5)`. Angles run counterclockwise from +x.
Bins use half-open radii (four equal-width rings) and 16 sectors; the center
belongs to sector 0. No tolerance or snapping is applied. The sampled domain
is disk intersect RGB extent; clipped disks may contain empty cells.

Independent interval-membership checks verify all image pixel centers, including
outside pixels, gaps, overlaps and label IDs. Tests also cover exact/adjacent
radial boundaries, angular axes/wraparound, fractional centers and clipped disks.

Limitations: fixed heading; pixel-center sampling without fractional areas;
assumed source scale; existing RGB is not the exact manuscript image. This is
partition debugging only and does not establish complete Algorithm 1 compliance.
