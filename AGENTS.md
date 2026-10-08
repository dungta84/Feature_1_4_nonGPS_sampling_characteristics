# Repository instructions

## Priorities and scope

1. Task01 - UAV Feature 4: preserve the previous implementation plan and historical reports in `docs/Task01_UAV_Feature4/`.
2. Task02 - Convex Partition and Algorithm 1: both new deliverables belong in `docs/Task02_Convex_and_Algo1/`. Convexity detection, partition, validation, complexity analysis, benchmarks and before/after figures are Mr. Huu's immediate priority; see `CONVEX_PARTITION_SPEC.md` there. Algorithm 1 integration and UAV experiments follow; see `ALGORITHM1_SPEC.md` there.

Use `docs/README.md` as the documentation index. Preserve historical prose and dates; only approved link-target repairs may change historical reports. The deletion of `docs/BAN_GIAO_PROTOTYPE.md` is intentional; do not restore it.

The preparation task does not authorize implementation of either algorithm. Do not change existing geometry algorithms to reconcile paper discrepancies without explicit approval.

## Sources and invariants

- The primary manuscript is `../Feature4_leaf_tree_non_GPS-2026100615h.pdf`; `../main.pdf` is supporting numerical/implementation evidence. Read `docs/PAPER_NOTES.md` before interpreting older comments or results.
- Preserve original region IDs on convex pieces. Pieces are not independent Voronoi sites. Keep input sites `C_k`, Voronoi cells `V_k`, and descriptor bins `A_i` distinct.
- The new manuscript uses a two-block 128D example and weighted Euclidean matching; the existing single-block normalized SABD prototype is legacy behavior, not Algorithm 1 compliance.
- Do not modify input datasets, overwrite historical results, remove files/environments without approval, change the current branch, or push to remotes unless explicitly authorized.

## Architecture and verification

- `cpp/`: C++17 CGAL engine and pybind11 bindings. `python/gvd_uav/`: Python pipeline. `tests/`: regression suite. `docs/Task01_UAV_Feature4/`: historical work; `docs/Task02_Convex_and_Algo1/`: current supervisor plan and both deliverables.
- Use `.venv312/Scripts/python.exe -m ...` on this Windows checkout. The Python 3.14 `.venv` is preserved but is not the verified development environment.
- Follow `docs/WINDOWS_SETUP_NGHIA.md` for the MSVC/vcpkg build. Reinstall the editable package after moving the checkout or changing native sources. Do not patch `sys.path`, set `PYTHONPATH`, or redirect `TEMP`/`TMP` to make imports/tests pass.
- The backend manages `build/{wheel_tag}` from `pyproject.toml`; do not reuse relocated `build_skbuild` caches or set `SKBUILD_BUILD_DIR` manually.
- Run the existing suite with `.venv312/Scripts/python.exe -B -m pytest -v` after native/build changes. Add meaningful geometry tests when implementation is authorized.
- Write Task02 deliverable 1 figures to `results/convex_partition/figures/` and metrics/logs to `results/convex_partition/metrics/`. These generated paths are ignored by Git.
- Stage only intended source/docs. Preserve pre-existing working-tree changes. Report units, tolerances, failures and limitations; same-image crops do not establish flight accuracy.
