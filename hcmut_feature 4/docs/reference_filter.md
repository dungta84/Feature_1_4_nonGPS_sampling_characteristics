# Reference candidate filtering

The reusable reference selection step follows M1 and precedes descriptor support:
**full-R M1 vertices -> tau_s connected components -> original medoids**.
Code, configuration, tests and generated artifacts all live in `hcmut_feature 4/`.

## Inputs and method

The default [configuration](../configs/reference_filter.json) reads all **4,408**
unique valid vertices from immutable M1 `full_867dd819c5`. This is the geometric
set before M2 excludes vertices with inadequate descriptor support; the 3,483-row
descriptor database is not the filtering input. RGB, validity and coordinate
frame are reused from the M1 preparation cache after checksum validation.

The existing `cluster_candidates` kernel is imported unchanged. Edges connect
points at distance **strictly less than 80 analysis pixels =16 m** at 0.20 m/px.
Each connected component keeps one original medoid minimizing the sum of member
distances. Exact ties use smaller residual, larger fourth-site margin, then the
stable index assigned by sorted M1 `vertex_id`. Connected components can chain
beyond 80 px; this threshold does not bound diameter or distance to the medoid.

CSV input uses upper-left `(u,v)` analysis pixel edges. The adapter uses
`x=u*0.20`, `y=(H-v)*0.20` in local lower-left metres, +y up. It validates the
exported UTM EPSG:32648 coordinates against the frozen affine at 1e-6 m tolerance.
Original M1 fields, native pixel coordinates and parent site IDs remain intact.

## Run and verify

From the repository root in PowerShell, with the existing `.venv312`:

```powershell
& '.\.venv312\Scripts\python.exe' -B -m 'hcmut_feature 4.scripts.reference_filter' run
& '.\.venv312\Scripts\python.exe' -B -m 'hcmut_feature 4.scripts.reference_filter' test --run '<REFERENCE_FILTER_OUTPUT>'
```

The equivalent convenience wrapper is `scripts/run_reference_filter.ps1`, with
the same arguments. The current sandbox blocks `.ps1` execution, so the verified
commands invoke Python directly, preserving system execution policy. The existing
3.12 interpreter lives in the user's uv directory; this session needed execution
outside the sandbox to access it. Neither virtual environment was modified.

`run` prints a fresh `outputs/reference_candidate_filter/run_<id>/` path. Pass
that completed path to `test`; verification itself also creates a fresh run.
The CLI accepts `--config` for an explicit HCMUT-contained configuration file.
Python modules are invoked with the quoted spaced package name; no import-path,
TEMP/TMP or environment-installation changes are needed. Library caches and
pytest temporary files use the new run's `cache/` directory.

| Directory within a run | Contents |
|---|---|
| `metadata/` | Purpose, config/frame, input/source hashes, versions and completion manifest |
| `candidates/` | All assignments, retained original vertices and complete cluster membership |
| `metrics/` | Counts, reduction, chaining/diameter/medoid distances in px and m; report or test metrics |
| `figures/` | Whole-R before/after and the largest connected component with its medoid |
| `logs/` | Progress, pytest output or preserved failure traceback |
| `cache/` | Process-local caches and pytest temporary files; excluded from artifact manifest |

Runs never overwrite old directories. `metadata/manifest.json` is written only
after successful export, CSV round-trip and before/after input/source checks.
Failures retain `metadata/failure.json` and the traceback. Generated artifacts
remain ignored by Git. No segmentation/GVD rerun, descriptors, queries, matching
or accuracy scoring are part of this step. Existing M2/M3 bundles and their
reference-selection policy remain historical results, not filtered evaluations.

## Verified result

Executed **2026-10-25**, using default configuration and the original CC/medoid
kernel. The frozen [filter run](../outputs/reference_candidate_filter/run_b95f699d0c/metadata/manifest.json)
contains [assignments for every point](../outputs/reference_candidate_filter/run_b95f699d0c/candidates/assignments.csv)
and [the six retained vertices](../outputs/reference_candidate_filter/run_b95f699d0c/candidates/retained_vertices.csv).

