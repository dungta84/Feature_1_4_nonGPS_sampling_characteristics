# Milestone 3 — Frozen geographic benchmark and failure diagnosis

## Execution scope confirmed 2026-10-23

The owner authorized completing the Feature 4 continuation after the M2
candidate-position clarification. The executed target is
`predicted_candidate_position` versus provisional query GT: **proxy localization
error**, with `estimated_query_center=null`. This does not establish the original
roadmap's corrected query-center comparison. DenseUAV comparison and M4 remain
deferred. The roadmap below is preserved; acceptance of the current deliverable
is limited to a frozen 112-query Feature 4 proxy benchmark, independent scoring,
reference-availability diagnostics, failures, timing and reproducibility.

M2's frozen config retains its historical `milestone_3_authorized=false` flag;
the current authorization is recorded here without changing the descriptor
configuration or invalidating prior source/config hashes.

## Prerequisites

M1 full-R reference vertices and M2 immutable descriptor database, query prediction implementation, and coordinate-center policy are audited. Predeclare parameter settings and a development/validation/final-test split before inspecting final scores. If the historical 112 queries have already influenced development, label the study exploratory and procure a fresh held-out set for confirmatory claims.

## Goal

Compare **end-to-end localization accuracy** of Feature 4 (full-R vertex DB) and DenseUAV (existing 393-gallery embeddings and nearest-gallery-center prediction) on matched independent 2026 queries, using the same provisional GT and projected CRS.

## Dataset and fairness contract

- Source R: HCMUT 2025 orthomosaic; Feature 4 reference constructed once over whole R.
- DenseUAV reference: **reuse existing 393 gallery PNGs** and documented DenseUAV model predictions from `Dataset/HCMUT_DenseUAV_Eval_V2/`. Do not regenerate/crop these images unless a specific audited inconsistency requires it.
- Queries: existing **112 2026 JPEGs**; must be identical ID set and input semantics for each method. Cross-date (2025 vs 2026) and query EXIF uncertainty documented.
- Evaluate all positions in **EPSG:32648 meters** and compare predicted **query center**, not Feature 4 candidate position to DenseUAV gallery center.
- Verify DenseUAV baseline prediction provenance. If original per-query predictions are missing, rerun only the necessary DenseUAV inference as a separate versioned artifact and disclose model/preprocessing revision.
- Query GPS/GT may be read only by **post-prediction** evaluator.

## Primary metrics

For each query: `error_m = sqrt((pred_E - gt_E)^2 + (pred_N - gt_N)^2)`.

Report denominator-inclusive Success@10m, @20m, @50m; median and P90 with explicit failure handling; number of predictions, ambiguity, no candidate and exceptions; finite-only mean/median/P90 separately; runtime per query and peak memory. If setting failed-query error to infinity, state the convention and avoid interpreting `mean = ∞` as a useful magnitude. Keep counts alongside percentages.

**Recall@K is optional supplementary retrieval analysis, not the primary goal.**

## Diagnostic analyses

1. **Candidate availability upper bound:** whether any *reference vertex* lies within 10/20/50 m of GT (not a query-inference metric and uses GT only in analysis).
2. **Gallery-center oracle:** minimum distance from each GT to any of the 393 valid gallery centers. This is an optimistic quantization floor for a gallery-center-only localization policy; it is **not crop-tool error**, and not DenseUAV's actual prediction error.
3. **Error decomposition:** unmatched vs wrong reference vertex vs good reference match but incorrect query-center offset.
4. **Sensitivity:** heading, GSD/scale, date-dependent segmentation, crop support boundaries, spatial distribution, and location ambiguity. Label any GT-assisted sweep as **oracle diagnostic**, not deployable inference.
5. **Quality uncertainty:** source georegistration and camera EXIF may lack independently surveyed accuracy; report GT as provisional and no unjustified sub-10-m certainty.

## Suggested outputs

```text
outputs/m3_benchmark/<run_id>/
├── frozen_predictions/
├── evaluation/per_query.csv
├── evaluation/metrics.json
├── evaluation/comparison.md
├── diagnostics/candidate_coverage.csv
├── diagnostics/gallery_center_oracle.csv
├── diagnostics/failure_cases.csv
├── figures/
└── verification.json
```

## Acceptance criteria

- [ ] Consistent 112 query IDs and GT in both methods; any exclusions documented.
- [ ] Prediction hashes frozen **before** evaluation.
- [ ] Correct coordinate systems verified through round trips and known gallery metadata.
- [ ] Failures included in success denominators and reported explicitly.
- [ ] Gallery-center oracle clearly separated from DenseUAV error and image-cropping correctness.
- [ ] Reproducible metrics and independently checked scoring.
- [ ] No query GT leaks into preprocessing, matching or selection.

## Out of scope

Paper-level claims of superiority; strong robustness statements without fresh held-out validation; modifying historical DenseUAV dataset/results.
