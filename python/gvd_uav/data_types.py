"""Data types exchanged between the CGAL engine and the localization logic.

Conventions (see README / open-question answers; defaults marked [ASSUMPTION]):

* World frame: metres, x to the right (east), y up (north).  A raster pixel
  (row r, col c) has its centre at
      x = origin[0] + (c + 0.5) * gsd,   y = origin[1] + (H - r - 0.5) * gsd.
  [ASSUMPTION: the paper gives positions in metres (Sec. 11.4) but does not
  fix the image-axis orientation.]
* Angles theta in [0, 2*pi), counter-clockwise from +x (as in Sec. 11.4).
* Radial-angular cells are half-open, [R_{k-1}, R_k) x [theta_{j-1}, theta_j),
  indexed ring-major: i = k * N_theta + j (0-based).  [ASSUMPTION: ordering
  taken from the companion Feature-1 paper; the SABD paper does not fix it.]
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import numpy as np


# --------------------------------------------------------------------------
# Geometry inputs
# --------------------------------------------------------------------------
@dataclass
class Region:
    """A closed segmented canopy region C_k (Definition 9.1).

    ``rings`` are closed polygonal boundary rings (first vertex not repeated),
    world coordinates, shape (n, 2).  A region may consist of several
    components and may have holes; point membership uses the even-odd rule
    over all rings of the region.
    """

    region_id: int
    rings: List[np.ndarray]
    is_hole: List[bool] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.rings = [np.ascontiguousarray(r, dtype=np.float64) for r in self.rings]
        if not self.is_hole:
            self.is_hole = [False] * len(self.rings)
        for r in self.rings:
            if r.ndim != 2 or r.shape[1] != 2 or r.shape[0] < 3:
                raise ValueError("each ring must be an (n>=3, 2) array")


@dataclass
class GeoRaster:
    """Photometric field G, occupancy field Phi (both H x W) and geo-reference."""

    G: np.ndarray                      # brightness / vegetation index, >= 0
    Phi: np.ndarray                    # soft occupancy in [0, 1]
    gsd: float                         # metres per pixel
    origin: Tuple[float, float] = (0.0, 0.0)   # world coords of the lower-left image corner
    labels: Optional[np.ndarray] = None        # instance label map (0 = background)
    water: Optional[np.ndarray] = None         # binary river/water mask R (Def. 9.2), optional

    def __post_init__(self) -> None:
        self.G = np.asarray(self.G, dtype=np.float64)
        self.Phi = np.asarray(self.Phi, dtype=np.float64)
        if self.G.shape != self.Phi.shape:
            raise ValueError("G and Phi must have the same shape")
        if np.any(self.Phi < 0) or np.any(self.Phi > 1):
            raise ValueError("Phi must take values in [0, 1] (Sec. 5.2)")
        if np.any(self.G < 0):
            raise ValueError("G must be non-negative (Sec. 3)")

    @property
    def shape(self) -> Tuple[int, int]:
        return self.G.shape  # type: ignore[return-value]

    @property
    def pixel_area(self) -> float:
        return self.gsd * self.gsd

    def extent(self) -> Tuple[float, float, float, float]:
        H, W = self.shape
        x0, y0 = self.origin
        return x0, x0 + W * self.gsd, y0, y0 + H * self.gsd

    def pixel_to_world(self, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
        H, _ = self.shape
        x = self.origin[0] + (np.asarray(cols) + 0.5) * self.gsd
        y = self.origin[1] + (H - np.asarray(rows) - 0.5) * self.gsd
        return np.stack([x, y], axis=-1)


# --------------------------------------------------------------------------
# CGAL engine output
# --------------------------------------------------------------------------
@dataclass
class GVDVertices:
    """Order-3 generalized canopy-region Voronoi vertices (Def. 9.1, Thm 9.6)."""

    vertices: np.ndarray       # (V, 2)   x*
    regions: np.ndarray        # (V, 3)   (i, j, l) ascending
    rho: np.ndarray            # (V,)     rho*
    projections: np.ndarray    # (V, 3, 2) y_i, y_j, y_l
    kappa: np.ndarray          # (V,)     max over triple orderings of sigma_min(J) (label-invariant)
    margin: np.ndarray         # (V,)     m(x*)
    edge_pairs: np.ndarray     # (E, 2)   (i, j) of each edge of Vor{C_k}
    kappa_sorted: np.ndarray = None  # (V,) sigma_min(J), (i,j,l) ascending labels (literal eq. 9.4)
    num_sites: int = 0
    num_voronoi_vertices: int = 0
    edge_offsets: np.ndarray = None  # (E+1,) polyline e = edge_points[off[e]:off[e+1]]
    edge_points: np.ndarray = None   # (P, 2) exact CGAL primal, sampled (parabolic arcs)
    bbox: Tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    n_unbounded_parabolas_skipped: int = 0
    n_unreliable_vertices: int = 0
    engine_counters: dict = None     # exact recomputations / skipped edges (numerical audit)

    def edge_polylines(self) -> List[np.ndarray]:
        """Edges of the Voronoi diagram of the sets C_k, as polylines."""
        if self.edge_offsets is None:
            return []
        o = self.edge_offsets
        return [self.edge_points[o[e]:o[e + 1]] for e in range(len(o) - 1)]

    @property
    def bisectors(self) -> np.ndarray:
        """Edges split into straight pieces (x0, y0, x1, y1), for plotting."""
        segs = [np.c_[pl[:-1], pl[1:]] for pl in self.edge_polylines() if len(pl) >= 2]
        return np.vstack(segs) if segs else np.zeros((0, 4))

    def __len__(self) -> int:
        return int(self.vertices.shape[0])

    @property
    def delta2(self) -> np.ndarray:
        """delta_2 = 3 kappa m / (6 kappa + 32 sqrt 2)  (Theorem 9.6).

        delta_1 = 3 kappa r0 / (16 sqrt 2) also needs r0, which the paper does
        not make computable, so only delta_2 is reported.
        """
        k, m = self.kappa, np.where(np.isfinite(self.margin), self.margin, np.inf)
        return 3.0 * k * m / (6.0 * k + 32.0 * np.sqrt(2.0))

    def subset(self, mask: np.ndarray) -> "GVDVertices":
        mask = np.asarray(mask, dtype=bool)
        return GVDVertices(self.vertices[mask], self.regions[mask], self.rho[mask],
                           self.projections[mask], self.kappa[mask], self.margin[mask],
                           self.edge_pairs, self.kappa_sorted[mask], self.num_sites,
                           self.num_voronoi_vertices, self.edge_offsets, self.edge_points,
                           self.bbox)


# --------------------------------------------------------------------------
# Descriptor / localization
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class SABDConfig:
    """Radial-angular partition of U = B(x*, R) (Sec. 3, 11.5)."""

    R: float = 5.0          # metres  [ASSUMPTION: R = 5 m as in Sec. 11.4]
    n_r: int = 4            # [ASSUMPTION: N_r = 4, N_theta = 16 as in Sec. 11.5]
    n_theta: int = 16

    @property
    def N(self) -> int:
        return self.n_r * self.n_theta


@dataclass(frozen=True)
class FilterConfig:
    """Stability filter of Corollary 9.9 and ranking weights of eq. (5.5)."""

    tau_kappa: float = 0.10     # [ASSUMPTION: free hyper-parameter, Sec. 15]
    tau_m: float = 0.50         # metres [ASSUMPTION]
    alpha: float = 0.0          # S_geom weight   (S_geom not defined in the paper)
    beta: float = 0.0           # S_SABD weight   (S_SABD not defined in the paper)
    gamma: float = 1.0          # uniqueness U weight (eq. 9.1)
    top_L: int = 10             # candidates retained per image
    require_full_disk: bool = True  # keep x* only if B(x*, R) lies inside the image (U(x*) in Omega)
    use_interface: bool = True      # add canopy-river interface candidates when a water mask exists
    core_disk_margin_m: Optional[float] = None  # [EXTENSION, window lemma] keep a Voronoi x* only
                                         # if dist(x*, boundary of the image) >= rho* + margin, i.e. its
                                         # empty disk (plus a segmentation margin) lies in the image;
                                         # such vertices are guaranteed to exist in the reference map too
    min_descriptor_entropy: float = 0.0  # [EXTENSION] drop x* whose W_hat has normalised entropy
                                         # H = -sum w log w / log N below this (0 = paper behaviour)
    interface_band_m: float = 1.0   # [ASSUMPTION] half-width of the numerical band around dR n dC (Def. 9.2)
    interface_nms_m: float = 2.5    # [ASSUMPTION] non-maximum-suppression radius along the interface


@dataclass
class Candidate:
    x: np.ndarray                       # x* (world, metres)
    kind: str                           # "voronoi" (| "interface" hook, Def. 9.2)
    regions: Tuple[int, int, int]
    rho: float
    kappa: float
    margin: float
    W: np.ndarray                       # raw SABD vector (N,)
    W_hat: np.ndarray                   # l1-normalised SABD (eq. 8.8)
    U: float = 0.0                      # uniqueness (eq. 9.1)
    S_geom: float = 0.0
    S_sabd: float = 0.0
    score: float = 0.0                  # eq. (5.5)
    entropy: float = 0.0                # normalised Shannon entropy of W_hat, in [0, 1]


@dataclass
class ReferenceEntry:
    """One element (W_hat_{j,l}, p_j) of the georeferenced feature database (Sec. 12)."""

    image_id: str
    position: np.ndarray                # p_j (metres)
    x_star: np.ndarray                  # x*_{j,l} (reference-image frame)
    W_hat: np.ndarray
    kind: str = "voronoi"


@dataclass
class MatchResult:
    image_id: str
    position: np.ndarray                # p_hat_q = p_{j*}
    distance: float                     # min D(q, j, l)
    query_x_star: Optional[np.ndarray]
    ref_x_star: Optional[np.ndarray]
    ranking: List[Tuple[str, float]]    # best distance per reference image, ascending
    heading_steps: int = 0              # m: query rotated by m*2pi/N_theta w.r.t. reference (Prop. 9.5)
    ref_kind: str = "voronoi"
