# Git checkpoint validation — 2026-10-12

The owner requested an automatic commit at the end of every prompt that changes
files, and a checkpoint/push of all existing feature work on the current branch.
This checkpoint includes experiment consolidation, the eight Algorithm 1 phase
contracts and scaffolding, independent ConvexHull/RDP experiments, overlap
resolution experiments, archived artifacts, and relocated documentation/test
references. Phase scaffolding does not establish Algorithm 1 compliance.

## Validation in the current checkout

- Reinstalled `gvd-uav` using `.venv312/Scripts/python.exe`, the repository's
  `build/{wheel_tag}` configuration, and the existing vcpkg toolchain. The old
  editable install pointed to the previous `C:\Personal\...` checkout.
- Repository regression: **306 passed, 8 warnings**, using
  `experiments/run_tests.py`. Evidence is in the local ignored run
  `experiments/regression/runs/run_2107ade7bb/`.
- Overlap resolution regression: **117 passed**, using pytest with fresh
  temporary files, JUnit XML, logs, and cache below that experiment's `runs/`.
- Staged Python files passed AST parsing; staged JSON files passed JSON parsing.
- `pip check`: no broken requirements found.
- Previously tracked files were retained at their relocated paths, including
  historical logs excluded by the general `*.log` ignore rule. Log content was
  compared with Git after normalizing CRLF/LF line endings.

## Limitations

The independent ConvexHull/RDP editable packages still reference the old checkout.
A ConvexHull reinstall through its Ninja build script failed during the compiler
probe with Windows resource compiler error RC2136. A subsequent Visual Studio
generator attempt failed compiler detection. Their native test suites were not
rerun successfully in this checkpoint; historical test reports are not a claim
of current validation. Build diagnostics remain local under
`experiments/build_diagnostics/logs/`.

Ignored environments, credentials, build caches, fresh experiment runs, and
generated local output remain excluded. Existing geometry algorithms and input
datasets were not changed during this checkpoint request.
