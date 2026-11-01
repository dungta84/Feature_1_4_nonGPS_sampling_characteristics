"""Experimental RGB -> river/tree masks; no changes to pipeline geometry.

RGB is float HxWx3 in [0, 1]. Masks use array [row, col] (upper-left
origin, x=col, y=row), at the original resolution. Labels: 1 river, 2 tree.
The two-class constraint forces mud, boats and shadows into one of those labels.
"""
from dataclasses import asdict, dataclass
import time
import warnings

import numpy as np
from scipy import ndimage as ndi
from skimage import color, morphology, segmentation

from gvd_uav.image_io import SegmentationParams, segment_rgb


@dataclass(frozen=True)
class ResearchConfig:
    image: str = "examples/rung-ngap-man-can-gio-viviu-14.jpg"
    gsd_m_per_px_assumed: float = 0.1
    tree_margin_lab: float = 2.0
    tree_erosion_px: int = 2
    water_erosion_px: int = 3
    water_max_exg: float = 0.05
    water_max_saturation: float = 0.45
    water_min_value: float = 0.25
    gaussian_sigma_px: float = 1.0
    beta: float = 130.0
    solver_tolerance: float = 0.000001
    probability_tolerance: float = 0.001
    water_probability_threshold: float = 0.5

    def __post_init__(self):
        if not isinstance(self.image, str) or not self.image:
            raise ValueError("image must be a nonempty path")
        for name in ("gsd_m_per_px_assumed", "gaussian_sigma_px", "beta",
                     "solver_tolerance", "probability_tolerance", "water_probability_threshold"):
            value = getattr(self, name)
            if isinstance(value, bool) or not np.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if self.solver_tolerance >= 1 or self.probability_tolerance >= 1 or self.water_probability_threshold >= 1:
            raise ValueError("tolerance and probability threshold must be below 1")
        if not np.isfinite(self.tree_margin_lab) or self.tree_margin_lab < 0:
            raise ValueError("tree_margin_lab must be finite and nonnegative")
        for name in ("water_max_saturation", "water_min_value"):
            if not np.isfinite(getattr(self, name)) or not 0 <= getattr(self, name) <= 1:
                raise ValueError(f"{name} must be in [0, 1]")
        if not np.isfinite(self.water_max_exg) or not -1 <= self.water_max_exg <= 2:
            raise ValueError("water_max_exg must be in [-1, 2]")
        for name in ("tree_erosion_px", "water_erosion_px"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a nonnegative integer")


def validate_rgb(rgb: np.ndarray) -> None:
    if (not isinstance(rgb, np.ndarray) or rgb.ndim != 3 or rgb.shape[-1] != 3
            or min(rgb.shape[:2]) < 3 or not np.issubdtype(rgb.dtype, np.floating)):
        raise ValueError("Expected float RGB HxWx3 with H,W >= 3")
    if not np.isfinite(rgb).all() or rgb.min() < 0 or rgb.max() > 1:
        raise ValueError("RGB values must be finite in [0, 1]")


def automatic_markers(rgb, canopy, exg, threshold, config):
    """Return disjoint markers from every component; no hand-picked locations.

    ExG is the unchanged production-smoothed chromatic ExG. Lab greenness
    is smoothed with the experimental sigma; HSV uses the original RGB.
    Erosion uses an explicit False exterior, including at image boundaries.
    """
    lab = color.rgb2lab(rgb)
    greenness = ndi.gaussian_filter(-lab[..., 1], config.gaussian_sigma_px)
    hsv = color.rgb2hsv(rgb)
    trees = canopy & (greenness > threshold + config.tree_margin_lab)
    water = (~canopy & (exg < config.water_max_exg)
             & (hsv[..., 1] < config.water_max_saturation)
             & (hsv[..., 2] > config.water_min_value))
    for mask, radius in ((trees, config.tree_erosion_px), (water, config.water_erosion_px)):
        if radius:
            mask[:] = ndi.binary_erosion(mask, structure=morphology.disk(radius), border_value=0)
    markers = np.zeros(canopy.shape, dtype=np.uint8)
    markers[water] = 1
    markers[trees] = 2
    if not water.any() or not trees.any():
        raise ValueError("Automatic markers require both river and tree seeds after erosion")
    features = ndi.gaussian_filter(lab, (config.gaussian_sigma_px, config.gaussian_sigma_px, 0))
    features /= np.array([100.0, 128.0, 128.0])
    return markers, features


def water_probabilities(features, markers, config):
    """Solve seeded diffusion, rejecting solver/probability warnings.

    scikit-image's all-seeded shortcut has a different probability shape;
    handle it explicitly rather than transposing by ambiguous dimension sizes.
    """
    if features.shape != (*markers.shape, 3) or markers.ndim != 2 or not np.isfinite(features).all():
        raise ValueError("Expected finite HxWx3 features and HxW markers")
    if set(np.unique(markers)) - {0, 1, 2} or not all((markers == k).any() for k in (1, 2)):
        raise ValueError("Markers must contain river=1 and tree=2; unknown=0")
    if not (markers == 0).any():
        return (markers == 1).astype(float)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        probabilities = segmentation.random_walker(
            features, markers, beta=config.beta, mode="cg_j", tol=config.solver_tolerance,
            return_full_prob=True, prob_tol=config.probability_tolerance, channel_axis=-1)
    if caught:
        raise RuntimeError("Random Walker emitted warnings: " + "; ".join(str(w.message) for w in caught))
    if probabilities.shape != (2, *markers.shape) or not np.isfinite(probabilities).all():
        raise RuntimeError("Invalid Random Walker probability shape or nonfinite values")
    tol = config.probability_tolerance
    if probabilities.min() < -tol or probabilities.max() > 1 + tol:
        raise RuntimeError("Random Walker probabilities outside numerical tolerance")
    if not np.allclose(probabilities.sum(axis=0), 1, atol=5 * tol, rtol=0):
        raise RuntimeError("Random Walker class probabilities do not sum to one")
    water = np.clip(probabilities[0], 0, 1)
    if not (np.all(water[markers == 1] == 1) and np.all(water[markers == 2] == 0)):
        raise RuntimeError("Random Walker did not preserve seed labels")
    return water


def mask_counts(water):
    n = water.size
    return {"river_pixels": int(water.sum()), "tree_pixels": int((~water).sum()),
            "river_percent": float(100 * water.mean()), "tree_percent": float(100 * (~water).mean()),
            "total_pixels": n}


def segment_scene(rgb: np.ndarray, config: ResearchConfig):
    validate_rgb(rgb)
    started = time.perf_counter()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        baseline = segment_rgb(rgb, config.gsd_m_per_px_assumed, SegmentationParams())
    baseline_seconds = time.perf_counter() - started
    markers, features = automatic_markers(rgb, baseline.canopy, baseline.exg,
                                          baseline.veg_threshold, config)
    marked_at = time.perf_counter()
    probability = water_probabilities(features, markers, config)
    solved_at = time.perf_counter()
    water = probability >= config.water_probability_threshold
    baseline_water = ~baseline.canopy
    legacy = np.zeros(water.shape, dtype=bool) if baseline.water is None else baseline.water.copy()
    arrays = {"baseline_water": baseline_water, "baseline_tree": baseline.canopy,
              "legacy_water": legacy, "markers": markers, "water_probability": probability,
              "random_walker_water": water, "random_walker_tree": ~water,
              "uncertain": (probability >= 0.4) & (probability <= 0.6)}
    summary = {"image_shape_hwc": list(rgb.shape), "units": "pixels, percent, seconds",
               "coordinates": "array[row,col]; upper-left origin; x=col, y=row",
               "label_encoding": {"1": "river", "2": "tree"},
               "baseline": mask_counts(baseline_water), "random_walker": mask_counts(water),
               "legacy_water_pixels": int(legacy.sum()),
               "legacy_water_canopy_overlap_pixels": int((legacy & baseline.canopy).sum()),
               "legacy_neither_pixels": int((~legacy & ~baseline.canopy).sum()),
               "tree_seed_pixels": int((markers == 2).sum()),
               "river_seed_pixels": int((markers == 1).sum()),
               "uncertain_pixels_0_4_to_0_6": int(arrays["uncertain"].sum()),
               "baseline_disagreement_pixels": int((baseline_water != water).sum()),
               "otsu_threshold_lab_greenness": float(baseline.veg_threshold),
               "baseline_parameters": asdict(SegmentationParams()),
               "baseline_warnings": sorted(set(str(w.message) for w in caught)),
               "elapsed_seconds": {"baseline": baseline_seconds,
                                   "automatic_markers": marked_at - started - baseline_seconds,
                                   "random_walker": solved_at - marked_at,
                                   "segmentation_total": solved_at - started},
               "accuracy_measured": False, "method_selected": None,
               "production_integration": False}
    return arrays, summary
