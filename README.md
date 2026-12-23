# Generalized Voronoi–integral descriptors for GNSS-denied UAV localization

Code for the Rung Sac experiments of the manuscript "Generalized Voronoi–Integral Descriptors for
GNSS-Denied UAV Localization from a Single Aerial Image": the localization of the two mangrove
flights (Rung Sac 1 and Rung Sac 2) and the sweep of the descriptor weights. The construction
builds on the Lebesgue-integral shape vector of
https://github.com/dungta84/Feature_1_3_UAV_nonGPS_with_nonfly_zone, whose regularity (Lipschitz
stability, Poincaré inequalities) is studied at
https://github.com/dungta84/Feature_3_Lebesgue_descriptor_Lipschitz_Poincare.

Tree crowns in a nadir UAV image (query) are the compact sets of a generalized Voronoi diagram
(GVD). At each order-three vertex x* of the GVD the descriptor S(x*) = W_geom(x*) ⊕ W_app(x*)
holds, in each cell of a disk of radius R around x* split into 4 rings and 16 sectors, the
integral of the canopy occupancy Φ and of the occupancy-weighted grey level gΦ (128 values).
Query vertices are matched against the vertices of a georeferenced orthomosaic (image R) with
the weighted distance D_W² = λg ‖ΔW_geom‖² + λa ‖ΔW_app‖²; the matched reference vertex gives the
map position. Each query is rotated north-up by the compass heading and resampled **once**, at
the footprint predicted from relative altitude and field of view (multiple 1.00); the paper uses
no scale search. No GPS is used at inference.

## Quick start

