# Milestone 3 completion — 2026-10-23

The authorized **Feature 4 candidate-position proxy benchmark** is complete on
all 112 existing HCMUT V2 query images. Predictions were frozen before query GT
was opened. Accuracy is low: only **9/112 queries are within 50 m**. This result
does not establish corrected query-image center localization or a DenseUAV
comparison; those parts of the original roadmap remain deferred.

## Authoritative artifacts

| Artifact | Frozen bundle |
|---|---|
| M1 full-region geometry | `full_867dd819c5`, 4,408 vertices / 2,347 hull sites |
| M2 descriptor database | `m2_reference_db/run_0bdfeb70d2`, 3,483 raw 128D descriptors |
| M3 inference | [run_372ec41a86](../outputs/m3_benchmark/run_372ec41a86/) |
| Frozen prediction manifest | [prediction_manifest.json](../outputs/m3_benchmark/run_372ec41a86/prediction_manifest.json) |
| M3 evaluation | [run_4ccc0e4afe](../outputs/m3_evaluation/run_4ccc0e4afe/) |
| Per-query results | [per_query.csv](../outputs/m3_evaluation/run_4ccc0e4afe/per_query.csv) |
| Complete metrics / split and sector results | [metrics.json](../outputs/m3_evaluation/run_4ccc0e4afe/metrics.json) |
| Coordinate and independent-scoring checks | [verification.json](../outputs/m3_evaluation/run_4ccc0e4afe/verification.json) |
| Generated result report | [report.md](../outputs/m3_evaluation/run_4ccc0e4afe/report.md) |

Prediction manifest SHA-256:
`df974743dd0ff5ddfb8a5961d389eb59ee0d113118a9cc9fe8589d7597fc3935`.

All generated artifacts remain under the ignored `outputs/` tree. This report
records their identities and headline values in Git; input datasets, environments
and historical output bytes are preserved. The project source prerequisites for
the existing M1/M2 runs were previously untracked and are captured alongside M3
for reproducibility, without changing their geometry or descriptor kernels.

## Evaluation contract and results

Positions and distances use **EPSG:32648, metres**. The predicted position is
the matched full-reference vertex. `estimated_query_center` remains null for
112/112 queries because independent query scale/heading are unavailable.
Candidate-to-camera-GPS distance is therefore **proxy localization error**.
GPS is provisional evaluation truth, not independently surveyed footprint truth.

| Metric | All 112 queries, failures = infinity | Conditional on 107 valid predictions |
|---|---:|---:|
| Mean proxy error (m) | infinity | 197.452 |
| Median proxy error (m) | 179.430 | 174.093 |
| P90 proxy error (m) | 410.464 | 369.706 |
| Maximum proxy error (m) | infinity | 620.313 |

| Threshold / outcome | Count | Fraction of all 112 queries |
|---|---:|---:|
| Success@10 m | 1/112 | 0.89% |
| Success@20 m | 2/112 | 1.79% |
| Success@50 m | 9/112 | 8.04% |
| Matched, finite prediction | 107/112 | 95.54% |
| Explicit failure | 5/112 | 4.46% |
| Processing exception | 0/112 | 0.00% |

The finite-output count is not localization success. Wrong finite predictions
remain in the error distribution. Exact-minimum ties remain primary failures
even though deterministic representative coordinates are retained diagnostically.

![Finite errors and failure-inclusive success curve](../outputs/m3_evaluation/run_4ccc0e4afe/figures/proxy_error_distribution.png)

The three reserved development images have no successes within 50 m. The
remaining 109 images have 9/109 successes within 50 m and 5 failures. Historical
V2 results had already been inspected in the broader project; neither the 112
queries nor the remaining 109 constitute a fresh confirmatory held-out study.

## Failure diagnosis

The [failure ledger](../outputs/m3_evaluation/run_4ccc0e4afe/diagnostics/failure_cases.csv)
accounts for all five primary failures:

- `q_M2_DJI_0404`: 20 hulls and 21 raw candidates yield four CC representatives;
  all four fail the existing full-disk support requirement, leaving no usable
  query descriptor. This is a support failure, not a shortage of three sites.
- `q_M2_DJI_0353`, `q_M2_DJI_0447`, `q_M3_DJI_0552`, `q_M3_DJI_0596`: each has
  an exact two-way descriptor minimum at the two all-zero reference descriptors
  `v_042072b0e71c391ffa53` and `v_9c5bcb15b3a84ec88dbf`. Their minimum distances
  are positive; no query descriptor is all zero. The existing tie policy is
  preserved, rather than promoting an arbitrary representative to success.

The [reference coverage table](../outputs/m3_evaluation/run_4ccc0e4afe/diagnostics/candidate_coverage.csv)
uses GT only after prediction freeze. It is an optimistic availability bound
for candidate-position retrieval, not an inference score or a bound on recovered
image-center accuracy.

| GT radius | All 4,408 geometric vertices | 3,483 descriptor-eligible vertices | Actual proxy successes |
|---|---:|---:|---:|
| 10 m | 104/112 | 104/112 | 1/112 |
| 20 m | 112/112 | 112/112 | 2/112 |
| 50 m | 112/112 | 112/112 | 9/112 |

