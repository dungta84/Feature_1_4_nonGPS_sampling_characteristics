"""Audit selected outputs against source hashes and direct Phi/g integrals."""
from datetime import datetime, timedelta, timezone
import json

import numpy as np

from experiments.algorithm_1.phase_06_descriptor.code.bins import partition_labels
from experiments.algorithm_1.phase_06_descriptor.code.run_integral_descriptor import load_source
from .organize_approved_flow import ROOT, TESTING, digest, read, write


def validate():
    flow = read(TESTING/'APPROVED_FLOW.json')
    relocation = read(ROOT/flow['archive_manifest'])
    for entry in relocation['relocated_files']:
        assert not (ROOT/entry['source']).exists(), entry['source']
        assert digest(ROOT/entry['target']) == entry['sha256'], entry['target']
    for entry in relocation['copied_artifacts']:
        assert digest(ROOT/entry['target']) == entry['sha256'], entry['target']
        assert digest(ROOT/entry['source']) == entry.get('source_sha256', entry['sha256'])
    runs = {int(k): ROOT/v for k,v in flow['phase_runs'].items()}
    for phase in TESTING.glob('phase_*'):
        for kind in ('runs', 'results'):
            parent = phase/kind
            if parent.exists():
                visible = [p for p in parent.iterdir() if p.is_dir() and p.name != 'trials']
                expected = [p for p in runs.values() if p.parent == parent]
                assert set(visible) == set(expected), f'Unexpected output outside trials: {parent}'
    p3, p5, p6 = runs[3], runs[5], runs[6]
    original = read(p3/'geometry/original.geojson')['features']
    hulls = read(p3/'geometry/hulls.geojson')['features']
    assert len(original) == len(hulls) == 106
    assert {f['properties']['region_id'] for f in original} == {f['properties']['region_id'] for f in hulls}
    with np.load(p3/'geometry/labels.npz', allow_pickle=False) as labels:
        assert set(labels.files) == {'original_labels', 'separated_labels'}
        source = ROOT/next(r['source'] for r in relocation['copied_artifacts']
                           if r['target'] == (p3/'geometry/labels.npz').relative_to(ROOT).as_posix())
        with np.load(source, allow_pickle=False) as saved:
            for key in labels.files:
                np.testing.assert_array_equal(labels[key], saved[key])
    raw = read(p5/'metrics/raw_candidates.json')
    cfg = dict(source_run=p5.relative_to(ROOT).as_posix(), tau_s_px=80)
    rgb, candidates, gsd, hashes = load_source(cfg)
    assert len(raw) == 171 and len(candidates) == 21
    raw_lookup = {r['index']: r for r in raw}
    for r in candidates:
        p = r['source_properties']
        assert all(p[k] == raw_lookup[r['candidate_id']][k] for k in ('x_m', 'y_m', 'active_region_ids'))
    ids = np.load(p6/'descriptors/candidate_ids.npy', allow_pickle=False)
    assert ids.tolist() == [r['candidate_id'] for r in candidates]
    assert [p.name for p in (p6/'descriptors').iterdir() if p.is_dir()] == ['R80']
    with np.load(p6/'fields/paper_example_fields.npz', allow_pickle=False) as fields:
        phi, g = fields['Phi'], fields['g']
    red, green, blue = np.moveaxis(rgb.astype(np.float64), -1, 0)
    np.testing.assert_array_equal(phi, np.clip((2*green-red-blue-5)/87, 0, 1))
    np.testing.assert_array_equal(g, (.299*red+.587*green+.114*blue)/255)
    with np.load(p6/'descriptors/R80/blocks.npz', allow_pickle=False) as block:
        geom, app, s = block['W_geom'], block['W_app'], block['S']
        np.testing.assert_array_equal(block['candidate_ids'], ids)
        np.testing.assert_array_equal(block['ring_boundaries'], [0,20,40,60,80])
    assert geom.shape == app.shape == (21,64) and s.shape == (21,128)
    assert geom.dtype == app.dtype == s.dtype == np.float64
    np.testing.assert_array_equal(s, np.concatenate([geom, app], axis=1))
    cells = read(p6/'descriptors/R80/cells_and_integrals.json')
    max_error = 0.
    for i, r in enumerate(candidates):
        labels = partition_labels(phi.shape, r['center_px'], [0,20,40,60,80], 16)
        a = np.array([phi[labels == j].sum() for j in range(64)])
        b = np.array([(g[labels == j]*phi[labels == j]).sum() for j in range(64)])
        np.testing.assert_allclose(geom[i], a, rtol=1e-12, atol=1e-9)
        np.testing.assert_allclose(app[i], b, rtol=1e-12, atol=1e-9)
        assert cells[i]['candidate_id'] == int(ids[i])
        np.testing.assert_array_equal(cells[i]['S'], s[i])
        np.testing.assert_array_equal(cells[i]['W_geom'], geom[i])
        np.testing.assert_array_equal(cells[i]['W_app'], app[i])
        np.testing.assert_array_equal(cells[i]['pixel_counts'], np.bincount(labels[labels >= 0], minlength=64))
        max_error = max(max_error, float(abs(geom[i]-a).max()), float(abs(app[i]-b).max()))
    for p, value in hashes.items():
        assert digest(ROOT/p) == value
    return dict(passed=True, flow_id=flow['flow_id'], region_count=106, raw_candidates=171,
                medoids=21, W_geom_shape=list(geom.shape), W_app_shape=list(app.shape), S_shape=list(s.shape),
                moved_files_verified=len(relocation['relocated_files']), copies_verified=len(relocation['copied_artifacts']),
                maximum_integral_error=max_error, rtol=1e-12, atol=1e-9, gsd_m_per_px=gsd,
                pixel_area=1, normalized=False)


def main():
    folder = TESTING/'phase_06_descriptor/runs/trials'/datetime.now(timezone(timedelta(hours=7))).strftime(
        'run_%Y%m%d_%H%M%S_%f_flow_audit')
    result = validate()
    write(folder/'summary.json', result)
    print(json.dumps(result, indent=2))
    print(f'Audit: {folder}')


if __name__ == '__main__':
    main()
