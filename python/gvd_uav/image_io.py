"""From an RGB UAV image to the model inputs (G, Phi, C_k, R).

This is the *upstream* segmentation stage G of the pipeline L = M o N o S o G
(Sec. 12).  The SABD paper deliberately does not prescribe it; here we use
standard, parameter-light choices cited in the paper:

* photometric field g  = Excess Green Index ExG = 2g - r - b on chromatic
  coordinates [20], mapped to [0, 1] by a fixed affine map;
* soft occupancy  Phi  in [0, 1] (Sec. 5.2), from either
    - HSV: green hue window x saturation (fixed thresholds), or
    - CIELAB: logistic(-a*; Otsu threshold), a* = green-red axis;
* canopy regions  C_k  = marker-controlled watershed [18] on the distance
  transform of the canopy mask;
* water region    R    = largest connected non-vegetation component with a
  brown/grey-water colour criterion (Sec. 11.5).

No generalized-Voronoi computation happens here (that is CGAL's job).
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from operator import index
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import color, filters, io, measure, morphology, segmentation, transform

from .data_types import GeoRaster


@dataclass
class SegmentationParams:
    """All spatial parameters are in metres (converted with the image GSD), so
    the same scene segments consistently at different resolutions/altitudes."""
    veg_feature: str = "lab"             # vegetation feature for Phi and the canopy mask:
                                         # "lab": v = -a* (CIELAB), threshold = Otsu or veg_threshold
                                         # "hsv": hue window + saturation (fixed thresholds below)
    hsv_hue_deg: tuple = (55.0, 170.0)   # green hue window (degrees)
    hsv_s_min: float = 0.30              # minimum saturation of vegetation
    hsv_soft_hue_deg: float = 4.0        # logistic widths for the soft occupancy
    hsv_soft_s: float = 0.03
    phi_softness: float = 2.0            # logistic width on -a* (CIELAB units)
    veg_threshold: Optional[float] = None  # threshold on -a*; None -> Otsu on this image
    feature_sigma_m: float = 0.10        # Gaussian pre-smoothing of ExG and -a*
    open_radius_m: float = 0.20          # morphological opening of the canopy mask
    min_crown_m2: float = 1.5            # remove canopy specks / fill holes smaller than this
    dist_sigma_m: float = 0.20           # smoothing of the distance map (watershed)
    marker_min_distance_m: float = 3.0   # min spacing of watershed markers (crowns)
    marker_h_m: float = 0.10             # h-maxima height on the distance map
    g_max_exg: float = 1.5               # g = clip(ExG, 0, g_max)/g_max  (fixed, image-independent)
    water_max_exg: float = 0.05
    water_open_m: float = 0.30
    water_hole_m2: float = 20.0
    water_min_frac: float = 0.02         # water component must cover >= 2% of image
    region_mode: str = "crowns"          # how C_k are delineated from the canopy mask:
                                         # "crowns": marker-controlled watershed (one C_k per crown)
                                         # "components": connected components of the canopy mask


@dataclass
class SegmentedImage:
    raster: GeoRaster               # G, Phi, labels (instance canopy regions)
    rgb: np.ndarray
    exg: np.ndarray
    canopy: np.ndarray              # binary canopy mask
    water: Optional[np.ndarray]     # binary river/water mask R (or None)
    veg_threshold: float            # Otsu threshold on -a*


def _remove_small(mask: np.ndarray, min_px: int) -> np.ndarray:
    """Drop 8-connected components with fewer than ``min_px`` pixels."""
    lab, n = ndi.label(mask, structure=np.ones((3, 3)))
    if n == 0:
        return mask.copy()
    sizes = np.bincount(lab.ravel())
    keep = sizes >= min_px
    keep[0] = False
    return keep[lab]


def load_rgb(path: str, scale: float = 1.0) -> np.ndarray:
    im = io.imread(path)
    if im.ndim == 2:
        im = np.stack([im] * 3, -1)
    im = im[..., :3].astype(np.float64) / 255.0
    if scale != 1.0:
        im = transform.rescale(im, scale, channel_axis=-1, anti_aliasing=True)
    return np.clip(im, 0, 1)


def generate_query(reference_path, x0: int, y0: int, width: int, height: int,
                   query_path) -> dict:
    """Save a plain crop of an 8-bit RGB reference as PNG plus a JSON sidecar.

    Coordinates are integer pixel offsets from the reference's upper-left
    corner. The window is reference[y0:y0+height, x0:x0+width]; centres use
    pixel-edge coordinates (x0 + width/2, y0 + height/2), not pixel indices.
    The sidecar is evaluation-only ground truth. No segmentation, labels or
    georeferenced raster are constructed or passed to localization here.

    Returns the same metadata saved in query_path.with_suffix('.json').
    Existing output files and the reference image are never overwritten.
    """
    values = []
    for name, value in (("x0", x0), ("y0", y0), ("width", width), ("height", height)):
        if isinstance(value, (bool, np.bool_)):
            raise ValueError(f"{name} must be an integer pixel value")
        try:
            values.append(index(value))
        except TypeError as exc:
            raise ValueError(f"{name} must be an integer pixel value") from exc
    x0, y0, width, height = values
    if x0 < 0 or y0 < 0 or width <= 0 or height <= 0:
        raise ValueError("crop offsets must be non-negative and dimensions positive")

    output = Path(query_path)
    if output.suffix.lower() != ".png":
        raise ValueError("query_path must end in .png for lossless RGB output")
    if output.resolve() == Path(reference_path).resolve():
        raise ValueError("query_path must differ from the reference image")
    sidecar = output.with_suffix(".json")
    for path in (output, sidecar):
        if path.exists():
            raise FileExistsError(f"output already exists: {path}")

    rgb = load_rgb(str(reference_path))
    h, w = rgb.shape[:2]
    if x0 + width > w or y0 + height > h:
        raise ValueError(f"crop extends outside the {w} x {h} pixel reference")
    crop = np.rint(rgb[y0:y0 + height, x0:x0 + width] * 255).astype(np.uint8)
    metadata = {"x0": x0, "y0": y0, "width": width, "height": height,
                "center_x": x0 + width / 2.0, "center_y": y0 + height / 2.0}
    output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(crop).save(output, format="PNG")
    sidecar.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


def excess_green(rgb: np.ndarray) -> np.ndarray:
    s = rgb.sum(-1) + 1e-6
    r, g, b = rgb[..., 0] / s, rgb[..., 1] / s, rgb[..., 2] / s
    return 2 * g - r - b


def segment_rgb(rgb: np.ndarray, gsd: float, params: SegmentationParams = SegmentationParams(),
                origin=(0.0, 0.0)) -> SegmentedImage:
    px = lambda m: max(1, int(round(m / gsd)))                 # metres -> pixels
    area_px = lambda m2: max(1, int(round(m2 / gsd ** 2)))
    fs = params.feature_sigma_m / gsd
    exg = ndi.gaussian_filter(excess_green(rgb), fs)
    # vegetation feature for occupancy: CIELAB greenness v = -a*.  On pale
    # grey-green mangrove crowns ExG is small (~0.2) while -a* still separates
    # them cleanly from brown/grey water (-a* < 0).
    if params.veg_feature == "hsv":
        hsv_s = color.rgb2hsv(ndi.gaussian_filter(rgb, (fs, fs, 0)))
        hdeg, sat = hsv_s[..., 0] * 360.0, hsv_s[..., 1]
        h0, h1 = params.hsv_hue_deg
        sig = lambda z: 1.0 / (1.0 + np.exp(-z))
        Phi_hsv = (sig((sat - params.hsv_s_min) / params.hsv_soft_s)
                   * sig((hdeg - h0) / params.hsv_soft_hue_deg)
                   * sig((h1 - hdeg) / params.hsv_soft_hue_deg))
        v, t = Phi_hsv, 0.5                     # canopy = {Phi > 1/2}
    elif params.veg_feature == "lab":
        v = ndi.gaussian_filter(-color.rgb2lab(rgb)[..., 1], fs)
        t = float(filters.threshold_otsu(v)) if params.veg_threshold is None else float(params.veg_threshold)
    else:
        raise ValueError("veg_feature must be 'lab' or 'hsv'")

    # photometric field g: ExG mapped to [0, 1] by a FIXED affine map (bounded, M = 1),
    # so that g does not depend on the image extent (query vs reference).
    G = np.clip(exg, 0, params.g_max_exg) / params.g_max_exg
    # soft occupancy (no thresholding needed by SABD, Sec. 5.2)
    Phi = v if params.veg_feature == "hsv" else 1.0 / (1.0 + np.exp(-(v - t) / params.phi_softness))

    # binary canopy mask -> instance regions by marker-controlled watershed [18]
    canopy = v > t
    canopy = ndi.binary_opening(canopy, morphology.disk(px(params.open_radius_m)))
    canopy = _remove_small(canopy, area_px(params.min_crown_m2))
    canopy = ~_remove_small(~canopy, area_px(params.min_crown_m2))
    dist = ndi.distance_transform_edt(canopy) * gsd                # metres
    dist_s = ndi.gaussian_filter(dist, params.dist_sigma_m / gsd)
    peaks = morphology.h_maxima(dist_s, params.marker_h_m) & canopy
    md = params.marker_min_distance_m / gsd                         # min marker spacing (px)
    lab_peaks = measure.label(peaks)
    props = sorted(measure.regionprops(lab_peaks, intensity_image=dist_s),
                   key=lambda p: (-p.intensity_max, p.centroid))
    kept = []
    for p in props:
        c = np.array(p.centroid)
        if all(np.hypot(*(c - q)) >= md for q in kept):
            kept.append(c)
    markers = np.zeros(canopy.shape, np.int32)
    for i, c in enumerate(kept, 1):
        markers[int(round(c[0])), int(round(c[1]))] = i
    if params.region_mode == "components":
        labels = measure.label(canopy, connectivity=2).astype(np.int32)
    elif params.region_mode == "crowns":
        labels = segmentation.watershed(-dist_s, markers, mask=canopy).astype(np.int32)
    else:
        raise ValueError("region_mode must be 'crowns' or 'components'")

    # water / river region R: non-vegetation, water-like colour, largest component
    hsv = color.rgb2hsv(rgb)
    water = (~canopy) & (exg < params.water_max_exg) & (hsv[..., 1] < 0.45) & (hsv[..., 2] > 0.25)
    water = ndi.binary_opening(water, morphology.disk(px(params.water_open_m)))
    lab_w = measure.label(water)
    R = None
    if lab_w.max() > 0:
        sizes = np.bincount(lab_w.ravel())[1:]
        k = int(np.argmax(sizes)) + 1
        if sizes[k - 1] >= params.water_min_frac * water.size:
            R = ~_remove_small(~(lab_w == k), area_px(params.water_hole_m2))

    raster = GeoRaster(G=G, Phi=Phi, gsd=gsd, origin=origin, labels=labels, water=R)
    return SegmentedImage(raster, rgb, exg, canopy, R, t)
