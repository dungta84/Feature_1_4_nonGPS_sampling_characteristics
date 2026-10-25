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
