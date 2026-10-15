# Phase 06 — Radial–angular descriptor

> **Phase 06: Radial–angular descriptor.** Xem [contract](docs/CONTRACT.md), [code](code/), [config](configs/phase.json) và [phase index](../README.md). Algorithm 1 chưa được triển khai; script hiện có là baseline legacy.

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
