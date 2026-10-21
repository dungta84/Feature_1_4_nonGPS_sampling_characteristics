"""Bounded-memory exact original distances, gallery aggregation and center output."""
from __future__ import annotations

from importlib import import_module

import numpy as np

from .georeference import PixelUTMTransform

weighted_distances = import_module('experiments.algo_1.07_matching.code.weighted_matching').weighted_distances
localize_match = import_module('experiments.algo_1.08_localization.code.localization').localize_match


def match_candidates(query, reference, frames, query_size_wh, descriptor_config, policy):
    """Exhaustive matching without storing every 64-component pair difference.

    Uses the existing weighted_distances operation in chunks; no dot-product
    distance shortcut, approximate search, normalization or geographic pruning.
    Minimum-pair ties use original query local ID then reference global ID.
    Each gallery score is its best pair. Exact global minimum ties are explicit
    primary failures; deterministic ranks are retained for diagnostics only.
    """
    nq, nr = len(query['local_candidate_ids']), len(reference['candidate_ids'])
    if len(set(query['local_candidate_ids'].tolist())) != nq:
        raise ValueError('Duplicate query local candidate IDs')
    if not nq or not nr:
        return dict(status='no_query_candidates' if not nq else 'empty_reference',
                    minimum_tie_count=0, ranked_galleries=[], prediction=None)
    best_distance = np.full(nr, np.inf)
    best_query = np.full(nr, -1, dtype=np.int64)
    query_order = np.argsort(query['local_candidate_ids'], kind='stable')
    global_minimum, tie_count = np.inf, 0
    for start in range(0, nq, policy['query_chunk']):
        qi = query_order[start:start+policy['query_chunk']]
        for r0 in range(0, nr, policy['reference_chunk']):
            r1 = min(nr, r0+policy['reference_chunk'])
            distances = weighted_distances(
                {key: query[key][qi] for key in ('W_geom', 'W_app')},
                {key: reference[key][r0:r1] for key in ('W_geom', 'W_app')},
                lambda_g=policy['lambda_g'], lambda_a=policy['lambda_a'],
                query_config=descriptor_config, reference_config=descriptor_config)
            minimum = float(distances.min())
            if minimum < global_minimum:
                global_minimum, tie_count = minimum, int(np.count_nonzero(distances == minimum))
            elif minimum == global_minimum:
                tie_count += int(np.count_nonzero(distances == minimum))
            winners = np.argmin(distances, axis=0)
            values = distances[winners, np.arange(r1-r0)]
            improve = values < best_distance[r0:r1]
            best_distance[r0:r1][improve] = values[improve]
            best_query[r0:r1][improve] = qi[winners[improve]]
    qids = query['local_candidate_ids'][best_query]
    ordering = np.lexsort((reference['candidate_ids'], qids, best_distance))
    representatives = {}
    for row in ordering:
        representatives.setdefault(str(reference['gallery_ids'][row]), int(row))
    ranked = []
    for gid, reference_row in representatives.items():
        qrow = int(best_query[reference_row])
        winner = dict(query_row=0, reference_row=0,
            query_id=int(query['local_candidate_ids'][qrow]),
            reference_id=int(reference['candidate_ids'][reference_row]),
            distance=float(best_distance[reference_row]))
        frame = frames[gid]
        localized = localize_match(winner, query['centers_px'][qrow:qrow+1],
            reference['centers_px'][reference_row:reference_row+1], list(query_size_wh), frame['image_size_wh'])
        center = PixelUTMTransform(tuple(frame['pixel_to_utm_affine'])).lower_left_to_utm(
            localized['image_center_extension']['reference_px_lower_left'], image_height=frame['image_size_wh'][1])
        ranked.append(dict(rank=len(ranked)+1, gallery_id=gid, distance=winner['distance'],
            query_local_candidate_id=winner['query_id'], reference_candidate_id=winner['reference_id'],
            reference_local_candidate_id=int(reference['local_candidate_ids'][reference_row]),
            reference_candidate_utm=reference['centers_utm'][reference_row].tolist(),
            query_candidate_px=query['centers_px'][qrow].tolist(),
            estimated_query_center_utm=center.tolist(), gallery_center_utm=frame['center_utm'],
            query_boundary_limited=bool(query['boundary_limited'][qrow]),
            reference_boundary_limited=bool(reference['boundary_limited'][reference_row])))
    status = 'ambiguous' if tie_count > 1 else 'matched'
    return dict(status=status, minimum_distance=global_minimum, minimum_tie_count=tie_count,
                ranked_galleries=ranked,
                prediction=ranked[0]['estimated_query_center_utm'] if status == 'matched' else None,
                tie_policy=policy['tie_policy'], gallery_score_definition=policy['gallery_ranking'],
                acceptance_threshold=None, matched_is_not_localization_success=True)
