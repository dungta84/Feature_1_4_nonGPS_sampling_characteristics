"""Count query GVD vertices with complete R=80 px support at an estimated scale."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from math import radians, tan
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from core.common import descriptor_config, paper_example_fields
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, segment_rgb
from experiments.rung_sac.build_database import GRID_STEPS_PX, RUNS_ROOT, create_run, descriptor, gvd, selection
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M


RADIUS_PX = 80
TAU_VALUES_PX = (20, 40, 80)


def estimate_footprint(width, height, relative_altitude, horizontal_fov):
    """Pinhole approximation for nadir imagery using relative altitude as AGL."""
    if not (width >= height > 0 and np.isfinite(relative_altitude)
            and relative_altitude > 0 and 0 < horizontal_fov < 180):
        raise ValueError('Invalid dimensions, relative altitude or horizontal FOV')
    width_m = 2 * relative_altitude * tan(radians(horizontal_fov) / 2)
    length_m = width_m * height / width
    analysis_size = tuple(max(1, round(m / ANALYSIS_GSD_M)) for m in (width_m, length_m))
    return width_m, length_m, analysis_size


def read_metadata(folder):
    result = subprocess.run(
        ['exiftool', '-j', '-n', '-G1', '-ext', 'JPG', '-File:ImageWidth', '-File:ImageHeight',
         '-IFD0:Orientation', '-Composite:FOV', '-XMP-drone-dji:RelativeAltitude',
         '-XMP-drone-dji:GimbalPitchDegree', str(folder)],
        check=True, capture_output=True, encoding='utf-8')
    images = sorted(json.loads(result.stdout), key=lambda row: row['SourceFile'])
    if not images:
        raise ValueError(f'No JPEG queries found in {folder}')
    return images


def prepare_query(row, radius_px=RADIUS_PX):
    source = Path(row['SourceFile'])
    width, height = row['File:ImageWidth'], row['File:ImageHeight']
    relative_altitude = float(row['XMP-drone-dji:RelativeAltitude'])
    fov = float(row['Composite:FOV'])
    pitch = float(row['XMP-drone-dji:GimbalPitchDegree'])
    if row['IFD0:Orientation'] != 1 or not -90 <= pitch <= -89:
        raise ValueError(f'Expected a landscape, near-nadir query in {source.name}')
    width_m, length_m, size = estimate_footprint(width, height, relative_altitude, fov)
    with Image.open(source) as image:
        if image.size != (width, height):
            raise ValueError(f'JPEG size disagrees with metadata in {source.name}')
        rgb = np.array(image.convert('RGB').resize(size, Image.Resampling.BOX))

    segmented = segment_rgb(rgb.astype(float) / 255, ANALYSIS_GSD_M,
                            SegmentationParams(veg_feature='lab', region_mode='crowns'))
    canopy = find_canopy_regions(segmented.raster)
    hulls = {ident: geom.convex_hull for ident, geom in canopy.geoms.items()}
    extent = segmented.raster.extent()
    raw, checked = [], []
    if len(hulls) >= 3:
        raw, _, _ = gvd.union_candidates(hulls, extent, ANALYSIS_GSD_M, GRID_STEPS_PX)
        checked = selection.revalidate(raw, hulls, extent, 0.001 * ANALYSIS_GSD_M)
        if any(not item['valid'] for item in checked):
            raise ValueError(f'A raw vertex failed the geometric checks in {source.name}')

    # A JPEG query has no NoData mask. The complete disk must lie inside its rectangle.
    w, h = size
    supported = []
    for item in checked:
        x, y = item['x_m'] / ANALYSIS_GSD_M, item['y_m'] / ANALYSIS_GSD_M
        if radius_px <= x <= w - radius_px and radius_px <= y <= h - radius_px:
            supported.append(item)

    counts = dict(image=source.name, native_width_px=width, native_length_px=height,
                  relative_altitude_m=relative_altitude, composite_fov_deg=fov,
                  estimated_width_m=width_m, estimated_length_m=length_m,
                  analysis_width_px=w, analysis_length_px=h, canopy_hulls=len(hulls),
                  raw_vertices=len(raw), full_radius_vertices=len(supported))
    return rgb, supported, counts


def count_query(row):
    rgb, supported, counts = prepare_query(row)
    edges = descriptor_config(TAU_VALUES_PX[0], RADIUS_PX)['ring_edges_px']
    phi, appearance = paper_example_fields(rgb)
    nonzero_by_id = {}
    for tau in TAU_VALUES_PX:
        clusters, assignments = selection.cluster_candidates(supported, tau, ANALYSIS_GSD_M)
        counts[f'medoids_tau_{tau}'] = len(clusters)
        nonzero = 0
        for item in assignments:
            if not item['retained']:
                continue
            ident = item['index']
            if ident not in nonzero_by_id:
                center = (item['x_m'] / ANALYSIS_GSD_M, item['y_m'] / ANALYSIS_GSD_M)
                _, _, vector = descriptor.compute_integral_descriptor(center, phi, appearance, edges)
                nonzero_by_id[ident] = bool(np.any(vector != 0))
            nonzero += nonzero_by_id[ident]
        counts[f'nonzero_tau_{tau}'] = nonzero
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--queries', type=Path, required=True)
    args = parser.parse_args()
    try:
        metadata = read_metadata(args.queries.resolve())
        rows = []
        with ProcessPoolExecutor(max_workers=4) as pool:
            for row in pool.map(count_query, metadata):
                rows.append(row)
                if len(rows) % 8 == 0 or len(rows) == len(metadata):
                    print(f'Checked {len(rows)}/{len(metadata)} queries', flush=True)
        run = create_run(RUNS_ROOT / 'query_support_R_80px')
        with (run / 'query_support.csv').open('x', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f'Query counts: {run / "query_support.csv"}', flush=True)
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Query audit failed: {exc}\n')


if __name__ == '__main__':
    main()
