# Nghia's Windows setup

Personal setup note for this machine, recorded 2026-10-02. The owner's
`pyproject.toml`, `CMakeLists.txt`, dependency declarations and setup instructions
remain authoritative and unchanged. `requirements.txt` is a personal convenience
list, not a replacement dependency specification.

## Verified environment

- CPython 3.12.13, x64, in `.venv312`.
- MSVC x64 Build Tools and Windows SDK installed. Current Visual Studio path:
  `C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools`.
- vcpkg in `.tools\vcpkg`; CGAL 6.2.1 with `x64-windows-static-md`.
- CMake generator in the successful build: `Visual Studio 18 2026`.
- Editable `gvd-uav` 0.1.0 builds and imports; CGAL reports `6.2.1-I-900`.
- Before crop-generator changes, all 57 existing tests passed (reported verified
  setup). After these changes, the full suite ran locally on Python 3.12.13:
  **79 passed in 11.88 s** (57 existing tests plus 22 crop-generator cases).
  Six scikit-image/NumPy deprecation warnings occurred in existing tests.
- `SKBUILD_BUILD_DIR=%CD%\build_skbuild` was required on this machine to avoid a
  temporary-directory `WinError 32` during the build.

## Setup and build commands

Use **Command Prompt** for the following commands. The C++ prerequisites are
Visual Studio Build Tools with the x64 C++ toolset and Windows SDK. These are
machine prerequisites, not packages installed by `requirements.txt`.

```bat
cd /d C:\Personal\Work\IVS\UAV\Feature_1_4_nonGPS_sampling_characteristics
call "C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
where cl
```

The Python used to create this machine's environment was installed by uv at the
following path (already present; do not replace the owner's environment):

```bat
"C:\Users\admin\AppData\Roaming\uv\python\cpython-3.12.13-windows-x86_64-none\python.exe" -m venv .venv312
call .venv312\Scripts\activate.bat
python --version
python -m pip install -r requirements.txt
```

Skip environment creation if `.venv312` already exists. The requirements file
pins only the seven direct runtime/test/plot packages from the verified environment
and includes the two declared Python build requirements. Transitive dependencies
are resolved by pip. Editable installation still uses pip build isolation.

For a fresh local vcpkg checkout (skip cloning/bootstrap when already present):

```bat
git clone https://github.com/microsoft/vcpkg .tools\vcpkg
call .tools\vcpkg\bootstrap-vcpkg.bat
.tools\vcpkg\vcpkg.exe install cgal:x64-windows-static-md
.tools\vcpkg\vcpkg.exe list cgal
```

The current checkout has CGAL 6.2.1 installed. A future fresh checkout may select
a different port version; inspect `vcpkg list cgal` before calling it the same setup.

Build from the project directory with the virtual environment active:

```bat
set "SKBUILD_BUILD_DIR=%CD%\build_skbuild"
python -m pip install -e ".[test,plot]" -v ^
  -Ccmake.define.CMAKE_TOOLCHAIN_FILE="%CD%\.tools\vcpkg\scripts\buildsystems\vcpkg.cmake" ^
  -Ccmake.define.VCPKG_TARGET_TRIPLET=x64-windows-static-md

python -c "import sys, gvd_uav; print(sys.version); print('CGAL', gvd_uav.CGAL_VERSION)"
python -m pytest -v -p no:cacheprovider
```

Expected CGAL output for the verified setup: `6.2.1-I-900`.

Do not commit `.venv312/`, `build_skbuild/`, `.tmp_build/`, or
`.tools/vcpkg/installed/`. Other local tool downloads, bytecode and build logs are
also local artifacts. Stage intended source/documentation files explicitly;
avoid `git add .`. The project `.gitignore` excludes local environments, tools,
build outputs and generated personal datasets/results. Already tracked historical
example outputs remain tracked. The owner's build configuration is unchanged.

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
the crop uses half-open bounds `[x0, x0+width)` and `[y0, y0+height)`.
Centres use pixel-edge coordinates: `(x0+width/2, y0+height/2)`.
For a reference of height H and GSD g, that centre in the existing lower-left
world frame is `(center_x*g, (H-center_y)*g)`.
The existing `LocalizationResult.position_px` uses pixel-centre indices; add
`0.5` to each component before comparing it to these edge-based centre values.

The sidecar is **evaluation-only ground truth**. Independently segment the PNG
in a local query frame; do not pass its crop offsets or ground-truth centre to
localization. Read metadata only after an estimate has been produced.

## Documentation organization

Previous UAV Feature 4 work is preserved under [Task01](Task01_UAV_Feature4/). Both current deliverables belong under [Task02](Task02_Convex_and_Algo1/): [Convex Partition](Task02_Convex_and_Algo1/CONVEX_PARTITION_SPEC.md) first, then [Algorithm 1](Task02_Convex_and_Algo1/ALGORITHM1_SPEC.md). See the [documentation index](README.md).
