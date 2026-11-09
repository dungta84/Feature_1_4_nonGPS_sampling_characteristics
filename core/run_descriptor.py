"""Compute raw descriptors for one or many tau selections and support radii."""
from core.common import new_run_path
from importlib import import_module
import argparse
import csv
from core.common import (ROOT, long_path, read_json, write_json, sha256, resolve_history, paper_example_fields, descriptor_config, positive_values, load_source)
from pathlib import Path
import sys
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
import numpy as np
from PIL import Image

from core.bins import partition_labels
from core.descriptor import compute_integral_descriptor

DEFAULT_CONFIG = ROOT/'experiments/algo_1/configs/integral_descriptor.json'
# Descriptors whose vegetation mass sum(W_geom) is at most this fraction of the disk area pi*R^2
# (including exactly zero) are dropped; they carry no canopy signal and tie with each other.
NEAR_ZERO_FRACTION = 0.01


def near_zero(w_geom, radius, fraction=NEAR_ZERO_FRACTION):
    """True where a descriptor is zero or near zero (rows of W_geom)."""
    return np.asarray(w_geom, dtype=float).reshape(-1, 64).sum(axis=1) <= fraction*np.pi*radius**2


def overview(rgb, records, radius, path, tau_s_px=80):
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
           ylabel='y (px, up)', title=f'Existing CC medoids, tau_s={tau_s_px:g} px; R={radius:g} px; 64 cells')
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


