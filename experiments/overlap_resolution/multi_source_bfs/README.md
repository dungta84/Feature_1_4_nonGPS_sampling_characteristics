# Multi-source BFS / label propagation

Every original seed pixel of an ID enters a FIFO queue at distance zero. The
four-neighbor traversal computes that ID's Manhattan distances within its hull
bounding rectangle. Distinct-region fronts are streamed into eligible winner and
runner-up candidates, preserving alternatives and keeping original pixels fixed.

```powershell
# From Feature_1_4_nonGPS_sampling_characteristics/
.venv312/Scripts/python.exe -B -m experiments.overlap_resolution.multi_source_bfs.benchmark
.venv312/Scripts/python.exe -B -m pytest experiments/overlap_resolution/multi_source_bfs/tests -p no:cacheprovider -q
```

Default: five warmups, 31 samples, 0.10 m/pixel, two-pixel ambiguity band. Each
fresh `runs/run_*/` contains case-specific before/after figures, GeoJSON/NPZ
geometry, per-region metrics, raw timings and logs. The standalone script also
evaluates exact ties, one-pixel ambiguity and full assignment.

`implementation.resolve(prepared, ambiguity_px=2)` returns labels, ambiguity,
eligible best/second-best distances, IDs, counters and an internal wall time.
`ambiguity_px=None` assigns all raster hull pixels; exact ties prefer smaller IDs.

The distance map is Θ(N_k); the complete resolver is O(N + ΣN_k), worst-case
O(KN). BFS counts queue pushes and neighbor checks. Python scalar queue traversal
can be slower than compiled EDT despite comparable grid bounds. Four-neighbor
distance is orientation dependent and is not Euclidean distance.

See the [shared README](../README.md) and [complexity analysis](../COMPLEXITY.md)
for preservation rules, metrics, junction caveats and complete pipeline costs.
