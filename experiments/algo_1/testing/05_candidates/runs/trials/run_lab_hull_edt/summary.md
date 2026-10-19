# Lab/Otsu crowns → convex hull → EDT → Voronoi

Regions: 106. Hull overlap pairs: 64.
EDT overlap pairs: 0; touching pairs: 65.
Convex regions after EDT: 0/106.
Validated interior candidates: 173; rejected: 0.
Maximum tie residual: 6.83860257e-08 m; tolerance: 0.0001 m.

EDT is exact distance to original raster seed centers, restricted to each hull;
original vector regions are preserved during EDT. Expansion ambiguity threshold: 2.0 px.
CGAL handoff applies a separate inward offset of 0.05 px (0.005000000000000001 m)
to all EDT regions to remove touching boundaries. Removed area: 18.3732296 m².
Candidates use distances to these final polygonal sets, with original IDs.
Convexity is not guaranteed after EDT; hulls are not taken again.

GSD 0.1 m/px is assumed, not measured. Lab crowns leave
1158 canopy pixels without labels before separation (known legacy limitation).
This is an experimental geometry preview, not full Algorithm 1 compliance or a flight accuracy result.
No descriptor, riverbank candidate or localization is computed.

![Pipeline](figures/pipeline_comparison.png)
![Candidates](figures/voronoi_candidates.png)
