# Exact Euclidean Distance Transform + label assignment

For each original region, SciPy transforms the inverted original seed mask over
its hull bounding rectangle. It computes exact Euclidean distances between pixel
centers. Candidate ownership is then restricted to covering hulls, with a distinct
eligible runner-up and immutable original pixels.

```powershell
# From Feature_1_4_nonGPS_sampling_characteristics/
.venv312/Scripts/python.exe -B -m experiments.overlap_resolution.exact_edt.benchmark
.venv312/Scripts/python.exe -B -m pytest experiments/overlap_resolution/exact_edt/tests -p no:cacheprovider -q
```

Default: five warmups, 31 samples, 0.10 m/pixel, two-pixel ambiguity band. Each
fresh `runs/run_*/` contains case-specific before/after figures, GeoJSON/NPZ
geometry, per-region metrics, raw timings and logs. The standalone script also
evaluates exact ties, one-pixel ambiguity and full assignment.

`implementation.resolve(prepared, ambiguity_px=2)` returns labels, ambiguity,
eligible best/second-best distances, IDs, counters and an internal wall time.
`ambiguity_px=None` assigns all raster hull pixels; exact ties prefer smaller IDs.

Each transform is O(N_k) in two dimensions; the complete resolver is
O(N + ΣN_k), worst-case O(KN). Regions are processed serially and no K×N distance
tensor is retained. SciPy performs compiled distance-transform work; Python/Numpy
candidate allocation and assignment are included in benchmark timing.

This is exact raster distance, not exact distance to continuous polygon boundaries.
See the [shared README](../README.md) and [complexity analysis](../COMPLEXITY.md)
for preservation rules, metrics, junction caveats and complete pipeline costs.