Eligible-reference median nearest-GT distance is 4.241 m. Nearby eligible
positions exist for every query at 20 m, so lack of reference positions within
that radius cannot explain the low success count. This does not establish a
corresponding, repeatable query feature or certify exhaustive GVD discovery.

The [query geometry ledger](../outputs/m3_evaluation/run_4ccc0e4afe/diagnostics/query_geometry.csv)
shows median 300 raw candidates, median three CC representatives and median two
usable descriptors; 92/112 queries have at most three usable descriptors. Raw
candidate counts range from 16 to 652; usable descriptor counts range from zero
to seven. These observations identify candidate selection/support as an area
for a separate controlled investigation, without proving its causal contribution
to each wrong correspondence.

Frozen reference support is R=80 analysis pixels =16 m at 0.20 m/pixel. Query
images are resized to 1024x576 with unknown metric scale and grid-north heading;
the same R=80 working pixels does not establish equal physical support or
orientation. Cross-date segmentation, descriptor ambiguity, candidate-to-center
offset and registration/GPS uncertainty remain entangled. No GT-assisted scale,
heading or parameter selection was performed, and center-offset error cannot be
separated from matching error with this output contract.

## Continuation, timing and validation

The new run hash-checks and reuses 48 completed pipelines from
`run_c194d585af`, then extracts the 64 missing queries. It does not overwrite
either interrupted run, recompute M1, rebuild the reference database, or change
the frozen parameters: R=80 px, query tau_s=80 px, four rings, sixteen sectors,
raw two-block 128D S, weights 1 and 0.5, no normalization.

Original fresh inference timing is recovered from 3 M2 queries, 45 historical
M3 queries and 64 newly processed M3 queries. Mean/median/P90 are
**24.983 / 23.830 / 32.903 s/query**. Continuation wall time is **774.065 s**
with three workers and cache reuse; wall/112 is 6.911 s/query throughput, not
serial inference latency. Earlier interrupted-run wall time is excluded.
Largest recorded per-inference-process peak is **394,326,016 bytes**; this is
not aggregate simultaneous-worker memory. Database construction, Python startup,
plots/export and geographic evaluation are outside the reported inference timer.

- [M3 acceptance tests](../outputs/m3_tests/run_44ad8cd85b/pytest.log): **123 passed**,
  no failures/errors/skips, 32.74 s. They verify cached predictions against their
  originals, source hashes, the full frozen result, scalar nearest-reference
  coverage, failure denominators, unchanged kernels and M1 geometry/artifacts.
- [Repository regression](../../regression/runs/run_ea3d40c649/metrics/execution.json):
  **595 passed**, no failures/errors/skips, 63.98 s; 19 existing deprecation
  warnings. This covers production tests, ref/query tools, candidate/descriptor/
  matching/localization experiments and the prior HCMUT benchmark.
- All 4,408 native-pixel/UTM conversions pass: maximum axis discrepancy
  **3.492e-9 m**, tolerance `1e-6 m`; maximum native-pixel round-trip discrepancy
  **1.192e-7 px**, tolerance `2e-7 px`. These measure arithmetic consistency.
- Independent distances and success denominators agree with the dataset scorer
  at `1e-9 m` absolute / `1e-12` relative tolerance. Both prediction/evaluation
  manifests are verified; authoritative image-path and ID joins cover all 112.

An [initial combined test attempt](../outputs/m3_tests/run_81c253b67c/pytest.log)
preserves three failures caused by M1's frozen coordinate launcher requiring
TEMP/TMP redirection. M3 preserves caller TEMP/TMP and uses a separate read-only
projection check for every exported coordinate. The final suite tests that policy;
no frozen M1 source or scientific tolerance was changed to pass validation.

Environment: Windows 11, Python 3.12.13; NumPy 2.5.3, SciPy 1.18.1,
scikit-image 0.26.0, Shapely 2.1.2, matplotlib 3.11.2, Pillow 12.3.0,
pytest 9.1.1. Existing dataset pyproj/affine dependencies are used read-only.

## Reproduce and hand off

See [reproduction and validation details](milestone_3_reproduction.md). Existing
frozen predictions can be audited without extraction:

```powershell
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' infer --run 'experiments/hcmut_feature 4/outputs/m3_benchmark/run_372ec41a86'
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' evaluate --run 'experiments/hcmut_feature 4/outputs/m3_benchmark/run_372ec41a86'
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' test --run 'experiments/hcmut_feature 4/outputs/m3_benchmark/run_372ec41a86' --evaluation 'experiments/hcmut_feature 4/outputs/m3_evaluation/run_4ccc0e4afe'
```

Evaluation and tests create fresh output directories. M3's accepted proxy scope
is complete. Corrected query-center localization, a comparable DenseUAV
evaluation and M4 ablations/reporting remain deferred. Any next method experiment
must be a separately declared version with development/validation decisions
kept separate from these already inspected query scores.
