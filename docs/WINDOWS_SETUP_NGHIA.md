# Nghia's Windows setup

Verified on 2026-10-08 in the current nested repository. This note supersedes the old location and the shell-level `SKBUILD_BUILD_DIR` workaround. No environment or historical build directory was removed.

## Verified environment

| Component | Verified value |
|---|---|
| Development Python | CPython 3.12.13 x64, `.venv312` |
| C++ standard/compiler | C++17, MSVC 19.51.36260.0 (toolset 14.51.36231) |
| Visual Studio | `C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools` |
| Windows SDK | 10.0.26100.0 |
| CMake/generator | 4.3.1 / Visual Studio 18 2026, x64 |
| CGAL | vcpkg 6.2.1, extension reports `6.2.1-I-900` |
| vcpkg triplet | `x64-windows-static-md` |
| scikit-build-core / pybind11 | 1.1.1 / 3.1.0 |
| Runtime packages | NumPy 2.5.3, SciPy 1.18.1, scikit-image 0.26.0, Shapely 2.1.2, Pillow 12.3.0 |
| Test/plot packages | pytest 9.1.1, Matplotlib 3.11.2 |

`.venv` (Python 3.14.4) remains untouched and is not the verified development environment. PDF inspection additionally installed pypdf 6.19.0 and PyMuPDF 1.28.2 into `.venv312`; they are inspection tools, not new runtime dependencies. Poppler was not available; PyMuPDF rendered the reviewed pages.

## Repairs verified

The moved checkout had stale absolute paths in the editable install and activation scripts. Reinstalling the package repaired source/native import routing, and `.venv312/Scripts/activate` and `activate.bat` now use this checkout. Use interpreter module commands below rather than relying on relocated third-party executable launchers.

The default transient MSBuild build reproduced a cleanup `WinError 32`. `pyproject.toml` now declares the backend's supported persistent `build/{wheel_tag}` cache. This is checked-in build configuration: no custom `TEMP`, `TMP`, `PYTHONPATH`, `--basetemp`, or shell `SKBUILD_BUILD_DIR` is required. Pip's isolated build dependencies and wheel staging still use its ordinary system temporary directory.

`CMakeLists.txt` selects Release before `project()` initializes vcpkg, preventing Debug GMP/MPFR libraries from being preferred for the Release extension. It uses modern FindPython for pybind11 and Boost configuration-package discovery on CMake versions with CMP0167. C++17 and the engine source/behavior are unchanged.

