"""Experiment-only A_i partition, in pixels: +x right, +y up, CCW angles."""
import numpy as np

R_EDGES = (0, 40, 80, 120, 160)
N_THETA = 16


def validate_parameters(r_edges=R_EDGES, n_theta=N_THETA):
    edges = np.asarray(r_edges, dtype=float)
    if (edges.ndim != 1 or len(edges) < 2 or not np.isfinite(edges).all()
            or edges[0] != 0 or np.any(np.diff(edges) <= 0)):
        raise ValueError("r_edges must start at zero and increase strictly, all finite")
    if isinstance(n_theta, bool) or not isinstance(n_theta, (int, np.integer)) or n_theta <= 0:
        raise ValueError("n_theta must be a positive integer")
    return edges


def local_polar(x, y, center):
    """Broadcast pixel-coordinate points around (cx, cy); center has theta=0."""
    center = np.asarray(center, dtype=float)
    if center.shape != (2,) or not np.isfinite(center).all():
        raise ValueError("center must contain two finite pixel coordinates")
    x, y = np.broadcast_arrays(np.asarray(x, dtype=float), np.asarray(y, dtype=float))
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("point coordinates must be finite")
    dx, dy = x - center[0], y - center[1]
    # Modulo may round a tiny negative angle to exactly 2*pi in float64.
    theta = np.minimum(np.mod(np.arctan2(dy, dx), 2 * np.pi), np.nextafter(2 * np.pi, 0))
    return np.hypot(dx, dy), theta


def assign_bins(x, y, center, r_edges=R_EDGES, n_theta=N_THETA):
    """Return ring, sector, cell arrays; all three are -1 outside r < R.

    Intervals are half-open, no snapping/tolerance; cell = ring*n_theta+sector.
    The singular center belongs to ring 0, sector 0 by convention.
    """
    edges = validate_parameters(r_edges, n_theta)
    radius, theta = local_polar(x, y, center)
    inside = radius < edges[-1]
    ring = np.where(inside, np.searchsorted(edges, radius, side="right") - 1, -1)
    sector = np.where(inside, np.minimum((theta / (2 * np.pi / n_theta)).astype(int), n_theta - 1), -1)
    cell = np.where(inside, ring * n_theta + sector, -1)
    return ring.astype(np.int32), sector.astype(np.int32), cell.astype(np.int32)


def partition_labels(shape, center, r_edges=R_EDGES, n_theta=N_THETA):
    """H x W labels: pixel [row,col] center=(col+.5, H-row-.5).

    The sampled domain is the disk intersected with the rectangular RGB extent.
    """
    if len(shape) != 2 or any(isinstance(v, bool) or not isinstance(v, (int, np.integer)) or v <= 0 for v in shape):
        raise ValueError("shape must be two positive integers")
    h, w = shape
    return assign_bins(np.arange(w)[None, :] + .5,
                       h - np.arange(h)[:, None] - .5, center, r_edges, n_theta)[2]


def validate_partition(labels, center, r_edges=R_EDGES, n_theta=N_THETA):
    """Independently count memberships using interval predicates, not label IDs."""
    edges = validate_parameters(r_edges, n_theta)
    h, w = labels.shape
    radius, theta = local_polar(np.arange(w)[None, :] + .5,
                               h - np.arange(h)[:, None] - .5, center)
    memberships = np.zeros(labels.shape, dtype=np.uint16)
    mismatches = 0
    counts = []
    for ring in range(len(edges) - 1):
        for sector in range(n_theta):
            mask = ((radius >= edges[ring]) & (radius < edges[ring + 1])
                    & (theta >= sector * (2 * np.pi / n_theta))
                    & (theta < (sector + 1) * (2 * np.pi / n_theta)))
            memberships += mask
            counts.append(int(mask.sum()))
            mismatches += int(np.count_nonzero(mask & (labels != ring * n_theta + sector)))
    inside = radius < edges[-1]
    result = dict(cell_count=len(counts), nonempty_cell_count=sum(c > 0 for c in counts),
                  inside_pixels=int(inside.sum()), outside_pixels=int((~inside).sum()),
                  unassigned_inside=int(np.count_nonzero(inside & (labels < 0))),
                  invalid_inside=int(np.count_nonzero(inside & ((labels < 0) | (labels >= len(counts))))),
                  assigned_outside=int(np.count_nonzero((~inside) & (labels != -1))),
                  overlap_pixels=int(np.count_nonzero(memberships > 1)),
                  membership_errors=int(np.count_nonzero(memberships != inside.astype(int))),
                  label_mismatches=mismatches)
    result['passed'] = all(result[k] == 0 for k in (
        'unassigned_inside', 'invalid_inside', 'assigned_outside', 'overlap_pixels',
        'membership_errors', 'label_mismatches'))
    return result, counts
