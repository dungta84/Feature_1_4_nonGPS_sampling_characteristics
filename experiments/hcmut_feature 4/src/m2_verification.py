"""Read-only validation of saved M2 predictions, geometry and descriptor bundles."""
from __future__ import annotations

import json
from pathlib import Path
import time

import numpy as np

from .common import contained, read_json, sha, write_json
from . import m2_io as io
from .m2_query import rank, present_matches, position_contract


def verify(database, pilot, cfg):
    started = time.perf_counter()
    database, pilot = contained(database), contained(pilot)
    database_provenance = io.verify_manifest(database, allow_adapter_drift=True)
    pilot_provenance = io.verify_manifest(pilot, allow_adapter_drift=True)
    schema = read_json(database/'descriptor_schema.json')
    upstream = io.m1_inputs(cfg)
    original = io.rows(upstream['vertices'])
    ledger = io.rows(database/'reference_candidates.csv')
    if {r['vertex_id'] for r in ledger} != {r['vertex_id'] for r in original} or len(ledger) != len(original):
        raise ValueError('M1 vertex accounting failed')
    with np.load(database/'reference_descriptors.npz', allow_pickle=False) as source:
        reference = {k: source[k] for k in source.files}
    include = [r for r in ledger if r['descriptor_status'] == 'included']
    if [r['vertex_id'] for r in include] != reference['vertex_ids'].tolist():
        raise ValueError('NPZ/index ID mapping failed')
    if any(not r['descriptor_reason'] for r in ledger if r['descriptor_status'] == 'excluded'):
        raise ValueError('Missing exclusion reason')
    if not np.array_equal(reference['S'], np.c_[reference['W_geom'], reference['W_app']]):
        raise ValueError('Invalid S block mapping')
    affine = schema['frame']['analysis_affine']
    h = schema['frame']['size_wh'][1]
    x, v = reference['centers_px'][:, 0], h-reference['centers_px'][:, 1]
    expected = np.c_[affine[0]*x+affine[1]*v+affine[2], affine[3]*x+affine[4]*v+affine[5]]
    np.testing.assert_allclose(reference['utm'], expected, atol=1e-8, rtol=0)
    predictions = [json.loads(line) for line in (pilot/'predictions.jsonl').read_text(encoding='utf-8').splitlines()]
    verified = []
    db_hash = sha(database/'manifest.json')
    for record in predictions:
        child = pilot/'per_query'/record['query_id']
        diag = read_json(child/'diagnostics.json')
        if diag['reference_manifest_sha256'] != db_hash or record['reference_manifest_sha256'] != db_hash:
            raise ValueError('Wrong reference database used')
        if diag['ground_truth_read'] or diag['GPS_used'] or record['ground_truth_read'] or record['GPS_used']:
            raise ValueError('Forbidden metadata flag')
        if sha(record['query_path']) != record['query_sha256']:
            raise ValueError('Original query bytes changed')
        with np.load(child/'query_descriptors.npz', allow_pickle=False) as source:
            arrays = {k: source[k] for k in source.files}
        repeat = rank(arrays, reference, schema, cfg)
        matches = present_matches(repeat, arrays, reference, diag['frame'])
        if matches != record['top_matches']:
            raise ValueError('Saved top matches cannot be reproduced')
        if not diag['frame']['center_model_identifiable'] and record['estimated_query_center_utm'] is not None:
            raise ValueError('Invented center from unknown geometry')
        if record['matching_status'] == 'ambiguous' and record['estimated_query_center_utm'] is not None:
            raise ValueError('Invented center from ambiguous correspondence')
        if record.get('prediction_schema') == 'hcmut_m2_prediction_v2':
            expected_contract = position_contract(dict(record))
            keys = ('predicted_candidate_position', 'estimated_query_center', 'coordinate_reference_system',
                    'position_order', 'candidate_position_status', 'evaluation_error_semantics',
                    'proxy_localization_error_m', 'evaluation_performed')
            if any(record.get(k) != expected_contract[k] for k in keys):
                raise ValueError('Invalid candidate/center proxy evaluation contract')
        verified.append(dict(query_id=record['query_id'], status=record['status'],
            descriptor_count=len(arrays['candidate_ids']), deterministic_replay=True,
            prediction_schema=record.get('prediction_schema','legacy_m2_candidate_fields'),
            query_pipeline_reused=diag['query_pipeline_reused'], independent_spot_checks=len(diag['query_descriptor_spot_check_max_errors'])))
    report = dict(status='passed', m1_vertex_count=len(original), accounted_vertex_count=len(ledger),
        reference_descriptor_count=len(reference['candidate_ids']), excluded_count=len(ledger)-len(include),
        full_reference_gvd_recomputed=False, reference_database_rebuilt=False,
        query_checks=verified, query_count=len(predictions),
        query_center_count=sum(p['estimated_query_center_utm'] is not None for p in predictions),
        center_model='tested conditional north-up planar correspondence; unavailable without independent query geometry',
        ground_truth_read=False, GPS_used=False, elapsed_seconds=time.perf_counter()-started,
        descriptor_spot_checks=read_json(database/'summary.json')['independent_spot_checks'],
        input_adapter_source_changes={'database':database_provenance['adapter_source_changes'],
                                      'pilot':pilot_provenance['adapter_source_changes']},
        reference_manifest_sha256=db_hash, pilot_manifest_sha256=sha(pilot/'manifest.json'),
        scientific_localization_success_established=False, milestone_3_executed=False)
    folder = io.fresh('m2_verification')
    write_json(folder/'verification.json', report)
    io.manifest(folder, inputs={str(database/'manifest.json'):db_hash,
        str(pilot/'manifest.json'):sha(pilot/'manifest.json')}, sources=io.source_hashes())
    print('M2_VERIFICATION', folder, flush=True)
    print(report, flush=True)
    return report
