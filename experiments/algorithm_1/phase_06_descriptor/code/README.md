# Code — phase 06

Xem [contract](../docs/CONTRACT.md) và [config](../configs/phase.json).

`bins.py`: local polar coordinates, ring/sector/cell assignment, full raster labels,
and independent partition validation.

`run_partition_preview.py`: load retained tau_60px candidates and source RGB,
select 1–3 preview IDs or all retained candidates with `--all-candidates`, save
per-candidate overlays, labels, cell metadata, reports and a combined overview.
See [usage and limitations](../README.md).

`descriptor.py`: vectorized clipped-ROI raw two-block integration via
`compute_integral_descriptor(candidate_xy, occupancy, appearance, ring_boundaries,
num_sectors, pixel_area)`. Default edges are `[0,40,80,120,160]`; outputs are
float64 (64,), (64,), (128,). Reuses `bins.py` orientation/order. Fields stay soft;
no normalization or rotation alignment. Only field values in the ROI are checked.

`run_integral_descriptor.py`: run as a module from repo root; loads the 21 existing
tau_s=80 CC medoids, verifies provenance (including relocated historical runs),
constructs explicit RGB example fields and compares R=40/80/120/160. Saves raw
vectors and figures, audits all cells against full-image sums. No candidate
generation or matching. See [report](../docs/INTEGRAL_DESCRIPTOR.md).

The earlier partition preview still computes no integrals. A separate
`integral_blocks.py` is unnecessary: both blocks share the descriptor ROI.

## Configurable sweep (2026-10-18)

`run_integral_descriptor.py --source-run <candidate-bundle> --tau-s 20 60 120 --radii 20 60 120 --databases` replaces parameter-specific runners.
The shipped default config is still tau80/R80; the code is not restricted to it.
I/O, fixed RGB fields and configuration validation are shared through `experiments.algorithm_1.common`.
[Full guide](../../docs/REUSABLE_PIPELINE.md).
