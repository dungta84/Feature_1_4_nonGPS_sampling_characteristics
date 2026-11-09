# Repository instructions

## Commit workflow

- The owner requested on 2026-10-12 that every completed prompt and every completed feature change ends with a Git commit of all task-related changes, after applicable validation. Do this automatically without asking again. If a prompt produces no file changes, report that there is nothing to commit; never create an empty or artificial commit.
- Use the owner's established Git author and committer identity. Inspect Git configuration and existing user-authored commits; clarify only if identity is missing or ambiguous. Never use an assistant identity or add AI co-author trailers.
- Review the staged diff before committing. Include completed task changes and preserve unrelated edits, secrets, local settings, environments, and ignored generated outputs.
- Report the actual commit hash and author. Push only when explicitly authorized; the owner's 2026-10-12 request authorizes committing the currently existing feature work and pushing it to the GitHub repository on the current branch.

## Priorities and scope

1. Task01 - UAV Feature 4: the owner confirmed the intentional deletion of `docs/Task01_UAV_Feature4/` during the output reorganization on 2026-10-09. Preserve that deletion; do not restore its four historical documents. Retain historical references as plain text.
2. Task02 - Convex Partition and Algorithm 1: both new deliverables belong in `docs/Task01_Convex_and_Algo1/`. Convexity detection, partition, validation, complexity analysis, benchmarks and before/after figures are Mr. Huu's immediate priority; see [Step B contracts](docs/Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md#step-b-contract-and-acceptance). Algorithm 1 integration and UAV experiments follow; see [Algorithm 1 roadmap](docs/Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md#algorithm-1-decisions-and-validation).

Use `docs/README.md` as the documentation index and `docs/Task01_Convex_and_Algo1/README.md` for Task02 navigation. Step A guides are under `docs/Task01_Convex_and_Algo1/convex/check_convex/`; Step B guides are under `convex/partition/`. Preserve historical prose and dates; only approved link-target repairs may change historical reports. The deletion of `docs/BAN_GIAO_PROTOTYPE.md` is intentional; do not restore it.

The owner authorized Task02 Step B convex partition implementation on 2026-10-09. Greene is the primary O(n log n) geometric-operation backend; Hertel-Mehlhorn is an explicit comparison, without a full-call O(n log n) claim. See the Step B report under `docs/Task01_Convex_and_Algo1/convex/partition/`. Algorithm 1 and Voronoi behavior changes remain outside that authorization. Do not change existing geometry algorithms to reconcile paper discrepancies without explicit approval.

## Sources and invariants

- The primary manuscript is `../Feature4_leaf_tree_non_GPS-2026100615h.pdf`; `../main.pdf` is supporting numerical/implementation evidence. Read `docs/PAPER_NOTES.md` before interpreting older comments or results.
- Preserve original region IDs on convex pieces. Pieces are not independent Voronoi sites. Keep input sites `C_k`, Voronoi cells `V_k`, and descriptor bins `A_i` distinct.
- The new manuscript uses a two-block 128D example and weighted Euclidean matching; the existing single-block normalized SABD prototype is legacy behavior, not Algorithm 1 compliance.
- Do not modify input datasets, overwrite historical results, remove files/environments without approval, change the current branch, or push to remotes unless explicitly authorized.

## Architecture and verification

