# gvd_uav: GNSS-denied UAV localization from canopy-region Voronoi descriptors

Code for localizing nadir UAV images over forest with a generalized Voronoi diagram (GVD) built
on tree-crown regions. Each nadir UAV image (query) is matched against a georeferenced
orthomosaic of the area (image R):

1. Crowns are segmented with Lab colour and Otsu thresholding on valid pixels, and each crown
   is replaced by its convex hull.
2. The GVD of the hulls is computed exactly with CGAL. Its order-three vertices are clustered
   (connected-component medoids, threshold `tau_s`).
3. Each kept vertex gets a raw 128-D descriptor in a disk of radius `R`: a 64-D geometry block
   and a 64-D appearance block.
4. Query and database vertices are matched by the weighted distance
   `D_W = lambda_g * ||G_q - G_r||^2 + lambda_a * ||A_q - A_r||^2`. Each query is rotated
   north-up from the DJI flight yaw and searched over 15 scale multiples, so no GPS is used at
   inference.

Default parameters: `tau_s = 20 px`, `R = 80 px` on a 0.20 m/px working grid, `lambda_g = 1`,
`lambda_a = 0.5`.

## Repository layout

| Path | Contents |
|---|---|
| `cpp/` | C++17 CGAL engine: generalized Voronoi diagram of polygonal regions, convexity check, convex partition; pybind11 bindings |
| `python/gvd_uav/` | Python package around the engine: image I/O and Lab/Otsu segmentation, canopy regions, Voronoi wrapper |
| `core/` | Algorithm 1 kernel: hull distance, candidate clustering, 128-D descriptor, database, weighted matching |
| `experiments/rung_sac/` | Shared Rung Sac pipeline: reference grid, database build, EXIF handling, query description, scale search, river-bank vertices |
| `experiments/rung_sac_1/` | Rung Sac dataset 1 (48 queries): database build, localization, GPS-trend diagnosis, vertex figure |
| `experiments/rung_sac_2/` | Rung Sac dataset 2 (14 queries, river): database build with river handling, localization, 9 `(tau_s, R)` pairs |
| `experiments/rung_sac_lambda/` | Sweep of the weight ratio `lambda_a / lambda_g` on both datasets |
| `experiments/trials/overlap_resolution/` | Geometry loader used by `core/filter.py` |
| `experiments/algo_1/river_tree_research/` | Main-river extraction used by the river-aware database |
| `tests/`, `core/tests/`, `experiments/rung_sac/tests/`, `experiments/algo_1/river_tree_research/tests/` | Tests of the Voronoi engine and of the modules above |
| `data/` | Input data (see [Data](#data)) |

## Installation

Requirements: Python 3.12 (the verified version), a C++17 compiler, CMake 3.20 or newer, CGAL 5.6 or newer
(with Boost, GMP and MPFR), and ExifTool on `PATH` to read the DJI metadata.

**Linux (Ubuntu/Debian).** From the repository root:

```bash
bash experiments/rung_sac/workspace/setup.sh
. .venv/bin/activate
```

The script installs the compiler, CGAL and ExifTool with `apt`, creates `.venv`, installs
`requirements.txt` and builds the package in editable mode.

**macOS.**

```bash
brew install cgal cmake exiftool
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

**Windows.** Install CGAL with vcpkg (`vcpkg install cgal:x64-windows-static-md`), then, from an
"x64 Native Tools Command Prompt for VS 2022":

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e . -Ccmake.define.CMAKE_TOOLCHAIN_FILE=<vcpkg>/scripts/buildsystems/vcpkg.cmake -Ccmake.define.VCPKG_TARGET_TRIPLET=x64-windows-static-md
```

Check the build:

```bash
python -c "import gvd_uav; print('CGAL', gvd_uav.CGAL_VERSION)"
exiftool -ver
```

## Data

The scripts expect this layout under `data/`. Set the environment variable `RUNG_SAC_DATA` to use
another folder with the same layout.

```
data/
  Rung_Sac_1/
    Rung_Sac_demo.png        image R, georeferenced orthomosaic (RGBA, alpha = valid pixels)
    Rung_Sac_Demo_1/         48 query images DJI_0282.JPG ... DJI_0329.JPG, with original EXIF/XMP
  Rung_Sac_2/
    Rung_Sac_demo_2.png      image R of dataset 2
    Rung_Sac_Demo_2/         14 query images DJI_0027.JPG ... DJI_0040.JPG, with original EXIF/XMP
```

Query images must keep their original DJI metadata (`FlightYawDegree`, field of view, relative
altitude). GPS tags are read only when scoring, after the predictions are frozen with SHA-256.
Ground truth is the camera GPS in the EXIF, mapped to the grid of image R through its
georeference.

## Reproducing the results

Run every command from the repository root with the environment active. Each command writes a
fresh run folder (`run`, `run_2`, ...) under the dataset's `runs/` directory and prints its path.
Outputs are not tracked by Git.

### Dataset 1: 48 queries

```bash
# Reference database: 275 vertices for tau_s = 20 px, R = 80 px
python -B -m experiments.rung_sac_1.build_database --reference data/Rung_Sac_1/Rung_Sac_demo.png
# Localization with scale search (8 worker processes; about 6 min per query on 8 cores)
python -B -m experiments.rung_sac_1.scale_search --queries data/Rung_Sac_1/Rung_Sac_Demo_1 --reference data/Rung_Sac_1/Rung_Sac_demo.png
# East/North decomposition of the error against camera GPS
python -B -m experiments.rung_sac_1.gps_trend
# Figure of all Voronoi vertices with a zoomed window
python -B -m experiments.rung_sac_1.vertex_figure --reference data/Rung_Sac_1/Rung_Sac_demo.png
```

`bash experiments/rung_sac_1/run_scale_search.sh [tau_s] [R]` runs the localization step in the
background and writes a log under `experiments/rung_sac_1/runs/logs/`.

Expected for the estimated image centre: 45/48 queries within 10 m, 48/48 within 20 m, median
error 5.33 m, P90 8.87 m, maximum 10.92 m.

### Dataset 2: 14 queries, with river

```bash
# Databases for the 9 pairs tau_s in {20, 40, 80} px x R in {40, 60, 80} px, with river handling
python -B -m experiments.rung_sac_2.build_database --reference data/Rung_Sac_2/Rung_Sac_demo_2.png
# Localization, default pair tau_s = 20 px, R = 80 px; add --tau and --radius for other pairs
python -B -m experiments.rung_sac_2.scale_search --queries data/Rung_Sac_2/Rung_Sac_Demo_2 --reference data/Rung_Sac_2/Rung_Sac_demo_2.png
# Table over all pairs that have been localized
python -B -m experiments.rung_sac_2.compare_pairs
```

Expected for `tau_s = 20 px, R = 80 px` (98 database vertices): 6/14 queries within 10 m,
14/14 within 20 m, median error 10.39 m.

### Weight-ratio sweep (lambda appendix)

Needs the databases of both datasets built above.

```bash
python -B -m experiments.rung_sac_lambda.lambda_sweep --dataset 1
python -B -m experiments.rung_sac_lambda.lambda_sweep --dataset 2
python -B -m experiments.rung_sac_lambda.lambda_sweep --report
```

`--report` writes `experiments/rung_sac_lambda/README.md` with one table per dataset and
saves the figure `success_vs_ratio.png` next to it.

## Tests

```bash
python -B experiments/run_tests.py tests core/tests experiments/rung_sac/tests experiments/algo_1/river_tree_research/tests
```

Logs and temporary files go to a fresh folder under `experiments/regression/runs/`. Plain
`python -m pytest tests` also works.

## Limitations

- Each dataset is a single flight, and image R was most likely stitched from the same flight as
  its queries. The results therefore do not establish accuracy on an independent flight.
- Errors are measured against camera GPS, which differs systematically from the georeference of
  image R (a linear north-south trend in dataset 1, a constant offset of about 9 m in dataset 2).
  The reported errors are an upper bound on the error of the method.

## License

MIT License, see [LICENSE](LICENSE).
