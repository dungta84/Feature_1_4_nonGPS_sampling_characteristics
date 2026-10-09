# Task02 - convexity CLI demonstration

Audited on **2026-10-09**. This entry point covers Task02 Deliverable 1,
Step A only: saved polygon coordinates → CGAL validation and
`Polygon_2::is_convex()` → CSV, JSON and classification figures. Region IDs
and source geometry are preserved. Convex partitioning has its own
[Step B guide](../partition/CLI_DEMO.md); Algorithm 1 remains deferred.

Output paths below were updated after the authorized reorganization.
Classification runs belong under `results/convex_partition/check_convex/`.
Saved logs retain their original execution paths and dated test counts.

See [DATA_PIPELINE.md](DATA_PIPELINE.md) for provenance and
[TECHNICAL_REPORT.md](TECHNICAL_REPORT.md) for API details and measured results.
Convexity is an **O(n) worst-case predicate scan** after validity is known;
distinct-vertex/simplicity validation is **O(n log n)**. Parsing is O(B) in
file bytes. Exact arithmetic cost also depends on coordinate bit complexity;
these are not end-to-end O(n) runtime claims. CGAL sources and measurement
boundaries are in the [technical report](TECHNICAL_REPORT.md#6-complexity-and-timing-boundaries).
Synthetic expectations are certified independently; see
[fixture inventory](../../../../tests/fixtures/convexity/README.md).
A function-call arrow diagram is an explanation, not a PowerShell command.

## Confirm the environment

Run PowerShell from this repository, using its explicit interpreter. The
native import works in Python 3.12.13; the installed backend reports CGAL
`6.2.1-I-900`, EPECK, MSVC `195136260`, C++17 and Release. No installation or
rebuild was performed during this documentation audit.

```powershell
Set-Location -LiteralPath 'C:\Personal\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics'
& ./.venv312/Scripts/python.exe -B --version
& ./.venv312/Scripts/python.exe -B -c "import sys, gvd_uav; from gvd_uav import _gvd_engine; print(sys.executable); print(gvd_uav.__file__); print(_gvd_engine.__file__); print(_gvd_engine.convexity_backend_info())"
& ./.venv312/Scripts/python.exe -B -m gvd_uav.polygon_convexity --help
& ./.venv312/Scripts/python.exe -B tests/fixtures/convexity/generate_convex_fixtures.py --check
```

The classifier supports `--geojson`, `--image`, `--out`, `--repetitions` and
`--warmups`, plus help. There is no no-image or overwrite flag.

## Run both datasets into separate fresh directories

The following classifier and plot commands were executed successfully.
The dated audit directory now exists: **change `$auditOut` to an unused name
before replaying the block**. The guard preserves existing results.

```powershell
$auditOut = 'results/convex_partition/check_convex/documentation_audit_2026_10_09'
if (Test-Path -LiteralPath $auditOut) { throw 'Choose a fresh auditOut; preserve existing results.' }
New-Item -ItemType Directory -Path "$auditOut/metrics" -ErrorAction Stop | Out-Null

& ./.venv312/Scripts/python.exe -B -m gvd_uav.polygon_convexity --geojson examples/output_steps/C_k_crowns.geojson --image examples/rung-ngap-man-can-gio-viviu-14.jpg --out "$auditOut/real" --repetitions 100 --warmups 5 2>&1 | Tee-Object -FilePath "$auditOut/metrics/real_cli.log"
if ($LASTEXITCODE -ne 0) { throw 'Real classification failed.' }
& ./.venv312/Scripts/python.exe -B -m gvd_uav.polygon_convexity --geojson tests/fixtures/convexity/synthetic_convex_polygons.geojson --image tests/fixtures/convexity/coordinate_canvas.png --out "$auditOut/synthetic" --repetitions 100 --warmups 5 2>&1 | Tee-Object -FilePath "$auditOut/metrics/synthetic_cli.log"
if ($LASTEXITCODE -ne 0) { throw 'Synthetic classification failed.' }
& ./.venv312/Scripts/python.exe -B examples/plot_convexity_fixture.py --geojson tests/fixtures/convexity/synthetic_convex_polygons.geojson --csv "$auditOut/synthetic/metrics/convexity_classification.csv" --out "$auditOut/synthetic/figures/01_synthetic_convex_dataset.png"
if ($LASTEXITCODE -ne 0) { throw 'Synthetic overview failed.' }
```

| Audited input | Valid | Convex | Nonconvex | Invalid / unsupported | Exit |
|---|---:|---:|---:|---:|---:|
| Historical canopy crowns, IDs 1–106 | 106 | 0 | 106 | 0 | 0 |
| Independent synthetic controls, IDs 1–20 | 20 | 20 | 0 | 0 | 0 |

Both classifier runs produce `metrics/convexity_classification.csv`,
`metrics/convexity_summary.json` and `figures/02_regions_classified.png` under
their own `real/` or `synthetic/` directory. The overview helper reads the
existing synthetic CSV and writes only its additional PNG; it does not
classify or partition geometry.

The historical CLI requires an 876×1095 image and the fixed metre domain
`(0,87.6,0,109.5)`. Its real overlay uses the unchanged aerial JPEG with
upper image origin and lower-left metre coordinates; GSD 0.10 m/px is assumed.
The synthetic background is a white coordinate canvas, with no aerial or
measured-GSD provenance. Its CLI-generated figure and JSON retain the legacy
crown-title/GSD template, so present `01_synthetic_convex_dataset.png` for the
positive controls. That overview has accurate synthetic titles and vertex
markers. Green means convex, orange means nonconvex, gray means invalid or
unsupported. ID labels are placed at the first stored vertex, not a centroid
or localization candidate.

## Inspect summaries and open figures

Use the current `$auditOut` from your run. CSV booleans import as strings;
compare them with `'True'` or `'False'`, rather than treating them as booleans.

```powershell
$realRows = @(Import-Csv -LiteralPath "$auditOut/real/metrics/convexity_classification.csv")
$syntheticRows = @(Import-Csv -LiteralPath "$auditOut/synthetic/metrics/convexity_classification.csv")
$realRows | Group-Object is_valid,is_convex | Select-Object Name,Count
$syntheticRows | Group-Object is_valid,is_convex | Select-Object Name,Count
$realSummary = Get-Content -LiteralPath "$auditOut/real/metrics/convexity_summary.json" -Raw | ConvertFrom-Json
$syntheticSummary = Get-Content -LiteralPath "$auditOut/synthetic/metrics/convexity_summary.json" -Raw | ConvertFrom-Json
$realSummary.counts | ConvertTo-Json
$syntheticSummary.counts | ConvertTo-Json
```

Additional inspection commands (used in the earlier dated CLI demo;
adapted here to the current audit variable):

```powershell
$syntheticRows | Select-Object region_id,n_vertices,is_valid,is_convex,n_reflex_vertices,original_winding | Format-Table -AutoSize
Get-FileHash -LiteralPath 'tests/fixtures/convexity/synthetic_convex_polygons.geojson','examples/output_steps/C_k_crowns.geojson','examples/rung-ngap-man-can-gio-viviu-14.jpg' -Algorithm SHA256 | Format-List
```

Expected grouped counts: `True, False : 106` and `True, True : 20`.
Every synthetic reflex count is zero. The summary records source hashes,
native versions, normalization flags, failures and separate timings.

The following are **operator commands, not executed during this audit**:

```powershell
Invoke-Item -LiteralPath "$auditOut/synthetic/figures/01_synthetic_convex_dataset.png"
Invoke-Item -LiteralPath "$auditOut/real/figures/02_regions_classified.png"
```

Saved figures from the executed audit:
[synthetic overview](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/synthetic/figures/01_synthetic_convex_dataset.png)
and [real aerial overlay](../../../../results/convex_partition/check_convex/documentation_audit_2026_10_09/real/figures/02_regions_classified.png).

## Tests and execution evidence

The latest audit executed the full suite using the following command after
creating the fresh metrics directory above:

```powershell
& ./.venv312/Scripts/python.exe -B -m pytest -v 2>&1 | Tee-Object -FilePath "$auditOut/metrics/full_pytest.log"
if ($LASTEXITCODE -ne 0) { throw 'Full test suite failed.' }
```

Actual result: **160 passed, 8 existing upstream warnings, 15.20 s, exit 0**.
The two classifier commands and the synthetic overview also exited 0.
The deterministic fixture `--check` passed. Audit evidence is saved beneath
`results/convex_partition/check_convex/documentation_audit_2026_10_09/`, including
`metrics/audit_verification.json` with counts, input hashes and execution
records, plus `metrics/full_pytest.log`. Generated results are ignored by Git.

The earlier targeted fixture run used this exact command and passed **30 tests
in 2.32 s**; it was not rerun separately during this documentation audit:

```powershell
.\.venv312\Scripts\python.exe -B -m pytest -v tests/test_convexity_fixtures.py
```

Those tests check all 20 expected-positive labels against CGAL, independent
exact-rational certificates and negative controls, CW/CCW normalization,
collinear retention, input preservation and reproducible artifacts. Synthetic
expected labels were established independently of the classifier.

## Build recovery and legacy pipeline inspection

The import check succeeds, so rebuilding is unnecessary for this handoff.
The command below is the **historically verified editable build**, provided
for future setup/recovery; it was **not executed** in the no-install audit.
It can install dependencies through pip's isolated build. Follow the
[Windows setup guide](../../../WINDOWS_SETUP_NGHIA.md) for compiler/toolchain
prerequisites and preserve existing environments and build caches.

```powershell
& ./.venv312/Scripts/python.exe -B -m pip install -e '.[test,plot]' -v "-Ccmake.define.CMAKE_TOOLCHAIN_FILE=$((Get-Location).Path)/.tools/vcpkg/scripts/buildsystems/vcpkg.cmake" '-Ccmake.define.VCPKG_TARGET_TRIPLET=x64-windows-static-md'
```

Standalone `cmake` is not on the current plain PowerShell PATH. The existing
successful native build used isolated CMake; its cache records CMake 4.4.4,
Visual Studio 18 2026 and Release. This is recorded build evidence, not a new
rebuild or an instruction to install tooling during the audit.

For a read-only look at the legacy segmentation → generalized Voronoi →
localization pipeline, inspect its source:

```powershell
Get-Content -LiteralPath examples/run_pipeline_steps.py
```

**Do not execute that script during this documentation audit.** It has no
`--out` option and writes directly into the historical `examples/output_steps/`
directory. The current convexity demo consumes those saved crowns without
rerunning the pipeline.

## Three-to-five-minute demonstration for Mr. Huu

| Time | Action and explanation |
|---|---|
| 0:00-0:30 | State scope: validate polygons and detect convexity. Show native CGAL/kernel metadata; no partition pieces or Algorithm 1 are produced. |
| 0:30-1:15 | Show fixture properties and run `--check`. Explain that expected labels come from construction/supporting half-planes, not CGAL. Highlight CW/CCW and collinear examples. |
| 1:15-2:00 | Run the synthetic CLI in a fresh destination; inspect `20 valid / 20 convex`. Open the synthetic overview. Point out triangles, irregular polygons and 100-vertex examples. |
| 2:00-3:00 | Run the real CLI into its separate fresh destination. Inspect `106 valid / 106 nonconvex`, then open the original-image overlay. Explain colour and ID placement. |
| 3:00-4:00 | Show the 30 fixture tests and full 160-test result. Explain O(n) convexity versus O(n log n) validation and parsing; measured timings are not a scaling proof. |
| 4:00-4:30 | Show input SHA-256 and separate classification output folders. Introduce the implemented Step B partition demo as a separate command/output stage; Algorithm 1 remains deferred. |

Pre-open the guide and fixture inventory; choose a fresh `$auditOut` before
presenting. Keep the saved tested outputs available if a live run encounters
a local environment problem.

## Troubleshooting

| Symptom | Action |
|---|---|
| `.venv312/Scripts/python.exe` missing | Confirm the repository root and checkout. `.venv` is the preserved Python 3.14 environment, not the verified one. Follow the Windows setup guide to create/restore a suitable Python environment separately; do not delete either existing environment. No environment recreation was performed in this task. |
| Import/DLL/build failure | Check the explicit interpreter and native import command above. After moving the checkout or changing native sources, use the editable MSVC/vcpkg build in the Windows setup guide, with the existing `x64-windows-static-md` triplet and this checkout's toolchain path. Check compiler/SDK and CGAL prerequisites. Recovery builds were not executed in this task. Do not add `PYTHONPATH`, patch `sys.path`, or redirect temporary paths. |
| GeoJSON/image missing | Check the working directory and relative path. The synthetic run needs both its fixture and coordinate canvas; the real run needs the unchanged crown GeoJSON and original JPEG. A nonexistent input is an execution error, not an invalid polygon classification. |
| Image size error | The historical CLI only accepts 876x1095 backgrounds. Use the supplied coordinate canvas or original aerial JPEG. Do not resize the source photograph or change polygon coordinates to bypass the check. |
| `refusing to overwrite` or initial fresh-directory guard | Choose a different `$auditOut`; preserve the existing directory. There is no overwrite/force flag. The synthetic overview utility also refuses an existing destination PNG. |
| Desktop viewer does not open | Locate the PNG in Explorer and choose an installed image viewer. File generation/readback was verified independently of Windows file association. |

No execution blocker remains. The historical CLI's fixed image/domain and
synthetic title/metadata wording remain a documented presentation limitation;
the separate synthetic overview avoids that ambiguity without changing the
completed classifier.

Earlier execution evidence, overwrite-refusal checks and `pip check` results
are retained as dated records in
[TECHNICAL_REPORT.md](TECHNICAL_REPORT.md#earlier-synthetic-cli-verification-2026-10-09).
No CLI or test commands were rerun during this documentation consolidation.

## Reorganized-path verification — 2026-10-09

Classification output is now grouped under check_convex. Saved dated records
remain unchanged. The following commands were replayed into fresh directories
after migration with five repetitions / one warmup for a path/export smoke
check, not a replacement for the historical timing experiment.

```powershell
.\.venv312\Scripts\python.exe -B -m gvd_uav.polygon_convexity --geojson examples/output_steps/C_k_crowns.geojson --image examples/rung-ngap-man-can-gio-viviu-14.jpg --out results/convex_partition/check_convex/reorganization_demo_2026_10_09/real --repetitions 5 --warmups 1
.\.venv312\Scripts\python.exe -B -m gvd_uav.polygon_convexity --geojson tests/fixtures/convexity/synthetic_convex_polygons.geojson --image tests/fixtures/convexity/coordinate_canvas.png --out results/convex_partition/check_convex/reorganization_demo_2026_10_09/synthetic --repetitions 5 --warmups 1
.\.venv312\Scripts\python.exe -B examples/plot_convexity_fixture.py --geojson tests/fixtures/convexity/synthetic_convex_polygons.geojson --csv results/convex_partition/check_convex/reorganization_demo_2026_10_09/synthetic/metrics/convexity_classification.csv --out results/convex_partition/check_convex/reorganization_demo_2026_10_09/synthetic/figures/01_synthetic_convex_dataset.png
```

Verified counts remain 106 valid nonconvex crowns and 20 valid convex controls,
with no unsupported/invalid cases. The classifier's default output root now
points to check_convex; always choose a fresh explicit --out for repeat demos.
No geometry algorithm, input data or historical measurements changed.
