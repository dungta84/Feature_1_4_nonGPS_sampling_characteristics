"""Register Rung Sac queries to the orthomosaic and derive one calibration for the flight.

Normalised cross-correlation of each query's central patch against the map, searched
over scale and rotation around the camera GPS, gives that query's footprint on the map.
The median scale and angle of the calibration images are the only values inference may
read. The per-query rows are evaluation ground truth.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess

import numpy as np
from skimage.feature import match_template
from skimage.transform import rescale, rotate

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import load_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.evaluate_localization import gps_positions
from experiments.rung_sac.localize_queries import QUERY_COUNT, RUNS_ROOT, write_csv
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference

PROTOCOL = read_json(Path(__file__).with_name('crop_retrieval.json'))
HALF_PATCH = (110, 150)   # rows, cols of the query's central patch at the EXIF scale
HALF_WINDOW = (230, 270)  # rows, cols of the map window around the camera GPS


def gray(rgb):
    return np.asarray(rgb, dtype=float) @ [.299, .587, .114] / 255


def search(query, window, scales, angles, half):
    """Best (ncc, scale, angle, row, col); row and col are the query centre in window pixels."""
    best = (-1.0,)
    for scale in scales:
        scaled = rescale(query, scale, anti_aliasing=True)
        hh, hw = int(half[0] * scale), int(half[1] * scale)
        cy, cx = scaled.shape[0] // 2, scaled.shape[1] // 2
        for angle in angles:
            patch = rotate(scaled, angle, resize=False, mode='reflect')[cy - hh:cy + hh, cx - hw:cx + hw]
            response = match_template(window, patch)
            row, col = np.unravel_index(response.argmax(), response.shape)
            # The patch is centred on index (cy, cx); the image centre is at shape / 2.
            best = max(best, (float(response.max()), float(scale), float(angle),
                              row + hh + scaled.shape[0] / 2 - cy, col + hw + scaled.shape[1] / 2 - cx))
    return best


def register(query, window, prior_angle):
    """Coarse search at half resolution, then a fine search around its best scale and angle."""
    coarse = search(rescale(query, .5, anti_aliasing=True), rescale(window, .5, anti_aliasing=True),
                    np.arange(.60, 1.101, .03), prior_angle + np.arange(-16, 16.1, 2), [v / 2 for v in HALF_PATCH])
    return search(query, window, coarse[1] + np.arange(-.03, .031, .01),
                  coarse[2] + np.arange(-2, 2.1, .5), HALF_PATCH)


def register_one(row, window):
    rgb, _, width_m, _ = load_query(row)
    prior = (360 - float(row['XMP-drone-dji:GimbalYawDegree'])) % 360
    return (*register(gray(rgb), window, prior), width_m, rgb.shape[1], rgb.shape[0])


def calibrate(rows, widths_m, native_size):
    """Median scale and angle of the calibration images, as the constants inference uses."""
    start, step = PROTOCOL['calibration_slice']
    subset = rows[start::step]
    if any(row['status'] != 'ok' for row in subset):
        raise ValueError('A calibration image failed registration')
    scale = float(np.median([row['scale'] for row in subset]))
    width_m = float(np.median(widths_m))
    return dict(scale=scale, angle_ccw_deg=float(np.median([row['angle_ccw_deg'] for row in subset])),
                native_size_wh=list(native_size), exif_width_m=width_m,
                px_per_native_px=scale * width_m / ANALYSIS_GSD_M / native_size[0],
                analysis_gsd_m=ANALYSIS_GSD_M, calibration_images=[row['image'] for row in subset])


def run(args):
    grid, rgb, _ = read_reference(args.reference)
    metadata = read_metadata(args.queries)
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(set(names)) != QUERY_COUNT:
        raise ValueError(f'Expected {QUERY_COUNT} distinct queries')
    gps = gps_positions(args.queries, set(names))
    to_analysis = np.asarray(grid.analysis_size_wh) / grid.native_size_wh
    camera = np.array([grid.lon_lat_to_native(gps[name]) * to_analysis for name in names])  # col, row
    pad = max(HALF_WINDOW)
    reference = np.pad(gray(rgb), pad, constant_values=1.0)
    starts = np.rint(camera).astype(int)
    windows = [reference[r + pad - HALF_WINDOW[0]:r + pad + HALF_WINDOW[0],
                         c + pad - HALF_WINDOW[1]:c + pad + HALF_WINDOW[1]] for c, r in starts]
    with ProcessPoolExecutor(max_workers=4) as pool:
        found = list(pool.map(register_one, metadata, windows))

    rows = []
    for name, (c, r), gps_xy, (ncc, scale, angle, row, col, _, w, h) in zip(names, starts, camera, found):
        col, row = c - HALF_WINDOW[1] + col, r - HALF_WINDOW[0] + row
        center = np.array([col, grid.analysis_size_wh[1] - row])
        lon, lat = grid.native_to_lon_lat(grid.analysis_to_native(center))
        rows.append(dict(
            image=name, status='ok' if ncc >= PROTOCOL['min_ncc'] else 'low_ncc', ncc=ncc, scale=scale,
            angle_ccw_deg=angle, center_x_work_px=float(center[0]), center_y_work_px=float(center[1]),
            width_px=scale * w, length_px=scale * h, longitude_deg=float(lon), latitude_deg=float(lat),
            gps_offset_east_m=float((col - gps_xy[0]) * grid.analysis_spacing_m[0]),
            gps_offset_north_m=float((gps_xy[1] - row) * grid.analysis_spacing_m[1])))
    native = metadata[0]['File:ImageWidth'], metadata[0]['File:ImageHeight']
    calibration = calibrate(rows, [item[5] for item in found], native)
    for row, gps_xy, item in zip(rows, camera, found):
        if row['status'] != 'ok':  # fall back to the camera GPS with the flight calibration
            center = np.array([gps_xy[0], grid.analysis_size_wh[1] - gps_xy[1]])
            lon, lat = grid.native_to_lon_lat(grid.analysis_to_native(center))
            row.update(scale=calibration['scale'], angle_ccw_deg=calibration['angle_ccw_deg'],
                       center_x_work_px=float(center[0]), center_y_work_px=float(center[1]),
                       width_px=calibration['scale'] * item[6], length_px=calibration['scale'] * item[7],
                       longitude_deg=float(lon), latitude_deg=float(lat),
                       gps_offset_east_m=0.0, gps_offset_north_m=0.0)

    output = create_run(RUNS_ROOT / 'query_registration')
    write_csv(output / 'registration.csv', rows, list(rows[0]))
    write_json(output / 'calibration.json', dict(
        **calibration, reference_sha256=sha256(args.reference),
        registered=sum(row['status'] == 'ok' for row in rows), query_count=len(rows),
        ncc_min=min(row['ncc'] for row in rows), ncc_median=float(np.median([row['ncc'] for row in rows]))))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('queries', 'reference'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    try:
        print(f'Query registration: {run(parser.parse_args())}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Registration failed: {exc}\n')


if __name__ == '__main__':
    main()
