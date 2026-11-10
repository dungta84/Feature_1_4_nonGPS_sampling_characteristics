"""One photo-backed figure: original segmentation -> overlapping hulls -> EDT.

Run from the project root with:
  .venv312/Scripts/python.exe -B -m experiments.trials.overlap_resolution.photo_pipeline
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
import shapely
from shapely.geometry.polygon import orient

from .common import HERE, PROJECT, safe_output, load_geometries
from .metrics import family_report
from .visualization import plt
from matplotlib.collections import LineCollection
from matplotlib.path import Path as PlotPath
from matplotlib.patches import PathPatch, Patch
import matplotlib.patheffects as effects

DEFAULT_CASE = HERE / "exact_edt/runs/run_2026_10_10_111418_750935/real_106"
DEFAULT_IMAGE = PROJECT / "examples/rung-ngap-man-can-gio-viviu-14.jpg"


def polygons(geom):
    if geom.geom_type == "Polygon":
        yield geom
    elif geom.geom_type in {"MultiPolygon", "GeometryCollection"}:
        for part in geom.geoms:
            yield from polygons(part)


def photo_coordinates(xy, height, gsd, origin):
    xy = np.asarray(xy)
    return np.column_stack(((xy[:, 0] - origin[0]) / gsd,
                           height - (xy[:, 1] - origin[1]) / gsd))


def outline(ax, geometries, height, gsd, origin):
    rings = [photo_coordinates(ring.coords, height, gsd, origin)
             for geom in geometries.values() for polygon in polygons(geom)
             for ring in (polygon.exterior, *polygon.interiors)]
    collection = LineCollection(rings, colors="#ffff00", linewidths=.65, zorder=4)
    collection.set_path_effects([effects.Stroke(linewidth=1.5, foreground="black"), effects.Normal()])
    ax.add_collection(collection)


def overlap_patch(ax, geometry, height, gsd, origin):
    for polygon in polygons(geometry):
        vertices, codes = [], []
        # Opposite winding preserves holes, including after y-axis conversion.
        polygon = orient(polygon, sign=1.)
        for ring in (polygon.exterior, *polygon.interiors):
            points = photo_coordinates(ring.coords, height, gsd, origin)
            vertices.extend(points)
            codes.extend([PlotPath.MOVETO, *([PlotPath.LINETO] * (len(points)-2)), PlotPath.CLOSEPOLY])
        ax.add_patch(PathPatch(PlotPath(vertices, codes), facecolor="#ff2424", edgecolor="#ff2424",
                               linewidth=.65, alpha=.65, zorder=5))


def create_figure(case=DEFAULT_CASE, image=DEFAULT_IMAGE, *, policy="ambiguity_2px", output=None):
    case, image = Path(case), Path(image)
    manifest = json.loads((case / "metrics/manifest.json").read_text(encoding="utf-8"))
    files = {"segmentation":case / "geometry/originals.geojson",
             "convex_hull":case / "geometry/hulls_before.geojson",
             "edt":case / f"geometry/{policy}.geojson"}
    if manifest["algorithm"] != "exact_edt":
        raise ValueError("the selected case must be an exact_edt run")
    inputs = {str(path.resolve()):path.read_bytes() for path in [image, *files.values()]}
    original, hulls, resolved = [load_geometries(files[k]) for k in ("segmentation", "convex_hull", "edt")]
    if original.keys() != hulls.keys() or original.keys() != resolved.keys():
        raise ValueError("the three stages must contain the same original region IDs")
    with Image.open(image) as source:
        photo = np.asarray(source.convert("RGB"))
    height, width = photo.shape[:2]
    gsd, origin = manifest["gsd_m"], manifest["grid_origin_m"]
    if [height, width] != manifest["grid_shape"] or origin != [0., 0.]:
        raise ValueError("photo must match the complete case grid and origin (0,0)")
    before, after = family_report(hulls), family_report(resolved)
    overlaps = shapely.union_all([hulls[p["region_a"]].intersection(hulls[p["region_b"]])
                                 for p in before["overlaps"]])
    destination = safe_output(output or case / "figures/photo_pipeline", create=True)
    fig, axes = plt.subplots(1, 3, figsize=(18, 8), constrained_layout=True)
    for ax, geoms in zip(axes, (original, hulls, resolved)):
        ax.imshow(photo, origin="upper", extent=(0,width,height,0), interpolation="nearest")
        outline(ax, geoms, height, gsd, origin)
        ax.set(xlim=(0,width), ylim=(height,0), aspect="equal")
        ax.axis("off")
    overlap_patch(axes[1], overlaps, height, gsd, origin)
    axes[0].set_title("1. Segmentation ban đầu\n106 vùng tán cây gốc", fontsize=13)
    axes[1].set_title(f"2. Sau ConvexHull\n{before['overlapping_pairs']} cặp chồng lấn (màu đỏ)", fontsize=13)
    axes[2].set_title(f"3. Sau EDT xử lý overlap\n{after['overlapping_pairs']} cặp chồng lấn diện tích", fontsize=13)
    fig.suptitle("Segmentation → ConvexHull → EDT trên cùng ảnh UAV", fontsize=16)
    fig.legend(handles=[Patch(facecolor="none", edgecolor="#b5a000", label="Biên vùng tại từng bước"),
                        Patch(facecolor="#ff2424", alpha=.65, label="Phần giao của các ConvexHull")],
               loc="outside lower center", ncol=2, fontsize=11)
    picture = destination / "seg_hull_edt.png"
    fig.savefig(picture, dpi=180)
    plt.close(fig)
    if any(Path(path).read_bytes() != contents for path, contents in inputs.items()):
        raise AssertionError("an input changed during plotting")
    details = dict(policy=policy, regions=len(original), overlap_pairs_before=before["overlapping_pairs"],
                   overlap_pairs_after=after["overlapping_pairs"], photo_shape=[height,width],
                   columns=["original segmentation", "raw convex hulls with red intersections", "saved EDT resolution"],
                   input_sha256={path:hashlib.sha256(contents).hexdigest() for path,contents in inputs.items()},
                   input_files_unchanged=True, output=picture.name)
    (destination / "manifest.json").write_text(json.dumps(details, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    print(picture)
    return picture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, default=DEFAULT_CASE)
    parser.add_argument("--image", type=Path, default=DEFAULT_IMAGE)
    parser.add_argument("--policy", choices=["ambiguity_2px", "ambiguity_1px", "exact_ties", "full_assignment"], default="ambiguity_2px")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    create_figure(args.case, args.image, policy=args.policy, output=args.output)


if __name__ == "__main__":
    main()
