# Feature 4 Progress Report — 4 October 2026

## Implemented milestone

The next task from `REPORT_2_OCTOBER.md` is implemented and verified:

- Explicit `fixed_heading_zero=True` in the pose matcher and `DroneParams`,
  exposed as CLI `--fixed-heading-zero`. It overrides heading priors and skips
  coarse heading search and fine refinement. The existing search default remains.
- Selected query candidate ID, type and local coordinates, plus up to five
  individual reference candidate IDs, types, map coordinates and L2 distances.
  Public types are `voronoi` and `canopy_river`.
- Selection over the top 10 ranked query candidates and all filtered reference
  candidates. The selected query's reference distances determine Top-5; no
  image-level aggregation or spatial suppression is applied to that list.
  Ties use query rank, reference ID, then database order.
- Existing centre-offset estimator reused. Empty inputs return no estimate;
  ambiguous results retain the estimate and Top-5 with `success=false`.
- Reproducible RGB crop evaluation with independent Lab/Otsu and watershed
  processing, evaluation-only GT, segmentation diagnostics and localization plots.

The baseline is assumed GSD 0.10 m/px, SABD R=6 m, 4 rings, 16 sectors,
L1 normalization and L2 distance. Both segmentation calls receive
`veg_threshold=None`. Existing filters use entropy >= 0.3, full descriptor disks,
and a 1 m query core-disk margin. The reference retains 216 candidates
(97 Voronoi, 119 interface), from 106 segmented canopy regions.

## Measured crop results

Reference: `examples/rung-ngap-man-can-gio-viviu-14.jpg`, **876 × 1095 pixels**.
All windows are `(x0, y0, width, height)` in upper-left pixel-edge coordinates.

| Query | Window | Query candidates | Centre error | Result |
|---|---|---:|---:|---|
| non_square | (100, 400, 360, 240) | 7 | 0 px / 0 m | Accepted |
| river_crop | (500, 350, 300, 300) | 10 | 1 px / 0.10 m | Accepted |
| matching_failure | (300, 250, 300, 300) | 10 | 327.563 px / 32.756 m | Ambiguous, ratio 0.97 |
| no_candidates | (700, 300, 176, 240) | 0 | No estimate | No usable candidates |

The last diagnostic window was corrected to fit the actual image width;
the initially proposed width of 320 extended beyond the image. The crop
generator correctly rejected that attempted window.

For the non-square example, the selected query point is `q0003`, type
`canopy_river`, at local `(16.85, 11.15)` m. Its best reference point is
`r0212` at `(26.85, 56.65)` m, descriptor distance 0.0004490079.
The predicted and GT centres are `(280, 520)` in pixel-edge coordinates,
or `(28, 57.5)` m. Heading is exactly 0 degrees and scale was not searched.

GT is first read after localization. Existing `position_px` uses pixel-centre
indices, so evaluation adds 0.5 to each component. GT world coordinates use
`(center_x * gsd, (reference_height - center_y) * gsd)`.

Outputs are in `results/fixed_heading_2026_10_04_verified/`: saved map,
plain query PNGs and sidecars, `summary.json`, per-query `result.json`,
canopy/river masks, `segmentation.png` and `localization.png`.
The existing-query invocation was also verified in
`results/fixed_heading_single_2026_10_04/`.

Visual inspection confirms visible canopy/water separation and interface points.
Dense canopy remains merged into large regions in parts of the watershed output.
The difficult crop has a substantially different Otsu threshold (about 8.12,
versus 16.18 for the reference); this is a diagnostic observation, not proof of
the matching failure's cause. The narrow river crop has too few usable features
after filtering. These failures are retained rather than hidden by parameter tuning.

## Verification and reproduction

Full suite: **93 passed, 8 dependency deprecation warnings, 14.26 seconds**.
Tests cover strict zero heading with search disabled, known translation in a
non-square local frame, candidate Top-5 and short lists, repeated image IDs,
tie ordering, empty inputs, selected candidate type, CLI opt-in behavior,
pixel-edge evaluation and GT read ordering. Existing rotation tests pass.

From the Feature directory, using a fresh output directory:

```powershell
.\.venv312\Scripts\python.exe -B examples/evaluate_fixed_heading.py --out results/fixed_heading
.\.venv312\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
```

## Cross-check against the 10-day plan

The implementation advances the crop/diagnostic work in Days 2–3, reuses the
existing geometry and descriptors in Days 4–6, completes this milestone's Day 7
candidate matching, and demonstrates Day 8 centre estimation and GT evaluation.
It does not complete the entire 10-day plan.

Next: diagnose segmentation/candidate failures, evaluate the planned 10–20 crops
with a defined retrieval correctness tolerance, then perform Day 9 brightness,
blur, noise and compression experiments. Day 10 final delivery remains pending.
The few selected examples establish integration, not general localization accuracy.
GSD remains an assumed experimental scale rather than measured georeferencing.
