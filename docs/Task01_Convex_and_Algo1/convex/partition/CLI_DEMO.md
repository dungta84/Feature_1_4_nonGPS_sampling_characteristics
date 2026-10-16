# Step B — CLI and supervisor demonstration

Execution record: **2026-10-09**. Commands below run from the repository root
`Feature_1_4_nonGPS_sampling_characteristics`. If your terminal is in its
parent `Task01_Convex_and_Algo1`, first run:

```powershell
Set-Location .\Feature_1_4_nonGPS_sampling_characteristics
```

Use the verified Python directly; activation is optional. The preserved
Python 3.14 `.venv` is not the verified `.venv312` environment.
The commands were originally executed before the output reorganization.
Their paths below now point to `results/convex_partition/partition/`;
the original logs retain their original execution paths. **These runs exist**:
choose a new final folder name when repeating a command. There is no overwrite
or force flag.

## Flow and outputs

Dataset provenance and how inputs pass validation/testing are documented in
[DATA_PIPELINE.md](DATA_PIPELINE.md). Classification-only output lives in
`results/convex_partition/check_convex/`; this CLI writes partition runs under
`results/convex_partition/partition/`, including its convex-control runs.

GeoJSON with unique integer `region_id` → existing Step A CGAL validation
and classification → copied CCW single ring → exact CGAL partition → exact
CGAL partition/piece/area checks → independent GEOS coverage checks →
CSV, JSON, closed-ring GeoJSON and PNGs. No segmentation is rerun.

`greene` is the primary backend; `hertel_mehlhorn` is a comparison.
`both` writes separate backend subdirectories. Convex inputs return one
unchanged represented polygon. Holes, multiple components, invalid IDs and
invalid rings have explicit failure rows; they cannot become successful pieces.

Every backend run writes:

- `metrics/partition_regions.csv`: parent-level diagnostics and timings.
- `metrics/partition_summary.json`: hashes, kernel/build, tolerances,
  fragmentation, failures and full per-region records.
- `geometry/convex_pieces.geojson`: accepted convex pieces only, with
  `parent_region_id`, `piece_id` and `display_id`.
- `figures/01_regions_original.png`, `02_regions_classified.png`,
  `03_regions_convex_partitioned.png`, `04_before_after_comparison.png`.
- `figures/zoom_region_XXX.png` for the selected demonstration parents.

Parent labels refer to source regions. Labels such as `97.1` identify pieces;
they are placed at interior display anchors, **not candidates x*** or vertices.
Zooms label at most 24 largest pieces but draw every piece, including tiny ones.
Local metre axes use the fixed aerial domain `(0,87.6,0,109.5)`,
x right/y up and image `origin="upper"`; GSD 0.10 m/px remains assumed.

## Executed PowerShell commands

### L/U teaching examples, then individual real crowns

```powershell
.\.venv312\Scripts\python.exe -B -m gvd_uav.polygon_partition --geojson tests/fixtures/partition/partition_cases.geojson --region-id 1 --region-id 2 --algorithm both --out results/convex_partition/partition/step_b_2026_10_09/teaching_L_U --warmups 5 --samples 31 --min-sample-ms 10

foreach ($DemoRegion in @(27,64,97,90,88,2,8)) {
    .\.venv312\Scripts\python.exe -B -m gvd_uav.polygon_partition --geojson examples/output_steps/C_k_crowns.geojson --image examples/rung-ngap-man-can-gio-viviu-14.jpg --region-id $DemoRegion --algorithm both --out "results/convex_partition/partition/step_b_2026_10_09/individual/region_$DemoRegion" --warmups 5 --samples 31 --min-sample-ms 10
    if ($LASTEXITCODE -ne 0) { throw "Region $DemoRegion failed" }
}
```

Teaching output: Greene L/U = 3/4 pieces; HM L/U = 2/3 pieces.
All seven individual crowns passed both exact and independent checks.
These are partitions, not a claim of the minimum possible number of pieces.

### All 106 historical crowns, then 20 convex controls

