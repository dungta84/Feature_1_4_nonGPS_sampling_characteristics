# Codex master prompt — HCMUT Feature 4 (reference-first)

You are working in the current `Feature_1_4_nonGPS_sampling_characteristics` repository and have access to the nearby `Dataset` directory. Implement the research roadmap documented by FOUR milestone files in this directory, **one milestone at a time**. Begin with **Milestone 1 only**; do not implement subsequent milestones without explicit approval.

## Scope and directory contract

Create a new project directory **at the same level as `experiments/`**, with the exact name **`hcmut_feature 4`** (note the space):

```text
<repository-root>/
├── experiments/                  # existing; preserve
├── hcmut_feature 4/              # NEW; all new project code, configs, tests, docs and outputs
│   ├── CODEX_MASTER_PROMPT.md
│   ├── MILESTONE_1_GVD.md
│   ├── MILESTONE_2_REFERENCE_AND_LOCALIZATION.md
│   ├── MILESTONE_3_BENCHMARK_AND_DIAGNOSTICS.md
│   ├── MILESTONE_4_REPORT_AND_REPRODUCIBILITY.md
│   ├── src/
│   ├── scripts/
│   ├── configs/
│   ├── tests/
│   ├── docs/
│   └── outputs/                   # versioned run folders, never overwritten
└── ...
```

Keep **all newly authored code and generated outputs** inside `hcmut_feature 4/`. It is acceptable to **read/import existing repository components** from their original locations and read input datasets externally, but do not edit, copy wholesale, regenerate or overwrite the original datasets, 393 gallery, 112 queries, DenseUAV results, older experiment runs or reference databases. If Python packaging cannot import a directory with a space using ordinary dotted syntax, use a `scripts/` entrypoint and a `src/` importable package name such as `hcmut_feature4` **inside** the required folder; do not rename the project directory. Use path resolution anchored to the script/repository root, not fragile current-working-directory assumptions.

## Confirmed repository context (verify against live files; do not take descriptions on faith)

- Source orthomosaic R (2025): `Dataset/BK_Dien_Hong_Merged/BKHCM_Dien_Hong.png`, reported at **24,708 × 29,878 px**. Embedded geographic metadata reportedly provides a source EPSG:4326 transformation; target metric CRS is **EPSG:32648**. Validate transforms from actual metadata and pixel conventions.
- DenseUAV evaluation dataset: `Dataset/HCMUT_DenseUAV_Eval_V2/`. Its `tools/prepare_dataset.py` reportedly generated **393 gallery images** from R with grid centers 20 m apart, each **100 m × 100 m**, **512 × 512 pixels**, north-up, with geographic fields in `metadata/gallery.csv`. The 112 queries are independent 2026 UAV JPEGs. **Do not reproduce gallery** during Milestone 1.
- Old code: `experiments/ref_query/database.py` constructs candidate and descriptor data using Lab/Otsu crowns, hulls and numerical GVD-like candidates; `experiments/hcmut_v2_feature4/` instead built its reference features separately on each of 393 gallery crops. The old **2,491-descriptor database is NOT equivalent to running GVD once over full R**.
- Manuscript Feature 4 uses compact-set distance functions, order-three Voronoi ties, optional boundary-constrained pairwise ties, and at each retained candidate a geometry/appearance integral descriptor `S = W_geom ⊕ W_app`. The numerical candidate finder currently may not guarantee discovery of **all** true vertices: do not describe a raster approximation as mathematically exhaustive.
- Query geolocation based on DJI EXIF is **provisional** ground truth. Keep georeferencing consistency and independently surveyed positional accuracy separate.

## Working principles

1. **Read/audit before implementing.** Identify existing segmentation, compact-set, distance transform, candidate-generation and georeferencing functions; cite exact paths/functions in a short audit note under `docs/`.
2. **Preserve raw vs retained vertices.** Raw approximate order-three/higher-order candidates and clustered/filtered candidates must be separately exported. Record tie residuals and fourth-nearest gap where computable. Boundary-constrained candidates must be labeled separately.
3. **Full-reference coherence.** Process the giant orthomosaic via memory-bounded tiling/windows as needed. Handle halo margins, compact sets crossing tiles, merging/identity across tiles and duplicate candidate removal in global R coordinates. Do not silently treat tiles as independent references.
4. **Coordinate integrity.** Make pixel-edge versus pixel-center conventions and image y-down vs mathematical y-up explicit. Convert `R pixel → EPSG:4326 → EPSG:32648` with a CRS transformation, not a fixed GSD multiplication. Keep original float coordinates and record source transform provenance.
5. **No evaluation leakage.** Never use query GPS/GT, DenseUAV predictions, or final test errors to construct or tune the reference candidates or inference predictions.
6. **Versioned and auditable results.** Every command should write to `outputs/<stage>/<run_id>/` with config snapshot, input hashes, software versions, diagnostics, manifest and clear failure states; no overwriting, no silent fallbacks.
7. **No commits/push unless explicitly requested.** Do not modify `experiments/`, `Dataset/`, stored 393 gallery, 112 queries or historical runs.
8. **Test on a small representative, manually inspectable area first.** Compare reference-derived coordinates against known metadata/crop transform test points, then scale to R. Report runtime/RAM and known completeness limitations.

## Execution plan

Read these milestone specifications in order:

1. `MILESTONE_1_GVD.md` — **implement this now only**: audit → reference metadata → full-R compact sets → GVD candidates/vertices → coordinates → visual checks.
2. `MILESTONE_2_REFERENCE_AND_LOCALIZATION.md` — later: 128D reference descriptors from full-R vertices, independent query processing, candidate-to-query-center localization.
3. `MILESTONE_3_BENCHMARK_AND_DIAGNOSTICS.md` — later: frozen 112-query assessment against existing DenseUAV 393-gallery baseline, geographic error and diagnostic analyses.
4. `MILESTONE_4_REPORT_AND_REPRODUCIBILITY.md` — later: ablations, error analysis, scientific report, complete reproducibility.

## Immediate deliverable: Milestone 1

- Produce an audit and concrete implementation plan with anticipated memory, runtime and correctness risks.
- Implement and test Milestone 1 in the required new directory; run representative region pilot first.
- Then, if feasible under available resources, run on the complete R. If not feasible, leave validated, resumable commands and a precise blocker report, **never claim the full-R GVD completed**.
- Return actual file paths, exact commands, number of compact sets, raw vertices, retained vertices, rejected vertices (by reason), georeferenced vertex counts, runtime, peak RAM, and visual outputs. If any number is unavailable, explicitly say why.
- Stop after Milestone 1; ask for confirmation before building descriptors, processing queries, or benchmarking.
