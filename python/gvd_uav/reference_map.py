"""Two-layer reference map and the localization prototype.

    Input : reference map (an orthophoto of the area) + one aerial (drone) image
    Output: position of the aerial image on the reference map (+ heading, scale)

Reference map layers (built once, saved, reloaded):
    * CANOPY layer : closed canopy regions C_k (STEP 1), the generalized Voronoi
      diagram Vor{C_k} computed with CGAL (STEP 2), and its stable order-3
      vertices x* with their SABD vectors (STEP 3, Def. 9.1).
    * RIVER layer  : the connected river / water region R and the canopy-river
      interface points (Def. 9.2) with their SABD vectors.

Localization of an aerial image: the same three steps on the image, SABD with a
rotated partition (heading search, Sec. 12), nearest map descriptor, pose.
The image scale comes from the drone parameters (GSD from altitude, focal
length and sensor width) or, if they are missing, from a scale search.

Conventions: map frame in metres, x to the right, y up, origin at the lower-left
corner of the map image; map pixel (row, col) of a point (x, y) is
(H - y/gsd - 0.5, x/gsd - 0.5).  heading alpha = rotation (counter-clockwise)
of the aerial image with respect to the map.  For a north-up map and a nadir
camera whose image top points to the drone's nose, alpha equals the drone yaw
measured clockwise from north [ASSUMPTION to be checked on the first flight].
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np
from shapely.geometry import mapping, shape

from .canopy_regions import find_canopy_regions
from .data_types import FilterConfig, ReferenceEntry, SABDConfig
from .image_io import SegmentationParams, load_rgb, segment_rgb
from .pose import (CandidatePoint, ReferenceCandidateMatch, PoseResult,
                   localize_pose, localize_unknown_scale)
from .region_voronoi import generalized_voronoi_of_regions
from .uav_localization import extract_candidates

FORMAT_VERSION = 1


# ------------------------------------------------------------------ defaults
def default_segmentation() -> SegmentationParams:
    # team decision (chat 29/09/2026): HSV for vegetation, connected components for C_k
    return SegmentationParams(veg_feature="hsv", region_mode="components")


def default_sabd() -> SABDConfig:
    return SABDConfig(R=6.0, n_r=4, n_theta=16)


def default_map_filter() -> FilterConfig:
    return FilterConfig(use_interface=True, min_descriptor_entropy=0.3, top_L=10 ** 9)


def default_query_filter() -> FilterConfig:
    # + window lemma: keep query vertices whose empty disk (+1 m) lies in the image
    return FilterConfig(use_interface=True, min_descriptor_entropy=0.3, core_disk_margin_m=1.0)


# ------------------------------------------------------------------ drone parameters
@dataclass
class DroneParams:
    """Operating parameters of the drone for one image (all optional).

    GSD (m/px) is taken from ``gsd_m`` if given, else computed as
    altitude * sensor_width / (focal_length * image_width); if neither is
    available the scale is searched (slower, less accurate)."""

    gsd_m: Optional[float] = None
    altitude_m: Optional[float] = None        # above the canopy/ground imaged
    focal_mm: Optional[float] = None
    sensor_width_mm: Optional[float] = None
    heading_deg: Optional[float] = None       # prior on alpha (e.g. yaw), degrees
    heading_tol_deg: float = 180.0            # +- search window around the prior
    fixed_heading_zero: bool = False          # bypass coarse search and refinement

    def gsd(self, image_width_px: int) -> Optional[float]:
        if self.gsd_m:
            return float(self.gsd_m)
        if self.altitude_m and self.focal_mm and self.sensor_width_mm:
            return float(self.altitude_m * self.sensor_width_mm / (self.focal_mm * image_width_px))
        return None


@dataclass
class LocalizationResult:
    success: bool
    position_m: Optional[List[float]]         # image centre on the map, metres
    position_px: Optional[List[float]]        # same, map pixel (col, row)
    heading_deg: Optional[float]
    gsd_used_m: Optional[float]
    scale_searched: bool
    descriptor_distance: Optional[float]
    ratio_to_second: Optional[float]          # < ~0.5: distinctive match
    matched_layer: Optional[str]              # "canopy" (Voronoi vertex) or "river" (interface)
    matched_map_point_m: Optional[List[float]]
    n_query_candidates: int
    message: str = ""
    selected_query_candidate: Optional[CandidatePoint] = None
    top_reference_matches: List[ReferenceCandidateMatch] = field(default_factory=list)


# ------------------------------------------------------------------ the map
@dataclass
class ReferenceMap:
    gsd: float
    shape: tuple                               # (H, W) of the map image
    entries: List[ReferenceEntry]
    canopy_geojson: dict
    voronoi_edges_geojson: dict
    river_geojson: Optional[dict]
    seg: SegmentationParams = field(default_factory=default_segmentation)
    sabd: SABDConfig = field(default_factory=default_sabd)
    report: Dict[str, object] = field(default_factory=dict)
    image_path: Optional[str] = None

    # ---------------------------------------------------------- build
    @classmethod
    def build(cls, image, gsd: float, seg: Optional[SegmentationParams] = None,
              sabd: Optional[SABDConfig] = None, fcfg: Optional[FilterConfig] = None
              ) -> "ReferenceMap":
        seg = seg or default_segmentation()
        sabd = sabd or default_sabd()
        fcfg = fcfg or default_map_filter()
        rgb = load_rgb(image) if isinstance(image, (str, Path)) else np.asarray(image, float)
        s = segment_rgb(rgb, gsd, seg)
        C = find_canopy_regions(s.raster)                            # STEP 1
        D = generalized_voronoi_of_regions(C, compute_cells=False)   # STEP 2 (CGAL)
        cands, st = extract_candidates(s.raster, sabd, fcfg, regions=C.regions)   # STEP 3
        entries = [ReferenceEntry(f"{'c' if c.kind == 'voronoi' else 'r'}{i:04d}", c.x.copy(),
                                  c.x.copy(), c.W_hat, c.kind) for i, c in enumerate(cands)]
        canopy = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"region_id": k, "area_m2": g.area},
             "geometry": mapping(g)} for k, g in C.geoms.items()]}
        edges = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"i": int(i), "j": int(j)},
             "geometry": {"type": "LineString", "coordinates": pl.tolist()}}
            for (i, j), pl in zip(D.gvd.edge_pairs, D.gvd.edge_polylines())]}
        river = None
        if s.water is not None:
            from .data_types import Region
            from .canopy_regions import region_geometry
            from .uav_localization import masks_to_regions
            wreg = masks_to_regions(s.raster, labels=s.water.astype(np.int32))
            if wreg:
                river = {"type": "FeatureCollection", "features": [
                    {"type": "Feature", "properties": {"layer": "river"},
                     "geometry": mapping(region_geometry(wreg[0]))}]}
        rep = {"step1": C.report, "step2": D.report,
               "n_canopy_points": sum(e.kind == "voronoi" for e in entries),
               "n_river_points": sum(e.kind == "interface" for e in entries)}
        return cls(gsd, tuple(s.raster.shape), entries, canopy, edges, river, seg, sabd, rep,
                   str(image) if isinstance(image, (str, Path)) else None)

    # ---------------------------------------------------------- save / load
    def save(self, folder) -> None:
        f = Path(folder)
        f.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(f / "entries.npz",
                            x=np.array([e.x_star for e in self.entries]).reshape(-1, 2),
                            W_hat=np.array([e.W_hat for e in self.entries]).reshape(len(self.entries), -1),
                            kind=np.array([e.kind for e in self.entries]),
                            ids=np.array([e.image_id for e in self.entries]))
        (f / "canopy_regions.geojson").write_text(json.dumps(self.canopy_geojson))
        (f / "canopy_voronoi_edges.geojson").write_text(json.dumps(self.voronoi_edges_geojson))
        if self.river_geojson:
            (f / "river.geojson").write_text(json.dumps(self.river_geojson))
        meta = {"format_version": FORMAT_VERSION, "gsd": self.gsd, "shape": list(self.shape),
                "segmentation": asdict(self.seg), "sabd": asdict(self.sabd),
                "report": self.report, "image_path": self.image_path}
        (f / "map.json").write_text(json.dumps(meta, indent=2, default=float))

    @classmethod
    def load(cls, folder) -> "ReferenceMap":
        f = Path(folder)
        meta = json.loads((f / "map.json").read_text())
        z = np.load(f / "entries.npz", allow_pickle=False)
        entries = [ReferenceEntry(str(i), x.copy(), x.copy(), w, str(k))
                   for i, x, w, k in zip(z["ids"], z["x"], z["W_hat"], z["kind"])]
        seg = meta["segmentation"]
        seg["hsv_hue_deg"] = tuple(seg["hsv_hue_deg"])
        rv = f / "river.geojson"
        return cls(meta["gsd"], tuple(meta["shape"]), entries,
                   json.loads((f / "canopy_regions.geojson").read_text()),
                   json.loads((f / "canopy_voronoi_edges.geojson").read_text()),
                   json.loads(rv.read_text()) if rv.exists() else None,
                   SegmentationParams(**seg), SABDConfig(**meta["sabd"]), meta["report"],
                   meta.get("image_path"))

    # ---------------------------------------------------------- localize
    def localize(self, image, drone: DroneParams = DroneParams(),
                 fcfg: Optional[FilterConfig] = None,
                 scale_hypotheses: Sequence[float] = tuple(np.geomspace(0.5, 2.0, 13)),
                 min_ratio_ok: float = 0.6) -> LocalizationResult:
        fcfg = fcfg or default_query_filter()
        rgb = load_rgb(image) if isinstance(image, (str, Path)) else np.asarray(image, float)
        h, w = rgb.shape[:2]
        gsd = drone.gsd(w)
        kw = dict(heading_prior_deg=drone.heading_deg, heading_tol_deg=drone.heading_tol_deg,
                  fixed_heading_zero=drone.fixed_heading_zero)
        seg_fn = lambda im, g: segment_rgb(im, g, self.seg)
        searched = gsd is None
        if searched:
            res: Optional[PoseResult] = localize_unknown_scale(
                rgb, [self.gsd / s for s in scale_hypotheses], seg_fn, self.entries, self.sabd,
                fcfg, **kw)
        else:
            res = localize_pose(seg_fn(rgb, gsd).raster, self.entries, self.sabd, fcfg, **kw)
        if res is None:
            return LocalizationResult(False, None, None, None, gsd, searched, None, None, None, None,
                                      0, "empty reference database" if not self.entries else
                                      "no reference-point candidate in the query image")
        H = self.shape[0]
        px = [float(res.position[0] / self.gsd - 0.5), float(H - res.position[1] / self.gsd - 0.5)]
        inside = 0 <= px[0] < self.shape[1] and 0 <= px[1] < H
        ok = bool(inside and res.ratio <= min_ratio_ok)
        msg = "" if ok else ("estimated position outside the map" if not inside
                             else f"ambiguous match (ratio {res.ratio:.2f} > {min_ratio_ok})")
        return LocalizationResult(ok, [float(v) for v in res.position], px, float(res.heading_deg),
                                  float(res.gsd), searched, float(res.distance), float(res.ratio),
                                  "canopy" if res.ref_kind == "voronoi" else "river",
                                  [float(v) for v in res.ref_x], int(res.n_query_candidates), msg,
                                  res.selected_query_candidate, res.top_reference_matches)

    # ---------------------------------------------------------- overlay
    def overlay(self, result: LocalizationResult, query_shape_px, path, map_rgb=None) -> None:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        H, W = self.shape
        ext = (0, W * self.gsd, 0, H * self.gsd)
        fig, ax = plt.subplots(figsize=(8, 8 * H / W))
        if map_rgb is None and self.image_path and Path(self.image_path).exists():
            map_rgb = load_rgb(self.image_path)
        if map_rgb is not None:
            ax.imshow(map_rgb, extent=ext)
        for feat in self.voronoi_edges_geojson["features"]:
            c = np.asarray(feat["geometry"]["coordinates"])
            ax.plot(c[:, 0], c[:, 1], c="w", lw=0.4, alpha=0.7)
        if self.river_geojson:
            g = shape(self.river_geojson["features"][0]["geometry"])
            for poly in getattr(g, "geoms", [g]):
                xs, ys = poly.exterior.xy
                ax.fill(xs, ys, color=(0.1, 0.5, 1.0), alpha=0.25)
        xs = np.array([e.x_star for e in self.entries])
        kinds = np.array([e.kind for e in self.entries])
        if len(xs):
            ax.plot(*xs[kinds == "voronoi"].T, "o", ms=3, c="red", label="canopy layer x*")
            ax.plot(*xs[kinds == "interface"].T, "o", ms=3, c="cyan", label="river layer x*")
        if result.position_m is not None and result.gsd_used_m:
            hq, wq = query_shape_px
            a = np.deg2rad(result.heading_deg)
            corners = np.array([[-wq, -hq], [wq, -hq], [wq, hq], [-wq, hq], [-wq, -hq]]) * \
                result.gsd_used_m / 2
            ca, sa = np.cos(-a), np.sin(-a)
            wc = np.c_[ca * corners[:, 0] - sa * corners[:, 1], sa * corners[:, 0] + ca * corners[:, 1]]
            wc += np.asarray(result.position_m)
            col = "lime" if result.success else "orange"
            ax.plot(wc[:, 0], wc[:, 1], c=col, lw=2, label="estimated footprint")
            ax.plot(*result.position_m, "*", ms=14, c=col)
            top = (wc[2] + wc[3]) / 2
            ax.annotate("", xy=top, xytext=result.position_m,
                        arrowprops=dict(arrowstyle="->", color=col, lw=1.5))
        ax.set_xlim(ext[:2]); ax.set_ylim(ext[2:]); ax.legend(loc="lower left", fontsize=7)
        ax.set_title(f"position {np.round(result.position_m, 2) if result.position_m else '-'} m, "
                     f"heading {result.heading_deg:.1f} deg" if result.position_m else "not localized")
        fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)
