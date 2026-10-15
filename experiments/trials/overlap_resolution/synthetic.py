"""Deterministic disjoint canopy cores with controllable overlapping hulls."""
import math

import numpy as np
from shapely.geometry import MultiPolygon, box

from .common import prepare


def scene(*, size=96, regions=4, overlap="moderate", gsd=.1):
    if regions < 1 or size < 16 or overlap not in {"none", "moderate", "dense"}:
        raise ValueError("invalid synthetic scene parameters")
    # Three disconnected canopy patches per ID. Every provided hull is the
    # actual convex hull of its original; large triangles can share their center.
    originals = {}
    if overlap == "none":
        side = math.ceil(math.sqrt(regions))
        step = size / side
        for i in range(regions):
            row, col = divmod(i, side)
            cx, cy = (col + .5) * step, (row + .5) * step
            radius = min(1.25, step / 5)
            originals[10 + i * 7] = box((cx-radius)*gsd, (cy-radius)*gsd,
                                        (cx+radius)*gsd, (cy+radius)*gsd)
    else:
        # Distinct angular slots give nonoverlapping core patches around a circle.
        # Moderate triangles cover an arc <180 degrees; dense triangles surround center.
        radius = size * .40
        spacing_angle = np.pi / (3 * regions) if overlap == "moderate" else 2*np.pi / (3 * regions)
        patch = min(1.25, radius * np.sin(spacing_angle / 2) * .3)
        if patch <= .5:
            raise ValueError("increase size to provide at least one seed per angular patch")
        for i in range(regions):
            angle = (i + .17) * 2 * np.pi / (3 * regions)
            offsets = (0, 2*np.pi/3, 4*np.pi/3) if overlap == "dense" else (0, np.pi/3, 2*np.pi/3)
            # Moderate mode places all 3K distinct slots in a semicircle, so
            # triangles overlap without enclosing the common scene center.
            if overlap == "moderate":
                angle = (i + .17) * np.pi / (3*regions)
                offsets = (0, np.pi/3, 2*np.pi/3)
            pieces = []
            for offset in offsets:
                cx = size*.5 + radius*np.cos(angle+offset)
                cy = size*.5 + radius*np.sin(angle+offset)
                pieces.append(box((cx-patch)*gsd, (cy-patch)*gsd,
                                  (cx+patch)*gsd, (cy+patch)*gsd))
            originals[10 + i * 7] = MultiPolygon(pieces)
    return prepare(originals, {k:g.convex_hull for k,g in originals.items()},
                   gsd=gsd, origin=(0., 0.), shape=(size, size))


def benchmark_cases():
    return [(f"size_{n}_k4_dense", dict(size=n, regions=4, overlap="dense")) for n in (64, 128, 256)] + [
        (f"size_192_k{k}_dense", dict(size=192, regions=k, overlap="dense")) for k in (3, 8, 16)] + [
        (f"size_128_k4_{density}", dict(size=128, regions=4, overlap=density)) for density in ("none", "moderate")]
