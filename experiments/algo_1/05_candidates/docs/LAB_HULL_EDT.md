# Lab/Otsu crowns → convex hull → EDT → Voronoi preview

Run from the repository root:

```powershell
.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_05_candidates.code.run_lab_hull_edt
```

Configuration: [lab_hull_edt.json](../configs/lab_hull_edt.json).
Each run creates a fresh directory under `experiments/algorithm_1/testing/phase_05_candidates/runs/`.
Refresh the [run index](../../testing/RUN_INDEX.md) after execution.

The experiment uses existing production Lab/Otsu watershed crowns and takes each
original region's convex hull, keeping parent IDs. It then uses the existing exact
EDT overlap resolver: distance to original raster seed centers, ownership restricted
to each hull, original geometry locked, and a 2 px ambiguity band on expansion.
The EDT export can still have touching closed boundaries. A separately reported
0.05 px inward offset on each region supplies disjoint polygonal sets to the existing
CGAL engine. No convex hull is reapplied after EDT: that could recreate overlaps.
Final sets can be nonconvex; geometry changes and lost area are reported explicitly.

CGAL order-three vertices inside the image are independently checked with Shapely
distances to all final sets: three distinct parent IDs, outside their union, triple
distance residual ≤ 0.001 px, and strictly positive fourth-site margin exceeding that
tolerance. No legacy stability, full-descriptor-disk, entropy or top-L filter is applied.
No riverbank candidates, descriptors, matching or localization are computed.

First run: `run_20261014_222936_729740_lab_hull_edt` (2026-10-14, UTC+07:00).
106 crowns → 106 convex hulls with 64 overlapping pairs → EDT with zero area-overlap
pairs and 65 touching pairs → inward-offset handoff with no touching pairs →
173 independently validated in-domain Voronoi candidates, zero rejected.
Maximum triple residual: 6.83860257e-08 m, tolerance 0.0001 m.
All 106 EDT outputs are nonconvex. Handoff offset removes 18.3732296 m² from the EDT outputs.

Image: `examples/rung-ngap-man-can-gio-viviu-14.jpg`, 876×1095 px.
The 0.1 m/px scale is assumed. Lab crowns retain the known 1158 canopy pixels without
labels before separation. This preview does not establish full Algorithm 1 compliance.
Shapely emitted buffer RuntimeWarnings during this run; all exported handoff geometries
were verified valid, nonempty, and pairwise disjoint and all displayed candidates passed
independent validation. The warnings are retained as a numerical implementation limitation.

Run artifacts include four-stage comparison, candidate overlay, all geometry stages,
labels, candidate coordinates/parent IDs, per-region EDT metrics, input hash, and parameters.
Generated outputs are ignored by Git; code, configuration and this report are committed.

Validation: four new regression tests passed (geometry roundtrip with holes and multiple
components, sparse-ID CGAL vertices, rejection of unequal/four-way ties, and synthetic
EDT-to-CGAL integration). Evidence: `experiments/regression/runs/run_707c1dffb5/`.
The initial combined invocation with legacy overlap tests stopped during pytest setup:
that group's conftest requires temporary files inside `overlap_resolution/`, conflicting
with the centralized regression runner. No legacy code or temporary-directory settings
were changed; the four phase tests passed through the required regression runner.