- `cpp/`: C++17 CGAL engine and pybind11 bindings. `python/gvd_uav/`: Python pipeline. `tests/`: regression suite. The historical `docs/Task01_UAV_Feature4/` was intentionally deleted by the owner; `docs/Task01_Convex_and_Algo1/`: current supervisor plan and both deliverables.
- Use `.venv312/Scripts/python.exe -m ...` on this Windows checkout. The Python 3.14 `.venv` is preserved but is not the verified development environment.
- Follow `docs/WINDOWS_SETUP_NGHIA.md` for the MSVC/vcpkg build. Reinstall the editable package after moving the checkout or changing native sources. Do not patch `sys.path`, set `PYTHONPATH`, or redirect `TEMP`/`TMP` to make imports/tests pass.
- The backend manages `build/{wheel_tag}` from `pyproject.toml`; do not reuse relocated `build_skbuild` caches or set `SKBUILD_BUILD_DIR` manually.
- Run the existing suite with `.venv312/Scripts/python.exe -B -m pytest -v` after native/build changes. Add meaningful geometry tests when implementation is authorized.
- The owner requested consolidation under `experiments/` on 2026-10-11. Keep all new experiment scripts, configurations, figures, metrics, geometry, logs and test artifacts there. Classification belongs under `experiments/convex_partition/check_convex/`; partition belongs under `experiments/convex_partition/partition/`, including convex controls. Use fresh per-run subdirectories; never overwrite historical outputs. See `experiments/README.md`. Algorithm 1 experiments are organized into eight engineering phases under `experiments/algorithm_1/`; use its `phases.json` and per-phase contracts. Keep new phase code/config/docs in the corresponding phase; put all run outputs under `experiments/algorithm_1/testing/<phase>/runs/`. Folder creation and legacy baselines do not establish Algorithm 1 compliance.
- Develop and compare proposed changes inside `experiments/` first. Modify or reorganize production files only after the owner explicitly finalizes the approach. Relocation-related script/config/test/link repairs are authorized; geometry algorithms remain unchanged.
- Run new regression checks with `.venv312/Scripts/python.exe -B experiments/run_tests.py`; it keeps pytest logs, JUnit metrics, cache and temporary test files in a fresh `experiments/regression/runs/` directory without changing TEMP/TMP.
- Stage only intended source/docs. Preserve pre-existing working-tree changes. Report units, tolerances, failures and limitations; same-image crops do not establish flight accuracy.

## Algorithm 1 output location (2026-10-14)

The owner now requires all Algorithm 1 phase outputs under `experiments/algorithm_1/testing/<phase>/runs/`, with existing historical archives under `testing/<phase>/results/`. This supersedes the per-phase `runs/` location above. Keep code/config/contracts in the phase folders; keep run contents unchanged during relocation. Use `testing/README.md` and refresh `testing/RUN_INDEX.md` with `testing/code/index_results.py` after new runs.

## Algorithm 1 runs - reaffirmed 2026-10-15

All Algorithm 1 runs, including preview/debug runs, must be stored under `experiments/algorithm_1/testing/<phase>/runs/`. Do not create phase-local `runs/` folders. The owner reaffirmed this rule; it supersedes the earlier Phase 06 preview task output location. Phase 06 partition previews belong in `testing/phase_06_descriptor/runs/`. Keep run contents unchanged during relocation, update script defaults and documentation links, and regenerate `testing/RUN_INDEX.md`. Code/config/docs remain in their phase folders.

## Approved flow and trials — 2026-10-16

The owner approved the Lab/Otsu crowns -> 106 convex hulls without EDT -> 171 numerical candidates -> CC medoids tau_s=80 px -> 21 centers -> raw W_geom/W_app and 128D S at R=80 px flow. `experiments/algorithm_1/testing/APPROVED_FLOW.json` identifies selected Phase 03/05/06 output bundles. Keep only those approved bundles directly under phase `runs/`; new experiments, comparisons, validation and previews default to `runs/trials/` in fresh subdirectories. Historical Phase 08 results are under `results/trials/`. Preserve complete historical run bytes and source provenance. Matching remains outside this approved flow. See `testing/docs/APPROVED_FLOW.md` and its relocation manifest. No geometry changes are authorized by this organization.

## Layout - 2026-11-09

The owner moved shared Algorithm 1 code to root-level `core/` (see `core/README.md`) and removed the eight phase folders, `phases.json`, `run_phase.py`, `phase.json` and `CONTRACT.md` files. This supersedes the per-phase folder and contract instructions above. `experiments/algo_1/` now holds `code/`, `configs/`, `tests/`, `docs/`, `tex-examples/`, `river_tree_research/` and `testing/`; run outputs stay under `testing/<phase>/runs/`. `rung_sac/` and `hcmut_feature 4/` moved to `experiments/rung_sac/` and `experiments/hcmut_feature 4/` (run as `-m experiments.rung_sac.<module>` and through the HCMUT `scripts/*.ps1`). HCMUT frozen manifests keep their old source names; `src/m2_io.source_ok` resolves them through `configs/algo_1_relocation.json`, and `src/common.relocate` maps absolute paths stored under the old project folder. Changes to modules that HCMUT uses require updating `experiments/hcmut_feature 4/configs/algo_1_relocation.json`.
