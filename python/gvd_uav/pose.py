"""Position + heading (+ optional scale) estimation from SABD matches.

Sec. 12 of the SABD paper: "If a reference heading is available, angular
matching can be extended by rotating the partition theta_i -> theta_i + alpha."
Here alpha is unknown and is searched over a grid (coarse, then refined), so
arbitrary rotations -- not only the multiples of 2pi/N_theta of Prop. 9.5 --
are handled.  An unknown image scale (altitude / GSD) can be searched over a
set of GSD hypotheses (extension; the paper assumes a known GSD).

Pose model.  A query image rotated by alpha (counter-clockwise) w.r.t. the
map sees a world direction phi at angle phi + alpha; hence the query SABD
computed with the partition rotated by theta0 = alpha equals the reference
SABD.  With the matched pair (x*_q in the query frame, x*_ref in the map frame)
the query-image centre c_q is located at
        p_hat = x*_ref + Rot(-alpha_hat) (c_q - x*_q).
Only p_hat = position of the matched *reference point* is used; the paper's
tile-level rule p_hat = p_{j*} is the special case of a coarse database.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

import numpy as np

from .data_types import FilterConfig, GeoRaster, ReferenceEntry, SABDConfig
from .uav_localization import TWO_PI, extract_candidates, normalize


# --------------------------------------------------------------------------
def sabd_headings(raster: GeoRaster, x_star: Sequence[float], cfg: SABDConfig,
                  thetas: np.ndarray, eps: float = 1e-9) -> np.ndarray:
    """SABD vectors (T, N) at x* for partitions rotated by each theta0 in ``thetas``:
    cell (k, j) = {R_k-1 <= r < R_k, theta0 + j*dth <= theta < theta0 + (j+1)*dth}.
    thetas = [0] reproduces ``uav_localization.sabd`` exactly."""
    H, W = raster.shape
    gsd = raster.gsd
    xs, ys = float(x_star[0]), float(x_star[1])
    c0 = max(int(np.floor((xs - raster.origin[0] - cfg.R) / gsd - 0.5)) - 1, 0)
    c1 = min(int(np.ceil((xs - raster.origin[0] + cfg.R) / gsd - 0.5)) + 1, W - 1)
    r0 = max(int(np.floor(H - 0.5 - (ys - raster.origin[1] + cfg.R) / gsd)) - 1, 0)
    r1 = min(int(np.ceil(H - 0.5 - (ys - raster.origin[1] - cfg.R) / gsd)) + 1, H - 1)
    thetas = np.atleast_1d(np.asarray(thetas, float))
    T = len(thetas)
    if c1 < c0 or r1 < r0:
        return np.zeros((T, cfg.N))
    rows, cols = np.mgrid[r0:r1 + 1, c0:c1 + 1]
    xy = raster.pixel_to_world(rows, cols)
    dx, dy = (xy[..., 0] - xs).ravel(), (xy[..., 1] - ys).ravel()
    q = (raster.G[r0:r1 + 1, c0:c1 + 1] * raster.Phi[r0:r1 + 1, c0:c1 + 1]).ravel() * raster.pixel_area
    r = np.hypot(dx, dy)
    k = np.floor(r * (cfg.n_r / cfg.R) + eps).astype(np.int64)
    sel = k < cfg.n_r
    dx, dy, q, k = dx[sel], dy[sel], q[sel], k[sel]
    th = np.arctan2(dy, dx)
    rel = np.mod(th[None, :] - thetas[:, None], TWO_PI)                     # (T, P)
    j = np.mod(np.floor(rel * (cfg.n_theta / TWO_PI) + eps).astype(np.int64), cfg.n_theta)
    idx = np.arange(T)[:, None] * cfg.N + k[None, :] * cfg.n_theta + j
    out = np.bincount(idx.ravel(), weights=np.broadcast_to(q, idx.shape).ravel(),
                      minlength=T * cfg.N)
    return out.reshape(T, cfg.N)


def _normalize_rows(A: np.ndarray) -> np.ndarray:
    s = np.abs(A).sum(-1, keepdims=True)
    return np.divide(A, s, out=np.zeros_like(A), where=s > 0)


@dataclass
class CandidatePoint:
    """Candidate coordinates in metres (query-local or reference-map frame).

    Type is unknown only for direct coordinate-only ``match_pose`` calls;
    ``localize_pose`` fills it from the extracted query candidate.
    """
    candidate_id: str
    candidate_type: Optional[str]
    position_m: List[float]


@dataclass
class ReferenceCandidateMatch(CandidatePoint):
    """One reference entry and its L2 distance to the selected query descriptor."""
    distance: float


def candidate_type(kind: str) -> str:
    return "canopy_river" if kind == "interface" else kind


@dataclass
class PoseResult:
    position: np.ndarray            # estimated query-image centre (map frame, metres)
    heading_deg: float              # alpha_hat in [0, 360)
    distance: float                 # D = ||W_hat_q(alpha) - W_hat_ref||_2
    ratio: float                    # D_best / D_second (second = other map point > sep_m away)
    ref_x: np.ndarray
    query_x: np.ndarray
    ref_kind: str
    n_query_candidates: int
    gsd: float                      # GSD used for the query (known or estimated)
    query_index: int = 0
    selected_query_candidate: Optional[CandidatePoint] = None
    top_reference_matches: List[ReferenceCandidateMatch] = field(default_factory=list)


def match_pose(query: GeoRaster, query_x: np.ndarray, db: Sequence[ReferenceEntry],
               cfg: SABDConfig, n_coarse: int = 72, refine_step_deg: float = 0.5,
               sep_m: float = 3.0, heading_prior_deg: Optional[float] = None,
               heading_tol_deg: float = 180.0,
               fixed_heading_zero: bool = False) -> Optional[PoseResult]:
    """argmin over (query candidate, heading theta0, map entry) of the SABD distance.
    With ``heading_prior_deg`` (e.g. from the compass / IMU) only headings within
    +-``heading_tol_deg`` of the prior are searched.

    ``fixed_heading_zero`` overrides heading priors and bypasses both searches.
    Its ties use query rank, reference ID, then database order. Top-5 refers
    to individual database entries for the selected query point at the final
    heading, without the spatial suppression used by the distinctiveness ratio.
    """
    if len(query_x) == 0 or len(db) == 0:
        return None
    R = np.stack([e.W_hat for e in db])                                     # (M, N)
    Rn = (R ** 2).sum(-1)
    if fixed_heading_zero:
        # Direct differences preserve zero distances without cancellation from
        # the dot-product identity used by the larger heading search.
        Q = np.stack([_normalize_rows(sabd_headings(query, x, cfg, np.array([0.0])))[0]
                      for x in query_x])
        distances = np.linalg.norm(Q[:, None, :] - R[None, :, :], axis=-1)
        ci = int(np.argmin(distances.min(axis=1)))
        D = distances[ci:ci + 1]
        t = 0
        m = min(range(len(db)), key=lambda i: (D[0, i], db[i].image_id, i))
        alpha = 0.0
    else:
        return _match_searched_pose(query, query_x, db, cfg, n_coarse,
                                    refine_step_deg, sep_m, heading_prior_deg,
                                    heading_tol_deg, R, Rn)
    return _pose_result(query, query_x, db, ci, alpha, D[t], m, sep_m)


def _match_searched_pose(query, query_x, db, cfg, n_coarse, refine_step_deg,
                         sep_m, heading_prior_deg, heading_tol_deg, R, Rn):
    thetas = np.arange(n_coarse) * (TWO_PI / n_coarse)
    if heading_prior_deg is not None and heading_tol_deg < 180.0:
        dev = np.rad2deg(np.angle(np.exp(1j * (thetas - np.deg2rad(heading_prior_deg)))))
        thetas = thetas[np.abs(dev) <= heading_tol_deg]
        if len(thetas) == 0:
            thetas = np.array([np.deg2rad(heading_prior_deg)])
    best = (np.inf, None, None, None)
    for ci, x in enumerate(query_x):
        Q = _normalize_rows(sabd_headings(query, x, cfg, thetas))           # (T, N)
        D2 = (Q ** 2).sum(-1)[:, None] + Rn[None, :] - 2 * Q @ R.T
        t, m = np.unravel_index(int(np.argmin(D2)), D2.shape)
        if D2[t, m] < best[0]:
            best = (float(D2[t, m]), ci, float(thetas[t]), int(m))
    _, ci, th0, _ = best
    # refinement of the heading around the best coarse value (all map entries)
    step = TWO_PI / n_coarse
    fine = th0 + np.deg2rad(np.arange(-np.rad2deg(step), np.rad2deg(step) + 1e-9, refine_step_deg))
    Q = _normalize_rows(sabd_headings(query, query_x[ci], cfg, fine))
    D = np.sqrt(np.maximum((Q ** 2).sum(-1)[:, None] + Rn[None, :] - 2 * Q @ R.T, 0))
    t, m = np.unravel_index(int(np.argmin(D)), D.shape)
    alpha = float(np.mod(fine[t], TWO_PI))
    return _pose_result(query, query_x, db, ci, alpha, D[t], m, sep_m)


def _pose_result(query, query_x, db, ci, alpha, distances, m, sep_m):
    ref = db[m]
    # distinctiveness: best distance to any map point farther than sep_m from the match
    far = np.array([np.linalg.norm(e.x_star - ref.x_star) > sep_m for e in db])
    d2nd = float(distances[far].min()) if far.any() else np.inf
    H, W = query.shape
    c_q = np.array([query.origin[0] + W * query.gsd / 2, query.origin[1] + H * query.gsd / 2])
    v = c_q - np.asarray(query_x[ci])
    ca, sa = np.cos(-alpha), np.sin(-alpha)
    p = ref.x_star + np.array([ca * v[0] - sa * v[1], sa * v[0] + ca * v[1]])
    order = sorted(range(len(db)), key=lambda i: (distances[i], db[i].image_id, i))[:5]
    matches = [ReferenceCandidateMatch(db[i].image_id, candidate_type(db[i].kind),
                                       db[i].x_star.tolist(), float(distances[i])) for i in order]
    return PoseResult(position=p, heading_deg=float(np.rad2deg(alpha)), distance=float(distances[m]),
                      ratio=float(distances[m] / d2nd) if np.isfinite(d2nd) and d2nd > 0 else 0.0,
                      ref_x=ref.x_star.copy(), query_x=np.asarray(query_x[ci]).copy(),
                      ref_kind=ref.kind, n_query_candidates=len(query_x), gsd=query.gsd,
                      query_index=ci,
                      selected_query_candidate=CandidatePoint(f"q{ci:04d}", None,
                                                               np.asarray(query_x[ci]).tolist()),
                      top_reference_matches=matches)


def localize_pose(query: GeoRaster, db: Sequence[ReferenceEntry], cfg: SABDConfig,
                  fcfg: FilterConfig = FilterConfig(), **kw) -> Optional[PoseResult]:
    """Candidates (CGAL Voronoi + interface) in the query, then ``match_pose``."""
    cands, _ = extract_candidates(query, cfg, fcfg)
    xs = np.array([c.x for c in cands]) if cands else np.zeros((0, 2))
    result = match_pose(query, xs, db, cfg, **kw)
    if result is not None:
        result.selected_query_candidate.candidate_type = candidate_type(cands[result.query_index].kind)
    return result


def localize_unknown_scale(rgb: np.ndarray, gsd_hypotheses: Sequence[float], segment_fn,
                           db: Sequence[ReferenceEntry], cfg: SABDConfig,
                           fcfg: FilterConfig = FilterConfig(), **kw) -> Optional[PoseResult]:
    """Unknown altitude: try each GSD hypothesis (re-segmentation with metric
    parameters + candidates + pose matching) and keep the smallest distance.
    Extension beyond the paper, which assumes a known GSD."""
    best: Optional[PoseResult] = None
    for g in gsd_hypotheses:
        seg = segment_fn(rgb, g)
        res = localize_pose(seg.raster, db, cfg, fcfg, **kw)
        if res is not None and (best is None or res.distance < best.distance):
            best = res
    return best


def build_map_database(raster: GeoRaster, cfg: SABDConfig, fcfg: FilterConfig
                       ) -> List[ReferenceEntry]:
    """Georeferenced feature database {(W_hat(x*), x*)} of a reference map."""
    f = FilterConfig(**{**fcfg.__dict__, "top_L": 10 ** 9})
    cands, _ = extract_candidates(raster, cfg, f)
    return [ReferenceEntry(f"x{i:03d}", c.x.copy(), c.x.copy(), c.W_hat, c.kind)
            for i, c in enumerate(cands)]
