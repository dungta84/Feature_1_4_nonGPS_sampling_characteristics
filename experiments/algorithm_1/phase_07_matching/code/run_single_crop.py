"""Build a configured reference database and one same-source query crop."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import sys
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np
from PIL import Image

from gvd_uav.image_io import generate_query
from experiments.algorithm_1.common import (
    ROOT, long_path, paper_example_fields, sha256, write_json,
)
from .reference_database import DEFAULT_CACHE, load_cached, load_database, write_database
from experiments.algorithm_1.common import descriptor_config
from .query_crop import compute_query, crop_coordinates, inside_crop, select_crop


def csv_file(path, rows):
    with path.open('x', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows(rows)


def visualize(rgb, crop, centers, local, ids, rect, folder, config):
    radius = config["radius_px"]
    tau = config["tau_s_px"]
    h, w = rgb.shape[:2]
    ch, cw = crop.shape[:2]
    for partitions, name in ((False, 'crop_with_vertices.png'), (True, 'descriptor_partitions.png')):
        fig, ax = plt.subplots(figsize=(9, 7), constrained_layout=True)
        ax.imshow(crop, extent=(0, cw, 0, ch), origin='upper')
        for center, candidate_id in zip(local, ids):
            ax.plot(*center, 'r+', ms=10)
            ax.annotate(str(candidate_id), center, xytext=(4, 4), textcoords='offset points', color='yellow')
            if partitions:
                for radius in config['ring_edges_px'][1:]:
                    ax.add_patch(Circle(center, radius, fill=False, color='white', lw=.8))
                for angle in np.arange(config['sectors'])*2*np.pi/config['sectors']:
                    ax.plot([center[0], center[0]+radius*np.cos(angle)],
                            [center[1], center[1]+radius*np.sin(angle)], color='white', lw=.6)
        ax.set(xlim=(0, cw), ylim=(0, ch), aspect='equal', xlabel='x crop (px)', ylabel='y crop (px, up)',
               title=f'Same-source synthetic query crop {cw}x{ch}; tau_s={tau:g} px; R={radius:g} px\n'+
                     ('Descriptor bins A_i (4 rings x16 sectors)' if partitions else f'{len(ids)} retained centers'))
        fig.savefig(folder/name, dpi=150)
        plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(13, 7), constrained_layout=True)
    axes[0].imshow(rgb, extent=(0, w, 0, h), origin='upper')
    left, top, width, height = rect
    axes[0].add_patch(Rectangle((left, h-top-height), width, height, fill=False, edgecolor='red', lw=2))
    axes[1].imshow(crop, extent=(0, cw, 0, ch), origin='upper')
    for ax, points, title in zip(axes, (centers, local), ('Reference pixels', 'Query pixels')):
        for p, candidate_id in zip(points, ids):
            ax.plot(*p, 'r+')
            ax.annotate(f'{candidate_id}: ({p[0]:.3f},{p[1]:.3f})', p,
                        xytext=(3, 5), textcoords='offset points', color='yellow', fontsize=8)
        ax.set(title=title, xlabel='x (px)', ylabel='y (px, up)')
    fig.suptitle(f'x_query=x_ref-{left}; y_query=y_ref-{h-top-height}\n'
                 f'Upper-left image convention: col_query=col_ref-{left}; row_query=row_ref-{top}')
    fig.savefig(folder/'reference_crop_comparison.png', dpi=150)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', default=DEFAULT_CACHE)
    parser.add_argument('--crop', nargs=4, type=int, metavar=('LEFT','TOP','WIDTH','HEIGHT'),
                        help='Manual RGB window; describes all cached reference centers inside it')
    args = parser.parse_args(argv)
    started = time.perf_counter()
    rgb, records, arrays, cache_meta, provenance = load_cached(args.cache)
    # Check cached source bytes before use, without rerunning upstream algorithms.
    config = cache_meta.get('config') or descriptor_config(cache_meta['tau_s_px'], cache_meta['radius_px'])
    radius = config['radius_px']
    if args.crop is None:
        selection = select_crop(arrays['centers_px'], arrays['candidate_ids'], rgb.shape, radius=radius)
    else:
        indices = np.flatnonzero(inside_crop(arrays['centers_px'], rgb.shape[0], args.crop)).tolist()
        if not indices: raise ValueError('Manual crop contains no retained reference candidate')
        selection = dict(rect=args.crop, indices=indices, rule='explicit caller rectangle')
    if args.crop is None and selection != select_crop(arrays['centers_px'], arrays['candidate_ids'], rgb.shape, radius=radius):
        raise AssertionError('Crop selection is not deterministic')
    run = long_path(ROOT/'experiments/algorithm_1/testing/phase_07_matching/runs/trials'/
                    datetime.now(timezone(timedelta(hours=7))).strftime('run_%Y%m%d_%H%M%S_%f')/f'tau_{config["tau_s_px"]:g}_R{radius:g}')
    run.mkdir(parents=True, exist_ok=False)
    query = run/'query_crop_001'
    reports = run/'reports'
    figures = query/'visualizations'
    figures.mkdir(parents=True)
    reports.mkdir()
    reference_path = long_path(ROOT/cache_meta['reference_image'])
    image_id = cache_meta['reference_image']
    write_database(run/'database', arrays, dict(config=config, reference_image_id=image_id,
                   reference_image_sha256=sha256(reference_path), image_size_wh=[rgb.shape[1], rgb.shape[0]],
                   provenance=provenance, candidate_filter_source=cache_meta['candidate_source'],
                   boundary_limited_reference_count=cache_meta['boundary_limited_descriptors']), records)
    loaded, dbmeta = load_database(run/'database', expected_config=config)
    rect = selection['rect']
    left, top, width, height = rect
    generate_query(reference_path, left, top, width, height, query/'crop.png')
    crop = np.asarray(Image.open(query/'crop.png').convert('RGB'))
    np.testing.assert_array_equal(crop, rgb[top:top+height, left:left+width])
    indices = selection['indices']
    ids = arrays['candidate_ids'][indices]
    centers = arrays['centers_px'][indices]
    local = crop_coordinates(centers, rgb.shape[0], rect)
    assert inside_crop(arrays['centers_px'], rgb.shape[0], rect).sum() == len(indices)
    if not ((local >= radius) & (local+radius < [width, height])).all():
        raise ValueError('Crop must contain complete descriptor disks for every selected center')
    phi, appearance = paper_example_fields(crop)
    blocks = compute_query(local, phi, appearance, config)
    full_phi, full_g = paper_example_fields(rgb)
    full = compute_query(centers, full_phi, full_g, config)
    repeat = compute_query(local, phi, appearance, config)
    for key in ('W_geom', 'W_app', 'S'):
        np.testing.assert_allclose(blocks[key], full[key], rtol=1e-12, atol=1e-9)
        np.testing.assert_allclose(full[key], loaded[key][indices], rtol=1e-12, atol=1e-9)
        np.testing.assert_array_equal(blocks[key], repeat[key])
    np.testing.assert_array_equal(blocks['S'], np.c_[blocks['W_geom'], blocks['W_app']])
    np.savez_compressed(query/'query_descriptors.npz', candidate_ids=ids,
                        centers_px=local, reference_centers_px=centers, **blocks)
    write_json(query/'descriptor_config.json', config)
    crop_meta = dict(label='Same-source synthetic query crop', crop_left=left, crop_top=top,
                     crop_width=width, crop_height=height, candidate_ids=ids.tolist(),
                     reference_centers_px=centers.tolist(), crop_centers_px=local.tolist(),
                     reference_image_id=image_id, georeferenced=False,
                     transform_lower_left=dict(x_offset=left, y_offset=rgb.shape[0]-top-height),
                     transform_upper_left=dict(col_offset=left, row_offset=top),
                     selection=selection, config=config,
                     note='Reuse reference candidate locations; no independent query GVD or matching. Crop offsets are evaluation-only.',
                     crop_sha256=sha256(query/'crop.png'))
    write_json(query/'crop_metadata.json', crop_meta)
    csv_file(query/'candidates.csv', [['candidate_id', 'x_ref', 'y_ref', 'x_crop', 'y_crop', 'image_col_crop', 'image_row_crop']]+
             [[int(i), *ref, *q, q[0], height-q[1]] for i, ref, q in zip(ids, centers, local)])
    csv_file(query/'descriptor_values.csv', [['candidate_id', 'cell_index', 'ring', 'sector', 'W_geom', 'W_app']]+
             [[int(i), j, j//16, j%16, blocks['W_geom'][k, j], blocks['W_app'][k, j]]
              for k, i in enumerate(ids) for j in range(64)])
    values = []
    for k, candidate_id in enumerate(ids):
        a, b = blocks['W_geom'][k], blocks['W_app'][k]
        values.append(dict(candidate_id=int(candidate_id), sum_W_geom=float(a.sum()), sum_W_app=float(b.sum()),
                           norm_W_geom=float(np.linalg.norm(a)), norm_W_app=float(np.linalg.norm(b)),
                           dimension=128, max_abs_full_crop_difference=float(abs(blocks['S'][k]-full['S'][k]).max()),
                           max_abs_cached_difference=float(abs(full['S'][k]-loaded['S'][indices[k]]).max())))
    csv_file(reports/'descriptor_validation.csv', [list(values[0])]+[list(v.values()) for v in values])
    visualize(rgb, crop, centers, local, ids, rect, figures, config)
    for path, digest in provenance.items():
        if sha256(path) != digest:
            raise ValueError('Input changed during execution')
    summary = dict(label='Same-source synthetic query crop', configuration=config,
                   database_entries=len(loaded['candidate_ids']), query_count=len(indices), crop=crop_meta, descriptors=values,
                   validation=dict(passed=True, finite=True, full_disks=True, exactly_three_centers=(len(indices)==3),
                                   repeat_bitwise_equal=True, database_reload=True, rtol=1e-12, atol=1e-9,
                                   reference_cache_reused=True, upstream_regenerated=False, source_hashes_unchanged=True),
                   limitations=['Pixel-center quadrature approximates continuous integrals.',
                                'Numerical no-EDT candidates are not a certified complete CGAL GVD.',
                                'Same-source reused centers do not measure query candidate repeatability or flight accuracy.',
                                'No georeference, matching, ranking, weights or localization inferred.'],
                   command=dict(interpreter=sys.executable, argv=sys.argv, cwd=str(ROOT)),
                   seconds=time.perf_counter()-started)
    write_json(reports/'experiment_summary.json', summary)
    (run/'README.md').write_text(
        f'# Phase 07: tau_s={config["tau_s_px"]:g}, R={radius:g} px\n\nSame-source synthetic query crop.\n\n'
        f'{len(records)} cached reference descriptors; {len(indices)} independently computed crop descriptors.\n'
        'No normalization, ranking, localization or georeference. Full support disks fit the crop.\n\n'
        'Source configuration, hashes, candidate types/IDs and ordering: database/metadata.json.\n'
        'Crop and both coordinate conventions: query_crop_001/crop_metadata.json.\n'
        'Measured block sums/norms and comparisons: reports/descriptor_validation.csv.\n'
        'Summary and timing: reports/experiment_summary.json.\n\n'
        'Run: `.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_07_matching.code.run_single_crop`\n',
        encoding='utf-8')
    # Completion manifest audits every expected file, including the lossless crop.
    write_json(run/'manifest.json', dict(complete=True, files={p.relative_to(run).as_posix(): sha256(p)
               for p in sorted(run.rglob('*')) if p.is_file()}))
    print(str(run), flush=True)
    print(f'PASS: {len(records)} database entries; {len(indices)} query descriptors; rect={rect}; IDs={ids.tolist()}; {summary["seconds"]:.6f}s')
    print(values, flush=True)
    return run


if __name__ == '__main__':
    main()
