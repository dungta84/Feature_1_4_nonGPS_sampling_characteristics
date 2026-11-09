"""Post-freeze, GT-assisted diagnostics; never used to select predictions."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np

from .common import PROJECT, contained, read_json, write_csv, write_json
from . import m2_io


def nearest_distances(targets, reference):
    targets, reference = np.asarray(targets, dtype=float), np.asarray(reference, dtype=float)
    if (targets.ndim != 2 or targets.shape[1] != 2 or reference.ndim != 2
            or reference.shape[1] != 2 or not len(reference)
            or not np.isfinite(targets).all() or not np.isfinite(reference).all()):
        raise ValueError('Finite projected Nx2 targets and nonempty reference required')
    distances = np.linalg.norm(targets[:, None, :]-reference[None, :, :], axis=2)
    indices = np.argmin(distances, axis=1)
    return distances[np.arange(len(targets)), indices], indices


def create(folder, run, plan, joined, rows):
    database = contained(plan['database'])
    with np.load(database/'reference_descriptors.npz', allow_pickle=False) as data:
        reference_en = data['utm']
        reference_ids = data['vertex_ids']
        reference_zero = np.count_nonzero(np.all(data['S'] == 0, axis=1))
    m1 = PROJECT/'outputs/milestone_1'
    all_vertices = m2_io.rows(m1/'geo'/plan['m2_config']['m1_run_id']/'retained_vertices_utm.csv')
    all_en = np.array([[float(v['easting_m']), float(v['northing_m'])] for v in all_vertices])
    targets = np.array([[float(q['easting_m']), float(q['northing_m'])] for _, q in joined])
    eligible_distance, eligible_index = nearest_distances(targets, reference_en)
    geometric_distance, geometric_index = nearest_distances(targets, all_en)
    coverage, geometry = [], []
    for i, ((record, _), evaluated) in enumerate(zip(joined, rows)):
        coverage.append(dict(query_id=evaluated['query_id'], split=record['split'],
            nearest_geometric_vertex_id=all_vertices[int(geometric_index[i])]['vertex_id'],
            nearest_geometric_vertex_distance_m=float(geometric_distance[i]),
            nearest_eligible_vertex_id=str(reference_ids[eligible_index[i]]),
            nearest_eligible_vertex_distance_m=float(eligible_distance[i]),
            **{f'eligible_vertex_within_{t}m':bool(eligible_distance[i] <= t) for t in (10, 20, 50)},
            gt_assisted_diagnostic_only=True))
        child = run/'per_query'/record['query_id']
        diagnostic = read_json(child/'diagnostics.json') if (child/'diagnostics.json').exists() else {}
        zero_count = None
        if (child/'query_descriptors.npz').exists():
            with np.load(child/'query_descriptors.npz', allow_pickle=False) as data:
                zero_count = int(np.count_nonzero(np.all(data['S'] == 0, axis=1)))
        geometry.append(dict(query_id=evaluated['query_id'], matching_status=record['matching_status'],
            hull_count=diagnostic.get('hull_count'), raw_candidate_count=diagnostic.get('raw_candidate_count'),
            cc_cluster_count=diagnostic.get('query_cluster_count'), usable_descriptors=record['query_candidate_count'],
            zero_descriptors=zero_count, support_exclusions=len(diagnostic.get('support_exclusions', [])),
            proxy_error_m=evaluated['proxy_error_m'], exact_minimum_tie_count=record['exact_minimum_tie_count']))
    write_csv(folder/'diagnostics/candidate_coverage.csv', coverage, list(coverage[0]))
    write_csv(folder/'diagnostics/query_geometry.csv', geometry, list(geometry[0]))
    summaries = {}
    for name, distances in (('all_geometric_vertices', geometric_distance), ('descriptor_eligible_vertices', eligible_distance)):
        summaries[name] = dict(reference_count=len(all_en) if name == 'all_geometric_vertices' else len(reference_en),
            median_nearest_distance_m=float(np.median(distances)),
            coverage_at_m={str(t):dict(count=int(np.count_nonzero(distances <= t)), denominator=len(targets),
                fraction=float(np.mean(distances <= t))) for t in (10, 20, 50)})
    summary = dict(schema='hcmut_m3_post_prediction_diagnostics_v1',
        interpretation='GT-assisted reference-position availability upper bound, not an inference result',
        **summaries, reference_zero_descriptors=int(reference_zero),
        matching_status_counts=dict(Counter(r['matching_status'] for r in rows)),
        queries_with_at_most_three_usable_descriptors=sum(r['usable_descriptors'] <= 3 for r in geometry),
        queries_with_zero_descriptors=sum(bool(r['zero_descriptors']) for r in geometry),
        center_offset_error_separable=False,
        limitation='Unknown physical query scale and heading; no corrected query-center error decomposition')
    write_json(folder/'diagnostics/summary.json', summary)
    return summary
