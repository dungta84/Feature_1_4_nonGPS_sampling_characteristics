# Convex hull without EDT: direct candidate-generation attempt

Status: **rejected_intersecting_hull_boundaries**.

106 original convex hulls; 64 overlapping pairs; 1 touching pairs.
Hull coordinates and original parent IDs preserved byte-for-byte. No EDT, inward offset, clipping or merging.

CGAL response: `boundary rings 0 and 2 intersect: regions must be pairwise disjoint (run STEP 1, canopy_regions.find_canopy_regions)`.

Candidate count is unavailable, not zero: the existing wrapper rejects intersecting boundaries before the native engine runs.
No candidate GeoJSON is fabricated when the input contract is rejected. No filtering or Phase 06 is run.

Continuing with unchanged overlapping hulls requires a separately evaluated overlap-capable candidate extractor.
Disabling validation is not a valid workaround: the native traits assume non-intersecting boundary segments.

Original source run and image hashes unchanged. GSD is assumed 0.1 m/px; no localization claim.

![Hulls and overlap](figures/hulls_no_edt.png)
