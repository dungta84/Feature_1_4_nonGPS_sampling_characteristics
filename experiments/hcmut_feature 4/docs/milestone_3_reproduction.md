# M3 reproduction and validation contract — 2026-10-23

Run from the repository root with the existing `.venv312` interpreter. The
sibling `Dataset/` layout, existing dataset projection interpreter, original
M1 bundle `full_867dd819c5`, preparation cache, M2 database `run_0bdfeb70d2` and
development bundle `run_99b82bc2cd` are required. They are read-only dependencies;
this procedure neither prepares a new dataset nor rebuilds M1/M2.

## Continue inference

```powershell
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' infer --reuse-run 'experiments/hcmut_feature 4/outputs/m3_benchmark/run_c194d585af'
```

This creates a fresh `outputs/m3_benchmark/run_<id>/`. Every completed checkpoint
in the old plan is checked against its image hash and all recorded artifact
hashes. Frozen descriptor settings, reference manifest and consumed algorithm
sources must agree. Adapter changes are recorded in the new inference plan.
The completed cached pipelines are reranked/spot-checked/exported, while missing
queries undergo fresh extraction. Incomplete directories in the old run remain
untouched. Thus `checkpoint_reused=false` in the new progress log does not mean
that a cached query pipeline was recomputed; inspect `task.cached` and
`diagnostics.query_pipeline_reused` for that distinction.

To continue after another interruption, supply the newly interrupted run to
`--reuse-run`; it again creates a fresh destination. `infer --run <existing>` is
safe only for an intact resumable directory or a fully frozen run: the scheduler
refuses to overwrite an incomplete per-query directory. A frozen run is audited
and returned without repeating inference.

All 112 rows, including explicit failures, are serialized before
`prediction_manifest.json` is written. Inference reads query RGB and names, not
query metadata/GPS, GT or DenseUAV predictions. The 3 development and 109
remainder labels are retained; the overall study is exploratory because this
dataset was already inspected in earlier work.

## Evaluate and test

Use the `M3_RUN` printed by inference, then the `M3_EVALUATION` printed by scoring:

```powershell
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' evaluate --run '<M3_RUN>'
& '.\experiments\hcmut_feature 4\scripts\run_m3.ps1' test --run '<M3_RUN>' --evaluation '<M3_EVALUATION>'
```

The evaluator validates the complete prediction manifest before opening query
GT. It checks all 4,408 native-pixel/UTM coordinate conversions using the existing
dataset interpreter's pyproj, then joins authoritative GT IDs by image path.
Projected distance tolerance is `1e-6 m`; native-pixel round-trip tolerance is
`2e-7 px`. These test coordinate arithmetic, not surveyed geographic accuracy.
An independent metric implementation is compared with the dataset's existing
geographic scorer (`1e-9 m` absolute / `1e-12` relative error agreement).

The prediction target is the matched reference vertex, not an independently
recovered image center. All-query error statistics assign `+infinity` to no
candidate, exact-minimum ambiguity and processing exceptions. Finite-only
statistics remain explicitly conditional. Success@10/20/50 m always uses all
112 queries; counts accompany fractions. A wrong finite prediction is not a
missing-output failure. Diagnostic coordinates for exact ties do not override
the failure policy.

GT-assisted nearest-reference coverage and query geometry diagnostics run only
after prediction freeze. They cannot select predictions or change parameters.
All 4,408 geometric vertices and the 3,483 descriptor-eligible subset have
separate coverage tables. Query-center offset errors cannot be isolated without
independent physical scale, heading and correspondence information.

## Runtime and source integrity

M3 preserves inherited `TEMP`, `TMP`, `TMPDIR` and import paths. Caches and GDAL
scratch have fresh directories under `outputs/m3_tmp/`; pytest explicitly sets
its `--basetemp` under `outputs/m3_tests/`. M1's immutable launcher still has its
historical TEMP/TMP requirement and is not invoked by M3. The initial combined
test attempt exposed three legacy coordinate-launcher failures; its log is
preserved. M3's focused suite covers unchanged M1 geometry/artifact hashes and
performs a separate read-only check of every exported coordinate.

Original fresh query processing times are recovered through cached-diagnostic
provenance, including M2 and prior M3 runs. Replay latency is not substituted for
original inference. Continuation wall time excludes earlier interrupted runs;
wall/112 measures throughput with reuse, not serial latency. Recorded peak
memory is per inference process, not total simultaneous worker memory.

Source manifests retain exact bytes. The project `.gitattributes` disables
newline conversion so Git preserves mixed historical CRLF/LF source hashes.
Generated outputs and environments remain ignored. DenseUAV comparison,
parameter tuning and M4 are outside this continuation.