def run_sweep(source_run, taus, radii, *, output=None, figures=True, audit=False, databases=False,
              near_zero_fraction=NEAR_ZERO_FRACTION):
    """Calculate each original candidate once per radius, then slice tau subsets."""
    taus = positive_values(taus, 'tau values')
    radii = positive_values(radii, 'radii')
    started = time.perf_counter()
    selections, all_records, hashes = {}, {}, {}
    rgb = None
    for tau in taus:
        current, records, gsd, source_hashes = load_source(dict(source_run=str(source_run), tau_s_px=tau))
        if rgb is not None and not np.array_equal(current, rgb):
            raise ValueError('Tau selections must share identical source RGB')
        rgb = current
        hashes.update(source_hashes)
        selections[tau] = records
        for record in records:
            ident = record['candidate_id']
            if ident in all_records and record['center_px'] != all_records[ident]['center_px']:
                raise ValueError('Same candidate ID has different coordinates')
            all_records[ident] = record
    source = resolve_history(source_run)
    source_meta = read_json(source/'metrics/summary.json')
    # Image is already hash-verified by the source loader.
    image = next(p for p in hashes if str(p).lower().endswith(('.jpg', '.png', '.avif', '.jpeg', '.tif', '.tiff')))
    image_path = long_path(image)
    reference_image = str(image_path).removeprefix('\\\\?\\')
    try:
        reference_image = Path(reference_image).relative_to(ROOT).as_posix()
    except ValueError:
        pass
    run = long_path(output or new_run_path(ROOT/'experiments/algo_1/testing/06_descriptor/runs/trials', 'run_descriptor_sweep'))
    run.mkdir(parents=True, exist_ok=False)
    (run/'metrics').mkdir()
    phi, g = paper_example_fields(rgb)
    np.savez_compressed(run/'fields.npz', Phi=phi, g=g)
    cache, rows, evaluations = {}, [], 0
    for radius in radii:
        edges = np.linspace(0, radius, 5)
        for ident, record in all_records.items():
            geom, app, vector = compute_integral_descriptor(record['center_px'], phi, g, edges)
            if audit:
                labels = partition_labels(phi.shape, record['center_px'], edges)
                np.testing.assert_allclose(geom, [phi[labels == i].sum() for i in range(64)], rtol=1e-12, atol=1e-9)
                np.testing.assert_allclose(app, [(g[labels == i]*phi[labels == i]).sum() for i in range(64)], rtol=1e-12, atol=1e-9)
            cache[ident, radius] = (geom, app, vector)
            evaluations += 1
        for tau, records in selections.items():
            folder = run/f'tau_{tau:g}'/f'R_{radius:g}'
            folder.mkdir(parents=True)
            config = descriptor_config(tau, radius)
            dropped = []
            if near_zero_fraction is not None:
                drop = near_zero([cache[r['candidate_id'], radius][0] for r in records], radius, near_zero_fraction)
                dropped = [r['candidate_id'] for r, d in zip(records, drop) if d]
                records = [r for r, d in zip(records, drop) if not d]
            ids = np.asarray([r['candidate_id'] for r in records], dtype=np.int64)
            centers = np.asarray([r['center_px'] for r in records], dtype=float).reshape(-1, 2)
            arrays = dict(candidate_ids=ids, centers_px=centers)
            arrays.update({key: np.asarray([cache[int(i), radius][j] for i in ids], dtype=float).reshape(-1, size)
                           for j, (key, size) in enumerate([('W_geom', 64), ('W_app', 64), ('S', 128)])})
            np.savez_compressed(folder/'descriptors.npz', **arrays)
            with (folder/'candidates.csv').open('x', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['candidate_id', 'x_px', 'y_px', 'image_col_px', 'image_row_px'])
                writer.writerows((int(i), x, y, x, rgb.shape[0]-y) for i, (x, y) in zip(ids, centers))
            clipped = sum(not (radius <= x <= rgb.shape[1]-radius and radius <= y <= rgb.shape[0]-radius) for x, y in centers)
            metadata = dict(schema='descriptor_bundle_v1', config=config, tau_s_px=tau, radius_px=radius,
                            radial_bins=4, angular_sectors=16, ring_edges_px=edges.tolist(),
                            pixel_area_px2=1, normalized=False, reference_image=reference_image,
                            image_size_wh=[rgb.shape[1], rgb.shape[0]], image_sha256=sha256(image_path),
                            candidate_source=str(source_run), retained_candidate_count=len(records),
                            raw_candidate_count=source_meta.get('raw_candidate_count', source_meta.get('raw_count')),
                            candidate_records=records, boundary_limited_descriptors=int(clipped),
                            near_zero_fraction=near_zero_fraction, near_zero_dropped_count=len(dropped),
                            near_zero_dropped_ids=dropped,
                            input_sha256=hashes, descriptor_dimension=128)
            write_json(folder/'metadata.json', metadata)
            if figures and records:
                overview(rgb, records, radius, folder/'candidate_visualization.png', tau_s_px=tau)
                candidate_figure(rgb, records[0], radius, arrays['W_geom'][0], arrays['W_app'][0], folder/'descriptor_visualization.png')
            if databases and records:
                write_database = import_module('core.database').write_database
                write_database(folder/'database', arrays, dict(config=config, reference_image_id=reference_image,
                               reference_image_sha256=sha256(image_path),
                               image_size_wh=[rgb.shape[1], rgb.shape[0]], provenance=hashes), records)
            rows.append(dict(tau_s_px=tau, radius_px=radius, retained_count=len(records), clipped_count=int(clipped),
                             near_zero_dropped_count=len(dropped),
                             path=folder.relative_to(run).as_posix()))
    if any(sha256(p) != digest for p, digest in hashes.items()):
        raise ValueError('Source bytes changed during sweep')
    summary = dict(schema='descriptor_sweep_v1', taus_px=taus, radii_px=radii, results=rows,
                   descriptor_evaluations=evaluations, unique_candidate_count=len(all_records),
                   naive_evaluations=sum(len(v) for v in selections.values())*len(radii),
                   source_run=str(source_run), input_sha256=hashes, seconds=time.perf_counter()-started,
                   full_image_audit=audit, coordinate_convention=config['pixel_centers'],
                   limitations=['Pixel-center quadrature; no normalization; numerical GVD completeness is not certified.'])
    write_json(run/'metrics/summary.json', summary)
    write_json(run/'command.json', dict(interpreter=sys.executable, argv=sys.argv))
    write_json(run/'manifest.json', dict(complete=True, files={p.relative_to(run).as_posix(): sha256(p)
               for p in sorted(run.rglob('*')) if p.is_file()}))
    print(str(run), flush=True)
    print(f'{len(rows)} combinations; {evaluations} descriptor evaluations', flush=True)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=DEFAULT_CONFIG)
    parser.add_argument('--source-run')
    parser.add_argument('--tau-s', type=float, nargs='+')
    parser.add_argument('--radii', type=float, nargs='+')
    parser.add_argument('--no-figures', action='store_true')
    parser.add_argument('--audit', action='store_true')
    parser.add_argument('--databases', action='store_true')
    args = parser.parse_args(argv)
    cfg = read_json(args.config)
    taus = args.tau_s or cfg.get('tau_values_px', [cfg.get('tau_s_px', 80)])
    run_sweep(args.source_run or cfg['source_run'], taus, args.radii or cfg['radii_px'],
              figures=not args.no_figures, audit=args.audit, databases=args.databases)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
