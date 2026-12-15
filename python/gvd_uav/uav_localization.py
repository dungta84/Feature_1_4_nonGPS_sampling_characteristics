"""GNSS-denied UAV localization pipeline of the SABD paper (Sections 5, 9, 12).

    I -> (G, Phi) -> regions C_k -> [CGAL] order-3 Voronoi vertices x*
      -> stability filter (Cor. 9.9) -> SABD W(x*) (eq. 5.1) -> W_hat (eq. 8.8)
      -> ranking S (eq. 5.5) -> matching argmin ||W_hat_q - W_hat_{j,l}||_2
      -> p_hat_q = p_{j*}                                           (Sec. 12)
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy import ndimage as ndi
from skimage import measure, morphology

from .data_types import (Candidate, FilterConfig, GeoRaster, GVDVertices, MatchResult,
                         ReferenceEntry, Region, SABDConfig)
from .voronoi_wrapper import region_voronoi_vertices

TWO_PI = 2.0 * np.pi


# ==========================================================================
# 1. Segmented regions  ->  closed polygonal regions C_k
# ==========================================================================
def _drop_collinear(ring: np.ndarray) -> np.ndarray:
    """Remove vertices lying on the segment between their neighbours (exact on
    the half-pixel lattice produced by marching squares at level 0.5)."""
    changed = True
    while changed and len(ring) > 3:
        prev = np.roll(ring, 1, axis=0)
        nxt = np.roll(ring, -1, axis=0)
        cross = (ring[:, 0] - prev[:, 0]) * (nxt[:, 1] - prev[:, 1]) - \
                (ring[:, 1] - prev[:, 1]) * (nxt[:, 0] - prev[:, 0])
        keep = np.abs(cross) > 1e-12
        changed = not keep.all()
        ring = ring[keep]
    return ring


def separate_touching(labels: np.ndarray) -> np.ndarray:
    """Remove pixels of a region that are 4-adjacent to a *different* region.

    [ASSUMPTION for open question 3] Touching crowns are kept as distinct
    regions; the 1-pixel separation moves each C_k by Hausdorff distance
    <= 1 pixel, which is covered by Theorem 9.6.  The rule is symmetric, so
    it does not depend on the labels (Prop. 9.3).
    """
    lab = labels.copy()
    touch = np.zeros(lab.shape, bool)
    for axis in (0, 1):
        a = np.moveaxis(labels, axis, 0)
        diff = (a[1:] != a[:-1]) & (a[1:] > 0) & (a[:-1] > 0)
        t = np.moveaxis(touch, axis, 0)
        t[1:] |= diff
        t[:-1] |= diff
    lab[touch] = 0
    return lab


def masks_to_regions(raster: GeoRaster, labels: Optional[np.ndarray] = None,
                     min_pixels: int = 4) -> List[Region]:
    """Instance label map (0 = background) -> closed polygonal regions.

    Boundaries are the level-0.5 marching-squares contours of each binary
    instance mask (padded so that every ring closes), i.e. the polygon through
    the mid-points between inside and outside pixel centres, with no
    simplification other than removing exactly collinear vertices.
    """
    labels = raster.labels if labels is None else labels
    if labels is None:
        raise ValueError("an instance label map is required to define C_k (Def. 9.1)")
    lab = separate_touching(np.asarray(labels))
    H, _ = lab.shape
    regions: List[Region] = []
    for k in np.unique(lab):
        if k == 0:
            continue
        mask = lab == k
        if mask.sum() < min_pixels:
            continue
        padded = np.pad(mask.astype(np.uint8), 1)
        rings, holes = [], []
        for c in measure.find_contours(padded, 0.5):
            rc = c[:-1] - 1.0 if np.allclose(c[0], c[-1]) else c - 1.0
            xy = np.stack([raster.origin[0] + (rc[:, 1] + 0.5) * raster.gsd,
                           raster.origin[1] + (H - rc[:, 0] - 0.5) * raster.gsd], axis=1)
            xy = _drop_collinear(xy)
            if len(xy) < 3:
                continue
            area2 = np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - np.roll(xy[:, 0], -1) * xy[:, 1])
            rings.append(xy)
            holes.append(bool(area2 < 0))   # informational; engine uses even-odd rule
        if rings:
            regions.append(Region(int(k), rings, holes))
    return regions


# ==========================================================================
# 2. SABD descriptor (eqs. 4.2, 5.1, 5.3, 8.8)
# ==========================================================================
def cell_index(dx: np.ndarray, dy: np.ndarray, cfg: SABDConfig, eps: float = 1e-9) -> np.ndarray:
    """Ring-major index of the half-open radial-angular cell containing (dx, dy);
    -1 outside U = B(0, R).

    Cell boundaries are measure-zero in the continuous model, but on a regular
    pixel grid many pixel centres lie exactly on them (e.g. on 45-degree rays).
    Values within ``eps`` (relative to one bin) below a boundary are snapped
    onto it, so the half-open rule [a, b) is applied consistently and exactly
    rotation-equivariant (Prop. 9.5) despite floating-point rounding.
    """
    r = np.hypot(dx, dy)
    th = np.mod(np.arctan2(dy, dx), TWO_PI)
    kf = r * (cfg.n_r / cfg.R) + eps
    jf = th * (cfg.n_theta / TWO_PI) + eps
    k = np.floor(kf).astype(np.int64)
    j = np.mod(np.floor(jf).astype(np.int64), cfg.n_theta)   # th ~ 2pi -> sector 0
    idx = k * cfg.n_theta + j
    idx[k >= cfg.n_r] = -1
    return idx


def sabd(raster: GeoRaster, x_star: Sequence[float], cfg: SABDConfig,
         pixel_area: Optional[np.ndarray] = None) -> np.ndarray:
    """W_i = sum_{(u,v) in C_i(x*)} G_uv Phi_uv dA_uv   (eq. 5.1 / 5.3).

    Single pass over the pixels of the bounding box of B(x*, R): O(P) time,
    O(P + N) memory (Sec. 5.3).  Pixel membership uses the pixel centre.
    """
    H, W = raster.shape
    gsd = raster.gsd
    xs, ys = float(x_star[0]), float(x_star[1])
    c0 = int(np.floor((xs - raster.origin[0] - cfg.R) / gsd - 0.5)) - 1
    c1 = int(np.ceil((xs - raster.origin[0] + cfg.R) / gsd - 0.5)) + 1
    r0 = int(np.floor(H - 0.5 - (ys - raster.origin[1] + cfg.R) / gsd)) - 1
    r1 = int(np.ceil(H - 0.5 - (ys - raster.origin[1] - cfg.R) / gsd)) + 1
    c0, r0 = max(c0, 0), max(r0, 0)
    c1, r1 = min(c1, W - 1), min(r1, H - 1)
    out = np.zeros(cfg.N)
    if c1 < c0 or r1 < r0:
        return out
    rows, cols = np.mgrid[r0:r1 + 1, c0:c1 + 1]
    xy = raster.pixel_to_world(rows, cols)
    idx = cell_index(xy[..., 0] - xs, xy[..., 1] - ys, cfg)
    q = raster.G[r0:r1 + 1, c0:c1 + 1] * raster.Phi[r0:r1 + 1, c0:c1 + 1]
    q = q * (raster.pixel_area if pixel_area is None else pixel_area[r0:r1 + 1, c0:c1 + 1])
    sel = idx >= 0
    out += np.bincount(idx[sel], weights=q[sel], minlength=cfg.N)
    return out


def normalize(W: np.ndarray) -> np.ndarray:
    """l1 normalisation W_hat = W / ||W||_1 (eq. 8.8); zero vector stays zero."""
    s = np.abs(W).sum()
    return W / s if s > 0 else W.copy()


def representative_point_sum(g: Callable[[np.ndarray, np.ndarray], np.ndarray],
                             nu: np.ndarray, centres: Tuple[np.ndarray, np.ndarray]) -> float:
    """W_N = sum_A g(xi_A) nu(A)  (Definition 10.1)."""
    return float(np.sum(g(*centres) * nu))


# ==========================================================================
# 3. Candidates: CGAL Voronoi vertices, stability filter, ranking
# ==========================================================================
def stability_filter(gvd: GVDVertices, fcfg: FilterConfig) -> np.ndarray:
    """Corollary 9.9: keep x* with kappa(x*) > tau_kappa and m(x*) > tau_m."""
    return (gvd.kappa > fcfg.tau_kappa) & (gvd.margin > fcfg.tau_m)


def inside_domain(points: np.ndarray, raster: GeoRaster, R: float) -> np.ndarray:
    """U(x*) = B(x*, R) contained in the image domain Omega."""
    x0, x1, y0, y1 = raster.extent()
    p = np.atleast_2d(points)
    return (p[:, 0] - R >= x0) & (p[:, 0] + R <= x1) & (p[:, 1] - R >= y0) & (p[:, 1] + R <= y1)


def descriptor_entropy(W_hat: np.ndarray) -> float:
    """Normalised Shannon entropy -sum w log w / log N of an l1-normalised SABD
    vector: 0 = all mass in one cell (little angular/radial information),
    1 = uniform.  Used by the optional informativeness filter."""
    w = np.asarray(W_hat, float)
    w = w[w > 0]
    return float(-(w * np.log(w)).sum() / np.log(len(W_hat))) if len(w) else 0.0


def uniqueness(W_hat: np.ndarray) -> np.ndarray:
    """U(x) = min_{y != x} ||W_hat(x) - W_hat(y)||_2  (eq. 9.1)."""
    n = W_hat.shape[0]
    if n < 2:
        return np.full(n, np.inf)
    D = np.sqrt(((W_hat[:, None, :] - W_hat[None, :, :]) ** 2).sum(-1))
    np.fill_diagonal(D, np.inf)
    return D.min(axis=1)


def interface_candidates(raster: GeoRaster, water: np.ndarray, fcfg: FilterConfig,
                         labels: Optional[np.ndarray] = None) -> np.ndarray:
    """Canopy-river interface candidates X*_CR (Definition 9.2).

    Gamma_CR = dR n dC is taken numerically as the non-canopy pixels lying
    within ``interface_band_m`` of both R and the canopy union C (shaded crown
    edges leave a thin gap between the two masks).  Saliency of a band
    pixel [ASSUMPTION, not defined in the paper] = -|f - 1/2|, where f is the
    canopy fraction in a 1 m disk (a clean, straight canopy/water edge has
    f ~ 1/2).  Greedy non-maximum suppression with radius ``interface_nms_m``,
    deterministic order (saliency desc, row, col).  Returns world coords (n, 2).
    """
    labels = raster.labels if labels is None else labels
    C = np.asarray(labels) > 0
    Rm = np.asarray(water, bool)
    b = morphology.disk(max(1, int(round(fcfg.interface_band_m / raster.gsd))))
    band = ndi.binary_dilation(Rm, b) & ndi.binary_dilation(C, b) & ~C
    if not band.any():
        return np.zeros((0, 2))
    rad = max(1, int(round(1.0 / raster.gsd)))
    k = morphology.disk(rad).astype(float)
    frac = ndi.convolve(C.astype(float), k / k.sum(), mode="nearest")
    rows, cols = np.nonzero(band)
    sal = -np.abs(frac[rows, cols] - 0.5)
    order = np.lexsort((cols, rows, -sal))
    nms_px = fcfg.interface_nms_m / raster.gsd
    kept_rc: List[Tuple[int, int]] = []
    occupied = np.zeros(C.shape, bool)
    r_px = int(np.ceil(nms_px))
    disk = morphology.disk(r_px).astype(bool)
    H, W = C.shape
    for i in order:
        r, c = int(rows[i]), int(cols[i])
        if occupied[r, c]:
            continue
        kept_rc.append((r, c))
        r0, r1 = max(0, r - r_px), min(H, r + r_px + 1)
        c0, c1 = max(0, c - r_px), min(W, c + r_px + 1)
        occupied[r0:r1, c0:c1] |= disk[r0 - r + r_px:r1 - r + r_px, c0 - c + r_px:c1 - c + r_px]
    if not kept_rc:
        return np.zeros((0, 2))
    rc = np.array(kept_rc)
    return raster.pixel_to_world(rc[:, 0], rc[:, 1])


def extract_candidates(raster: GeoRaster, cfg: SABDConfig, fcfg: FilterConfig = FilterConfig(),
                       regions: Optional[List[Region]] = None,
                       s_geom: Optional[Callable[[Candidate], float]] = None,
                       s_sabd: Optional[Callable[[Candidate], float]] = None,
                       compute_cells: bool = False,
                       ) -> Tuple[List[Candidate], Dict[str, object]]:
    """Candidate construction (Sec. 5.4), in the order
    STEP 1 C_k  ->  STEP 2 Vor{C_k} (CGAL)  ->  STEP 3 order-3 vertices, filter,
    SABD, ranking.

    X*_cand = X*_Vor (CGAL, filtered by Cor. 9.9) u X*_CR (Def. 9.2, only if
    ``raster.water`` is given and ``fcfg.use_interface``).  ``s_geom`` /
    ``s_sabd`` default to 0 because the paper does not define them.
    """
    # STEP 1: the closed canopy regions C_k (validated family), then
    # STEP 2: the generalized Voronoi diagram of the SETS C_k (CGAL).
    from .canopy_regions import CanopyRegions, find_canopy_regions, region_geometry
    from .region_voronoi import generalized_voronoi_of_regions
    if regions is None:
        C = find_canopy_regions(raster, check_pairs=compute_cells)
    else:
        C = CanopyRegions(regions, {r.region_id: region_geometry(r) for r in regions},
                          raster.labels, raster.extent(), {"K": len(regions)})
    regions = C.regions
    D = None
    if C.K >= 3:
        D = generalized_voronoi_of_regions(C, compute_cells=compute_cells)
        gvd = D.gvd
    else:   # Def. 9.1 needs three distinct regions: no Voronoi candidate exists
        gvd = GVDVertices(np.zeros((0, 2)), np.zeros((0, 3), np.int32), np.zeros(0),
                          np.zeros((0, 3, 2)), np.zeros(0), np.zeros(0), np.zeros((0, 2), np.int32),
                          np.zeros(0), edge_offsets=np.zeros(1, np.int64),
                          edge_points=np.zeros((0, 2)))
    keep_stable = stability_filter(gvd, fcfg)
    keep_dom = inside_domain(gvd.vertices, raster, cfg.R) if fcfg.require_full_disk \
        else np.ones(len(gvd), bool)
    keep_core = np.ones(len(gvd), bool)
    if fcfg.core_disk_margin_m is not None and len(gvd):
        # window-restriction lemma: B(x*, rho*) inside the image => x* is also a
        # vertex of the diagram of the uncropped scene (same rho*, kappa)
        x0, x1, y0, y1 = raster.extent()
        v = gvd.vertices
        dist_border = np.minimum.reduce([v[:, 0] - x0, x1 - v[:, 0], v[:, 1] - y0, y1 - v[:, 1]])
        keep_core = dist_border >= gvd.rho + fcfg.core_disk_margin_m
    kept = gvd.subset(keep_stable & keep_dom & keep_core)

    cands: List[Candidate] = []
    for v in range(len(kept)):
        W = sabd(raster, kept.vertices[v], cfg)
        cands.append(Candidate(x=kept.vertices[v].copy(), kind="voronoi",
                               regions=tuple(int(t) for t in kept.regions[v]),
                               rho=float(kept.rho[v]), kappa=float(kept.kappa[v]),
                               margin=float(kept.margin[v]), W=W, W_hat=normalize(W)))
    n_interface = 0
    if fcfg.use_interface and raster.water is not None:
        xi = interface_candidates(raster, raster.water, fcfg)
        if fcfg.require_full_disk and len(xi):
            xi = xi[inside_domain(xi, raster, cfg.R)]
        n_interface = len(xi)
        for x in xi:
            W = sabd(raster, x, cfg)
            cands.append(Candidate(x=np.asarray(x, float), kind="interface", regions=(-1, -1, -1),
                                   rho=0.0, kappa=float("nan"), margin=float("nan"),
                                   W=W, W_hat=normalize(W)))
    for c in cands:
        c.entropy = descriptor_entropy(c.W_hat)
    n_before_entropy = len(cands)
    if fcfg.min_descriptor_entropy > 0:
        cands = [c for c in cands if c.entropy >= fcfg.min_descriptor_entropy]
    n_removed_entropy = n_before_entropy - len(cands)
    if cands:
        U = uniqueness(np.stack([c.W_hat for c in cands]))
        for c, u in zip(cands, U):
            c.U = float(u) if np.isfinite(u) else 0.0
            c.S_geom = float(s_geom(c)) if s_geom else 0.0
            c.S_sabd = float(s_sabd(c)) if s_sabd else 0.0
            c.score = fcfg.alpha * c.S_geom + fcfg.beta * c.S_sabd + fcfg.gamma * c.U
        # deterministic ranking: score desc, then lexicographic x*
        cands.sort(key=lambda c: (-c.score, c.x[0], c.x[1]))
        cands = cands[: fcfg.top_L]
    stats = {
        "num_regions": len(regions),
        "num_sites": gvd.num_sites,
        "num_sdg_faces": gvd.num_voronoi_vertices,
        "num_order3_vertices": len(gvd),
        "num_stable": int(keep_stable.sum()),
        "num_stable_in_domain": int((keep_stable & keep_dom).sum()),
        "num_after_core_filter": int((keep_stable & keep_dom & keep_core).sum()),
        "num_interface": n_interface,
        "num_removed_low_entropy": n_removed_entropy,
        "num_retained": len(cands),
        "num_retained_voronoi": sum(c.kind == "voronoi" for c in cands),
        "gvd": gvd,
        "regions": regions,
        "C": C,                      # STEP 1 result (+ report)
        "diagram": D,                # STEP 2 result (+ cells/report if compute_cells)
    }
    return cands, stats


# ==========================================================================
# 4. Reference database and matching (Sec. 12)
# ==========================================================================
def build_reference_database(references: Sequence[Tuple[str, GeoRaster, np.ndarray]],
                             cfg: SABDConfig, fcfg: FilterConfig = FilterConfig()
                             ) -> List[ReferenceEntry]:
    """D_ref = {(I_j, p_j, F_j)} -> {(W_hat_{j,l}, p_j)}."""
    db: List[ReferenceEntry] = []
    for image_id, raster, p in references:
        cands, _ = extract_candidates(raster, cfg, fcfg)
        for c in cands:
            db.append(ReferenceEntry(image_id, np.asarray(p, float), c.x, c.W_hat, c.kind))
    return db


def rotate_descriptor(W: np.ndarray, m: int, cfg: SABDConfig) -> np.ndarray:
    """Prop. 9.5: rotating the image by m*2pi/N_theta cyclically permutes the
    angular blocks.  Returns the descriptor re-expressed in a frame rotated back
    by m steps (ring-major layout)."""
    return np.roll(np.asarray(W).reshape(cfg.n_r, cfg.n_theta), -m, axis=1).ravel()


def match_descriptors(query_W_hat: Sequence[np.ndarray], db: Sequence[ReferenceEntry],
                      query_x: Optional[Sequence[np.ndarray]] = None,
                      cfg: Optional[SABDConfig] = None, heading_search: bool = False
                      ) -> MatchResult:
    """(j*, l*) in argmin D(q, j, l),  D = ||W_hat_q - W_hat_{j,l}||_2;  p_hat_q = p_{j*}.

    With several retained query candidates the minimum is also taken over
    them [ASSUMPTION: the paper states the rule for one query descriptor].
    With ``heading_search`` the query angular blocks are cyclically shifted by
    m = 0..N_theta-1 (Prop. 9.5 / Sec. 12, unknown heading) and the best m is
    kept.  Ties are broken deterministically (smallest m, then database order).
    """
    if not db:
        raise ValueError("empty reference database")
    Q0 = np.atleast_2d(np.asarray(query_W_hat, float))
    R = np.stack([e.W_hat for e in db])
    shifts = range(cfg.n_theta) if (heading_search and cfg is not None) else [0]
    best = None
    for m in shifts:
        Q = Q0 if m == 0 else np.stack([rotate_descriptor(q, m, cfg) for q in Q0])
        Dm = np.sqrt(((Q[:, None, :] - R[None, :, :]) ** 2).sum(-1))
        if best is None or Dm.min() < best[1].min() - 1e-15:
            best = (m, Dm)
    m_best, D = best
    qi, ri = np.unravel_index(int(np.argmin(D)), D.shape)
    best_per_image: Dict[str, float] = {}
    col_min = D.min(axis=0)
    for e, d in zip(db, col_min):
        best_per_image[e.image_id] = min(best_per_image.get(e.image_id, np.inf), float(d))
    ranking = sorted(best_per_image.items(), key=lambda t: (t[1], t[0]))
    e = db[ri]
    return MatchResult(image_id=e.image_id, position=e.position.copy(), distance=float(D[qi, ri]),
                       query_x_star=None if query_x is None else np.asarray(query_x[qi]),
                       ref_x_star=e.x_star, ranking=ranking, heading_steps=int(m_best),
                       ref_kind=e.kind)


def localize(query: GeoRaster, db: Sequence[ReferenceEntry], cfg: SABDConfig,
             fcfg: FilterConfig = FilterConfig(), heading_search: bool = False
             ) -> Tuple[MatchResult, List[Candidate]]:
    """Online pipeline, steps (1)-(6) of Sec. 12."""
    cands, _ = extract_candidates(query, cfg, fcfg)
    if not cands:
        raise RuntimeError("no stable reference-point candidate in the query image")
    res = match_descriptors([c.W_hat for c in cands], db, [c.x for c in cands],
                            cfg=cfg, heading_search=heading_search)
    return res, cands


# re-export for convenience
__all__ = [
    "masks_to_regions", "separate_touching", "cell_index", "sabd", "normalize",
    "representative_point_sum", "stability_filter", "inside_domain", "uniqueness",
    "extract_candidates", "build_reference_database", "match_descriptors", "localize",
    "interface_candidates", "rotate_descriptor", "descriptor_entropy",
]