```powershell
.\.venv312\Scripts\python.exe -B -m gvd_uav.polygon_partition --geojson examples/output_steps/C_k_crowns.geojson --image examples/rung-ngap-man-can-gio-viviu-14.jpg --algorithm both --out results/convex_partition/partition/step_b_2026_10_09/crowns_all --warmups 5 --samples 31 --min-sample-ms 10

.\.venv312\Scripts\python.exe -B -m gvd_uav.polygon_partition --geojson tests/fixtures/convexity/synthetic_convex_polygons.geojson --algorithm both --out results/convex_partition/partition/step_b_2026_10_09/convex_controls --warmups 5 --samples 31 --min-sample-ms 10
```

Convex controls intentionally have no aerial-image background. See
[TECHNICAL_REPORT.md](TECHNICAL_REPORT.md) for actual counts and measurements.

### Scaling and regression tests

```powershell
.\.venv312\Scripts\python.exe -B examples/benchmark_convex_partition.py --algorithm both --out results/convex_partition/partition/step_b_2026_10_09/scaling --warmups 5 --samples 31 --min-sample-ms 10

.\.venv312\Scripts\python.exe -B -m pytest -v --junitxml=results/convex_partition/partition/step_b_2026_10_09/evidence/pytest.xml
```

Full regression result: **306 passed, 8 existing dependency warnings, 35.68 s**.
Step B adds 146 tests, including both algorithms, CW/CCW, closure, collinear
boundaries, tiny polygons, L/U, narrow necks, invalid/self-intersecting rings,
unsupported topology, output conflicts, all crowns, 20 convex controls and
26 constructed concave examples. Scaling has 24 cases per backend:
three families × n = 32 through 4096 by doubling.

Repeated samples measure native partition and CGAL piece construction/destruction
on a prevalidated polygon, excluding parsing, validation, verification, bindings
and export. Each block lasts at least 10 ms; 5 warmups and 31 retained samples
supply median/P90. CSV records normalized timings and doubling ratios. The
theoretical partition bound is O(n log n) for Greene, distinct from the O(n)
convexity scan, O(n log n) input validation and output-sensitive verification.
Empirical slopes are not proofs; see the technical report's source-backed table.

`--samples 0` disables repeated benchmarking, useful for quick visualization.
It was exercised by the automated CLI tests, including both backends and
failure exits. Exit 0 means all regions succeeded, 1 records geometry failures,
and 2 indicates a configuration/file/output error.

## Inspect results

The CSV and JSON inspection commands were exercised after artifact generation.

```powershell
$GreeneRun = 'results/convex_partition/partition/step_b_2026_10_09/crowns_all/greene'
$Summary = Get-Content "$GreeneRun/metrics/partition_summary.json" -Raw | ConvertFrom-Json
$Summary.counts
$Summary.failures
Import-Csv "$GreeneRun/metrics/partition_regions.csv" | Select-Object region_id,n_vertices,n_pieces,is_partition_valid,partition_median_us,tiny_piece_count
Test-Path "$GreeneRun/figures/04_before_after_comparison.png"
Get-FileHash examples/output_steps/C_k_crowns.geojson -Algorithm SHA256
```

To open pictures on the supervisor's Windows machine:

```powershell
Invoke-Item "$GreeneRun/figures/04_before_after_comparison.png"
Invoke-Item "$GreeneRun/figures/zoom_region_097.png"
Invoke-Item 'results/convex_partition/partition/step_b_2026_10_09/scaling/figures/05_scaling_and_doubling.png'
Invoke-Item 'results/convex_partition/partition/step_b_2026_10_09/scaling/figures/06_normalized_scaling.png'
```

These `Invoke-Item` commands are manual demo actions; this execution inspected
the saved images directly without launching the desktop image viewer.

## 3–5 minute demo for Mr. Huu

1. **0:00–0:45:** Show the L teaching example before/after: the concave input
   is preserved as a union of three Greene pieces. Explain parent versus
   piece labels, then contrast HM's two pieces.
