"""Deterministic Step B inputs; construction defines labels, not the classifier."""
import argparse
import json
import math
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[3]
DEFAULT = (ROOT / "experiments/convex_partition/runs" /
           datetime.now().strftime("run_%Y%m%d_%H%M%S_%f") /
           "geometry/partition_cases.geojson")
SIZES = (32, 64, 128, 256, 512, 1024, 2048, 4096)


def cases():
    features = []
    def add(vertices, family, region_id):
        features.append(dict(type="Feature", properties=dict(
            region_id=region_id, family=family, n_vertices=len(vertices),
            expected_is_convex=False, coordinate_units="m",
            construction="Analytic ordered simple concave ring; no classifier used for labels"),
            geometry=dict(type="Polygon", coordinates=[vertices + [vertices[0]]])))
    add([[0,0],[3,0],[3,1],[1,1],[1,3],[0,3]], "L_demo", 1)
    add([[0,0],[3,0],[3,3],[2,3],[2,1],[1,1],[1,3],[0,3]], "U_demo", 2)
    for family_index, family in enumerate(("shallow_sawtooth", "deep_sawtooth", "alternating_star")):
        for size_index, n in enumerate(SIZES):
            if family == "alternating_star":
                vertices = [[(1 if i % 2 == 0 else .25)*math.cos(2*math.pi*i/n),
                             (1 if i % 2 == 0 else .25)*math.sin(2*math.pi*i/n)] for i in range(n)]
            else:
                m = n - 3
                height = 15/16 if family == "shallow_sawtooth" else 1/16
                vertices = [[0,0],[m/n,0]] + [
                    [j/n, 1 if j in (0,m) or j % 2 == 0 else height] for j in range(m,-1,-1)]
            add(vertices, family, 100 + 10*family_index + size_index)
    return dict(type="FeatureCollection",
                metadata=dict(seed=None, deterministic=True, units="m",
                              note="Synthetic local geometry; not aerial-image regions."),
                features=features)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        json.dump(cases(), stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"Created 26 deterministic concave polygons: {args.out}")


if __name__ == "__main__":
    main()

