"""Exact Euclidean distances to original pixel centers, with hull eligibility."""
import numpy as np
from scipy.ndimage import distance_transform_edt

from ..common import resolve_candidates


def distance_map(seeds):
    seeds = np.asarray(seeds, dtype=bool)
    if seeds.ndim != 2 or not seeds.any():
        raise ValueError("EDT requires a 2D mask with at least one seed")
    return distance_transform_edt(~seeds), dict(edt_calls=1)


def resolve(prepared, *, ambiguity_px=2.):
    return resolve_candidates(prepared, distance_map, ambiguity_px=ambiguity_px,
                              metric="exact Euclidean distance to raster seed centers (pixels)")
