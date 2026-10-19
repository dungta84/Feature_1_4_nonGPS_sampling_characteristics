"""Preview A_i only from a Phase 05 tau_60px GeoJSON; no field integration."""
import argparse
from experiments.algorithm_1.common import load_source as shared_source, resolve_history, CANDIDATE_SOURCE, long_path
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shlex
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import numpy as np
from PIL import Image

if __package__:
    from .bins import N_THETA, partition_labels, validate_partition
else:
    from bins import N_THETA, partition_labels, validate_partition

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_SOURCE = ROOT / 'experiments/algorithm_1/testing/phase_05_candidates/runs/trials/run_20261014_224719_348455_candidate_clustering'
DEFAULT_OUTPUT = ROOT / 'experiments/algorithm_1/testing/phase_06_descriptor/runs/trials'


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _legacy_source(source, tau=60):
    """Use source image provenance and its fixed lower-left (0,0) world frame."""
    summary_path = source / 'metrics/summary.json'
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    geometry = source / f'geometry/tau_{tau:g}px.geojson'
    upstream = resolve_history(summary['config']['source_run']) / 'metrics/summary.json'
    if sha256(upstream) != summary['input_sha256'][summary['config']['source_run']+'/metrics/summary.json']:
        raise ValueError('Upstream summary hash mismatch')
    original = json.loads(upstream.read_text(encoding='utf-8'))
    image = ROOT / original['config']['image']
    if sha256(image) != original['image_sha256'] or sha256(image) != summary['input_sha256'][original['config']['image']]:
        raise ValueError('RGB source hash mismatch')
    gsd = float(summary['gsd_m_per_px'])
    if not np.isfinite(gsd) or gsd <= 0 or gsd != original['config']['gsd_m_per_px']:
        raise ValueError('Invalid/inconsistent source GSD')
    rgb = np.asarray(Image.open(image).convert('RGB'))
    records = []
    for feature in json.loads(geometry.read_text(encoding='utf-8'))['features']:
        p = feature['properties']
        if p.get('retained') is not True or p.get('valid') is not True or feature['geometry']['type'] != 'Point':
            raise ValueError('Expected valid retained Point candidates only')
        xy = np.asarray(feature['geometry']['coordinates'], dtype=float)
        if xy.shape != (2,) or not np.isfinite(xy).all() or not np.array_equal(xy, [p['x_m'], p['y_m']]):
            raise ValueError('Invalid/inconsistent candidate coordinates')
        records.append(dict(candidate_id=p['index'], center_px=(xy / gsd).tolist(),
                            source_properties=p))
    if not records or len({r['candidate_id'] for r in records}) != len(records):
        raise ValueError('Empty or duplicate candidate IDs')
    stats = next(t for t in summary['thresholds'] if t['threshold_px'] == tau)
    if stats['retained_count'] != len(records):
        raise ValueError('tau_60px candidate count disagrees with summary')
    paths = [summary_path, geometry, upstream, image]
    return rgb, records, gsd, {str(p.relative_to(ROOT)): sha256(p) for p in paths}


def load_source(source, tau=60):
    meta = json.loads((long_path(source)/'metrics/summary.json').read_text(encoding='utf-8'))
    if meta.get('schema') == 'candidate_bundle_v1' or meta.get('method') == 'Connected Components + Original Medoid':
        return shared_source(dict(source_run=str(source), tau_s_px=tau))
    return _legacy_source(source, tau)


def choose_candidates(records, shape, count=3, ids=None, radius=160, all_candidates=False):
    if all_candidates:
        if ids is not None:
            raise ValueError('Use either all candidates or explicit IDs')
        return sorted(records, key=lambda r: r['candidate_id'])
    if ids is not None:
        if not 1 <= len(ids) <= 3 or len(set(ids)) != len(ids):
            raise ValueError('Choose 1-3 distinct candidate IDs')
        lookup = {r['candidate_id']: r for r in records}
        if any(i not in lookup for i in ids):
            raise ValueError('Requested ID absent from tau_60px retained candidates')
        return [lookup[i] for i in ids]
    h, w = shape
    # Prefer complete disks, then deterministic spatially separated examples.
    pool = [r for r in records if radius <= r['center_px'][0] <= w-radius
            and radius <= r['center_px'][1] <= h-radius] or records
    pool = sorted(pool, key=lambda r: r['candidate_id'])
    selected = [pool.pop(0)]
    while pool and len(selected) < count:
        best = max(pool, key=lambda r: min(np.linalg.norm(np.array(r['center_px']) - s['center_px']) for s in selected))
        selected.append(best)
        pool.remove(best)
    return selected


