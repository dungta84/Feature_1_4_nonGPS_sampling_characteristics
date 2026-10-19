"""Raw block weighted Euclidean distances; weights must be supplied explicitly."""
import numpy as np
from experiments.algorithm_1.common import compatible_configs


def weighted_distances(query, reference, *, lambda_g, lambda_a, query_config, reference_config):
    if not compatible_configs(query_config, reference_config):
        raise ValueError('Reference/query configuration mismatch')
    if any(isinstance(v, (bool, np.bool_)) or not np.isscalar(v)
           or not np.isfinite(v) or v <= 0 for v in (lambda_g, lambda_a)):
        raise ValueError('Explicit finite positive block weights required')
    for blocks in (query, reference):
        for key in ('W_geom', 'W_app'):
            a = np.asarray(blocks[key])
            if a.ndim != 2 or a.shape[1] != 64 or a.dtype.kind not in 'fiu' or not np.isfinite(a).all():
                raise ValueError('Invalid descriptor block')
        if blocks['W_geom'].shape != blocks['W_app'].shape:
            raise ValueError('Block lengths disagree')
    with np.errstate(over='raise', invalid='raise'):
        squared = sum(weight*np.sum((np.asarray(query[key], dtype=np.float64)[:, None, :]
                                    -np.asarray(reference[key], dtype=np.float64)[None, :, :])**2, axis=-1)
                      for key, weight in (('W_geom', lambda_g), ('W_app', lambda_a)))
        return np.sqrt(squared)


def rank_candidates(query, reference, *, query_ids, reference_ids, lambda_g, lambda_a,
                    query_config, reference_config, top_k=5):
    """Exhaustive Algorithm 1 argmin; exact ties use query ID then reference ID.

    Rows retain their original NPZ mapping. Empty, correctly shaped blocks are
    supported. A minimum is a retrieval result, not a calibrated correctness test.
    """
    if isinstance(top_k, (bool, np.bool_)) or not isinstance(top_k, (int, np.integer)) or top_k < 1:
        raise ValueError('top_k must be a positive integer')
    distances = weighted_distances(query, reference, lambda_g=lambda_g, lambda_a=lambda_a,
                                  query_config=query_config, reference_config=reference_config)
    ids = []
    for values, count in zip((query_ids, reference_ids), distances.shape):
        values = np.asarray(values)
        if (values.shape != (count,) or values.dtype.kind not in 'iu'
                or (values < 0).any() or len(set(values.tolist())) != count):
            raise ValueError('Candidate IDs must be unique nonnegative integers matching descriptor rows')
        ids.append(values)
    qids, rids = ids

    def record(q, r):
        return dict(query_row=int(q), reference_row=int(r), query_id=int(qids[q]),
                    reference_id=int(rids[r]), distance=float(distances[q, r]))

    qi, ri = np.indices(distances.shape)
    order = np.lexsort((rids[ri.ravel()], qids[qi.ravel()], distances.ravel()))
    pairs = [record(qi.ravel()[i], ri.ravel()[i]) for i in order]
    per_query = []
    for q in np.argsort(qids):
        ordered = np.lexsort((rids, distances[q]))
        per_query.append(dict(query_id=int(qids[q]), query_row=int(q),
                              top_matches=[record(q, r) for r in ordered[:top_k]]))
    winner = pairs[0] if pairs else None
    runner_up = pairs[1] if len(pairs) > 1 else None
    tied = [p for p in pairs if p['distance'] == winner['distance']] if winner else []
    status = ('no_query_candidates' if not len(qids) else 'empty_reference' if not len(rids)
              else 'ambiguous' if len(tied) > 1 else 'matched')
    return dict(status=status, distances=distances, pairs=pairs, per_query=per_query,
                winner=winner, runner_up=runner_up, minimum_tie_count=len(tied),
                tied_minima=tied, top_k=int(top_k),
                distance_gap=(runner_up['distance']-winner['distance']) if runner_up else None,
                tie_policy='exact distance equality; query ID, then reference ID',
                acceptance_threshold=None)
