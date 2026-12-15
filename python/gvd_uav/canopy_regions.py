"""STEP 1 of the pipeline: determine the closed canopy regions C_1, ..., C_K.

The generalized Voronoi diagram of Section 5.4 / Definition 9.1 is a diagram
of SETS: V_k = {x : d_k(x) <= d_l(x) for all l}, d_k(x) = dist(x, C_k).
It is only defined once the family {C_k} is fixed, so the regions are built,
checked and stored here, before any Voronoi computation (canopy -> C_k ->
Vor{C_k}).

A region C_k is a closed polygonal set (possibly with holes and several
components) in world coordinates (metres).  It is obtained from an instance
label map (segmentation stage), and the family is validated:
    * every C_k is a valid, non-empty closed polygonal set;
    * the C_k are pairwise disjoint (touching crowns are separated by one
      pixel, symmetrically, so that d_i and d_j do not vanish together);
    * K >= 3 (Definition 9.1 needs three distinct regions).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import shapely
from shapely.geometry import Polygon, mapping

from .data_types import GeoRaster, Region
from .uav_localization import masks_to_regions, separate_touching


def region_geometry(reg: Region):
    """Shapely geometry of C_k: even-odd combination of all its rings."""
    geom = None
    for ring in reg.rings:
        p = Polygon(ring)
        if not p.is_valid:
            p = shapely.make_valid(p)
        geom = p if geom is None else geom.symmetric_difference(p)
    return geom


@dataclass
class CanopyRegions:
    """The family {C_k} and its validation report."""

    regions: List[Region]
    geoms: Dict[int, object]            # k -> shapely (Multi)Polygon of C_k
    labels: np.ndarray                  # label map actually used (after separation)
    domain: tuple                       # Omega = (xmin, xmax, ymin, ymax)
    report: Dict[str, object] = field(default_factory=dict)

    @property
    def K(self) -> int:
        return len(self.regions)

    def ids(self) -> List[int]:
        return [r.region_id for r in self.regions]

    def to_geojson(self, path: str) -> None:
        feats = [{"type": "Feature", "properties": {"region_id": k, "area_m2": g.area},
                  "geometry": mapping(g)} for k, g in self.geoms.items()]
        with open(path, "w") as f:
            json.dump({"type": "FeatureCollection", "features": feats}, f)


def find_canopy_regions(raster: GeoRaster, labels: Optional[np.ndarray] = None,
                        min_pixels: int = 4, check_pairs: bool = True) -> CanopyRegions:
    """STEP 1: instance label map -> validated family of closed regions {C_k}."""
    labels = raster.labels if labels is None else labels
    if labels is None:
        raise ValueError("an instance label map is required to define C_k")
    used = separate_touching(np.asarray(labels))
    n_touch_px = int(((np.asarray(labels) > 0) & (used == 0)).sum())
    regions = masks_to_regions(raster, labels=labels, min_pixels=min_pixels)
    geoms = {r.region_id: region_geometry(r) for r in regions}
    areas = np.array([g.area for g in geoms.values()]) if geoms else np.zeros(0)
    rep: Dict[str, object] = {
        "K": len(regions),
        "enough_regions_(K>=3)": len(regions) >= 3,
        "all_valid": all(g.is_valid and not g.is_empty for g in geoms.values()),
        "area_min_m2": float(areas.min()) if len(areas) else 0.0,
        "area_median_m2": float(np.median(areas)) if len(areas) else 0.0,
        "area_max_m2": float(areas.max()) if len(areas) else 0.0,
        "canopy_fraction": float(areas.sum() / ((raster.extent()[1] - raster.extent()[0]) *
                                                (raster.extent()[3] - raster.extent()[2]))),
        "n_multi_component": int(sum(g.geom_type == "MultiPolygon" for g in geoms.values())),
        "n_with_holes": int(sum(len(getattr(g, "interiors", [])) > 0 if g.geom_type == "Polygon"
                                else any(len(q.interiors) > 0 for q in g.geoms)
                                for g in geoms.values())),
        "separation_pixels_removed": n_touch_px,
    }
    if check_pairs and len(geoms) > 1:
        tree = shapely.STRtree(list(geoms.values()))
        keys = list(geoms)
        gl = list(geoms.values())
        overlaps, min_gap = 0, np.inf
        for a in range(len(gl)):
            for b in tree.query(gl[a].buffer(1e-9)):
                if b <= a:
                    continue
                if gl[a].intersection(gl[b]).area > 1e-9:
                    overlaps += 1
                min_gap = min(min_gap, gl[a].distance(gl[b]))
        rep["pairwise_overlaps"] = overlaps
        rep["pairwise_disjoint"] = overlaps == 0 and (min_gap > 0 if np.isfinite(min_gap) else True)
        rep["min_gap_between_neighbouring_regions_m"] = float(min_gap) if np.isfinite(min_gap) else None
    return CanopyRegions(regions, geoms, used, raster.extent(), rep)
