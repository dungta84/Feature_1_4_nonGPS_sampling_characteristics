# Independent crop candidate detection

7 convex hulls; 4 valid raw vertices; 3 CC medoids at tau_s=60 px.

Computed from crop RGB independently; reference positions used for evaluation only.
No EDT, inset, matching or localization. Numerical backend is not certified complete.

![Independent vertices](figures/crop_hulls_vertices.png)
![Reference comparison](figures/reference_comparison.png)

## Validation and interpretation

97 tests passed, 0 failed; one dependency deprecation warning.
Repeated crop detection and clustering are identical. All raw candidates pass the original hull-distance validation.

| Reference ID | Nearest raw vertex distance px | Nearest retained distance px |
|---|---:|---:|
|96|0.669900|44.804247|
|105|4.415284|4.415284|
|115|3.584664|3.584664|

Raw crop IDs 0 and 1 form one 45.473640 px component; the existing tie breakers retain ID1.
Only two of the three retained crop centers have complete R60 disks. No candidates were discarded for this reason.
This verifies detection on this particular crop, not universal small-image repeatability.