Sources: [scikit-build-core persistent build configuration](https://scikit-build-core.readthedocs.io/en/stable/configuration/index.html#other-options), [pybind11 FindPython mode](https://pybind11.readthedocs.io/en/stable/cmake/index.html#new-findpython-mode). This setup is verified for Release; separate Debug configurations need their own ABI/dependency verification.

## Build commands (Command Prompt)

Start a fresh **Command Prompt** so previous shell overrides are not inherited. Run from the repository root:

```bat
cd /d C:\Personal\Work\IVS\Task04_UAVSeg\Task01_Convex_and_Algo1\Feature_1_4_nonGPS_sampling_characteristics
call "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64

.venv312\Scripts\python.exe --version
.venv312\Scripts\python.exe -m pip install "scikit-build-core>=0.10" "pybind11>=2.12"
.tools\vcpkg\vcpkg.exe list cgal

.venv312\Scripts\python.exe -m pip install -e ".[test,plot]" -v ^
  -Ccmake.define.CMAKE_TOOLCHAIN_FILE="%CD%\.tools\vcpkg\scripts\buildsystems\vcpkg.cmake" ^
  -Ccmake.define.VCPKG_TARGET_TRIPLET=x64-windows-static-md
```

These commands reuse the existing Python environment and installed CGAL. Installing build helpers is useful for inspection; pip still performs an isolated editable build. Machine prerequisites remain MSVC x64 C++ tools, Windows SDK and CMake. For a different machine, adapt the VS/vcpkg paths and install the prerequisites before treating the commands as verified there. `requirements.txt` is the existing convenience pin list; `pyproject.toml` remains the package dependency declaration.

The fresh repaired build compiled both C++ translation units and linked successfully without the old runtime conflict. A subsequent configure/build/install after enabling modern Boost discovery also completed without build warnings. New build products are under `build/cp312-cp312-win_amd64/`. The old `build_skbuild/` cache was preserved; do not reuse it because it refers to the old source location.

## Import and test commands

Run in the repository root after building:

```bat
.venv312\Scripts\python.exe -B -c "import sys, gvd_uav, gvd_uav._gvd_engine as e; print(sys.executable); print(gvd_uav.__file__); print(e.__file__); print('CGAL', gvd_uav.CGAL_VERSION)"
.venv312\Scripts\python.exe -m pip check
.venv312\Scripts\python.exe -B -m pytest -v
```

For PowerShell use `& ./.venv312/Scripts/python.exe` with the same module arguments. Optional Command Prompt activation is `call .venv312\Scripts\activate.bat`; it was checked to select this checkout's interpreter. Rebuild/reinstall after moving the checkout or changing native sources, rather than editing import paths.

Expected imports are `python/gvd_uav/__init__.py` in this checkout and `.venv312/Lib/site-packages/gvd_uav/_gvd_engine.cp312-win_amd64.pyd`; CGAL prints `6.2.1-I-900`. `pip check` reports no broken requirements.

The full existing suite executed with ordinary pytest caching and system temporary paths: **93 passed, 8 warnings in 12.95 s**. The warnings are upstream scikit-image use of NumPy's deprecated array-shape assignment; no tests failed. No `PYTHONPATH`, `SKBUILD_BUILD_DIR`, temp-root override, or cache-disabling workaround was used. The CGAL partition, partition-traits and polygon headers also passed an MSVC C++17 syntax-only probe; no partition algorithm was invoked.

Evidence is saved under `results/convex_partition/partition/preparation/metrics/`: `build.log`, `pytest.log`, `environment.json`, `partition_headers_probe.cpp`, `partition_headers_probe.log` and `preparation_summary.md`. These are environment-preparation records, not convex partition benchmark results.

## Working-tree hygiene and next task

Preserve both environments, old build outputs, input images and pre-existing document moves. Keep the current branch and do not push. Git ignores environments, tools, build outputs and generated results; stage intended documentation/configuration explicitly.

Task02 deliverable 1 has no environment blocker. Start with [Step B implementation plan](Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md#step-b-contract-and-acceptance); identify the intended supervisor-provided polygon source before claiming a real-data result. Task02 deliverable 2 (Algorithm 1) remains deferred. The exact 2048x1536 primary-paper photograph and independent reference georeferencing have not been identified in this checkout.

## Plain RGB crop generation

```bat
python examples\generate_query.py ^
  --reference examples\rung-ngap-man-can-gio-viviu-14.jpg ^
  --x0 100 --y0 250 --width 300 --height 200 ^
  --out data\queries\query_001.png
```

This reuses `gvd_uav.image_io.load_rgb` for an 8-bit reference, crops the decoded
RGB pixels directly, and writes a lossless RGB PNG plus `query_001.json`. There is
no rotation, resizing, segmentation or matching. Invalid windows are rejected
rather than clipped. Existing query/sidecar files are not overwritten.

The JSON contains only `x0`, `y0`, `width`, `height`, `center_x`, `center_y`.
Offsets are zero-based pixel coordinates from the reference's **upper-left**;
the crop uses half-open bounds `x0, x0+width)` and `[y0, y0+height)`.
Centres use pixel-edge coordinates: `(x0+width/2, y0+height/2)`.
For a reference of height H and GSD g, that centre in the existing lower-left
world frame is `(center_x*g, (H-center_y)*g)`.
The existing `LocalizationResult.position_px` uses pixel-centre indices; add
`0.5` to each component before comparing it to these edge-based centre values.

The sidecar is **evaluation-only ground truth**. Independently segment the PNG
in a local query frame; do not pass its crop offsets or ground-truth centre to
localization. Read metadata only after an estimate has been produced.

## Documentation organization

Previous UAV Feature 4 work is preserved under [Task01 (intentionally deleted by owner; historical reference: `Task01_UAV_Feature4`). Both current deliverables belong under [Task02](Task01_Convex_and_Algo1/): [Convex Partition](Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md#step-b-contract-and-acceptance) first, then [Algorithm 1](Task01_Convex_and_Algo1/IMPLEMENTATION_PLAN.md#algorithm-1-decisions-and-validation). See the [documentation index](README.md).
