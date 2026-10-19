# Phase 07 - reusable database and matching interfaces

2026-10-19: exhaustive raw-128D ranking is implemented. See the
[single-crop localization guide](../phase_08_localization/docs/SINGLE_CROP_LOCALIZATION.md)
for the Phase 08 caller, measured results and pixel-only limitations.

See [phases 01-07 guide](../docs/REUSABLE_PIPELINE.md) for the current entry point,
configurable crop, tau/R sweeps, output layout, migration and validation.

- `reference_database.py`: raw 64+64 descriptor storage with dynamic tau/R
  metadata, hash checks, row mappings and explicit pixel-only coordinates.
- `query_crop.py`: configurable-radius deterministic three-center selection,
  coordinate conversion and independent descriptor calculation on a crop.
- `run_single_crop.py --cache <descriptor-bundle>`: use any supported tau/R;
  optionally `--crop LEFT TOP WIDTH HEIGHT`. This controlled experiment uses
  inherited reference centers, while the root pipeline independently detects
  crop vertices.
- `weighted_matching.py`: all-pairs block weighted Euclidean distance with
  caller-supplied positive weights. Same descriptor fields/partition/radius/units
  are required. Tau may differ because it controls selection, not integrals.
- `rank_candidates()`: all pairs, per-query Top-k, global winner/runner-up,
  explicit empty outcomes and exact-minimum ties ordered by query/reference ID.
- `plot_crop_comparison_vi.py --query <query-folder> --detection <candidate-run>
  --tau-s 60`: Vietnamese side-by-side plot; no fixed source run.

New runs default to fresh folders in testing/phase_07_matching/runs/trials.
This phase's controlled `run_single_crop` still prepares database/query only;
the Phase 08 runner supplies fixed weights and executes ranking/localization.
No normalization is introduced.
The approved tau80/R80 flow and all historical outputs remain unchanged.
