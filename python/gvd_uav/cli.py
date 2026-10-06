"""Command-line prototype:  gvd-uav build-map | localize

  gvd-uav build-map --image map.jpg --gsd 0.10 --out map_dir
  gvd-uav localize  --map map_dir --image aerial.jpg [--gsd G | --altitude A --focal-mm F
                    --sensor-width-mm S] [--heading H --heading-tol T]
                    [--out result.json] [--overlay result.png]

Output (JSON): success, position_m (map metres, origin lower-left), position_px
(map col, row), heading_deg, gsd_used_m, descriptor distance, ratio to the
second best map point, matched layer (canopy / river).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict

from .image_io import load_rgb
from .reference_map import DroneParams, ReferenceMap


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gvd-uav", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build-map", help="build and save the two-layer reference map")
    b.add_argument("--image", required=True)
    b.add_argument("--gsd", type=float, required=True, help="map ground sampling distance (m/px)")
    b.add_argument("--out", required=True, help="output folder")
    loc = sub.add_parser("localize", help="locate an aerial image on a saved reference map")
    loc.add_argument("--map", required=True)
    loc.add_argument("--image", required=True)
    loc.add_argument("--gsd", type=float)
    loc.add_argument("--altitude", type=float, help="m above the imaged surface")
    loc.add_argument("--focal-mm", type=float)
    loc.add_argument("--sensor-width-mm", type=float)
    loc.add_argument("--heading", type=float, help="prior on the image rotation (deg, CCW)")
    loc.add_argument("--heading-tol", type=float, default=180.0)
    loc.add_argument("--fixed-heading-zero", action="store_true",
                     help="fix heading at exactly 0 degrees; overrides heading priors")
    loc.add_argument("--canopy-height", type=float, default=0.0,
                     help="m, subtracted from the DJI RelativeAltitude (take-off level) "
                          "to get the altitude above the canopy")
    loc.add_argument("--dji", action="store_true",
                     help="read altitude (RelativeAltitude) and focal length from the DJI XMP/EXIF")
    loc.add_argument("--out", help="result JSON")
    loc.add_argument("--overlay", help="PNG with the estimated footprint on the map")
    a = ap.parse_args(argv)

    t0 = time.perf_counter()
    if a.cmd == "build-map":
        m = ReferenceMap.build(a.image, a.gsd)
        m.save(a.out)
        r = m.report
        print(f"map saved to {a.out}: K = {r['step1']['K']} canopy regions, "
              f"{r['step2']['n_order3_vertices']} Voronoi vertices, "
              f"{r['n_canopy_points']} canopy-layer points, {r['n_river_points']} river-layer points "
              f"({time.perf_counter() - t0:.1f} s)")
        return 0

    m = ReferenceMap.load(a.map)
    meta = None
    if a.dji:
        from .drone_meta import read_dji_metadata
        meta = read_dji_metadata(a.image)
        if a.altitude is None and meta["RelativeAltitude"] is not None:
            a.altitude = meta["RelativeAltitude"] - a.canopy_height
        if a.focal_mm is None and meta["FocalLength_mm"] is not None:
            a.focal_mm = meta["FocalLength_mm"]
    drone = DroneParams(gsd_m=a.gsd, altitude_m=a.altitude, focal_mm=a.focal_mm,
                        sensor_width_mm=a.sensor_width_mm, heading_deg=a.heading,
                        heading_tol_deg=a.heading_tol, fixed_heading_zero=a.fixed_heading_zero)
    rgb = load_rgb(a.image)
    res = m.localize(rgb, drone)
    out = asdict(res)
    out["time_s"] = round(time.perf_counter() - t0, 3)
    if meta is not None:
        out["dji_metadata"] = meta        # kept to calibrate the yaw/heading convention
    print(json.dumps(out, indent=2))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(out, f, indent=2)
    if a.overlay:
        m.overlay(res, rgb.shape[:2], a.overlay)
    return 0 if res.success else 2


if __name__ == "__main__":
    sys.exit(main())