1. Install the requirements and build the package (see [Installation](#installation)).
2. Build the reference database of Rung Sac 1 and localize its 48 queries:

   ```bash
   python -B -m experiments.rung_sac_1.build_database --reference data/Rung_Sac_1/Rung_Sac_demo.png
   python -B -m experiments.rung_sac_1.scale_search --queries data/Rung_Sac_1/Rung_Sac_Demo_1 --reference data/Rung_Sac_1/Rung_Sac_demo.png
   ```

3. Do the same for Rung Sac 2 and the weight sweep (see [What the scripts do](#what-the-scripts-do)).

Every command runs from the repository root, writes a fresh run folder (`run`, `run_2`, ...)
under the dataset's `runs/` directory and prints its path. Outputs are not stored in the
repository.

## Descriptor vertices: order-three vertices of the crown GVD

Canopy pixels are separated by Otsu's threshold on the Lab feature −a*, computed on the valid
pixels only, and each crown is replaced by its convex hull. The GVD of the hulls is computed
exactly with CGAL (`cpp/`). Its order-three vertices whose disk of radius R lies inside the
valid image are kept, and vertices closer than τ_s are clustered by connected components, each
cluster represented by its medoid. On Rung Sac 2 the vertices inside the river are removed and
river-bank vertices (points of the bank equidistant from their two nearest crowns) are added.

Defaults: τ_s = 20 px, R = 80 px on a 0.20 m/px working grid, λg = 1, λa = 0.5.

## What the scripts do

**Rung Sac 1** (48 queries, a mangrove strip without river):

```bash
python -B -m experiments.rung_sac_1.build_database --reference data/Rung_Sac_1/Rung_Sac_demo.png
python -B -m experiments.rung_sac_1.scale_search --queries data/Rung_Sac_1/Rung_Sac_Demo_1 --reference data/Rung_Sac_1/Rung_Sac_demo.png
python -B -m experiments.rung_sac_1.gps_trend
python -B -m experiments.rung_sac_1.vertex_figure --reference data/Rung_Sac_1/Rung_Sac_demo.png
```

1. `build_database` segments image R (2398 crown hulls, 4625 order-three vertices, 2686 with a
   full disk) and stores the 275 cluster medoids with their descriptors and map coordinates.
2. `scale_search` rotates each query north-up by its DJI flight yaw (`FlightYawDegree`),
   resamples it at the 15 multiples 0.65, 0.675, ..., 1.00 of the footprint predicted from
   altitude and field of view, and stores the best (query vertex, reference vertex) pair **at
   every multiple separately**, with the matched coordinate and the estimated image centre. The
   method of the paper is the multiple 1.00 alone: in `evaluation/run*/report.md`, section
   "Estimated image centre", read the row **"Fixed 1.000 (sensitivity only)"**. The first row,
   the smallest D_W over all 15 multiples, is the supplementary scale search below, not a result
   of the paper. The predictions are frozen with SHA-256 before the camera GPS is read for
   scoring (8 worker processes, about 6 min per query for the 15 multiples). `bash experiments/rung_sac_1/run_scale_search.sh [tau_s] [R]`
   runs it in the background with a log in `experiments/rung_sac_1/runs/logs/`.
3. `gps_trend` splits the error of the scale-search run into East and North components along
   the flight line (supplementary diagnostic, fitted on the GPS).
4. `vertex_figure` draws the 275 reference vertices and their disks on image R.

**Rung Sac 2** (14 queries, crossed by a river):

```bash
python -B -m experiments.rung_sac_2.build_database --reference data/Rung_Sac_2/Rung_Sac_demo_2.png
python -B -m experiments.rung_sac_2.scale_search --queries data/Rung_Sac_2/Rung_Sac_Demo_2 --reference data/Rung_Sac_2/Rung_Sac_demo_2.png
python -B -m experiments.rung_sac_2.compare_pairs
```

`build_database` builds the river-aware databases for the 9 pairs τ_s ∈ {20, 40, 80} px ×
R ∈ {40, 60, 80} px (98 vertices for the default pair: 87 interior, 11 on the river bank).
`scale_search` localizes the queries as above (add `--tau` and `--radius` for other pairs); the
paper uses the row "Fixed 1.000" of the default pair. `compare_pairs` tabulates the scale-search
row of every pair that has been localized (supplementary, not in the paper).

**Weight sweep** (supplementary, not in the paper; needs the databases of both data sets and
uses the 15 multiples of the scale search):

```bash
python -B -m experiments.rung_sac_lambda.lambda_sweep --dataset 1
python -B -m experiments.rung_sac_lambda.lambda_sweep --dataset 2
python -B -m experiments.rung_sac_lambda.lambda_sweep --report
```

It re-scores both data sets for 38 values of r = λa/λg, including the geometric block alone
(r = 0) and the appearance block alone (r = ∞). `--report` writes
`experiments/rung_sac_lambda/README.md` and the figure `success_vs_ratio.png`.

## Results (as in the paper)

Estimated image centre against the camera GPS, default parameters, one resampling at the
predicted footprint (row "Fixed 1.000" of the `scale_search` reports):

| Data set | queries | reference vertices | ≤ 10 m | ≤ 20 m | ≤ 50 m | median | max | R@1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Rung Sac 1 | 48 | 275 | 19/48 | 22/48 | 27/48 | 34.07 m | 601.73 m | 41.7 % |
| Rung Sac 2 | 14 | 98 | 2/14 | 10/14 | 12/14 | 14.03 m | 173.38 m | 50.0 % |

R@1 is the share of queries whose top-ranked reference tile (10 m tile grid, correct within
15 m) is correct; the code that computes it is not in this repository. On Rung Sac 1, 19 of the
48 queries have errors above 100 m; on Rung Sac 2, 2 of the 14.

**The method is sensitive to image scale.** The descriptor is not scale-invariant. On Rung Sac 1
the predicted footprint is 23–39 % too wide (image registration, used only for evaluation, puts
the true footprint at 0.72–0.81 of it), and this is the main cause of the failures above.
Estimating the scale without ground truth is not solved here. The method also needs the compass
heading, since the descriptor is not rotation-invariant.

Each data set is a single flight, and image R was most likely stitched from the same flight as
its queries, so the results do not establish accuracy on an independent flight. The camera GPS
differs systematically from the georeference of image R (a linear North trend along the strip
on Rung Sac 1, an offset of about 9 m on Rung Sac 2), and the reported errors include it.

### Supplementary: scale search over 15 multiples (not in the paper)

The row "Search over all multiples (smallest D_W)" of the same reports keeps, for each query,
the smallest D_W over the multiples 0.65–1.00. This range was chosen **after** the true scale of
Rung Sac 1 had been measured by registration, so these numbers are not a test of the method:

| Data set | ≤ 10 m | ≤ 20 m | median | max |
|---|---:|---:|---:|---:|
| Rung Sac 1 | 45/48 | 48/48 | 5.33 m | 10.92 m |
| Rung Sac 2 | 6/14 | 14/14 | 10.39 m | 12.80 m |

The row "Fixed 0.800" is the diagnostic quoted in Section 4.3 of the paper (43 of 48 Rung Sac 1
queries within 10 m); it uses the registered scale and is not part of the method.

### Not reproduced by this repository

- The Can Gio worked example (Section 4.2): its scripts are not included.
- The DenseUAV comparison (Section 4.4, Table 7, Figure 3) and the R@1 of our method: the tile
  export, DenseUAV fine-tuning and joint scoring code are not included.
- The Rung Sac 1 run without compass (four rotation angles) and the image registration that
  measures the true footprint.

The learned retrieval baseline in the paper is DenseUAV (Dai et al., IEEE TIP 2024). Its code is
not part of this repository; use the authors' repository: https://github.com/Dmmm1997/DenseUAV.

## Data

```
data/
  Rung_Sac_1/
    Rung_Sac_demo.png        image R, georeferenced orthomosaic (RGBA, alpha = valid pixels)
    Rung_Sac_Demo_1/         48 query images DJI_0282.JPG ... DJI_0329.JPG, original EXIF/XMP
  Rung_Sac_2/
    Rung_Sac_demo_2.png      image R of Rung Sac 2
    Rung_Sac_Demo_2/         14 query images DJI_0027.JPG ... DJI_0040.JPG, original EXIF/XMP
```

The two images R are stored with Git LFS (`git lfs install` before cloning). Set the
environment variable `RUNG_SAC_DATA` to use another folder with the same layout. The query
images must keep their DJI metadata (flight yaw, field of view, relative altitude); the GPS tags
are read only for scoring. All images were taken by Assoc. Prof. Ngo Khanh Hieu.

## Installation

Python 3.12 (the verified version), a C++17 compiler, CMake 3.20 or newer, CGAL 5.6 or newer
(with Boost, GMP and MPFR), and ExifTool on `PATH`.

**Linux (Ubuntu/Debian):**

```bash
bash experiments/rung_sac/workspace/setup.sh
. .venv/bin/activate
```

The script installs the compiler, CGAL and ExifTool with `apt`, creates `.venv`, installs
`requirements.txt` and builds the package in editable mode.

**macOS:**

```bash
brew install cgal cmake exiftool
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

**Windows:** install CGAL with vcpkg (`vcpkg install cgal:x64-windows-static-md`), then, from an
"x64 Native Tools Command Prompt for VS 2022":

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e . -Ccmake.define.CMAKE_TOOLCHAIN_FILE=<vcpkg>/scripts/buildsystems/vcpkg.cmake -Ccmake.define.VCPKG_TARGET_TRIPLET=x64-windows-static-md
```

Check the build with `python -c "import gvd_uav; print('CGAL', gvd_uav.CGAL_VERSION)"` and
`exiftool -ver`. Run the tests with

```bash
python -B experiments/run_tests.py tests core/tests experiments/rung_sac/tests
```

## Files

| Path | Content |
|---|---|
| `cpp/` | C++17 CGAL engine: GVD of polygonal regions, convexity check, convex partition; pybind11 bindings |
| `python/gvd_uav/` | Python package around the engine: image I/O, Lab/Otsu segmentation, canopy regions, Voronoi wrapper |
| `core/` | Algorithm 1: hull distance, candidate clustering, 128-D descriptor, database, weighted matching |
| `experiments/rung_sac/` | Shared Rung Sac pipeline: reference grid, database build, EXIF handling, query description, scale search, river-bank vertices, main-river mask |
| `experiments/rung_sac_1/` | Rung Sac 1: database, localization, GPS trend, vertex figure |
| `experiments/rung_sac_2/` | Rung Sac 2: river-aware databases, localization, comparison of the 9 (τ_s, R) pairs |
| `experiments/rung_sac_lambda/` | Sweep of λa/λg on both data sets (supplementary) |
| `tests/`, `core/tests/`, `experiments/rung_sac/tests/` | Tests |
| `data/` | The two Rung Sac data sets |

## Contact and license

Prof. Phan Thanh An (thanhan@hcmut.edu.vn) and Tran Tuan Nghia (nghia.tran2457@hcmut.edu.vn or
tuannghia.tran@student.uts.edu.au), Institute of Mathematical and Computational Sciences
(IMACS). The code is released under the MIT License (LICENSE).