| Measurement | Result |
|---|---:|
| Input M1 vertices | 4,408 |
| Retained original medoids | 6 |
| Removed | 4,402 (99.863884%) |
| Connected components | 6 |
| Components chaining beyond tau_s | 2 |
| Largest component | 4,393 members |
| Maximum component diameter | 3,895.980872 px / 779.196174 m |
| Maximum member-to-medoid distance | 2,082.937480 px / 416.587496 m |
| Filtering plus accounting | 8.838 s |
| Total filter function, including input checks/export/plots | 12.067 s |

Component sizes in deterministic cluster-ID order are **4,393 / 2 / 9 / 1 / 1 / 2**.
The 9-member component also chains: its diameter is 117.073957 px / 23.414791 m.
The large reduction is the actual consequence of transitive connectivity on the
full map: 80 px bounds individual graph edges, while a component can span 779 m.
The radius was not adjusted after seeing this result. This measures selection
behavior only; it does not establish improved matching or localization accuracy.

Both generated images were visually inspected: the background, metre axes,
point placement, retained stars, counts and legends agree with the saved data.

- [Whole-R before / after](../outputs/reference_candidate_filter/run_b95f699d0c/figures/before_after.png)
- [Largest connected component and medoid](../outputs/reference_candidate_filter/run_b95f699d0c/figures/largest_component.png)
- [Machine-readable summary](../outputs/reference_candidate_filter/run_b95f699d0c/metrics/summary.json)

Validation run [run_d9cb95760b](../outputs/reference_candidate_filter/run_d9cb95760b/metrics/execution.json)
passed **350 tests**, zero failures/errors/skips, in **52.76 s** (8 existing
scikit-image/NumPy deprecation warnings). This includes 21 new tests, the production
suite, existing CC/medoid and numerical-hull controls, and immutable M1 artifact
and independent all-site geometry checks. A spatial-tree graph independently
reproduces all real component memberships; independent distance sums verify the
real medoids. Original vertex fields survive CSV export unchanged.

Exact verified test invocation:

```powershell
& '.\.venv312\Scripts\python.exe' -B -m 'hcmut_feature 4.scripts.reference_filter' test --run 'hcmut_feature 4/outputs/reference_candidate_filter/run_b95f699d0c'
```

All consumed input and execution-source checksums passed before completion and
again in artifact tests. Existing M1 source/artifact hashes and every original
retained vertex's nearest-site geometry also passed the existing checks. No
M1/M2/M3 bundle was modified or promoted to a new matching benchmark.

## Additional run: tau_s=20 px — 2026-10-25

At the owner's request, the same 4,408 M1 vertices were filtered again using
[reference_filter_tau20.json](../configs/reference_filter_tau20.json):
**tau_s=20 analysis pixels =4 m**. The original 80px configuration, source
kernel, M1 geometry and previous output bundles remain unchanged. The no-argument
CLI still uses the original configuration; select the 20px configuration explicitly:

```powershell
& '.\.venv312\Scripts\python.exe' -B -m 'hcmut_feature 4.scripts.reference_filter' run --config 'hcmut_feature 4/configs/reference_filter_tau20.json'
& '.\.venv312\Scripts\python.exe' -B -m 'hcmut_feature 4.scripts.reference_filter' test --run 'hcmut_feature 4/outputs/reference_candidate_filter/run_83904dc4a9'
```

The new [frozen run](../outputs/reference_candidate_filter/run_83904dc4a9/metadata/manifest.json)
retains **2,124 original medoids**, removing **2,284 vertices (51.814882%)**.

