# Candidate filtering at four spatial thresholds

Run from the repository root:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_05_candidates.code.filter_candidates
```

Configuration: [candidate_clustering.json](../configs/candidate_clustering.json).
Input is the 173 original coordinates shown in `highlighted_candidates.png`, from
`testing/phase_05_candidates/runs/run_20261014_222936_729740_lab_hull_edt/metrics/candidates.json`.
Distances are checked against that run's unchanged `handoff.geojson`.

## Paper and selection rule

The primary manuscript `Feature4_leaf_tree_non_GPS-2026100615h.pdf`, Definition 2.8
(physical page 6), requires three distinct nearest sites, a strictly farther fourth site,
and a location outside the site union. Revalidation uses a triple residual ≤ 0.001 px
and fourth-site margin > 0.001 px. All 173 input points passed again.

Section 3 (physical page 10) describes spatial clustering with distance strictly less
than tau_s, retaining one representative. Section 4.2 (page 12) uses 120 px specifically
for its reproducibility example. The paper does not make this a universal threshold.
This experiment makes two implementation choices explicit: connected components of the
distance-threshold graph, and an original medoid minimizing the sum of Euclidean distances
to cluster members. Exact medoid-score ties prefer lower residual, larger fourth-site
margin, then smaller source index. It never replaces a candidate with an averaged coordinate.

## First result

Run: `run_20261014_224719_348455_candidate_clustering`, 2026-10-14 (UTC+07:00).

| Threshold px | Retained | Reduction % | Largest cluster | Clusters spanning the threshold | Maximum diameter px |
|---:|---:|---:|---:|---:|---:|
| 20 | 122 | 29.48 | 3 | 4 | 31.97 |
| 40 | 88 | 49.13 | 7 | 14 | 79.26 |
| 60 | 40 | 76.88 | 35 | 14 | 356.09 |
| 120 | 7 | 95.95 | 152 | 2 | 1275.69 |

These counts match the read-only planning calculation. Components can extend much farther
than the edge threshold through a chain of neighboring points. At 120 px, 152 candidates
collapse to one representative; fewer retained points is not evidence of better localization.
No preferred threshold is selected.

## Output and validation

Fresh output directories are under `testing/phase_05_candidates/runs/`. Each contains
a five-panel baseline/comparison figure, four individual figures, candidate assignments
and cluster metrics in JSON/CSV, retained points in GeoJSON, a comparison CSV, source
hashes, execution command, and a summary. Red circles with white borders are retained
original medoids; smaller colored points show cluster membership. Update the testing
run index with `testing/code/index_results.py` after runs.

Segmentation, hull, EDT, GVD, source coordinates, and original region IDs are unchanged.
GSD is the source's assumed 0.1 m/px; thresholds correspond to 2, 4, 6 and 12 m.
There are no kappa, entropy, full-disk or top-L filters and no new descriptor/matching code.
This is Phase 05 selection evidence, not complete Algorithm 1 or flight accuracy evidence.

Tests cover strict threshold equality, chaining, medoid selection and tie rules,
input-order determinism, singleton/empty input, scale conversion, duplicate IDs,
and geometry rejection/coordinate preservation. Figures were checked visually.

Validation command: `.venv312/Scripts/python.exe -B experiments/run_tests.py tests experiments/algorithm_1/phase_05_candidates/tests`.
Result: **319 passed, 8 warnings**, no failures; evidence under
`experiments/regression/runs/run_560befceb4/`. Export checks also verified all four
counts, 173 assignments per threshold, unchanged source coordinates/active IDs,
one representative per cluster, and unchanged input hashes. The initial launch stopped
before output creation on a Windows path-separator hash lookup; the lookup now uses
POSIX relative paths consistently, and the subsequent run completed successfully.