def save_overlay(rgb, labels, center, candidate_id, path, r_edges):
    h, w = labels.shape
    outer_radius = r_edges[-1]
    zoom_radius = outer_radius * 1.1
    fig, axes = plt.subplots(1, 2, figsize=(14, 7), constrained_layout=True)
    for ax in axes:
        ax.imshow(rgb, extent=(0, w, 0, h), origin='upper')
        ax.imshow(np.ma.masked_less(labels, 0), extent=(0, w, 0, h), origin='upper',
                  cmap='turbo', vmin=0, vmax=63, alpha=.35, interpolation='nearest')
        for radius in r_edges[1:]:
            ax.add_patch(Circle(center, radius, fill=False, color='white', linewidth=1.2))
        for sector in range(N_THETA):
            angle = sector * 2*np.pi/N_THETA
            ax.plot([center[0], center[0]+outer_radius*np.cos(angle)],
                    [center[1], center[1]+outer_radius*np.sin(angle)], color='white', linewidth=.8)
            angle += np.pi/N_THETA
            for ring in range(4):
                radius = (r_edges[ring] + r_edges[ring+1])/2
                if ax is axes[1]:
                    ax.text(center[0]+radius*np.cos(angle), center[1]+radius*np.sin(angle),
                            str(ring*16+sector), color='black', fontsize=7, ha='center', va='center',
                            bbox=dict(facecolor='white', alpha=.7, edgecolor='none', pad=.2))
        ax.plot(*center, 'r+', markersize=10)
        ax.set(aspect='equal', xlabel='x (px, right)', ylabel='y (px, up)')
    axes[0].set(xlim=(0, w), ylim=(0, h), title='Original RGB + partition')
    axes[1].set(xlim=(max(0,center[0]-zoom_radius), min(w,center[0]+zoom_radius)),
                ylim=(max(0,center[1]-zoom_radius), min(h,center[1]+zoom_radius)), title='Cell IDs: ring * 16 + sector')
    fig.suptitle(f'Candidate {candidate_id}: 4 rings x 16 sectors; R={outer_radius:g} px; CCW from +x')
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-run', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--tau-s', type=float, default=60)
    parser.add_argument('--out-root', type=Path, default=DEFAULT_OUTPUT)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--candidate-ids', type=int, nargs='+')
    selection.add_argument('--count', type=int, choices=(1, 2, 3), default=3)
    selection.add_argument('--all-candidates', action='store_true', help='Generate partitions for every retained tau_60px candidate, including border candidates')
    parser.add_argument('--radius-px', type=float, default=40, help='Outer radius in pixels; four equal-width rings (default: 40)')
    args = parser.parse_args(argv)
    if not np.isfinite(args.radius_px) or args.radius_px <= 0:
        parser.error('--radius-px must be finite and positive')
    radius = args.radius_px
    r_edges = np.linspace(0, radius, 5).tolist()
    rgb, records, gsd, hashes = load_source(args.source_run.resolve(), args.tau_s)
    selected = choose_candidates(records, rgb.shape[:2], args.count, args.candidate_ids,
                                 radius=radius, all_candidates=args.all_candidates)
    run = long_path(args.out_root.resolve()) / datetime.now(timezone(timedelta(hours=7))).strftime('run_%Y%m%d_%H%M%S_%f_partition_preview')
    run.mkdir(parents=True, exist_ok=False)
    print(run, flush=True)
    results = []
    for record in selected:
        cid, center = record['candidate_id'], record['center_px']
        folder = run / f'candidate_{cid}'
        folder.mkdir()
        labels = partition_labels(rgb.shape[:2], center, r_edges)
        validation, counts = validate_partition(labels, center, r_edges)
        if validation['cell_count'] != 64 or not validation['passed']:
            raise RuntimeError(f'Partition validation failed: {validation}')
        np.save(folder / 'labels.npy', labels, allow_pickle=False)
        # Signed NPY is authoritative; PNG is a convenient view with outside=0, cell+1.
        Image.fromarray((labels + 1).astype(np.uint8)).save(folder / 'labels_cell_plus_one.png')
        cells = [dict(cell_id=i, ring_id=i//16, sector_id=i%16,
                      r_min_px=r_edges[i//16], r_max_px=r_edges[i//16+1],
                      theta_min_rad=(i%16)*2*np.pi/16, theta_max_rad=(i%16+1)*2*np.pi/16,
                      pixel_count=counts[i]) for i in range(64)]
        clipped = not (radius <= center[0] <= rgb.shape[1]-radius and radius <= center[1] <= rgb.shape[0]-radius)
        metadata = dict(record, r_edges_px=r_edges, n_theta=16, clipped_by_image=clipped,
                        validation=validation, cells=cells)
        write_json(folder / 'cells.json', metadata)
        save_overlay(rgb, labels, center, cid, folder / 'overlay.png', r_edges)
        results.append(metadata)
        print(f'Candidate {cid}: PASS ({len(results)}/{len(selected)})', flush=True)
    # Show all generated partitions together; each label map remains per candidate.
    h, w = rgb.shape[:2]
    fig, ax = plt.subplots(figsize=(10, 12), constrained_layout=True)
    ax.imshow(rgb, extent=(0, w, 0, h), origin='upper')
    for record in selected:
        center = record['center_px']
        for edge in r_edges[1:]:
            ax.add_patch(Circle(center, edge, fill=False, color='white', linewidth=.6))
        for sector in range(N_THETA):
            angle = sector * 2*np.pi/N_THETA
            ax.plot([center[0], center[0]+radius*np.cos(angle)],
                    [center[1], center[1]+radius*np.sin(angle)], color='white', linewidth=.4)
        ax.plot(*center, 'r+', markersize=5)
        ax.annotate(str(record['candidate_id']), center, xytext=(3, 3), textcoords='offset points',
                    fontsize=7, color='yellow', bbox=dict(facecolor='black', alpha=.5, pad=.3))
    ax.set(xlim=(0, w), ylim=(0, h), aspect='equal', xlabel='x (px, right)', ylabel='y (px, up)',
           title=f'{len(selected)} candidates from tau_s={args.tau_s:g} px; R={radius:g} px; 64 cells each')
    fig.savefig(run / 'figure_partition_overview.png', dpi=170)
    plt.close(fig)
    summary = dict(scope='A_i partition preview only', command=shlex.join([sys.executable, '-B', *sys.argv]),
                   source_run=str(args.source_run.resolve()), tau_s_px=args.tau_s, source_candidate_count=len(records),
                   image_shape=list(rgb.shape), assumed_gsd_m_per_px=gsd, input_sha256=hashes,
                   radius_px=radius, r_edges_px=r_edges, n_theta=N_THETA,
                   selected_candidate_count=len(selected), all_candidates=args.all_candidates,
                   coordinates='Lower-left image corner (0,0); pixel centers (col+.5,H-row-.5); +y up; CCW from +x',
                   intervals=f'Half-open radii {r_edges} px and 16 angular sectors; r>={radius:g} -> -1; center theta=0; no snapping tolerance',
                   candidates=results)
    write_json(run / 'summary.json', summary)
    lines = ['# Phase 06 partition preview', '', f'Command: `{summary["command"]}`', '',
             f'Source: `{args.source_run.resolve()}`; tau_s={args.tau_s:g} px; {len(records)} retained candidates.',
             f'Generated: {len(selected)} candidates; outer radius {radius:g} px.',
             '', '![Partition overview](figure_partition_overview.png)',
             '', summary['coordinates'], summary['intervals'], '',
             '| Candidate ID | Center (px) | Cells / nonempty | Inside pixels | Clipped | Validation |',
             '|---|---|---|---|---|---|']
    for r in results:
        v = r['validation']
        lines.append(f'| {r["candidate_id"]} | {r["center_px"]} | 64 / {v["nonempty_cell_count"]} | {v["inside_pixels"]} | {r["clipped_by_image"]} | PASS |')
    lines += ['', 'Each candidate folder: overlay.png, labels.npy (signed cell IDs, outside=-1),',
              'labels_cell_plus_one.png (outside=0), cells.json (all 64 cells and independent membership checks).',
              '', 'Validation: zero unassigned/invalid inside, assigned outside, overlapping memberships,',
              'membership errors or label mismatches. All checks cover every RGB pixel center.',
              '', 'Limitations: image-clipped disks; pixel-center sampling, no fractional coverage; fixed heading;',
              f'assumed GSD {gsd} m/px used only for input conversion; source RGB is not the exact manuscript image.',
              'No Phi/g integrals, W_geom, W_app, S, matching or flight-accuracy evaluation.']
    (run / 'summary.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(run)
    print('Candidate IDs:', [r['candidate_id'] for r in selected])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
