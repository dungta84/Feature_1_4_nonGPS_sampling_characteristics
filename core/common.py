"""Shared I/O, fixed RGB fields and descriptor configuration for phases 01-07."""
import hashlib
import json
import os
import re
from pathlib import Path
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_SOURCE = ('experiments/algo_1/testing/05_candidates/runs/trials/'
                    'run_cc_medoid_convex_hull_no_edt')


def positive_values(values, name):
    if (not values or any(isinstance(v, (bool, np.bool_)) or not np.isscalar(v)
                         or not np.isfinite(v) or v <= 0 for v in values)
            or len(set(values)) != len(values)):
        raise ValueError(f'{name} must be distinct finite positive numbers')
    return [float(v) for v in values]


def descriptor_config(tau_s=60, radius=60):
    positive_values([tau_s], 'tau_s')
    positive_values([radius], 'radius')
    return dict(tau_s_px=float(tau_s), radius_px=float(radius),
                ring_edges_px=np.linspace(0, radius, 5).tolist(), sectors=16,
                pixel_area_px2=1, normalized=False,
                ordering='ring-major; CCW from +x; S=[W_geom,W_app]',
                pixel_centers='(col+.5,H-row-.5); lower-left origin; +y up',
                boundary='disk intersect image; half-open r<R; no snapping',
                Phi='clip((2G-R-B-5)/87,0,1)', g='(.299R+.587G+.114B)/255')


def validate_config(config):
    if not isinstance(config, dict) or 'tau_s_px' not in config or 'radius_px' not in config:
        raise ValueError('Missing descriptor configuration')
    if config != descriptor_config(config['tau_s_px'], config['radius_px']):
        raise ValueError('Unsupported or inconsistent descriptor configuration')
    return config


def compatible_configs(query, reference):
    """Tau is selection provenance; support/fields/order determine compatibility."""
    validate_config(query)
    validate_config(reference)
    return all(query[k] == reference[k] for k in query if k != 'tau_s_px')


def canonical_path(path, *, keep_timestamp=False):
    """Map saved pre-rename locations without changing historical artifact bytes."""
    value = str(path).replace('\\', '/')
    value = value.removeprefix('//?/')
    value = value.replace('experiments/algorithm_1', 'experiments/algo_1')
    value = re.sub(r'(?<=/)phase_(0[1-8]_[a-z_]+)', r'\1', value)
    if not keep_timestamp:
        value = re.sub(r'(?<=run_)\d{8}_\d{6}_\d{6}_?', '', value)
    # Saved absolute paths can refer to an older checkout location.
    marker = 'experiments/algo_1/'
    if marker in value and Path(value).is_absolute():
        value = str(ROOT / (marker + value.split(marker, 1)[1]))
    return Path(value).resolve()


def long_path(path):
    original = Path(str(path).removeprefix('\\\\?\\')).resolve()
    path = original
    if not original.exists():
        path = canonical_path(original)
        locations = ROOT/'experiments/algo_1/testing/CURRENT_OUTPUTS.json'
        if locations.is_file():
            entries = json.loads(locations.read_text(encoding='utf-8'))['outputs']
            for entry in sorted(entries, key=lambda row: len(row['source']), reverse=True):
                legacy_source = (ROOT/entry['source']).resolve()
                source = canonical_path(legacy_source)
                target = canonical_path(ROOT/entry['target'])
                testing = (ROOT/'experiments/algo_1/testing').resolve()
                if (not source.is_relative_to(testing) or not target.is_relative_to(testing)
                        or source == testing or target == testing):
                    raise ValueError('Output relocation escapes testing')
                # Match historical names before stripping timestamps: different
                # saved runs can have the same shortened basename.
                original_key = canonical_path(original, keep_timestamp=True)
                legacy_key = canonical_path(legacy_source, keep_timestamp=True)
                if original_key.is_relative_to(legacy_key):
                    path = canonical_path(target/original_key.relative_to(legacy_key))
                    break
                if not path.exists() and path.is_relative_to(source):
                    path = target/path.relative_to(source)
                    break
        if not path.exists() and '/runs/' in path.as_posix() and '/runs/trials/' not in path.as_posix():
            archived = Path(path.as_posix().replace('/runs/', '/runs/trials/', 1))
            if archived.exists():
                path = archived
    return Path('\\\\?\\'+str(path)) if os.name == 'nt' else path


def new_run_path(parent, name):
    """Select a timestamp-free output path; callers create it with exist_ok=False."""
    if not name or Path(name).name != name or name in ('.', '..'):
        raise ValueError('Run name must be a single directory name')
    parent = long_path(parent)
    candidate = parent/name
    number = 2
    while candidate.exists():
        candidate = parent/f'{name}_{number}'
        number += 1
    return Path(str(candidate).removeprefix('\\\\?\\'))


def read_json(path):
    return json.loads(long_path(path).read_text(encoding='utf-8'))


def write_json(path, value):
    long_path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def sha256(path):
    return hashlib.sha256(long_path(path).read_bytes()).hexdigest()


def resolve_history(relative):
    """Resolve a relocated run by its unique basename; do not edit historical JSON."""
    path = long_path(ROOT/relative)
    if path.exists():
        return path
    base = long_path(ROOT/'experiments/algo_1/testing/05_candidates')
    matches = [p for p in base.rglob(canonical_path(relative).name) if p.is_dir()]
    if len(matches) != 1:
        raise ValueError(f'Expected one relocated source for {relative}, found {len(matches)}')
    return matches[0]