2. **0:45–1:45:** Show region 97's aerial zoom and the full before/after image.
   Orange is the original nonconvex boundary; blue is the new internal partition.
   Each output piece keeps parent 97. All crowns use the same source geometry,
   image, scale and axes.
3. **1:45–2:45:** Inspect the CSV/summary: 106 valid nonconvex inputs, accepted
   partitions, no failed region IDs. Explain that convex controls stay at one
   piece. Mention the explicit, geometry-preserving output-edge subdivision on
   region 47, with raw and final validator status both recorded.
4. **2:45–3:45:** Show scaling/normalized plots and median/P90 data. Greene has
   a documented O(n log n) geometric-operation bound. HM's linear claim applies
   only after triangulation; it is not the default chosen by this complexity
   gate. Explain that parsing/verification/rendering are separate costs.
5. **3:45–4:30:** Point out tiny fragments and the open descriptor-quality
   question. No pieces have been promoted to new Voronoi sites. Algorithm 1
   is still deferred. If running live, use a fresh output path and one selected
   crown; use the saved full benchmark for the timing discussion.

## Troubleshooting

| Symptom | Action |
|---|---|
| `.venv312/Scripts/python.exe` missing | Confirm the terminal is in the Feature repository. Follow [Windows setup](../../../WINDOWS_SETUP_NGHIA.md) to create the verified environment; preserve the old `.venv`. No missing-environment recovery was claimed as executed here. |
| Import has no partition functions / native build fails | Reinstall the editable package after C++ changes using the tested build command below. Check the MSVC/vcpkg log; do not patch `PYTHONPATH`, `sys.path`, `TEMP` or `TMP`. |
| Input/image missing | Use `Test-Path` / `Resolve-Path`; the image must be the original 876×1095 file for the fixed domain. Do not substitute another aerial image with this transform. |
| "refusing to overwrite" | Choose a new `--out` directory. Do not delete an old run or use an invented force flag. |
| Existing directory after a failed run | A run can leave partial **new** artifacts. Inspect its log, fix the cause and rerun into another fresh directory. |
| Exit 1 / verification_failed | Inspect parent ID, `reason`, raw/final CGAL flags and independent checks; failed geometry is excluded from accepted GeoJSON. No hull, buffer or silent HM fallback is performed. |
| Benchmark feels slow | It intentionally measures repeated blocks. Use `--samples 0` for a visual-only run and retain the saved benchmark; do not call that run a timing experiment. |

Tested Release build command (the scikit-build backend supplies CMake):

```powershell
.\.venv312\Scripts\python.exe -B -m pip install -e '.[test,plot]' -v "-Ccmake.define.CMAKE_TOOLCHAIN_FILE=$((Get-Location).Path)/.tools/vcpkg/scripts/buildsystems/vcpkg.cmake" '-Ccmake.define.VCPKG_TARGET_TRIPLET=x64-windows-static-md'
```

Reports/logs are under the fresh
[execution directory](../../../../results/convex_partition/partition/step_b_2026_10_09/).
Source datasets and the historical outputs still present match their baseline
hashes. The preservation audit found 12 historical Step A artifacts absent
from their original paths; see the technical report and preservation evidence.
This execution does not recreate those historical files.


## Reorganized-path verification — 2026-10-09

Original runs were moved with byte-identical SHA-256 values. Commands below
were replayed into **fresh** destinations after the move; they verify path
resolution and artifact export, not a rerun of the original benchmark.

```powershell
.\.venv312\Scripts\python.exe -B -m gvd_uav.polygon_partition --geojson tests/fixtures/partition/partition_cases.geojson --region-id 1 --region-id 2 --algorithm both --out results/convex_partition/partition/reorganization_demo_2026_10_09 --samples 0
```

Expected/verified teaching counts: Greene 2 parents / 7 pieces; HM 2 parents /
5 pieces, no failures. Repeat against the same output directory exits 2 and
preserves its files. Full 106-crown results and 48-case scaling remain the
original measurements in the migrated step_b directory.
