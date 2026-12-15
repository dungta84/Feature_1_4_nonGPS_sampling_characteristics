"""Deterministic synthetic canopy scenes consistent with the SABD model (Sec. 3).

Soft crown occupancy phi_k in [0,1] with sum_k phi_k <= 1 (eq. 3.2), a
non-negative brightness field g, an instance label map, and helpers to cut
georeferenced reference tiles and perturbed UAV query images.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import numpy as np
from scipy import ndimage as ndi

from .data_types import GeoRaster


@dataclass
class ForestScene:
    raster: GeoRaster               # whole world
    labels: np.ndarray              # instance labels (0 = background)
    centres: np.ndarray             # (K, 2) crown centres, metres


def make_forest(size_m: float = 120.0, gsd: float = 0.25, spacing: float = 6.5,
                seed: int = 0) -> ForestScene:
    rng = np.random.default_rng(seed)
    n = int(round(size_m / gsd))
    H = W = n
    # jittered-grid crown centres
    g1 = np.arange(spacing / 2, size_m, spacing)
    cx, cy = np.meshgrid(g1, g1)
    centres = np.stack([cx.ravel(), cy.ravel()], 1)
    centres += rng.uniform(-0.3 * spacing, 0.3 * spacing, centres.shape)
    K = len(centres)
    a = rng.uniform(1.8, 3.0, K)
    b = a * rng.uniform(0.7, 1.0, K)
    ang = rng.uniform(0, np.pi, K)
    base = rng.uniform(0.45, 1.0, K)

    phis = np.zeros((H, W))
    best = np.zeros((H, W))
    labels = np.zeros((H, W), np.int32)
    G = np.full((H, W), 0.25)
    for k in range(K):
        x0, y0 = centres[k]
        rad = a[k] + 0.6
        c0, c1 = int(max(0, (x0 - rad) / gsd)), int(min(W - 1, (x0 + rad) / gsd))
        r0 = int(max(0, H - (y0 + rad) / gsd)); r1 = int(min(H - 1, H - (y0 - rad) / gsd))
        rr, cc = np.mgrid[r0:r1 + 1, c0:c1 + 1]
        x = (cc + 0.5) * gsd - x0
        y = (H - rr - 0.5) * gsd - y0
        ca, sa = np.cos(ang[k]), np.sin(ang[k])
        u, v = ca * x + sa * y, -sa * x + ca * y
        rho = np.sqrt((u / a[k]) ** 2 + (v / b[k]) ** 2)
        phi = 0.97 / (1.0 + np.exp(-(1.0 - rho) / 0.06))          # soft crown edge
        win = (slice(r0, r1 + 1), slice(c0, c1 + 1))
        upd = phi > best[win]
        labels[win][upd & (phi > 0.5)] = k + 1
        best[win] = np.maximum(best[win], phi)
        phis[win] += phi
        shade = base[k] * (0.7 + 0.3 * np.clip(1 - rho ** 2, 0, 1))
        G[win] = np.where(upd & (phi > 0.2), shade, G[win])
    Phi = np.minimum(phis, 1.0)                                    # enforce sum phi_k <= 1
    texture = ndi.gaussian_filter(rng.normal(0, 1, (H, W)), 2.0)
    G = np.clip(G * (1.0 + 0.15 * texture / texture.std()), 0, None)
    raster = GeoRaster(G=G, Phi=Phi, gsd=gsd, origin=(0.0, 0.0), labels=labels)
    return ForestScene(raster, labels, centres)


def crop(scene: ForestScene, x_min: float, y_min: float, size_m: float) -> GeoRaster:
    """Georeferenced crop [x_min, x_min+size) x [y_min, y_min+size) (pixel aligned)."""
    r = scene.raster
    H, _ = r.shape
    n = int(round(size_m / r.gsd))
    c0 = int(round(x_min / r.gsd))
    rtop = H - int(round(y_min / r.gsd)) - n
    sl = (slice(rtop, rtop + n), slice(c0, c0 + n))
    return GeoRaster(G=r.G[sl].copy(), Phi=r.Phi[sl].copy(), gsd=r.gsd,
                     origin=(c0 * r.gsd, (H - rtop - n) * r.gsd), labels=scene.labels[sl].copy())


def perturb_query(img: GeoRaster, seed: int, brightness_scale: float = 1.15,
                  noise_g: float = 0.02, noise_phi: float = 0.03,
                  erode_prob: float = 0.5) -> GeoRaster:
    """UAV-image simulation: global brightness factor (cancelled by eq. 8.8),
    photometric noise (Thm 8.1), occupancy noise (Thm 8.2) and a <= 1-pixel
    segmentation perturbation of each crown (Hausdorff, Thm 9.6)."""
    rng = np.random.default_rng(seed)
    G = np.clip(brightness_scale * img.G + rng.normal(0, noise_g, img.G.shape), 0, None)
    Phi = np.clip(img.Phi + rng.normal(0, noise_phi, img.Phi.shape), 0, 1)
    lab = img.labels.copy()
    for k in np.unique(lab):
        if k == 0 or rng.random() >= erode_prob:
            continue
        m = lab == k
        lab[m & ~ndi.binary_erosion(m)] = 0
    return GeoRaster(G=G, Phi=Phi, gsd=img.gsd, origin=img.origin, labels=lab)


def tile_grid(size_m: float, tile_m: float) -> List[Tuple[str, float, float]]:
    """(tile id, x_min, y_min) of a regular non-overlapping tiling."""
    out = []
    n = int(size_m // tile_m)
    for i in range(n):
        for j in range(n):
            out.append((f"T{i}{j}", j * tile_m, i * tile_m))
    return out
