#!/usr/bin/env bash
# Install the Rung Sac pipeline on a Linux workspace (GVLab). Rerun after the workspace resets.
# Run from the repository root:  bash experiments/rung_sac/workspace/setup.sh
set -euo pipefail

if [ ! -f pyproject.toml ] || [ ! -d cpp ]; then
    echo "Run this script from the repository root (the folder with pyproject.toml and cpp/)." >&2
    exit 1
fi

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null; then SUDO=sudo; fi

# Compiler, CMake, CGAL (pulls Boost, GMP, MPFR) for gvd_uav._gvd_engine; exiftool reads the DJI EXIF.
$SUDO apt-get update
$SUDO apt-get install -y build-essential cmake libcgal-dev libimage-exiftool-perl python3-dev python3-venv

python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
# Pins match the verified Windows environment; fall back to current releases if this Python cannot take them.
if ! python -m pip install -r requirements.txt; then
    echo "Pinned requirements failed; installing unpinned versions instead." >&2
    python -m pip install numpy scipy scikit-image shapely pillow pytest matplotlib "scikit-build-core>=0.10" "pybind11>=2.12"
fi
# Builds the CGAL engine; scikit-build-core fetches a newer CMake itself if the system one is older than 3.20.
python -m pip install -e .

python -c "import gvd_uav; print('gvd_uav OK, CGAL', gvd_uav.CGAL_VERSION)"
exiftool -ver
echo "Done. Activate later with:  . .venv/bin/activate"
