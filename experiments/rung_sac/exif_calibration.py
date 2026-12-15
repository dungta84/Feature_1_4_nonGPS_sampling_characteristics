"""Write Rung Sac query calibrations taken from DJI EXIF instead of the GPS-guided registration.

`vertex_localization` reads only `angle_ccw_deg` and `px_per_native_px` from a calibration.
This writes four variants next to each other in a fresh run:

  exif_flight_yaw_exif_scale    angle from FlightYawDegree, scale from altitude and FOV (no GPS)
  exif_gimbal_yaw_exif_scale    angle from GimbalYawDegree, scale from altitude and FOV (no GPS)
  exif_flight_yaw_calib_scale   angle from FlightYawDegree, registered scale 0.775
  calib_angle_exif_scale        registered angle 190.95 deg, scale from altitude and FOV

DJI yaw is clockwise from north; the image is rotated counter-clockwise by 360 - yaw to
bring north up. Each yaw is the median over the 48 queries (spread 0.2 deg or less).
"""

import argparse
import json
from pathlib import Path
import statistics
import subprocess

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import estimate_footprint
from experiments.rung_sac.build_database import create_run
from experiments.rung_sac.common import QUERY_COUNT, RUNS_ROOT
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M


def read_exif(folder):
    result = subprocess.run(
        ['exiftool', '-j', '-n', '-ext', 'JPG', '-FileName', '-ImageWidth', '-ImageHeight', '-FOV',
         '-RelativeAltitude', '-GimbalYawDegree', '-FlightYawDegree', str(folder)],
        check=True, capture_output=True, encoding='utf-8')
    rows = json.loads(result.stdout)
    if len(rows) != QUERY_COUNT:
        raise ValueError(f'Expected {QUERY_COUNT} queries, found {len(rows)}')
    keys = ('FOV', 'RelativeAltitude', 'GimbalYawDegree', 'FlightYawDegree')  # DJI XMP values come as '+69.90'
    return [row | {key: float(row[key]) for key in keys} for row in rows]


def north_up_angle(yaw_deg):
    return (360 - yaw_deg) % 360


def variants(rows, registered):
    width, height = registered['native_size_wh']
    widths = [estimate_footprint(width, height, row['RelativeAltitude'], row['FOV'])[0] for row in rows]
    exif_factor = statistics.median(widths) / ANALYSIS_GSD_M / width
    flight = north_up_angle(statistics.median(row['FlightYawDegree'] for row in rows))
    gimbal = north_up_angle(statistics.median(row['GimbalYawDegree'] for row in rows))
    calib_factor = registered['px_per_native_px']
    return dict(
        exif_flight_yaw_exif_scale=(flight, exif_factor),
        exif_gimbal_yaw_exif_scale=(gimbal, exif_factor),
        exif_flight_yaw_calib_scale=(flight, calib_factor),
        calib_angle_exif_scale=(registered['angle_ccw_deg'], exif_factor),
    ), exif_factor


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--queries', required=True, type=Path)
    parser.add_argument('--calibration', required=True, type=Path, help='GPS-guided calibration.json')
    args = parser.parse_args()
    registered = read_json(args.calibration)
    chosen, exif_factor = variants(read_exif(args.queries), registered)
    run = create_run(RUNS_ROOT / 'exif_calibration')
    for name, (angle, factor) in chosen.items():
        # Keep the reference hash and the eight image names so the held-out split stays comparable.
        write_json(run / f'{name}.json', registered | dict(
            angle_ccw_deg=angle, px_per_native_px=factor, scale=factor / exif_factor, source=name,
            gps_used=name.startswith('exif_flight_yaw_calib') or name.startswith('calib_angle')))
        print(f'{name}: angle {angle:.2f} deg CCW, {factor:.5f} px per native px (scale {factor / exif_factor:.3f})')
    print(run)


if __name__ == '__main__':
    main()
