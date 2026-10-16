"""One-time, owner-approved selection and byte-preserving archival of saved outputs.

Default is a read-only inventory; --apply builds the selected outputs and archives
whole old runs. No segmentation, candidate generation or descriptor is rerun.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
if os.name == 'nt':
    ROOT = Path('\\\\?\\'+str(ROOT))
TESTING = ROOT/'experiments/algorithm_1/testing'
P05 = TESTING/'phase_05_candidates/runs'
LAB = P05/'trials/run_20261014_222936_729740_lab_hull_edt'
RAW = P05/'trials/run_20261015_094735_784843_hull_distance_no_edt'
MEDOID = P05/'run_20261015_100607_826001_cc_medoid_convex_hull_no_edt'
INTEGRAL = TESTING/'phase_06_descriptor/runs/run_20261016_102125_241657_integral_tau80'


def relative(path):
    return path.relative_to(ROOT).as_posix()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)+'\n', encoding='utf-8')


def safe(path):
    resolved = path.resolve()
    if not resolved.is_relative_to(TESTING.resolve()) or resolved == TESTING.resolve():
        raise ValueError(f'Output operation escapes testing: {path}')
    return path


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): digest(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def archive_moves():
    moves = []
    for phase in sorted(TESTING.glob('phase_*')):
        for kind in ('runs', 'results'):
            parent = phase/kind
            if not parent.exists():
                continue
            for item in sorted(parent.iterdir()):
                if item.is_dir() and item.name != 'trials':
                    if item.name.endswith('_approved_flow'):
                        raise ValueError('Approved outputs already exist; refusing a second organization')
                    target = parent/'trials'/item.name
                    safe(item); safe(target)
                    if target.exists():
                        raise FileExistsError(target)
                    moves.append((item, target))
    return moves


def apply():
    if (TESTING/'APPROVED_FLOW.json').exists():
        raise FileExistsError('APPROVED_FLOW.json already exists; do not overwrite the selected flow')
    moves = archive_moves()
    before = {relative(src): snapshot(src) for src, _ in moves}
    tracked = set(subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).splitlines())
    stamp = datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d_%H%M%S_%f')
    name = f'run_{stamp}_approved_flow'
    runs = {phase: TESTING/f'phase_{phase:02d}_{suffix}/runs'/name for phase, suffix in
            [(3, 'compact_sets'), (5, 'candidates'), (6, 'descriptor')]}
    for folder in runs.values():
        safe(folder).mkdir(parents=True, exist_ok=False)
    copies = []

    def archived(path):
        for src, dst in moves:
            if path.is_relative_to(src):
                return dst/path.relative_to(src)
        return path

    def copy(src, dst):
        safe(dst).parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            raise FileExistsError(dst)
        shutil.copy2(src, dst)
        value = digest(src)
        assert digest(dst) == value
        copies.append(dict(source_before=relative(src), source=relative(archived(src)),
                           target=relative(dst), sha256=value, operation='byte_identical_copy'))

    lab = read(LAB/'metrics/summary.json')
    image = ROOT/lab['config']['image']
    assert digest(image) == lab['image_sha256']
    p3, p5, p6 = runs[3], runs[5], runs[6]
    for filename in ('original.geojson', 'hulls.geojson'):
        copy(LAB/f'geometry/{filename}', p3/f'geometry/{filename}')
    copy(image, p3/'figures/input.jpg')
    with np.load(LAB/'geometry/labels.npz', allow_pickle=False) as labels:
        np.savez_compressed(p3/'geometry/labels.npz', original_labels=labels['original_labels'],
                            separated_labels=labels['separated_labels'])
    copies.append(dict(source_before=relative(LAB/'geometry/labels.npz'),
                       source=relative(LAB/'geometry/labels.npz'), target=relative(p3/'geometry/labels.npz'),
                       source_sha256=digest(LAB/'geometry/labels.npz'), sha256=digest(p3/'geometry/labels.npz'),
                       operation='select_original_labels_and_separated_labels_only'))
    original, hulls = read(p3/'geometry/original.geojson'), read(p3/'geometry/hulls.geojson')
    assert len(original['features']) == len(hulls['features']) == 106
    write(p3/'metrics/summary.json', dict(approved_flow=True, phase=3,
          config={k: lab['config'][k] for k in ('image', 'gsd_m_per_px', 'segmentation')},
          region_count=106, source_run=relative(LAB), image_sha256=lab['image_sha256'],
          segmentation_parameters=lab['segmentation_parameters'],
          known_unlabelled_canopy_pixels=lab['canopy_pixels_without_label'],
          geometry='original regions and convex hulls BEFORE EDT; original IDs preserved',
          labels='original watershed labels and separated labels only; no EDT labels',
          gsd_m_per_px=.1, stages={k: lab['stages'][k] for k in ('original', 'hulls')}))

    stem = 'cc_medoid_convex_hull_tau_s_80px'
    for part, filename in [('geometry', stem+'.geojson'), ('metrics', stem+'.json'),
                           ('metrics', stem+'_candidates.csv'), ('metrics', stem+'_clusters.csv'),
                           ('figures', stem+'.png')]:
        copy(MEDOID/part/filename, p5/part/filename)
    copy(RAW/'metrics/candidates.json', p5/'metrics/raw_candidates.json')
    copy(RAW/'geometry/candidates.geojson', p5/'geometry/raw_candidates.geojson')
    copy(RAW/'figures/candidates_no_edt.png', p5/'figures/raw_candidates_no_edt.png')
    raw_meta = read(RAW/'metrics/summary.json')
    medoid_meta = read(MEDOID/'metrics/summary.json')
    assert len(read(p5/'metrics/raw_candidates.json')) == 171
    assert len(read(p5/f'geometry/{stem}.geojson')['features']) == 21
    selected = next(r for r in medoid_meta['results'] if r['threshold_px'] == 80)
    summary5 = dict(medoid_meta, approved_flow=True, geometry_run=relative(p3),
                    config=dict(medoid_meta['config'], source_run=relative(RAW), thresholds_px=[80]),
                    results=[selected], input_sha256={
                        relative(RAW/'metrics/summary.json'): digest(RAW/'metrics/summary.json'),
                        raw_meta['source_run']+'/metrics/summary.json': digest(LAB/'metrics/summary.json'),
                        relative(image): digest(image)})
    write(p5/'metrics/summary.json', summary5)

    for folder in ('fields', 'descriptors/R80'):
        for src in sorted((INTEGRAL/folder).rglob('*')):
            if src.is_file():
                copy(src, p6/src.relative_to(INTEGRAL))
    for filename in ('descriptors/candidate_ids.npy', 'metrics/candidates.json', 'figures/overview_R80.png'):
        copy(INTEGRAL/filename, p6/filename)
    for src in sorted((INTEGRAL/'figures').glob('candidate_*.png')):
        copy(src, p6/'figures'/src.name)
    integral_meta = read(INTEGRAL/'metrics/summary.json')
    summary6 = dict(integral_meta, approved_flow=True,
                    config=dict(integral_meta['config'], source_run=relative(p5), radii_px=[80]),
                    results=[r for r in integral_meta['results'] if r['radius_px'] == 80],
                    source_descriptor_run=relative(archived(INTEGRAL)),
                    input_sha256={relative(p5/'metrics/summary.json'): digest(p5/'metrics/summary.json'),
                                  relative(p5/f'geometry/{stem}.geojson'): digest(p5/f'geometry/{stem}.geojson'),
                                  relative(image): digest(image)},
                    timing_scope='Copied original measurements; not a new algorithm benchmark')
    write(p6/'metrics/summary.json', summary6)

    relocations, tracked_moves = [], []
    for src, dst in moves:
        hashes = before[relative(src)]
        # Explicit containment and destination checks immediately before each move.
        safe(src); safe(dst)
        if dst.exists():
            raise FileExistsError(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        assert snapshot(dst) == hashes, f'Archive hash mismatch: {dst}'
        entries = [dict(source=relative(src/rel), target=relative(dst/rel), sha256=value)
                   for rel, value in hashes.items()]
        relocations.extend(entries)
        tracked_moves.extend(e for e in entries if e['source'] in tracked)
    for phase, folder in runs.items():
        phase_copies = [r for r in copies if r['target'].startswith(relative(folder)+'/')]
        for record in phase_copies:
            assert digest(ROOT/record['target']) == record['sha256']
            source_hash = record.get('source_sha256', record['sha256'])
            assert digest(ROOT/record['source']) == source_hash
        write(folder/'manifest.json', dict(phase=phase, copies=phase_copies))
        (folder/'summary.md').write_text(
            f'# Approved flow — Phase {phase:02d}\n\n'
            'Can Gio -> Lab/Otsu crowns -> 106 original convex hulls -> 171 no-EDT candidates '
            '-> CC medoid tau_s=80 px -> 21 centers -> W_geom + W_app -> S (128D), R=80 px.\n\n'
            + ('This phase contains pre-EDT regions/hulls and labels.\n' if phase == 3 else
               'Raw candidates and tau_s=80 only; numerical completeness is not certified.\n' if phase == 5 else
               'R=80 only; edges [0,20,40,60,80], 16 sectors. W_geom/W_app each 21x64; S 21x128. '
               'Phi=clip((2G-R-B-5)/87,0,1); g=(.299R+.587G+.114B)/255. '
               'Pixel area=1 px^2; no normalization; CCW from +x, y up; cell=ring*16+sector.\n')
            + '\nSee metrics/summary.json and manifest.json for selected metadata and source hashes. '
              'Copied saved outputs; no algorithm rerun. Older runs are preserved in trials.\n', encoding='utf-8')
    manifest = dict(schema_version=1, flow_id=name, selected=dict(tau_s_px=80, radius_px=80,
                    ring_edges_px=[0,20,40,60,80], sectors=16, pixel_area=1, normalized=False),
                    phase_runs={str(k): relative(v) for k,v in runs.items()},
                    image=relative(image), image_sha256=digest(image), stage='descriptor_computed_matching_not_implemented',
                    archive_manifest='experiments/algorithm_1/testing/docs/APPROVED_FLOW_RELOCATION.json')
    write(TESTING/'APPROVED_FLOW.json', manifest)
    write(TESTING/'docs/APPROVED_FLOW_RELOCATION.json', dict(schema_version=1, flow_id=name,
          copied_artifacts=copies, relocated_files=relocations, tracked_relocations=tracked_moves,
          moved_run_count=len(moves), moved_file_count=len(relocations), all_hashes_verified=True))
    print(json.dumps(dict(flow_id=name, copied_files=len(copies), moved_runs=len(moves),
                          moved_files=len(relocations), tracked_moves=len(tracked_moves)), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if args.apply:
        apply()
    else:
        for src, dst in archive_moves():
            print(f'{relative(src)} -> {relative(dst)}')


if __name__ == '__main__':
    main()
