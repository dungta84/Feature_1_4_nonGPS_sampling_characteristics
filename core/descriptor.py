"""Raw two-block integrals over the existing Phase 06 pixel-center partition.

Coordinates: lower-left image corner is (0,0), +y up; pixel [row,col]
has center (col+.5, H-row-.5). This is NOT a row/column index API.
"""
import numpy as np

from core.bins import N_THETA, R_EDGES, assign_bins, validate_parameters


def descriptor_samples(candidate_xy, occupancy, appearance,
                       ring_boundaries=R_EDGES, num_sectors=N_THETA,
                       pixel_area=1.0):
    """Return (cell IDs, Phi, g) in a clipped ROI, and the number of cells.

    Only the bounding ROI is converted to float64 and checked for finite,
    valid field values. No binarization, normalization, resampling, heading
    alignment, Voronoi labels or fractional pixel coverage is used.
    """
    edges = validate_parameters(ring_boundaries, num_sectors)
    center = np.asarray(candidate_xy, dtype=np.float64)
    if center.shape != (2,) or not np.isfinite(center).all():
        raise ValueError('candidate_xy must contain two finite coordinates')
    if (not np.isscalar(pixel_area) or isinstance(pixel_area, (bool, np.bool_))
            or not np.isfinite(pixel_area) or pixel_area <= 0):
        raise ValueError('pixel_area must be finite and positive')
    phi, g = np.asarray(occupancy), np.asarray(appearance)
    if phi.ndim != 2 or phi.shape != g.shape or min(phi.shape) <= 0:
        raise ValueError('occupancy and appearance must be matching nonempty H x W arrays')
    h, w = phi.shape
    cx, cy = center
    radius = edges[-1]
    # Broad conservative bounds; assign_bins enforces the exact half-open disk.
    def bounds(value, limit):
        return int(np.clip(np.floor(value-radius), 0, limit)), int(np.clip(np.ceil(value+radius), 0, limit))
    c0, c1 = bounds(cx, w)
    r0, r1 = bounds(h-cy, h)
    roi_phi = np.asarray(phi[r0:r1, c0:c1], dtype=np.float64)
    roi_g = np.asarray(g[r0:r1, c0:c1], dtype=np.float64)
    if (not np.isfinite(roi_phi).all() or np.any((roi_phi < 0) | (roi_phi > 1))
            or not np.isfinite(roi_g).all()):
        raise ValueError('ROI occupancy must be finite in [0,1]; appearance must be finite')
    cells = assign_bins(np.arange(c0, c1)[None, :] + .5,
                        h - np.arange(r0, r1)[:, None] - .5,
                        center, edges, num_sectors)[2]
    inside = cells >= 0
    return cells[inside], roi_phi[inside], roi_g[inside], (len(edges)-1)*num_sectors


def compute_integral_descriptor(candidate_xy, occupancy, appearance,
                                ring_boundaries=R_EDGES, num_sectors=N_THETA,
                                pixel_area=1.0):
    """Return float64 (W_geom, W_app, S=[W_geom,W_app]), without normalization.

    Half-open rings/sectors use ring-major ordering. Default output dimensions
    are 64, 64, 128. Outside-image pixels contribute nothing. pixel_area=1
    yields pixel-area units; supply GSD**2 explicitly for square metres.
    Appearance may be signed; the experiment's grayscale field is nonnegative.
    """
    cells, phi, g, count = descriptor_samples(
        candidate_xy, occupancy, appearance, ring_boundaries, num_sectors, pixel_area)
    with np.errstate(over='raise', invalid='raise'):
        geom = np.bincount(cells, weights=phi*pixel_area, minlength=count).astype(np.float64, copy=False)
        app = np.bincount(cells, weights=g*phi*pixel_area, minlength=count).astype(np.float64, copy=False)
    if not np.isfinite(geom).all() or not np.isfinite(app).all():
        raise ValueError('Descriptor overflowed float64')
    return geom, app, np.concatenate((geom, app))
