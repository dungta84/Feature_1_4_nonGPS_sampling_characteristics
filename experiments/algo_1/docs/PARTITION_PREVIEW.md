# Partition preview validation — 2026-10-15

Implemented experiment-only `bins.py` and `run_partition_preview.py`.
Production algorithms and phase 01–05 logic are unchanged. No Phi/g integrals,
W_geom, W_app or S are computed.

## Commands executed

From repository root:

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_06_descriptor/code/run_partition_preview.py
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_06_descriptor/tests
.venv312/Scripts/python.exe -B experiments/run_tests.py
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
git diff --check
```

## Inputs and outputs

Input: `experiments/algorithm_1/testing/phase_05_candidates/runs/run_20261014_224719_348455_candidate_clustering/geometry/tau_60px.geojson`.
This contains 40 retained candidates. Original IDs are preserved.
The RGB hash is checked against upstream and Phase 05 provenance; candidate
metres use the recorded assumed GSD 0.1 m/px and zero lower-left origin.

Output: [run summary](../../testing/phase_06_descriptor/runs/trials/run_20261015_083714_510855_partition_preview/summary.md)
and [JSON metadata](../../testing/phase_06_descriptor/runs/trials/run_20261015_083714_510855_partition_preview/summary.json),
relocated unchanged to `testing/phase_06_descriptor/runs/` on 2026-10-15
following the owner's reaffirmed output-location instruction.
Run files remain Git-ignored local artifacts.

| Candidate ID | Center x,y (px; y up) | Inside pixels | Nonempty cells | Clipped |
|---|---|---|---|---|
| 30 | 247.740540, 469.034883 | 80432 | 64 | No |
| 141 | 705.032930, 504.237296 | 80424 | 64 | No |
| 67 | 431.601046, 839.794062 | 80422 | 64 | No |

Each `candidate_<ID>/` contains `overlay.png`, `labels.npy`,
`labels_cell_plus_one.png` and `cells.json`. NPY holds signed int32 IDs 0–63
and -1 outside; PNG uses cell+1 with outside=0. Each cell records half-open
radial/angular bounds, ring/sector ID and sampled pixel count.

## Validation results

All three candidates PASS independent membership checks over every RGB pixel:
exactly 64 cells, all r<160 assigned once, all r>=160 labeled -1, zero overlaps,
zero missing memberships, zero mismatched labels. Bounds are in px; no snapping
tolerance is used. All three overlays were visually inspected: four rings,
16 sectors and IDs 0–63 are visible. Saved NPY files were reloaded and validated;
PNG encoding and JSON cell counts agree with the label maps.

Focused tests: **14 passed**, final evidence
`experiments/regression/runs/run_85575040b7/`.
Repository regression: **306 passed, 8 warnings**, evidence
`experiments/regression/runs/run_4731df6b15/`.
`git diff --check` passed.

## Known limitations

Fixed angular heading and pixel-center sampling; no fractional boundary areas.
The implementation samples disk intersect RGB extent, so explicitly selected
border candidates can have empty cells (all 64 definitions still exist).
The GSD is assumed, and this RGB is not the exact 2048×1536 manuscript image.
No complete descriptor, matching, localization or flight-accuracy claim follows.

## 40 px preview — 2026-10-15

The owner requested reducing the outer radius to 40 px on the tau_s=60 px
filtered candidate set. For direct comparison, this run uses the same three
original candidate IDs 30, 141 and 67, rather than all 40 retained candidates.
The runner now defaults to R=40 px, with four equal-width rings at
`[0,10,20,30,40]` px and 16 sectors. `--radius-px 160` reproduces the earlier size.

```powershell
.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_06_descriptor/code/run_partition_preview.py --radius-px 40 --candidate-ids 30 141 67
.venv312/Scripts/python.exe -B experiments/run_tests.py experiments/algorithm_1/phase_06_descriptor/tests
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
```

[40 px run summary](../../testing/phase_06_descriptor/runs/trials/run_20261015_084609_999040_partition_preview/summary.md)
and [JSON metadata](../../testing/phase_06_descriptor/runs/trials/run_20261015_084609_999040_partition_preview/summary.json).
The earlier 160 px run is preserved unchanged.

| Candidate ID | Inside pixels | Nonempty cells | Clipped | Validation |
|---|---|---|---|---|
| 30 | 5033 | 64 | No | PASS |
| 141 | 5036 | 64 | No | PASS |
| 67 | 5023 | 64 | No | PASS |

Every RGB pixel center with r<40 is assigned once; r>=40 has label -1.
Independent membership validation reports zero gaps, overlaps and label errors.
Focused regression: **15 passed** (`experiments/regression/runs/run_878eb7ef76/`).
No integrals, W_geom, W_app or S are calculated. Fixed heading, pixel-center
sampling and assumed source GSD limitations remain as above.

## All tau_s=60 px candidates, R=40 px - 2026-10-15

Command: `.venv312/Scripts/python.exe -B experiments/algorithm_1/phase_06_descriptor/code/run_partition_preview.py --radius-px 40 --all-candidates`.

[Run summary](../../testing/phase_06_descriptor/runs/trials/run_20261015_091147_334135_partition_preview/summary.md) and [combined partition overview](../../testing/phase_06_descriptor/runs/trials/run_20261015_091147_334135_partition_preview/figure_partition_overview.png).

All **40/40** retained source IDs are included, with **64 defined cells each** (2560 total cell definitions). Each candidate has its own RGB overlay, signed label map, PNG view and cell JSON.

Image-clipped candidate IDs: `[4, 5, 73, 92, 100, 171, 172, 176, 177]`. Candidates with empty sampled cells: `[100, 171, 172, 176, 177]`. Border candidates are retained; sampling uses disk intersect RGB extent.

Every saved label map was reloaded and independently validated: every r<40 pixel center is assigned once, every r>=40 pixel is -1, no within-partition overlaps or membership errors. PNG labels and JSON counts agree. Disks of different candidates may overlap.

Focused regression: **16 passed**, evidence `experiments/regression/runs/run_193347ffaa/`. Previous runs are preserved. No field integrals, W_geom, W_app or S are computed.
