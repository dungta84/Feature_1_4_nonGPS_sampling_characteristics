# Phase 06 integral descriptor — 2026-10-16

Implemented in experiments only, following the supplied descriptor specification
and the primary-paper interpretation in `docs/PAPER_NOTES.md`. Existing
candidate-generation, geometry, production descriptor and matching code is unchanged.

## Inputs and location

Source: Phase 05 `run_20261015_100607_826001_cc_medoid_convex_hull_no_edt`;
**tau_s=80 px, 21 retained original medoids of 171 raw candidates**. Retained
GeoJSON properties/coordinates/IDs agree with the threshold metrics. Source
summary, original RGB and consumed upstream summaries are hash-checked.
Historical source runs now under `runs/trials/` are resolved by unique basename;
their original JSON and stored paths are preserved.

Current result: [run summary](../../testing/phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/summary.md),
[metrics](../../testing/phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/metrics/summary.json),
[R=80 overview](../../testing/phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/figures/overview_R80.png),
[candidate 2 detail](../../testing/phase_06_descriptor/runs/trials/run_20261016_102125_241657_integral_tau80/figures/candidate_2.png).
The earlier `run_20261016_102034_020258_integral_tau80` is a preserved development
run; the linked run uses the final float64 handling for empty/outside ROIs.
Generated run files remain ignored by Git; implementation/config/report are committed.
The testing indexer uses extended Windows paths to include long filenames and
prioritizes overview figures, so the Phase 05 source figures remain discoverable.

## Integral and coordinate contract

`compute_integral_descriptor(candidate_xy, occupancy, appearance,
ring_boundaries=(0,40,80,120,160), num_sectors=16, pixel_area=1.0)` returns
`W_geom`, `W_app`, `S`, all float64, default shapes 64, 64, 128.

- `W_geom[i] = sum(Phi[p] * pixel_area)` over pixels in cell i.
- `W_app[i] = sum(g[p] * Phi[p] * pixel_area)`; `S=[W_geom,W_app]`.
- Cartesian frame inherited from Phase 06: lower-left origin; +x right, +y up;
  array pixel `[row,col]` has center `(col+.5,H-row-.5)`.
- Angles: `atan2(y-cy,x-cx)` modulo 2*pi; CCW from +x. Center belongs to sector 0.
- Half-open rings and sectors; cell index `ring*16+sector`; r>=R is excluded.
  No boundary snapping or rotation normalization. A_i are integration bins.
- Pixel-center quadrature over disk intersect image; outside pixels contribute
  zero. ROI coordinates only, weighted `np.bincount`, no full-image descriptor scan.
- No field binarization, vector normalization, image resizing or Voronoi labels.
  The API validates shape/parameters and field values in its ROI; it does not
  scan unrelated pixels. Appearance can be signed for the general integral API.

The runner builds explicit fields from the original 876x1095 RGB (no resize):
`Phi=clip((2G-R-B-5)/87,0,1)`, raw RGB 0..255;
`g=(0.299R+0.587G+0.114B)/255`, grayscale 0..1.
This is the manuscript-example field choice, with the grayscale conversion
made explicit. It differs from the legacy Lab logistic occupancy/chromatic ExG
appearance used to obtain upstream segmentation. Hulls are not occupancy masks.
The stored assumed GSD=0.1 m/px converts candidate positions to pixels only;
integrals use pixel_area=1 px². Supplying GSD² to the API would instead give m².

## Radius recommendation

| R (px) | Ring boundaries (px) | Clipped disks / 21 | Zero vectors | Min / median bins with positive Phi | Median Phi integral (px²) |
|---|---|---|---|---|---|
| 40 | 0,10,20,30,40 | 3 | 1 | 0 / 53 | 1030.069 |
| **80** | **0,20,40,60,80** | **5** | **0** | **11 / 56** | **7794.448** |
| 120 | 0,30,60,90,120 | 10 | 0 | 27 / 54 | 17572.678 |
| 160 | 0,40,80,120,160 | 12 | 0 | 36 / 56 | 33577.287 |

Start with **R=80 px**: eliminates the zero vector of candidate 8 at R=40,
while clipping fewer disks than 120/160. Each configuration has 4x16 cells and
128D. R=160 remains the manuscript-example comparison and API default. R=80
is about 8 m under the unverified assumed scale, not a measured ground radius.
tau_s controls graph clustering; it does not mathematically fix R or forbid
overlap between descriptor disks. A positive vector alone does not prove good
discrimination: the weakest R=80 candidate has only 11 positive bins. Candidate
matching/held-out evaluation is needed to choose an accuracy-optimal radius.
Raw values across radii have different support areas and must not be treated
as interchangeable database descriptors.

Median single-call elapsed times in this run: 0.392, 1.111, 2.620, 4.560 ms for
R=40/80/120/160, including ROI validation/accumulation. These are one call per
candidate, not repeated warmed benchmarks; field construction, independent audit,
I/O and figures are excluded.

## Validation and numerical example

The descriptor tests cover empty/soft occupancy, constants g=0/1/2.75/-2,
explicit pixel-area scaling, concatenation, one active pixel, exact radii
0/40/80/120/159/160, cardinal sector boundaries, fractional/edge/outside centers,
custom rings/sectors, input immutability, ROI locality and invalid inputs.
An independent nested scalar oracle checks coordinates, interval predicates
and both weighted sums on synthetic fields; it does not call `bins.py`.

For a 5x5 image, center `(2.5,2.5)`, only Phi[1,2]=0.5, g=3,
pixel_area=2: the pixel is one unit above center, ring 0/sector 4/cell 4.
`W_geom[4]=1`, `W_app[4]=3`, `S[4]=1`, `S[68]=3`; all other entries are zero.

All 84 real-data descriptors are audited against per-cell full-image sums
(the full-image work is validation only). Tolerance is rtol=1e-12, atol=1e-9;
maximum absolute discrepancy is 1.137e-11. Dimensions, finite/nonnegative
values, NPZ reload equality and consumed source hashes pass. Each radius stores
raw blocks with original candidate IDs and JSON pixel counts/all 128 entries.
21 candidate detail figures and the R=80 overview were generated; overview and
candidate 2 were inspected visually.

Regression evidence:

- Final Phase 06 check: **42 passed**, `experiments/regression/runs/run_ef43cd52fc/`.
  The earlier initial check also passed (`run_9a7f8c9588`).
- Extended `tests` + Phase 06: **347 passed, 1 failed, 8 warnings**,
  `experiments/regression/runs/run_e58378b7aa/`. Existing
  `test_fixture_generator_reproducible` invokes the absent old path
  `experiments/convex_partition/code/generate_partition_fixtures.py`.
- Including Phase 05 stops collection with **5 import errors**,
  `experiments/regression/runs/run_d5743cc4c4/`: existing modules still import
  absent `experiments.overlap_resolution`. No path hacks or geometry changes
  were made to bypass these unrelated relocation errors.

## Reproduce

From repository root, use the verified Python environment:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_06_descriptor.code.run_integral_descriptor
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_06_descriptor/tests
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
```

Each invocation creates a fresh `testing/phase_06_descriptor/runs/` folder.
Code/config/contracts remain in `phase_06_descriptor/`. No candidate generation,
matching, rotation/scale invariance or localization accuracy is established here.
