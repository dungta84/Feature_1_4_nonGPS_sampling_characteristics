"""Construct and independently certify synthetic convex detection fixtures.

Run with --check to verify the checked-in artifacts without overwriting them.
No classifier, CGAL, Shapely, random generator or external image is used here.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import struct
import zlib


HERE = Path(__file__).resolve().parent
DATASET = HERE / "synthetic_convex_polygons.geojson"
CANVAS = HERE / "coordinate_canvas.png"
DOMAIN = (0.0, 87.6, 0.0, 109.5)


def _cross(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a, b, p):
    return (_cross(a, b, p) == 0
            and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
            and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))


def _segments_intersect(a, b, c, d):
    abc, abd = _cross(a, b, c), _cross(a, b, d)
    cda, cdb = _cross(c, d, a), _cross(c, d, b)
    if ((abc > 0 > abd or abd > 0 > abc)
            and (cda > 0 > cdb or cdb > 0 > cda)):
        return True
    return ((abc == 0 and _on_segment(a, b, c))
            or (abd == 0 and _on_segment(a, b, d))
            or (cda == 0 and _on_segment(c, d, a))
            or (cdb == 0 and _on_segment(c, d, b)))


def certify_convex_ring(ring):
    """Prove simplicity and convexity using exact supporting half-planes.

    Fraction(float) describes the exact binary64 coordinates read from JSON,
    rather than a decimal approximation or a tolerance-based orientation scan.
    All nonadjacent edge pairs are checked for intersection independently.
    Every directed edge must support the complete set of vertices on its
    interior side; collinear boundary vertices are allowed. This O(n^2)
    fixture certificate is deliberately independent of CGAL's classifier.
    """
    if not isinstance(ring, list) or len(ring) < 4 or ring[0] != ring[-1]:
        raise ValueError("fixture ring must be closed with at least three vertices")
    points = []
    for point in ring[:-1]:
        if (not isinstance(point, list) or len(point) != 2
                or any(type(value) not in (int, float) or not math.isfinite(value)
                       for value in point)):
            raise ValueError("fixture coordinates must be finite numeric pairs")
        points.append(tuple(Fraction(value) for value in point))
    n = len(points)
    if len(set(points)) != n:
        raise ValueError("fixture has duplicate vertices")
    twice_area = sum(points[i][0] * points[(i + 1) % n][1]
                     - points[(i + 1) % n][0] * points[i][1] for i in range(n))
    if twice_area == 0:
        raise ValueError("fixture has zero area")
    sign = 1 if twice_area > 0 else -1
    for i in range(n):
        a, b = points[i], points[(i + 1) % n]
        if any(sign * _cross(a, b, point) < 0 for point in points):
            raise ValueError("fixture violates a supporting half-plane")
    nonadjacent_pairs = 0
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            nonadjacent_pairs += 1
            if _segments_intersect(points[i], points[(i + 1) % n],
                                   points[j], points[(j + 1) % n]):
                raise ValueError("fixture has intersecting nonadjacent edges")
    collinear = sum(_cross(points[i - 1], points[i], points[(i + 1) % n]) == 0
                    for i in range(n))
    return dict(is_convex=True, is_simple=True, n_vertices=n,
                orientation="CCW" if sign > 0 else "CW",
                area=float(abs(twice_area) / 2),
                twice_signed_area_exact=str(twice_area),
                collinear_boundary_vertices=collinear,
                supporting_half_plane_checks=n * n,
                nonadjacent_edge_pairs_checked=nonadjacent_pairs)


def _sample_circle(n, radius=7.0, x_scale=1.0, y_scale=1.0, offset=0.0):
    # Rounded analytic samples are a construction choice for synthetic data,
    # not a repair/snap of any existing dataset. Certify the stored coordinates.
    return [[round(radius * x_scale * math.cos(offset + 2 * math.pi * k / n), 6),
             round(radius * y_scale * math.sin(offset + 2 * math.pi * k / n), 6)]
            for k in range(n)]


def build_dataset():
    """Return 20 certified, closed, disjoint polygons on a 4-by-5 grid."""
    triangle = [[-6, -4], [6, -4], [-6, 5]]
    rectangle = [[-7, -4], [7, -4], [7, 4], [-7, 4]]
    shapes = [
        ("right_triangle", triangle, "integer right triangle"),
        ("scalene_triangle", [[-6, -4], [6, -3], [-1, 6]], "integer scalene triangle"),
        ("rectangle", rectangle, "axis-aligned integer rectangle"),
        ("slender_rectangle", [[-7, -2], [7, -2], [7, 2], [-7, 2]], "axis-aligned slender integer rectangle"),
        ("regular_pentagon", _sample_circle(5), "equal-angle circle samples rounded to 6 decimal places"),
        ("regular_pentagon", _sample_circle(5, offset=math.pi / 10), "rotated equal-angle circle samples rounded to 6 decimal places"),
        ("regular_hexagon", _sample_circle(6), "equal-angle circle samples rounded to 6 decimal places"),
        ("regular_hexagon", _sample_circle(6, offset=math.pi / 6), "rotated equal-angle circle samples rounded to 6 decimal places"),
        ("irregular_pentagon", [[-6, -4], [4, -5], [7, 1], [2, 6], [-5, 4]], "explicit integer convex pentagon"),
        ("irregular_heptagon", [[-7, -2], [-4, -5], [2, -6], [6, -2], [5, 4], [0, 6], [-6, 4]], "explicit integer convex heptagon"),
        ("rectangle_collinear", [[-7, -4], [0, -4], [7, -4], [7, 4], [0, 4], [-7, 4]], "integer rectangle with two edge midpoints retained"),
        ("triangle_collinear", [[-6, -4], [0, -4], [6, -4], [0, 2], [-6, 8], [-6, 2]], "integer right triangle with three edge midpoints retained"),
        ("regular_10_gon", _sample_circle(10), "equal-angle circle samples rounded to 6 decimal places"),
        ("regular_10_gon", _sample_circle(10, offset=math.pi / 20), "rotated equal-angle circle samples rounded to 6 decimal places"),
        ("regular_20_gon", _sample_circle(20), "equal-angle circle samples rounded to 6 decimal places"),
        ("irregular_20_gon", _sample_circle(20, x_scale=1.1, y_scale=0.7), "affine ellipse samples rounded to 6 decimal places"),
        ("regular_50_gon", _sample_circle(50), "equal-angle circle samples rounded to 6 decimal places"),
        ("irregular_50_gon", _sample_circle(50, x_scale=1.1, y_scale=0.7), "affine ellipse samples rounded to 6 decimal places"),
        ("regular_100_gon", _sample_circle(100), "equal-angle circle samples rounded to 6 decimal places"),
        ("irregular_100_gon", _sample_circle(100, x_scale=1.1, y_scale=0.7), "affine ellipse samples rounded to 6 decimal places"),
    ]
    features = []
    for index, (shape_type, local, construction) in enumerate(shapes):
        row, column = divmod(index, 4)
        centre = [11 + 22 * column, 11 + 22 * row]
        vertices = [[round(x + centre[0], 6), round(y + centre[1], 6)] for x, y in local]
        orientation = "CCW" if index % 2 == 0 else "CW"
        if orientation == "CW":
            vertices.reverse()
        ring = vertices + [vertices[0].copy()]
        certificate = certify_convex_ring(ring)
        if certificate["orientation"] != orientation:
            raise ValueError("construction winding disagrees with exact certificate")
        features.append(dict(
            type="Feature",
            properties=dict(region_id=index + 1, shape_type=shape_type,
                            expected_is_convex=True, expected_n_vertices=len(vertices),
                            expected_orientation=orientation,
                            expected_n_collinear_vertices=certificate["collinear_boundary_vertices"],
                            construction=construction, centre=centre,
                            expected_label_source="construction and independent exact-rational supporting-half-plane certificate"),
            geometry=dict(type="Polygon", coordinates=[ring])))
    return dict(
        type="FeatureCollection", name="synthetic convex positive controls",
        metadata=dict(synthetic=True, units="m", origin="lower-left", x_axis="right", y_axis="up",
                      domain=list(DOMAIN), grid=dict(columns=4, rows=5, spacing=22),
                      provenance="deterministic construction; no original canopy geometry or aerial imagery used",
                      coordinate_precision="six decimal places for analytic circle/ellipse constructions",
                      expected_label_method="exact rational support half-planes plus nonadjacent edge intersection checks; no CGAL classifier",
                      generator="tests/fixtures/convexity/generate_convex_fixtures.py"),
        features=features)


def dataset_bytes():
    return (json.dumps(build_dataset(), indent=2, allow_nan=False) + "\n").encode("utf-8")


def canvas_bytes():
    """A reproducible metadata-free, white RGB 876x1095 PNG (synthetic only)."""
    width, height = 876, 1095

    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", zlib.crc32(kind + payload) & 0xffffffff))

    scanline = b"\x00" + b"\xff\xff\xff" * width
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(scanline * height, level=9))
            + chunk(b"IEND", b""))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATASET)
    parser.add_argument("--canvas", type=Path, default=CANVAS)
    parser.add_argument("--check", action="store_true", help="verify exact artifact bytes; do not write")
    args = parser.parse_args(argv)
    artifacts = [(args.output, dataset_bytes()), (args.canvas, canvas_bytes())]
    try:
        if args.check:
            for path, expected in artifacts:
                if path.read_bytes() != expected:
                    raise ValueError(f"artifact differs from deterministic generation: {path}")
        else:
            for path, _ in artifacts:
                if path.exists():
                    raise FileExistsError(f"refusing to overwrite {path}; use --check or a fresh path")
            for path, content in artifacts:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(content)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"fixture generation failed: {exc}\n")
    print("Verified" if args.check else "Generated", "20 independently certified convex polygons and synthetic coordinate canvas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
