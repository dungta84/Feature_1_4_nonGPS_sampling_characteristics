"""Figures of one frozen `scale_search` run for the Feature 4 manuscript.

  localization_map.png    image R with the camera GPS and estimated centre of every query
  scale_sensitivity.png   images within 10 m per fixed scale multiple against the search, and
                          the selected multiple against the registered one
  match_example.png       the median-error query rotated by its compass heading, with its
                          cluster representatives, beside the matched image R vertex and its disc

Reads the run only after `verify_freeze`; writes to a fresh run folder.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np

from core.common import read_json
from experiments.rung_sac.audit_query_support import load_query, read_metadata
from experiments.rung_sac.build_database import create_run
from experiments.rung_sac.common import RUNS_ROOT, gps_positions, load_reference, read_csv, verify_freeze
from experiments.rung_sac.crop_gallery import describe_image
from experiments.rung_sac.exif_calibration import north_up_angle, read_exif
from experiments.rung_sac.reference_grid import ReferenceGrid, read_reference
from experiments.rung_sac.scale_search import best_per_query
from experiments.rung_sac.vertex_localization import TAU, to_work

ZOOM = (330, 930, 1700, 2300)  # x0, x1, y0, y1 in working-grid pixels, row 0 at the top; as the vertex figure
HALF = 230  # half width of the image R crop in match_example, px


def shown(rgb, valid):
    return np.where(valid[..., None], rgb, 255).astype(np.uint8)


def localization_map(rgb, valid, gps, centre, errors, centers, radius):
    h, w = valid.shape
    fig, (a, b) = plt.subplots(1, 2, figsize=(15, 11), layout='constrained', width_ratios=[.42, 1])
    order = sorted(errors, key=errors.get)
    err = np.array([errors[n] for n in order])
    for ax, size in ((a, 14), (b, 60)):
        ax.imshow(shown(rgb, valid))
        ax.scatter(*centers.T, s=size / 6, c='black', ec='white', lw=.4, zorder=2)
        for n in order:
            ax.plot(*np.array([gps[n], centre[n]]).T, c='white', lw=1.2 if ax is b else .6, zorder=3)
        ax.scatter(*np.array([gps[n] for n in order]).T, s=size, marker='x', c='#ff2d2d', lw=1.5, zorder=4,
                   label='camera GPS')
        dots = ax.scatter(*np.array([centre[n] for n in order]).T, s=size, c=err, cmap='viridis', vmin=0,
                          vmax=max(10, err.max()), ec='white', lw=.6, zorder=5, label='estimated image centre')
        ax.set(xlabel='column (working-grid px)', ylabel='row (px)', aspect='equal')
    a.set(xlim=(0, w), ylim=(h, 0), title=f'Whole map: {len(order)} queries, {len(centers)} reference vertices')
    x0, x1, y0, y1 = ZOOM
    a.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ec='#0057ff', lw=2, zorder=6))
    b.set(xlim=(x0, x1), ylim=(y1, y0), title='Zoom 600 x 600 px (blue box)')
    for spine in b.spines.values():
        spine.set(color='#0057ff', lw=2)
    b.legend(loc='upper right', framealpha=.9)
    fig.colorbar(dots, ax=b, shrink=.6, label='error against camera GPS (m)')
    fig.suptitle(f'Rung Sac: 48 queries localized with the compass heading and a scale search, no GPS '
                 f'(median {np.median(err):.1f} m, max {err.max():.1f} m); black dots: reference vertices, '
                 f'R = {radius:g} px', fontweight='bold')
    return fig


def scale_sensitivity(metrics, multiples, per_query):
    fixed = [metrics['all'][f'{m:.3f}|center|gps']['success_at_m']['10']['count'] for m in multiples]
    search = metrics['all']['search|center|gps']['success_at_m']['10']['count']
    n = metrics['all']['search|center|gps']['query_count']
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 4.8), layout='constrained')
    a.plot(multiples, fixed, 'o-', c='#4c72b0', label='one fixed multiple for all images')
    a.axhline(search, c='#dd8452', lw=2, label=f'search over all multiples ({search}/{n})')
    a.set(xlabel='scale multiple of the EXIF footprint (104.85 m wide)', ylabel=f'images within 10 m (of {n})',
          ylim=(0, n + 2), title='Localization within 10 m of the camera GPS')
    a.grid(alpha=.3)
    a.legend(loc='lower center')
    chosen = np.array([r['chosen_multiple'] for r in per_query], dtype=float)
    true = np.array([r['registered_multiple'] for r in per_query], dtype=float)
    b.scatter(true, chosen, c='#4c72b0', alpha=.7, ec='white')
    lims = (min(multiples), max(multiples))
    b.plot(lims, lims, c='grey', lw=1, ls='--', label='selected = registered')
    b.set(xlim=lims, ylim=lims, aspect='equal', xlabel='registered multiple (image registration, evaluation only)',
          ylabel='selected multiple (smallest D_W)',
          title=f'Selected scale (median |difference| {np.median(np.abs(chosen - true)):.3f})')
    b.grid(alpha=.3)
    b.legend(loc='upper left')
    fig.suptitle('Rung Sac: sensitivity to the query scale, compass heading, tau_s = 20 px, R = 80 px',
                 fontweight='bold')
    return fig


def match_example(query_rgb, query_valid, xy, medoid, picked, ref_rgb, ref_valid, vertex, centre, gps, radius,
                  title):
    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 6.5), layout='constrained')
    h, w = query_valid.shape
    to_px = lambda p: np.column_stack([w / 2 + p[:, 0], h / 2 - p[:, 1]])  # x east, y north from the centre
    points = to_px(xy[medoid])
    a.imshow(shown(query_rgb, query_valid))
    a.scatter(*points.T, s=30, c='black', ec='white', lw=.8, zorder=3, label='cluster representatives')
    p = to_px(picked[None])[0]
    a.add_patch(plt.Circle(p, radius, fill=False, ec='white', lw=1.5, zorder=3))
    a.scatter(*p, s=90, c='#ff2d2d', ec='white', lw=1, zorder=4, label='matched query vertex')
    a.scatter(w / 2, h / 2, s=90, marker='+', c='#ffd400', lw=2, zorder=4, label='image centre')
    a.set(title='Query, rotated north-up by the compass heading', xlabel='column (px)', ylabel='row (px)')
    a.legend(loc='lower right', framealpha=.9)
    x0, y0 = vertex - HALF
    b.imshow(shown(ref_rgb, ref_valid))
    b.add_patch(plt.Circle(vertex, radius, fill=False, ec='white', lw=1.5, zorder=3))
    b.scatter(*vertex, s=90, c='#ff2d2d', ec='white', lw=1, zorder=4, label='matched reference vertex')
    b.scatter(*centre, s=90, marker='+', c='#ffd400', lw=2, zorder=4, label='estimated image centre')
    b.scatter(*gps, s=90, marker='x', c='#00e5ff', lw=2, zorder=4, label='camera GPS')
    b.set(xlim=(x0, x0 + 2 * HALF), ylim=(y0 + 2 * HALF, y0), title='Image R around the matched vertex',
          xlabel='column (working-grid px)', ylabel='row (px)')
    b.legend(loc='lower right', framealpha=.9)
    fig.suptitle(title, fontweight='bold')
    return fig


def run(args):
    verify_freeze(args.run)  # draw only frozen predictions
    config = read_json(args.run / 'inference' / 'config.json')
    evaluation = args.run / 'evaluation' / 'run'
    metrics = read_json(evaluation / 'metrics.json')
    per_query = read_csv(evaluation / 'per_query.csv')
    best = best_per_query(read_csv(args.run / 'inference' / 'per_scale.csv'))
    grid = ReferenceGrid(**config['grid'])
    _, rgb, valid = read_reference(args.reference)
    h = valid.shape[0]
    (reference, descriptor, _), _ = load_reference(Path(config['database']), TAU, config['reference_sha256'])
    flip = lambda p: np.array([p[0], h - p[1]])  # lower-left working px -> image row/column
    centers = np.array([flip(c) for c in reference['centers_px']])
    names = sorted(best)
    gps_ll = gps_positions(args.queries, set(names))
    gps = {n: flip(to_work(grid, gps_ll[n])) for n in names}
    vertex = {n: centers[int(best[n]['reference'])] for n in names}
    centre = {n: vertex[n] - [float(best[n]['offset_x_px']), -float(best[n]['offset_y_px'])] for n in names}
    errors = {r['image']: float(r['search_center_vs_gps_m']) for r in per_query}
    radius = descriptor['radius_px']

    output = create_run(RUNS_ROOT / 'scale_search_figures')
    figures = dict(
        localization_map=localization_map(rgb, valid, gps, centre, errors, centers, radius),
        scale_sensitivity=scale_sensitivity(metrics, config['multiples'], per_query))

    name = sorted(errors, key=errors.get)[len(errors) // 2]  # median-error query, chosen without looking at images
    row = next(r for r in read_metadata(args.queries) if Path(r['SourceFile']).name == name)
    yaw = next(r['FlightYawDegree'] for r in read_exif(args.queries) if r['FileName'] == name)
    multiple = float(best[name]['multiple'])
    query_rgb, query_valid, _, _ = load_query(row, dict(
        native_size_wh=[row['File:ImageWidth'], row['File:ImageHeight']], angle_ccw_deg=north_up_angle(yaw),
        px_per_native_px=multiple * config['exif_px_per_native_px']))
    query = describe_image(query_rgb, query_valid, descriptor, RUNS_ROOT / 'scale_search' / 'raw_vertices')
    picked = np.array([float(best[name]['offset_x_px']), float(best[name]['offset_y_px'])])
    if not np.isclose(query['xy'][query['medoid']], picked).all(axis=1).any():
        raise ValueError(f'Recomputed vertices of {name} do not contain the frozen matched vertex')
    figures['match_example'] = match_example(
        query_rgb, query_valid, query['xy'], query['medoid'], picked, rgb, valid, vertex[name], centre[name],
        gps[name], radius,
        f'Rung Sac: {name}, compass heading {yaw:.1f} deg, selected multiple {multiple:g}, '
        f'D_W = {float(best[name]["distance"]):.1f}, error {errors[name]:.1f} m against the camera GPS')
    for key, fig in figures.items():
        fig.savefig(output / f'{key}.png', dpi=150)
        plt.close(fig)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key in ('run', 'queries', 'reference'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    print(run(parser.parse_args()))


if __name__ == '__main__':
    main()
