"""Plot the synthetic fixture and its existing CGAL classification CSV.

This demonstration utility does not classify, repair, or partition geometry.
Expected labels belong to the construction-certified fixture, not this plot.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def plot_fixture(geojson_path: Path, csv_path: Path, destination: Path) -> None:
    if destination.exists():
        raise FileExistsError(f"refusing to overwrite existing result: {destination}")
    document = json.loads(geojson_path.read_text(encoding="utf-8"))
    if document.get("type") != "FeatureCollection":
        raise ValueError("fixture must be a GeoJSON FeatureCollection")
    features = document["features"]
    with csv_path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    records = {int(row["region_id"]): row for row in rows}
    ids = [feature["properties"]["region_id"] for feature in features]
    if len(records) != len(rows) or len(set(ids)) != len(ids) or set(records) != set(ids):
        raise ValueError("fixture and CSV must have exactly the same unique region IDs")
    if len(features) != 20:
        raise ValueError("this overview expects the 20-polygon synthetic fixture")
    for feature in features:
        props, geometry = feature["properties"], feature["geometry"]
        row = records[props["region_id"]]
        if props["expected_is_convex"] is not True:
            raise ValueError("synthetic fixture expected labels must be true")
        if geometry["type"] != "Polygon" or len(geometry["coordinates"]) != 1:
            raise ValueError("overview requires hole-free Polygon geometry")
        ring = geometry["coordinates"][0]
        if ring[0] != ring[-1] or int(row["n_vertices"]) != len(ring) - 1:
            raise ValueError("CSV vertex count does not match the closed source ring")
        if (row["is_valid"], row["is_convex"], row["validation_status"], row["n_reflex_vertices"]) != (
            "True", "True", "valid", "0"
        ):
            raise ValueError(f"CGAL result differs from expected convexity: region {props['region_id']}")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch, Polygon
    import numpy as np

    figure, axes = plt.subplots(5, 4, figsize=(16, 19), layout="constrained")
    for ax, feature in zip(axes.flat, features):
        props = feature["properties"]
        row = records[props["region_id"]]
        vertices = np.asarray(feature["geometry"]["coordinates"][0][:-1], dtype=float)
        ax.add_patch(Polygon(vertices, closed=True, facecolor="#d7eedf", edgecolor="#16883e", linewidth=1.5))
        ax.scatter(vertices[:, 0], vertices[:, 1], s=14 if len(vertices) < 30 else 5,
                   color="#16883e", zorder=3)
        ax.scatter(*vertices[0], s=45, color="#1767b3", zorder=4)
        ax.annotate("v0", vertices[0], xytext=(5, 5), textcoords="offset points", color="#1767b3", fontsize=9)
        lo, hi = vertices.min(axis=0), vertices.max(axis=0)
        span = max(float((hi - lo).max()), 1.0)
        center = (lo + hi) / 2
        ax.set(xlim=(center[0] - 0.65 * span, center[0] + 0.65 * span),
               ylim=(center[1] - 0.65 * span, center[1] + 0.65 * span), aspect="equal",
               xlabel="x (synthetic m)", ylabel="y (synthetic m)")
        shape = props["shape_type"].replace("_", " ")
        ax.set_title(f"R{props['region_id']}: {shape}\n"
                     f"{len(vertices)} vertices | {row['original_winding']} | CGAL: convex", fontsize=11)
        ax.grid(alpha=0.18)
        ax.tick_params(labelsize=8)
    figure.suptitle("Synthetic convexity demonstration: 20 valid / 20 convex / 0 nonconvex\n"
                   "Expected labels certified independently from construction; every result matches CGAL\n"
                   "Original boundary vertices retained, including collinear vertices; no aerial image or partitioning",
                   fontsize=16)
    figure.legend(handles=[Patch(facecolor="#d7eedf", edgecolor="#16883e", label="CGAL: convex"),
                           Line2D([], [], marker="o", linestyle="none", color="#16883e", label="Boundary vertices"),
                           Line2D([], [], marker="o", linestyle="none", color="#1767b3", label="First stored vertex v0")],
                  loc="outside lower center", ncols=3, fontsize=12)
    destination.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(destination, dpi=160)
    plt.close(figure)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geojson", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="fresh destination PNG path")
    args = parser.parse_args()
    try:
        plot_fixture(args.geojson, args.csv, args.out)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"synthetic fixture plot failed: {exc}\n")
    print(f"Saved synthetic overview: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
