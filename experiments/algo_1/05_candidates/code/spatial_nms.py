"""Experimental geometric-priority Spatial NMS, without descriptor information.

Greedy suppression is O(N^2) worst-case after O(N log N) ordering, with O(N)
working memory. Distance vectors are one-dimensional, never an N x N matrix.
"""
from numbers import Integral

import numpy as np


def _validate_records(records):
    seen = set()
    for r in records:
        ident = r['index']
        if isinstance(ident, bool) or not isinstance(ident, Integral) or ident in seen:
            raise ValueError('Candidate indices must be unique integers')
        seen.add(ident)
        if not np.isfinite([r['x_m'], r['y_m']]).all():
            raise ValueError('Candidate coordinates must be finite')
        if not np.isfinite(r['tie_residual_m']) or r['tie_residual_m'] < 0:
            raise ValueError('Residual must be finite and nonnegative')
        margin = r['fourth_site_margin_m']
        # +inf is meaningful if a validated geometry has only three sites.
        if np.isnan(margin) or margin < 0:
            raise ValueError('Fourth-site margin must be nonnegative, not NaN')
        if r.get('valid', True) is not True:
            raise ValueError('NMS requires geometrically valid candidates')


def priority_order(records, residual_tie_tolerance_m=0.0):
    """Rank by residual tiers, descending margin within tier, then original ID.

    Sort residuals ascending. Anchor each tier at its lowest residual; include
    successive values <= anchor+tolerance, then start another tier. Anchoring
    avoids nontransitive pairwise isclose comparisons and chaining of ties.
    A zero tolerance means only exactly equal residuals share a tier.
    Returned records are the original objects; inputs are never modified.
    """
    if not np.isfinite(residual_tie_tolerance_m) or residual_tie_tolerance_m < 0:
        raise ValueError('Residual tie tolerance must be finite and nonnegative')
    _validate_records(records)
    ordered = sorted(records, key=lambda r: (r['tie_residual_m'], r['index']))
    ranked = []
    start = 0
    while start < len(ordered):
        anchor = ordered[start]['tie_residual_m']
        end = start + 1
        while end < len(ordered) and ordered[end]['tie_residual_m'] - anchor <= residual_tie_tolerance_m:
            end += 1
        ranked.extend(sorted(ordered[start:end], key=lambda r: (-r['fourth_site_margin_m'], r['index'])))
        start = end
    return ranked


def spatial_nms(records, threshold_px, gsd, residual_tie_tolerance_px=0.0):
    """Return retained original records and an assignment for every original ID.

    Suppress only distance_px < threshold_px; equality is retained. The first
    retained point to suppress a candidate owns its suppression record.
    GSD is metres/pixel, all input x/y and geometry-quality values are in metres.
    The tolerance changes ordering only, never the spatial suppression threshold.
    """
    if not np.isfinite(threshold_px) or threshold_px <= 0:
        raise ValueError('threshold_px must be finite and positive')
    if not np.isfinite(gsd) or gsd <= 0:
        raise ValueError('gsd must be finite and positive')
    if not np.isfinite(residual_tie_tolerance_px) or residual_tie_tolerance_px < 0:
        raise ValueError('Residual tie tolerance must be finite and nonnegative')
    ordered = priority_order(records, residual_tie_tolerance_px * gsd)
    if not ordered:
        return [], []
    xy = np.array([[r['x_m'], r['y_m']] for r in ordered], dtype=float) / gsd
    if not np.isfinite(xy).all():
        raise ValueError('Pixel coordinates overflow after GSD conversion')
    suppressed = np.zeros(len(ordered), dtype=bool)
    owners = np.full(len(ordered), -1, dtype=np.int64)
    distances = np.zeros(len(ordered), dtype=float)
    retained = []
    for i, record in enumerate(ordered):
        if suppressed[i]:
            continue
        retained.append(record)
        # Earlier points are already processed. Only suppress future, unowned rows.
        distance = np.hypot(xy[i+1:, 0] - xy[i, 0], xy[i+1:, 1] - xy[i, 1])
        victims = np.flatnonzero((distance < threshold_px) & ~suppressed[i+1:]) + i + 1
        suppressed[victims] = True
        owners[victims] = i
        distances[victims] = distance[victims-i-1]
    assignments = []
    for rank, record in enumerate(ordered):
        assignments.append(dict(record, retained=not bool(suppressed[rank]),
                                priority_rank=rank,
                                suppressed_by_index=ordered[owners[rank]]['index'] if suppressed[rank] else None,
                                suppression_distance_px=float(distances[rank]) if suppressed[rank] else None))
    return retained, sorted(assignments, key=lambda r: r['index'])
