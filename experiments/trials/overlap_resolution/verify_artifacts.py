"""Independently re-read saved run artifacts and verify their acceptance contract."""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely

from .benchmarking import digest, write_json
from .common import HERE, safe_output, load_geometries, area_tolerance
from .metrics import family_report


def verify(comparison):
    comparison = safe_output(comparison)
    runs = json.loads((comparison / "runs.json").read_text(encoding="utf-8"))
    checked = []
    for algorithm, relative in runs.items():
        root = safe_output(HERE / relative)
        for case in sorted(p for p in root.iterdir() if p.is_dir()):
            manifest = json.loads((case / "metrics/manifest.json").read_text())
            timing = json.loads((case / "metrics/timings.json").read_text())
            assert timing["samples"] == len(timing["samples_ms"])
            assert all(v > 0 for v in timing["samples_ms"])
            provenance = manifest["provenance"]
            if "source" in provenance:
                assert digest(provenance["source"]) == provenance["source_sha256"]
                assert digest(provenance["hulls"]) == provenance["hulls_sha256"]
            originals = load_geometries(case / "geometry/originals.geojson")
            hulls = load_geometries(case / "geometry/hulls_before.geojson")
            summary = json.loads((case / "metrics/summary.json").read_text())
            for policy, measured in summary["policies"].items():
                outputs = load_geometries(case / f"geometry/{policy}.geojson")
                assert outputs.keys() == originals.keys() == hulls.keys()
                family = family_report(outputs)
                assert family["overlapping_pairs"] == 0
                assert family["valid_regions"] == len(originals)
                lost = sum(g.difference(outputs[k]).area for k,g in originals.items())
                unauthorized = sum(g.difference(hulls[k]).area for k,g in outputs.items())
                tolerance = area_tolerance(shapely.union_all(list(hulls.values())).area)
                assert lost <= tolerance and unauthorized <= tolerance
                with np.load(case / f"geometry/{policy}_raster.npz") as raster:
                    labels, original = raster["labels"], raster["original_labels"]
                    assert labels.shape == tuple(manifest["grid_shape"])
                    assert np.array_equal(labels[original > 0], original[original > 0])
                    if policy == "full_assignment":
                        assert np.all(labels[raster["coverage"] > 0] > 0)
                assert measured["passed"]
                checked.append(dict(algorithm=algorithm, case=case.name, policy=policy,
                                    original_loss_m2=lost, unauthorized_area_m2=unauthorized))
    report = dict(passed=True, checked_policies=len(checked), checked=checked,
                  method="independent reread of GeoJSON/NPZ/timings and original input hashes")
    write_json(comparison / "artifact_verification.json", report)
    print(f"Verified {len(checked)} saved policy outputs and source hashes")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comparison", type=Path)
    verify(parser.parse_args().comparison)


if __name__ == "__main__":
    main()
