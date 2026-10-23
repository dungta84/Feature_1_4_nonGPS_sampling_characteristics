# Milestone 4 — Ablations, scientific report and reproducibility

## Prerequisites

Milestones 1–3 have passed their validation gates and results are frozen. Any method changes after final evaluation must create a new run/version; do not overwrite prior predictions or post-hoc revise baseline metrics.

## Goal

Produce a defensible research report that explains what Feature 4 accomplishes on the full HCMUT orthomosaic, how it compares with DenseUAV on independent UAV queries, where errors originate, and what remains unvalidated.

## Planned analyses

1. **Pipeline audit:** compact-set definition, full-R segmentation/GVD completeness limits, raw versus retained vertices, tile seam artifacts and candidate density maps.
2. **Descriptor ablations:** `W_geom` alone, `W_app` alone, combined `S`, fixed `lambda_g:lambda_a` settings; compare binary versus soft occupancy if supported. Explain dimensional scaling and keep model-selection separate from final test.
3. **Sensitivity tests:** angular rotation/heading handling, GSD mismatch, radius/sector count, segmentation noise, cross-date imagery, candidate support/boundary effects. Oracle (GT-assisted) analyses must be visibly distinguished from valid inference.
4. **Error analysis:** maps of successes/failures, pairwise query-level comparison, confidence/ambiguity or nearest-vs-second distance if meaningful, and selected case-study overlays.
5. **Efficiency:** total database-build time, per-query inference time, scoring time, RAM, disk footprint, hardware/software environment.
6. **Ground truth limitations:** source georegistration integrity vs absolute survey accuracy; query DJI EXIF as approximate camera/ground-footprint position, not independently surveyed truth.
7. **Related baseline fairness:** Feature 4 uses full R candidates whereas DenseUAV uses 393 cropped galleries; do not attribute performance differences solely to the descriptor without a matched-reference ablation.

## Report outline

- Problem statement and GNSS-denied operational assumptions.
- Dataset (R 2025, 393 gallery, 112 query 2026) and provenance.
- Full-R segmentation and GVD method with mathematical definitions.
- Descriptor/matching and center recovery conventions.
- Evaluation protocol and provisional geographic GT.
- Main results and ablations with confidence limits/coverage.
- Runtime and reproducibility.
- Failure modes, limitations and follow-up experiments.

## Suggested outputs

```text
outputs/m4_report/<run_id>/
├── report.md
├── tables/
├── figures/
├── ablation_summary.csv
├── reproducibility.md
├── artifact_index.json
└── final_audit.json
```

Use the existing Feature 4 manuscript for mathematical alignment, especially its conditional correctness statement: mathematical exact-match correctness **does not prove** real-flight accuracy or discriminability.

## Acceptance criteria

- [ ] All headline numbers traced to immutable experiment artifacts and evaluation scripts.
- [ ] Manuscript's geometric assumptions and implementation approximations clearly distinguished.
- [ ] Every plot/table has data source and run ID.
- [ ] Ablation parameters fixed without final-test tuning, or analysis explicitly labeled exploratory.
- [ ] Geographic accuracy language calibrated to the quality of available GT.
- [ ] Reproduction commands resolve paths from repo root and never require overwriting historical data.
- [ ] All new code, configs, report, figures, and outputs remain under `hcmut_feature 4/`.
- [ ] Final handoff summarizes achieved milestones, open blockers and next research questions.
