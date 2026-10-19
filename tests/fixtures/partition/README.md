# Step B deterministic fixtures

`partition_cases.geojson` contains L and U teaching examples, followed by
three increasing-concavity families at n = 32, 64, 128, 256, 512, 1024,
2048 and 4096 (26 polygons total).

Labels come from construction, not CGAL or Shapely:
- L/U have explicitly inset boundary corners.
- Sawtooth rings are x-monotone strips with positive top height. Interior
  downward teeth are reflex. All coordinates are dyadic; the shallow/deep
  families use top heights 15/16 and 1/16 respectively.
- Star rings connect vertices in increasing polar angle, alternate positive
  radii 1 and 1/4, and have half their vertices reflex. Angular gaps below pi
  keep edges in disjoint ordered angular sectors.

All are single simple, CCW, hole-free, positive-area polygons. Star coordinates
are binary64 trigonometric samples; exact arithmetic applies to those supplied
values, not an ideal transcendental circle. Coordinates use a synthetic metre
frame, without aerial provenance. Closure is stored once.

Generated deterministically by
[generate_partition_fixtures.py](../../../experiments/trials/convex_partition/code/generate_partition_fixtures.py).
The generator refuses to overwrite its output. Generate into a fresh path
to reproduce and compare bytes; do not alter the historical crown dataset.

