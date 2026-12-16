"""Main-river mask: wide water cores removed before vertices are kept.

The largest component of a *wide core* is selected before a single bounded
dilation. Full binary reconstruction would also flood connected narrow marsh
channels, which is precisely what this experiment is intended to avoid.
"""
import numpy as np
from scipy import ndimage as ndi


def extract_main_river(water: np.ndarray, radius_px: float, shore_margin_px: float = 10):
    """Return a conservative exclusion mask, selected core and pixel statistics.

    Boolean HxW input uses upper-left image array coordinates. The exterior
    of the image is treated as non-water (a conservative artificial boundary).
    radius_px is a clearance threshold, not an exact hydrological river width.
    No wide core means exclude nothing. No hole filling is performed.
    """
    if not isinstance(water, np.ndarray) or water.ndim != 2 or water.dtype != bool or not water.size:
        raise ValueError("water must be a nonempty boolean HxW array")
    for name, value, positive in (("radius_px", radius_px, True), ("shore_margin_px", shore_margin_px, False)):
        if isinstance(value, bool) or not np.isfinite(value) or value < 0 or (positive and value == 0):
            raise ValueError(f"{name} must be finite and {'positive' if positive else 'nonnegative'}")
    distance = ndi.distance_transform_edt(np.pad(water, 1, constant_values=False))[1:-1, 1:-1]
    cores, count = ndi.label(distance > radius_px, structure=ndi.generate_binary_structure(2, 1))
    selected = np.zeros_like(water)
    if count:
        sizes = np.bincount(cores.ravel())
        sizes[0] = 0
        selected = cores == int(np.argmax(sizes))  # equal areas -> first row-major label
        # One radius-limited dilation, NOT repeated growth/reconstruction.
        expanded = water & (ndi.distance_transform_edt(~selected) <= radius_px)
    else:
        expanded = np.zeros_like(water)
    excluded = expanded & (distance > shore_margin_px)
    kept_water = water & ~excluded
    arrays = {"input_water": water, "distance_to_nonwater_px": distance,
              "selected_wide_core": selected, "main_river_expanded": expanded,
              "excluded_main_river": excluded, "kept_water": kept_water}
    stats = {"status": "wide_core_found" if count else "no_wide_core_keep_all",
             "radius_px": float(radius_px), "shore_margin_px": float(shore_margin_px),
             "wide_core_components": int(count), "selected_core_pixels": int(selected.sum()),
             "input_water_pixels": int(water.sum()), "excluded_pixels": int(excluded.sum()),
             "kept_water_pixels": int(kept_water.sum()),
             "excluded_percent_of_image": float(100 * excluded.mean()),
             "excluded_percent_of_input_water": float(100 * excluded.sum() / max(1, water.sum())),
             "semantic_marsh_ground_truth_available": False, "descriptor_filter_applied": False}
    return arrays, stats
