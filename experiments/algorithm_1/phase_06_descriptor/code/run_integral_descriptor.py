"""Compute descriptors for existing CC medoids only; never generate or match candidates."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import numpy as np
from PIL import Image

from .bins import partition_labels
from .descriptor import compute_integral_descriptor

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG = Path(__file__).resolve().parents[1]/'configs/integral_descriptor.json'


def long_path(path):
    path = Path(path).resolve()
    return Path('\\\\?\\'+str(path)) if os.name == 'nt' and not str(path).startswith('\\\\?\\') else path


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
    base = long_path(ROOT/'experiments/algorithm_1/testing/phase_05_candidates')
    matches = [p for p in base.rglob(Path(relative).name) if p.is_dir()]
    if len(matches) != 1:
        raise ValueError(f'Expected one relocated source for {relative}, found {len(matches)}')
    return matches[0]


def load_source(cfg):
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


def paper_example_fields(rgb):
    """Explicit example fields, independent of Lab segmentation/candidate geometry."""
    rgb = np.asarray(rgb, dtype=np.float64)
    red, green, blue = np.moveaxis(rgb, -1, 0)
    return np.clip((2*green-red-blue-5)/87, 0, 1), (.299*red+.587*green+.114*blue)/255


def overview(rgb, records, radius, path):
    h, w = rgb.shape[:2]
    fig, ax = plt.subplots(figsize=(10, 12), constrained_layout=True)
    ax.imshow(rgb, extent=(0, w, 0, h), origin='upper')
    for r in records:
        center = r['center_px']
        for edge in np.linspace(0, radius, 5)[1:]:
            ax.add_patch(Circle(center, edge, fill=False, color='white', linewidth=.5))
        for theta in np.arange(16)*2*np.pi/16:
            ax.plot([center[0], center[0]+radius*np.cos(theta)],
                    [center[1], center[1]+radius*np.sin(theta)], color='white', lw=.3)
        ax.plot(*center, 'r+', ms=5)
        ax.annotate(str(r['candidate_id']), center, color='yellow', fontsize=8)
    ax.set(xlim=(0, w), ylim=(0, h), aspect='equal', xlabel='x (px, right)',
           ylabel='y (px, up)', title=f'Existing CC medoids, tau_s=80 px; R={radius:g} px; 64 cells')
    fig.savefig(path, dpi=150)
    plt.close(fig)


def candidate_figure(rgb, record, radius, geom, app, path):
    h, w = rgb.shape[:2]
    center = record['center_px']
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), constrained_layout=True)
    ax = axes[0]
    ax.imshow(rgb, extent=(0, w, 0, h), origin='upper')
    for edge in np.linspace(0, radius, 5)[1:]:
        ax.add_patch(Circle(center, edge, fill=False, color='white', lw=.8))
    for theta in np.arange(16)*2*np.pi/16:
        ax.plot([center[0], center[0]+radius*np.cos(theta)],
                [center[1], center[1]+radius*np.sin(theta)], color='white', lw=.5)
    ax.plot(*center, 'r+')
    ax.set(xlim=(max(0, center[0]-radius*1.1), min(w, center[0]+radius*1.1)),
           ylim=(max(0, center[1]-radius*1.1), min(h, center[1]+radius*1.1)),
           title='RGB + integration cells', xlabel='x (px)', ylabel='y (px, up)')
    for ax, values, title in zip(axes[1:], [geom, app], ['W_geom (px^2)', 'W_app (gray * px^2)']):
        im = ax.imshow(values.reshape(4, 16), aspect='auto', origin='lower', cmap='viridis', vmin=0)
        ax.set(title=title, xlabel='Sector (CCW from +x)', ylabel='Ring', yticks=range(4))
        fig.colorbar(im, ax=ax, shrink=.7)
    fig.suptitle(f'Candidate {record["candidate_id"]}; R={radius:g} px; raw 128D')
    fig.savefig(path, dpi=135)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args(argv)
    cfg = read_json(args.config)
    if cfg['tau_s_px'] != 80 or cfg['primary_radius_px'] not in cfg['radii_px']:
        raise ValueError('This experiment requires tau_s=80 and a primary radius in the sweep')
    radii = cfg['radii_px']
    if not radii or len(set(radii)) != len(radii) or any(not np.isfinite(r) or r <= 0 for r in radii):
        raise ValueError('Radii must be distinct finite positive values')
    rgb, records, gsd, hashes = load_source(cfg)
    hashes[str(long_path(args.config))] = sha256(args.config)
    phi, g = paper_example_fields(rgb)
    run = long_path(ROOT/'experiments/algorithm_1/testing/phase_06_descriptor/runs/trials'/datetime.now(
        timezone(timedelta(hours=7))).strftime('run_%Y%m%d_%H%M%S_%f_integral_tau80'))
    run.mkdir(parents=True, exist_ok=False)
    print(str(run), flush=True)
    for folder in ['metrics', 'figures', 'fields', 'descriptors', 'logs']:
        (run/folder).mkdir()
    write_json(run/'logs/command.json', dict(interpreter=sys.executable, argv=sys.argv, config=cfg,
                                             cwd=str(Path.cwd())))
    np.savez_compressed(run/'fields/paper_example_fields.npz', Phi=phi, g=g)
    np.save(run/'descriptors/candidate_ids.npy', [r['candidate_id'] for r in records], allow_pickle=False)
    write_json(run/'metrics/candidates.json', records)
    rows = []
    for radius in radii:
        edges = np.linspace(0, radius, 5)
        folder = run/f'descriptors/R{radius:g}'
        folder.mkdir()
        geoms, apps, timings, entries = [], [], [], []
        for record in records:
            start = time.perf_counter()
            geom, app, s = compute_integral_descriptor(record['center_px'], phi, g, edges)
            timings.append((time.perf_counter()-start)*1000)
            # Independent full-image interval sums audit the ROI implementation.
            labels = partition_labels(phi.shape, record['center_px'], edges)
            counts = np.bincount(labels[labels >= 0], minlength=64)
            ref_geom = np.array([phi[labels == i].sum() for i in range(64)])
            ref_app = np.array([(g[labels == i]*phi[labels == i]).sum() for i in range(64)])
            np.testing.assert_allclose(geom, ref_geom, rtol=1e-12, atol=1e-9)
            np.testing.assert_allclose(app, ref_app, rtol=1e-12, atol=1e-9)
            assert s.shape == (128,) and np.isfinite(s).all() and (s >= 0).all()
            cx, cy = record['center_px']
            clipped = not (radius <= cx <= phi.shape[1]-radius and radius <= cy <= phi.shape[0]-radius)
            entry = dict(candidate_id=record['candidate_id'], center_px=record['center_px'],
                         clipped=clipped, visible_pixels=int(counts.sum()),
                         nonempty_cells=int((counts > 0).sum()),
                         positive_occupancy_cells=int((geom > 0).sum()),
                         occupancy_sum_px2=float(geom.sum()), appearance_sum=float(app.sum()),
                         mean_occupancy=float(geom.sum()/counts.sum()) if counts.sum() else 0,
                         pixel_counts=counts.tolist(), W_geom=geom.tolist(), W_app=app.tolist(),
                         S=s.tolist(), oracle_max_abs_error=float(max(abs(geom-ref_geom).max(), abs(app-ref_app).max())))
            entries.append(entry)
            geoms.append(geom)
            apps.append(app)
            if radius == cfg['primary_radius_px']:
                candidate_figure(rgb, record, radius, geom, app, run/f'figures/candidate_{record["candidate_id"]}.png')
        geoms, apps = np.array(geoms), np.array(apps)
        vectors = np.concatenate([geoms, apps], axis=1)
        np.savez_compressed(folder/'blocks.npz', W_geom=geoms, W_app=apps, S=vectors,
                            candidate_ids=[r['candidate_id'] for r in records], ring_boundaries=edges)
        loaded = np.load(folder/'blocks.npz', allow_pickle=False)
        np.testing.assert_array_equal(loaded['S'], vectors)
        write_json(folder/'cells_and_integrals.json', entries)
        overview(rgb, records, radius, run/f'figures/overview_R{radius:g}.png')
        row = dict(radius_px=radius, ring_edges_px=edges.tolist(),
                   candidate_count=len(records), clipped_candidates=sum(e['clipped'] for e in entries),
                   zero_vectors=int(np.count_nonzero(~np.any(vectors, axis=1))),
                   min_positive_cells=min(e['positive_occupancy_cells'] for e in entries),
                   median_positive_cells=float(np.median([e['positive_occupancy_cells'] for e in entries])),
                   min_occupancy_sum_px2=float(geoms.sum(axis=1).min()),
                   median_occupancy_sum_px2=float(np.median(geoms.sum(axis=1))),
                   median_compute_ms=float(np.median(timings)),
                   max_oracle_abs_error=max(e['oracle_max_abs_error'] for e in entries))
        rows.append(row)
        print(f'R={radius:g}: {len(records)} x 128D; clipped={row["clipped_candidates"]}; audit PASS', flush=True)
    if any(sha256(path) != digest for path, digest in hashes.items()):
        raise AssertionError('Consumed source inputs changed during computation')
    summary = dict(scope='Phase 06 descriptor computation only; no generation or matching',
                   config=cfg, image_shape=list(rgb.shape), tau_s_px=80,
                   assumed_gsd_m_per_px=gsd, pixel_area=1.0, normalized=False,
                   coordinate_convention='lower-left (0,0); pixel centers (col+.5,H-row-.5); +y up; CCW from +x',
                   cell_order='ring-major: ring*16+sector; half-open; center sector=0; outside image ignored',
                   fields=dict(Phi='clip((2G-R-B-5)/87,0,1), raw RGB 0..255',
                               g='(0.299R+0.587G+0.114B)/255; grayscale 0..1',
                               relation_to_sites='Fields from original RGB, not hull masks, labels or Voronoi cells'),
                   input_sha256=hashes, inputs_unchanged=True, validations_passed=True,
                   validation_tolerance=dict(rtol=1e-12, atol=1e-9), results=rows,
                   timing_scope='One call/candidate, ROI validation and accumulation; excludes fields, I/O, oracle and figures',
                   limitations=['Pixel-center quadrature, no fractional pixel area', 'Fixed image heading',
                                'Assumed scale and different RGB from the manuscript example',
                                'Candidate numerical completeness is not certified; no flight/matching validation'])
    write_json(run/'metrics/summary.json', summary)
    lines = ['# Phase 06: integral descriptor, tau_s=80 px', '',
             f'{len(records)} unchanged CC medoids; W_geom=64, W_app=64, S=128 float64; pixel_area=1 px^2.',
             'No normalization, candidate generation or matching. Source hashes unchanged.', '',
             summary['coordinate_convention'], summary['cell_order'], '',
             'Phi = clip((2G-R-B-5)/87,0,1); g = (0.299R+0.587G+0.114B)/255.',
             'These explicit manuscript-example fields differ from the Lab/ExG legacy fields used in segmentation.', '',
             '| R px | Clipped / total | Zero S | Min / median positive bins | Median Phi integral px^2 | Median call ms |',
             '|---|---|---|---|---|---|']
    for r in rows:
        lines.append(f'| {r["radius_px"]} | {r["clipped_candidates"]}/{len(records)} | {r["zero_vectors"]} | '
                     f'{r["min_positive_cells"]}/{r["median_positive_cells"]:g} | {r["median_occupancy_sum_px2"]:.3f} | {r["median_compute_ms"]:.3f} |')
    lines += ['', f'Primary visualizations: R={cfg["primary_radius_px"]} px (initial engineering choice, not an accuracy optimum).',
              'R is descriptor support; tau_s is a clustering graph threshold, not a prescription for R.',
              'All vectors audited against full-image per-cell sums (rtol=1e-12, atol=1e-9). NPZ reloaded exactly.',
              'Rows of every NPZ follow descriptors/candidate_ids.npy; JSON contains all per-cell values/counts.',
              '', f'![Primary radius](figures/overview_R{cfg["primary_radius_px"]:g}.png)', '',
              'Limitations: clipped borders, fixed heading, assumed GSD, pixel-center sampling; no localization accuracy claim.']
    (run/'summary.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
