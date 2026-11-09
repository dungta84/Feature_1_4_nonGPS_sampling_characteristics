# Convex-hull candidates without EDT — 2026-10-15

Current scope: **generate raw candidates only**. No tau_s, CC selection, NMS,
descriptor partition, W_geom, W_app or S is applied. Production is unchanged.

The original 106 convex hulls are loaded from the pre-EDT `geometry/hulls.geojson`
intermediate of `run_20261014_222936_729740_lab_hull_edt`. The source folder name
does not mean EDT is invoked: the copied hull file is byte-identical, including
all **64 overlapping pairs and 1 touching pair**, with original region IDs.
No inward offset, hull clipping, merging or overlap ownership geometry is applied.

## Backend and limits

The unchanged CGAL wrapper rejects the intersecting hull boundaries before native
execution. The diagnostic script `code/run_lab_hull_no_edt.py` records that failure;
it does not disable validation or fabricate a zero-candidate result.

The separate experiment `code/hull_distance_candidates.py` instead samples
nearest **continuous polygon distances** using Shapely/STRtree, seeds 2x2
ownership junctions, and refines three-distance equations with bounded numerical
least squares. The sampled ownership grid is only a search aid; it never cuts or
modifies the original overlapping polygons. Distance evaluation is float64.

All accepted roots are revalidated with the existing `validate_vertices` logic
against every original hull: inside the image, outside the union, three distinct
nearest region IDs, residual <=0.001 px and fourth-site margin >0.001 px.
Nonisolated/numerically singular ties (Jacobian sigma_min <=1e-8) are excluded.
Repeated numerical roots with the same active triple within 0.001 px are combined;
this is numerical deduplication, not spatial candidate selection by tau_s.

This is **not a CGAL-certified or provably complete GVD construction**. Thin cells,
missed sampled junctions and ill-conditioned ties may cause omissions. Matching
counts across resolutions is a sensitivity check, not a completeness proof.
Candidate indices are new/local to this run; original region IDs are preserved.
The assumed GSD remains 0.1 m/px; prior segmentation limitations remain.

## Current raw-only result

Run: `testing/phase_05_candidates/runs/run_20261015_094735_784843_hull_distance_no_edt/`.

- **171 raw numerically validated candidates**, without spatial filtering.
- Sampling at 2, 1 and 0.5 px independently finds the same 171 roots.
- Maximum triple residual: **1.954e-13 px**; minimum fourth-site margin: **0.122457 px**.
- Source/history hashes and original hull file bytes unchanged.
- Reloaded GeoJSON/JSON identity and all 171 continuous-geometry checks passed.

[Raw candidate image](../../testing/phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt/figures/candidates_no_edt.png) ·
[Candidate GeoJSON](../../testing/phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt/geometry/candidates.geojson) ·
[Run summary](../../testing/phase_05_candidates/runs/trials/run_20261015_094735_784843_hull_distance_no_edt/summary.md).

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_05_candidates.code.run_hull_distance_candidates
.venv312/Scripts/python.exe -B experiments/run_tests.py tests experiments/algorithm_1/phase_05_candidates/tests
.venv312/Scripts/python.exe -B experiments/algorithm_1/testing/code/index_results.py
```

Regression: **354 passed, 8 warnings**, evidence
`experiments/regression/runs/run_4fd974686a/`. Seven new tests cover overlapping
hull preservation, a known exterior triple, a disjoint CGAL control, degenerate
and four-way tie rejection, scale/order determinism and a raw-only export test
that forbids NMS invocation and checks that no tau/NMS artifacts are written.
The first raw-only CLI fixture hit Windows path length limits; the final test uses
a short test-only output path/run ID under the regression temporary directory.

## Earlier attempts and cleanup

The 09:40 run records the direct CGAL rejection. The 09:43 draft additionally ran
NMS, which exceeded the user's requested scope; it is not the current result.
The 09:47 run supersedes it and contains raw generation only. On the owner's
cleanup request, 10 byte-identical files in the 09:43 draft were removed and
mapped to the canonical 09:47 copies. Unique prior files were preserved.
See [cleanup manifest](../../testing/phase_05_candidates/DEDUPLICATION_20261015.json).

## Source consolidation (2026-10-18)

The earlier standalone CGAL no-EDT diagnostic runner is now retained as historical source text. Its unchanged `attempt_candidates()` function lives in `phase_04_gvd/code/geometry.py`. Numerical candidate generation uses the reusable Phase05 runner; see [shared code in core/](../../../../core/README.md). Historical run reports remain unchanged.