| Measurement | tau_s=80 px (16 m) | tau_s=20 px (4 m) |
|---|---:|---:|
| Input vertices | 4,408 | 4,408 |
| Retained medoids / components | 6 | 2,124 |
| Removed | 4,402 | 2,284 |
| Reduction | 99.863884% | 51.814882% |
| Largest component by member count | 4,393 | 27 |
| Components chaining beyond tau_s | 2 | 340 |
| Maximum component diameter, px | 3,895.980872 | 158.913525 |
| Maximum component diameter, m | 779.196174 | 31.782705 |
| Maximum member-to-medoid distance, m | 416.587496 | 18.785997 |

The 27-member component shown in the detail figure has diameter 101.101047 px /
20.220209 m. The maximum diameter in the table belongs to a different, 22-member
component. Chaining remains possible at 20px; reducing the threshold splits the
previous giant component into smaller groups. These counts precede descriptor
support checks and do not measure matching or localization accuracy.

Filtering/accounting took **1.498 s**; the complete filter function, including
input checks, exports and figures, took **3.920 s**. Both output figures were
visually inspected. All consumed input and source hashes passed unchanged.

- [Whole-R before / after at 20px](../outputs/reference_candidate_filter/run_83904dc4a9/figures/before_after.png)
- [Largest component and medoid at 20px](../outputs/reference_candidate_filter/run_83904dc4a9/figures/largest_component.png)
- [Retained vertices](../outputs/reference_candidate_filter/run_83904dc4a9/candidates/retained_vertices.csv)
- [Summary](../outputs/reference_candidate_filter/run_83904dc4a9/metrics/summary.json)

Validation [run_9ddbdf72f8](../outputs/reference_candidate_filter/run_9ddbdf72f8/metrics/execution.json)
passed **350 tests**, zero failures/errors/skips, in **41.16 s**, with the same
8 existing deprecation warnings. Artifact checks now obtain the configuration
from the verified run manifest and compare tau_s with that frozen configuration,
so verification supports the explicit 20px configuration as well as the 80px one.
The independent spatial-tree graph and medoid checks cover all 2,124 components.
A separate [compatibility check](../outputs/reference_candidate_filter/run_54ff9e0ef5/metrics/execution.json)
passed both real-artifact tests on the original 80px run (2 passed in 1.41 s).

## Ablation runs: tau_s ∈ {10, 20, 40} px — 2026-10-25

Four reference filter thresholds were run to support the tau_s ablation benchmark.
All use the same 4,408 M1 input vertices, kernel, and M1 frame. Existing configs
and outputs are not modified; each threshold uses an explicit named configuration.

| tau_s (px) | tau_s (m) | Retained / components | Removed | Reduction | Chains > tau_s | Largest cluster | Max diameter (px) |
|---|---|---|---|---|---|---|---|
| 10 | 2.0 | 3,341 | 1,067 | 24.21% | 116 | 5 | 20.78 |
| 20 | 4.0 | 2,124 | 2,284 | 51.81% | 340 | 27 | 158.91 |
| 40 | 8.0 | 505 | 3,903 | 88.54% | 211 | 619 | 1,435.60 |
| 80 | 16.0 | 6 | 4,402 | 99.86% | 2 | 4,393 | 3,896.0 |

**tau_s=10px** (`run_be4b0721c5`): 3,341 medoids; max diameter 20.78 px / 4.16 m;
max member-to-medoid distance 16.47 px / 3.29 m. No giant component; largest is 5 members.

**tau_s=40px** (`run_d74cb5b464`): 505 medoids; largest component 619 members with
diameter 1,435.60 px / 287.12 m. Connected-component chaining extends well beyond 40px.
This is the consequence of transitive connectivity on the full map.

Each filter run feeds `milestone2.py build_filtered` to produce a filtered M2 reference DB
(configs: `reference_filter_tau10.json`, `reference_filter_tau40.json`).
M3 inference is run per filtered DB; localization results are aggregated in
`benchmark_results/` via `scripts/milestone_benchmark.py export`.
Benchmark results are gitignored; reproduce using `scripts/run_benchmark.ps1`.
