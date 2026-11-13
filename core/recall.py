"""Top-k retrieval for large reference databases and image-level Recall@K.

`core.matching.rank_candidates` ranks every (query, reference) pair and stays the
reference for frozen runs. These helpers return only what a recall study needs.
"""
import numpy as np
from core.common import compatible_configs

BLOCKS = ('W_geom', 'W_app')


def _blocks(values):
    arrays = {key: np.asarray(values[key], dtype=np.float64) for key in BLOCKS}
    if (any(a.ndim != 2 or a.shape[1] != 64 or not np.isfinite(a).all() for a in arrays.values())
            or arrays['W_geom'].shape != arrays['W_app'].shape):
        raise ValueError('Invalid descriptor block')
    return arrays


def top_matches(query, reference, *, lambda_g, lambda_a, query_config, reference_config,
                top_k=5, margin=8, chunk=256):
    """Return (reference_rows, distances), each (Q, min(top_k, R)), nearest first.

    Candidates come from the ||a||^2 + ||b||^2 - 2ab expansion, then their distances
    are recomputed with the same subtraction as `weighted_distances`, so returned
    values equal that function's. Equal distances are ordered by reference row.
    """
    if not compatible_configs(query_config, reference_config):
        raise ValueError('Reference/query configuration mismatch')
    weights = dict(W_geom=lambda_g, W_app=lambda_a)
    if any(isinstance(v, (bool, np.bool_)) or not np.isscalar(v) or not np.isfinite(v) or v <= 0
           for v in weights.values()):
        raise ValueError('Explicit finite positive block weights required')
    if isinstance(top_k, (bool, np.bool_)) or not isinstance(top_k, (int, np.integer)) or top_k < 1:
        raise ValueError('top_k must be a positive integer')
    q, r = _blocks(query), _blocks(reference)
    count, size = len(q['W_geom']), len(r['W_geom'])
    keep = min(top_k, size)
    # shortcut: pairs closer than the expansion's rounding error (~1e-12 relative) to the
    # top_k cut are only protected by `margin` extra candidates; raise it for tie-heavy data.
    shortlist = min(size, keep+margin)
    rows = np.empty((count, keep), dtype=np.int64)
    distances = np.empty((count, keep))
    norms = sum(weights[k]*np.einsum('ij,ij->i', r[k], r[k]) for k in BLOCKS)
    for start in range(0, count if keep else 0, chunk):
        part = slice(start, start+chunk)
        approximate = norms[None, :]-2*sum(weights[k]*(q[k][part] @ r[k].T) for k in BLOCKS)
        picked = (np.argpartition(approximate, shortlist-1, axis=1)[:, :shortlist]
                  if shortlist < size else np.tile(np.arange(size), (approximate.shape[0], 1)))
        picked.sort(axis=1)
        exact = np.sqrt(sum(weights[k]*np.sum((q[k][part][:, None, :]-r[k][picked])**2, axis=-1)
                            for k in BLOCKS))
        order = np.argsort(exact, axis=1, kind='stable')[:, :keep]
        rows[part] = np.take_along_axis(picked, order, axis=1)
        distances[part] = np.take_along_axis(exact, order, axis=1)
    return rows, distances


def distinct_ranked(positions, distances, min_separation, limit):
    """Indices of up to `limit` predictions, best first, pairwise farther than `min_separation`.

    Use it to turn many vertex matches of one query image (all vertices, all rotations)
    into K different predicted locations. Equal distances keep input order.
    """
    positions = np.asarray(positions, dtype=float).reshape(-1, 2)
    distances = np.asarray(distances, dtype=float)
    if distances.shape != (len(positions),) or not np.isfinite(positions).all() or np.isnan(distances).any():
        raise ValueError('One finite position and one distance per prediction required')
    if min_separation < 0 or limit < 1:
        raise ValueError('min_separation must be >= 0 and limit >= 1')
    kept = []
    for index in np.argsort(distances, kind='stable'):
        if all(np.hypot(*(positions[index]-positions[other])) > min_separation for other in kept):
            kept.append(int(index))
            if len(kept) == limit:
                break
    return kept


def recall_at_k(errors, ks=(1, 5, 10), thresholds=(10, 20, 50)):
    """Image-level Recall@K.

    `errors` holds one sequence per query image: the localization error of each ranked
    prediction, best first, in the caller's unit. An empty sequence is a query without
    a prediction and counts as a miss. A query is a hit at (K, threshold) when any of
    its first K errors is <= threshold. Returns counts and fractions per threshold and K.
    """
    ks, thresholds = [int(k) for k in ks], [float(t) for t in thresholds]
    if not ks or min(ks) < 1 or not thresholds or min(thresholds) < 0:
        raise ValueError('ks must be >= 1 and thresholds >= 0')
    best = np.full((len(errors), len(ks)), np.inf)
    for row, values in enumerate(errors):
        values = np.asarray(values, dtype=float).ravel()
        if np.isnan(values).any():
            raise ValueError('Errors must not be NaN; use inf or omit the prediction')
        for column, k in enumerate(ks):
            if values[:k].size:
                best[row, column] = values[:k].min()
    hits = {t: {k: int((best[:, c] <= t).sum()) for c, k in enumerate(ks)} for t in thresholds}
    total = len(errors)
    return dict(query_count=total, hits=hits,
                recall={t: {k: (n/total if total else float('nan')) for k, n in row.items()}
                        for t, row in hits.items()})


def sdm_at_k(distances, ks=(1, 3, 5, 10), scale=22.0):
    """Mean SDM@K (DenseUAV): rank-weighted exp(-d/scale) over each query's first K results.

    `distances` is (Q, >= max K): the distance from the query to each ranked result,
    best first, in the unit of `scale`. Rank i weighs K-i+1 and inf scores 0.
    The original degree-based form is scale = 1/5000.
    """
    d = np.asarray(distances, dtype=float)
    ks = [int(k) for k in ks]
    if (d.ndim != 2 or not len(d) or not ks or min(ks) < 1 or max(ks) > d.shape[1]
            or not scale > 0 or np.isnan(d).any() or (d < 0).any()):
        raise ValueError('Need (Q, >= max K) nonnegative distances, ks >= 1 and a positive scale')
    score = np.exp(-d/scale)
    return {k: float((score[:, :k] @ np.arange(k, 0, -1)).mean() / (k*(k+1)/2)) for k in ks}
