# Synthetic convexity positive controls

`synthetic_convex_polygons.geojson` contains 20 synthetic, hole-free, single-component
polygons for convexity detection. It complements the historical canopy dataset;
it does not replace, modify or derive geometry from that dataset. Each polygon
has a stable `region_id`, construction details, and independent expected labels.
The 20 polygons contain 420 vertices excluding closing duplicates, with 10 CW
and 10 CCW exteriors. All GeoJSON rings explicitly repeat their first vertex.

Coordinates use an artificial local metre frame with x right, y up and a
lower-left origin. A 4-column, 5-row grid keeps all polygons disjoint inside
`(0, 87.6, 0, 109.5)`. These coordinates have no aerial-image provenance or
georeferencing. `coordinate_canvas.png` is a generated plain-white RGB image
of size 876 × 1095; it is a synthetic plotting canvas, not an aerial image or
evidence of measured GSD. Its matching dimensions allow the existing report
command to use its fixed plotting domain without changing that command.

| Region ID | Shape | Vertices | Winding |
|---|---|---:|---|
| 1 | Right triangle | 3 | CCW |
| 2 | Scalene triangle | 3 | CW |
| 3 | Rectangle | 4 | CCW |
| 4 | Slender rectangle | 4 | CW |
| 5 | Regular pentagon samples | 5 | CCW |
| 6 | Rotated regular pentagon samples | 5 | CW |
| 7 | Regular hexagon samples | 6 | CCW |
| 8 | Rotated regular hexagon samples | 6 | CW |
| 9 | Irregular pentagon | 5 | CCW |
| 10 | Irregular heptagon | 7 | CW |
| 11 | Rectangle with two collinear edge vertices | 6 | CCW |
| 12 | Triangle with three collinear edge vertices | 6 | CW |
| 13 | Regular 10-gon samples | 10 | CCW |
| 14 | Rotated regular 10-gon samples | 10 | CW |
| 15 | Regular 20-gon samples | 20 | CCW |
| 16 | Affine ellipse 20-gon | 20 | CW |
| 17 | Regular 50-gon samples | 50 | CCW |
| 18 | Affine ellipse 50-gon | 50 | CW |
| 19 | Regular 100-gon samples | 100 | CCW |
| 20 | Affine ellipse 100-gon | 100 | CW |

The integer triangles, rectangles and irregular polygons are specified directly.
Regular polygon families sample equal angles on a circle; ellipse families apply
positive unequal axis scales. Analytic coordinates are rounded to six decimal
places during construction, so stored regular families are finite-precision
samples rather than exact algebraic regular polygons. No existing input geometry
is rounded, snapped, repaired or simplified.

Expected convex labels come from construction and a separate exact-rational
certificate, not from the production CGAL classifier. The certificate checks
distinct finite vertices, nonzero signed area, all vertices in the interior
half-plane of every directed edge, and every nonadjacent edge pair for
intersection. `Fraction(float)` represents the exact stored binary64 values,
so no geometric tolerance can hide an inward dent. Collinear boundary vertices
are retained and allowed. Its O(n²) verification cost is a fixture-validation
cost, not the complexity of CGAL convexity classification.

Run from the repository root using the verified environment:

```powershell
.\.venv312\Scripts\python.exe -B tests/fixtures/convexity/generate_convex_fixtures.py --check
.\.venv312\Scripts\python.exe -B -m pytest -v tests/test_convexity_fixtures.py
```

The generator uses only Python's standard library, no RNG and no geometry
classifier. Existing destinations are refused unless `--check` is requested;
check mode reads and compares artifact bytes without writing.

See the [tested CLI demonstration](../../../docs/Task01_Convex_and_Algo1/convex/check_convex/CLI_DEMO.md)
for synthetic/real runs, classification outputs, visualizations and the supervisor
script. Regeneration supports `--output` and `--canvas` pointing to fresh paths;
automated tests verify reproduction without replacing these fixture artifacts.
