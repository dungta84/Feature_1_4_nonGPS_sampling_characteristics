# Repository instructions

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
- Store classification outputs under `results/convex_partition/check_convex/` and partition outputs under `results/convex_partition/partition/`, including partition convex controls. Use fresh per-run subdirectories, with figures, metrics, geometry and logs separated; never overwrite historical outputs. These generated paths are ignored by Git.
- Stage only intended source/docs. Preserve pre-existing working-tree changes. Report units, tolerances, failures and limitations; same-image crops do not establish flight accuracy.