def paper_example_fields(rgb):
    """Explicit example fields, independent of Lab segmentation/candidate geometry."""
    rgb = np.asarray(rgb, dtype=np.float64)
    red, green, blue = np.moveaxis(rgb, -1, 0)
    return np.clip((2*green-red-blue-5)/87, 0, 1), (.299*red+.587*green+.114*blue)/255



def _load_historical_source(cfg):
    source = resolve_history(cfg['source_run'])
    summary_path = source/'metrics/summary.json'
    summary = read_json(summary_path)
    if summary['method'] != 'Connected Components + Original Medoid' or summary['geometry'] != 'unchanged convex hulls, no EDT':
        raise ValueError('Expected the CC-medoid convex-hull no-EDT source')
    tau = cfg['tau_s_px']
    name = f'cc_medoid_convex_hull_tau_s_{tau:g}px'
    geometry, metrics = source/f'geometry/{name}.geojson', source/f'metrics/{name}.json'
    detail = read_json(metrics)
    raw = resolve_history(summary['config']['source_run'])
    raw_path = raw/'metrics/summary.json'
    raw_meta = read_json(raw_path)
    if raw_meta['used_edt'] or raw_meta['spatial_filter_applied']:
        raise ValueError('Upstream must be the raw no-EDT result')
    original = resolve_history(raw_meta['source_run'])
    original_path = original/'metrics/summary.json'
    original_meta = read_json(original_path)
    image = long_path(ROOT/original_meta['config']['image'])
    gsd = float(summary['gsd_m_per_px'])
    if not np.isfinite(gsd) or gsd <= 0 or gsd != raw_meta['gsd_m_per_px'] or gsd != original_meta['config']['gsd_m_per_px']:
        raise ValueError('Inconsistent source GSD')
    # Historical keys retain their old locations. Verify consumed source bytes.
    for key, path in [(summary['config']['source_run']+'/metrics/summary.json', raw_path),
                      (raw_meta['source_run']+'/metrics/summary.json', original_path),
                      (original_meta['config']['image'], image)]:
        if summary['input_sha256'][key] != sha256(path):
            raise ValueError(f'Historical input hash mismatch: {key}')
    if original_meta['image_sha256'] != sha256(image):
        raise ValueError('RGB image hash mismatch')
    rgb = np.asarray(Image.open(image).convert('RGB'))
    expected = next(r for r in summary['results'] if r['threshold_px'] == tau)
    if detail['summary'] != expected or not detail['validation_passed']:
        raise ValueError('Threshold metrics disagree with source summary')
    retained = {r['index']: r for r in detail['candidates'] if r['retained']}
    records = []
    for feature in read_json(geometry)['features']:
        p = feature['properties']
        xy = np.asarray(feature['geometry']['coordinates'], dtype=float)
        if (feature['geometry']['type'] != 'Point' or p.get('valid') is not True
                or p.get('retained') is not True or retained.get(p['index']) != p
                or xy.shape != (2,) or not np.isfinite(xy).all()
                or not np.array_equal(xy, [p['x_m'], p['y_m']])):
            raise ValueError('Invalid or inconsistent retained candidate')
        center = xy/gsd
        if not (0 <= center[0] <= rgb.shape[1] and 0 <= center[1] <= rgb.shape[0]):
            raise ValueError('Candidate outside RGB extent')
        records.append(dict(candidate_id=p['index'], center_px=center.tolist(), source_properties=p))
    if (not records or len(records) != expected['retained_count']
            or len({r['candidate_id'] for r in records}) != len(records)
            or {r['candidate_id'] for r in records} != set(retained)):
        raise ValueError('Retained candidate count/IDs mismatch')
    paths = [summary_path, geometry, metrics, raw_path, original_path, image]
    hashes = {str(p): sha256(p) for p in paths}
    return rgb, sorted(records, key=lambda r: r['candidate_id']), gsd, hashes


def load_source(cfg):
    source = resolve_history(cfg['source_run'])
    meta = read_json(source/'metrics/summary.json')
    if meta.get('schema') != 'candidate_bundle_v1':
        return _load_historical_source(cfg)
    tau = float(cfg['tau_s_px'])
    selection = source/f'metrics/tau_{tau:g}.json'
    manifest = read_json(source/'manifest.json')
    if (manifest.get('complete') is not True
            or manifest['files'].get(selection.relative_to(source).as_posix()) != sha256(selection)
            or manifest['files'].get('metrics/summary.json') != sha256(source/'metrics/summary.json')):
        raise ValueError('Incomplete or corrupted candidate bundle')
    detail = read_json(selection)
    image = long_path(ROOT/meta['reference_image'])
    if sha256(image) != meta['image_sha256']:
        raise ValueError('Candidate bundle image hash mismatch')
    rgb = np.asarray(Image.open(image).convert('RGB'))
    records = detail['records']
    if detail['tau_s_px'] != tau or detail['retained_count'] != len(records):
        raise ValueError('Candidate bundle count/threshold mismatch')
    ids = [r['candidate_id'] for r in records]
    xy = np.asarray([r['center_px'] for r in records]).reshape(-1, 2)
    if len(set(ids)) != len(ids) or not np.isfinite(xy).all() or (xy < 0).any() or (xy >= rgb.shape[1::-1]).any():
        raise ValueError('Invalid candidate bundle coordinates/IDs')
    for record in records:
        props = record['source_properties']
        if (record['candidate_id'] != props['index'] or props.get('valid') is not True
                or props.get('retained') is not True
                or record['center_px'] != [props['x_m']/meta['gsd_m_per_px'], props['y_m']/meta['gsd_m_per_px']]):
            raise ValueError('Candidate coordinates/properties disagree')
    hashes = {str(p): sha256(p) for p in (source/'metrics/summary.json', selection, image)}
    return rgb, records, meta['gsd_m_per_px'], hashes
