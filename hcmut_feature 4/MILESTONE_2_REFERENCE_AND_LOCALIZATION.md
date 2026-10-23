# Milestone 2 — Reference descriptors and independent query localization

## Prerequisite

Milestone 1 passed its acceptance gates and produced an immutable, versioned full-R vertex dataset. **Do not silently substitute the older 2,491-descriptor database derived separately from 393 gallery crops.**

## Goal

Build a reusable reference database with descriptors at **full-R Voronoi vertices** and implement GNSS-free prediction for independent 2026 query images, including correct conversion of a matched candidate position into the estimated **query image center** when supported by scale/orientation geometry.

## Steps

1. **Freeze descriptor specification.** Audit existing `experiments/ref_query/database.py`, descriptor kernels and manuscript; record `Phi`, `g`, radial partition, angular sectors, radius in physical or pixel units, `tau_s`, weights, normalization policy and all frame conversions. Current documented numerical scheme: 4 rings × 16 sectors × 2 blocks = 128D, with no normalization in the mathematical method. Do not invent scale correction.
2. **Reference descriptor extraction.** Read immutable M1 retained vertices and source R, calculate `W_geom`, `W_app`, `S` in windows with adequate support radius; reject/flag insufficient support, invalid pixels, and missing sites; keep stable `vertex_id`. Save reference coordinates in R pixels and EPSG:32648. Build versioned `reference_descriptors.npz` and index/metadata with hashes.
3. **Query processing.** Load one independent DJI 2026 JPEG; apply the same semantic/occupancy/appearance rules, compute query compact sets/GVD/candidates/descriptors **without GT/GPS**. Heading/GSD must come from allowed non-GNSS inputs or be treated as unknown; no EXIF GPS-guided preprocessing.
4. **Matching.** Compare query candidates with reference DB using documented weighted distance; handle ties/no candidates explicitly. Preserve top matches for diagnostics, but do not treat reference candidate coordinate as the center of the query.
5. **Center recovery.** Formalize coordinate relationship from matched query candidate to query image center. Apply valid scale/orientation mapping; when not identifiable, report candidate-location estimate separately and flag center estimate as uncertain, rather than claiming center localization.
6. **Pilot.** On development queries only, inspect overlays and reference-map back-projection. Freeze prediction file before reading GT. Do not tune on final evaluation queries.

## Suggested outputs

```text
outputs/m2_reference_db/<run_id>/
  reference_descriptors.npz
  reference_candidates.csv
  descriptor_schema.json
  manifest.json
outputs/m2_queries/<run_id>/
  predictions.csv
  predictions.jsonl
  per_query/<query_id>/{candidates.csv,matches.csv,diagnostics.json,figures/}
  prediction_manifest.json
```

Each prediction distinguishes `matched_reference_vertex_utm` from `estimated_query_center_utm`, records `status`, reason, confidence/ambiguity diagnostic (not calibrated probabilities), and references immutable M1/M2 database hashes.

## Acceptance criteria

- [ ] Reference DB covers retained vertices from M1 or accounts for all exclusions.
- [ ] Reference descriptors independently spot-checked against existing implementation; units/conventions recorded.
- [ ] Query processing does not use GPS, query GT or DenseUAV labels.
- [ ] Query-center estimation has explicit tested coordinate model (or remains unavailable/flagged).
- [ ] Failures and exact-match ambiguities preserved, no invented positions.
- [ ] One-query and small-batch pilot pass determinism, hash and mapping checks.
- [ ] No old database, images or outputs overwritten.

## Out of scope

No final 112-query benchmark, metric-driven tuning, or direct comparison claims yet. Preserve 393 gallery images unchanged; they are DenseUAV reference inputs, not a replacement for the full-R GVD database.
