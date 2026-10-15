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

Output: [run summary](../../testing/phase_06_descriptor/runs/run_20261015_083714_510855_partition_preview/summary.md)
and [JSON metadata](../../testing/phase_06_descriptor/runs/run_20261015_083714_510855_partition_preview/summary.json),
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
