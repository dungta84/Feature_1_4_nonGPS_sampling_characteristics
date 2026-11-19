"""Drop the image R Voronoi vertices in the river interior and add vertices on the river bank.

1. Land vertices: the raw order-three vertices of `build_database --valid-otsu`, unchanged, minus
   those in the river interior (`extract_main_river`, as in `water_vertex_audit`).
2. Bank vertices: points b on the water edge where the nearest canopy hull changes from C_i to
   C_j, i.e. b in Gamma_R and B_ij with C_i, C_j the two closest hulls (the manuscript's
   riverbank-constrained Voronoi vertices). Found between neighbouring bank pixels whose nearest
   hull differs, by linear interpolation of d_i - d_j and an exact distance check at the point.
3. Both sets go through the same descriptor-disk support check and CC-medoid clustering as the
   Rung Sac database (tau_s = 20 px, R = 80 px).

Writes a figure, counts and the final vertex list to a fresh run under runs/river_bank_vertices/.
"""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from scipy.sparse.csgraph import connected_components
import shapely

from core.common import descriptor_config, write_json
from experiments.algo_1.river_tree_research.code.main_river import extract_main_river
from experiments.rung_sac.build_database import (RUNS_ROOT, create_run, raw_vertices, select, sha256,
                                                 valid_otsu)
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference
from experiments.rung_sac.water_vertex_audit import zone_of
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, segment_rgb

NEIGHBOURS = ((0, 1), (1, 0), (1, 1), (1, -1))  # each unordered 8-neighbour pair once


def canopy_and_hulls(rgb, valid, threshold):
    """Canopy mask and convex hulls exactly as `raw_vertices` builds them."""
    raster = segment_rgb(rgb.astype(float) / 255, ANALYSIS_GSD_M, SegmentationParams(
        veg_feature='lab', region_mode='crowns', veg_threshold=threshold)).raster
    raster.labels[~valid] = 0
    canopy = find_canopy_regions(raster)
    return raster.labels > 0, {ident: geom.convex_hull for ident, geom in canopy.geoms.items()}


def bank_pixels(river, valid):
    """River pixels with a 4-neighbour that is valid land (edges against NoData are not banks)."""
    land = np.pad(valid & ~river, 1, constant_values=False)
    touch = land[:-2, 1:-1] | land[2:, 1:-1] | land[1:-1, :-2] | land[1:-1, 2:]
    return river & touch


def bank_vertices(river, valid, hulls, gsd, first_index, merge_px=3):
    """Points on the water edge equidistant from their two nearest hulls, one per crossing."""
    bank = bank_pixels(river, valid)
    rows, cols = np.nonzero(bank)
    h = river.shape[0]
    ids = np.array(sorted(hulls))
    geoms = np.array([hulls[i] for i in ids], dtype=object)
    centre = lambda r, c: np.column_stack([(c + .5) * gsd, (h - r - .5) * gsd])
    points = centre(rows, cols)
    dist = shapely.distance(shapely.points(points)[:, None], geoms[None, :])
    nearest = dist.argmin(axis=1)
    index = np.full(river.shape, -1)
    index[rows, cols] = np.arange(len(rows))

    found = []
    for dr, dc in NEIGHBOURS:
        r2, c2 = rows + dr, cols + dc
        inside = (r2 >= 0) & (r2 < river.shape[0]) & (c2 >= 0) & (c2 < river.shape[1])
        p = np.flatnonzero(inside)
        q = index[r2[inside], c2[inside]]
        keep = q >= 0
        p, q = p[keep], q[keep]
        for a, b in zip(p, q):
            i, j = nearest[a], nearest[b]
            if i == j or dist[a, i] == 0 or dist[b, j] == 0:  # same owner, or a pixel inside a hull
                continue
            fa, fb = dist[a, i] - dist[a, j], dist[b, i] - dist[b, j]  # fa < 0 <= fb
            if fa == fb:
                continue
            xy = points[a] + fa / (fa - fb) * (points[b] - points[a])
            d = shapely.distance(shapely.points(xy), geoms)
            two = np.sort(np.argsort(d)[:2])
            if set(two) != {i, j} or d[i] == 0:  # i, j must stay the two closest at the crossing
                continue
            others = np.delete(d, [i, j])
            found.append(dict(pair=(int(ids[min(i, j)]), int(ids[max(i, j)])), x_m=float(xy[0]), y_m=float(xy[1]),
                              rho_m=float((d[i] + d[j]) / 2), tie_residual_m=float(abs(d[i] - d[j])),
                              fourth_site_margin_m=float(others.min() - max(d[i], d[j])) if len(others) else np.inf))

    rows_out = []
    for pair in sorted({f['pair'] for f in found}):  # one point per crossing of B_ij with the bank
        group = [f for f in found if f['pair'] == pair]
        xy = np.array([[f['x_m'], f['y_m']] for f in group]) / gsd
        near = np.linalg.norm(xy[:, None] - xy[None], axis=2) < merge_px
        _, labels = connected_components(near, directed=False)
        for label in np.unique(labels):
            best = min((group[k] for k in np.flatnonzero(labels == label)), key=lambda f: f['tie_residual_m'])
            rows_out.append(dict(index=first_index + len(rows_out), x_m=best['x_m'], y_m=best['y_m'],
                                 active_region_ids=list(best['pair']), rho_m=best['rho_m'],
                                 tie_residual_m=best['tie_residual_m'],
                                 fourth_site_margin_m=best['fourth_site_margin_m'],
                                 candidate_type='riverbank_two_way'))
    return rows_out, int(bank.sum())


def run(args):
    grid, rgb, valid = read_reference(args.reference)
    threshold = valid_otsu(rgb, valid)
    canopy, hulls = canopy_and_hulls(rgb, valid, threshold)
    river_arrays = extract_main_river(valid & ~canopy, args.core_px, args.shore_px)[0]
    interior, river = river_arrays['excluded_main_river'], river_arrays['main_river_expanded']
    if args.otsu_without_river:  # the river stays the one found above; only the canopy threshold changes
        threshold = valid_otsu(rgb, valid & ~river)
        canopy, hulls = canopy_and_hulls(rgb, valid, threshold)
    checked, _, _, _ = raw_vertices(sha256(args.reference), rgb, valid, RUNS_ROOT / 'raw_vertices', threshold)
    h = valid.shape[0]

    in_river = zone_of(checked, np.where(interior, 0, 2), h) == 0
    land = [dict(row, candidate_type='land_order_three') for row, out in zip(checked, in_river) if not out]
    bank, bank_px = bank_vertices(river, valid, hulls, ANALYSIS_GSD_M, max(r['index'] for r in checked) + 1)
    config = descriptor_config(args.tau, args.radius)
    supported, _, _, assignments = select(land + bank, valid, config)
    medoids = [row for row in assignments if row['retained']]
    count = lambda rows, kind: sum(r['candidate_type'] == kind for r in rows)
    counts = dict(raw=len(checked), removed_in_river=int(in_river.sum()), land_kept=len(land), bank=len(bank),
                  supported_land=count(supported, 'land_order_three'), supported_bank=count(supported, 'riverbank_two_way'),
                  medoid_land=count(medoids, 'land_order_three'), medoid_bank=count(medoids, 'riverbank_two_way'),
                  medoid_total=len(medoids), bank_pixels=bank_px, hulls=len(hulls))

    output = create_run(RUNS_ROOT.parent / 'river_bank_vertices')
    write_json(output / 'summary.json', dict(
        reference=str(args.reference), analysis_size_wh=list(grid.analysis_size_wh), veg_threshold=threshold,
        otsu_pixels='valid without the river' if args.otsu_without_river else 'valid',
        tau_s_px=args.tau, radius_px=args.radius, core_px=args.core_px, shore_px=args.shore_px, counts=counts))
    with (output / 'vertices.csv').open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['index', 'candidate_type', 'x_m', 'y_m', 'active_region_ids', 'retained'])
        for r in assignments:
            writer.writerow([r['index'], r['candidate_type'], r['x_m'], r['y_m'],
                             ' '.join(map(str, r['active_region_ids'])), r['retained']])

    shown = np.where(valid[..., None], rgb, 255).astype(float)
    shown[interior] = .55 * shown[interior] + .45 * np.array([0, 120, 255])
    to_px = lambda rows: np.array([[r['x_m'] / ANALYSIS_GSD_M, h - r['y_m'] / ANALYSIS_GSD_M]
                                   for r in rows]).reshape(-1, 2)
    fig, axes = plt.subplots(1, 2, figsize=(17, 7.5), layout='constrained')
    a, b = axes
    for ax in axes:
        ax.imshow(shown.astype(np.uint8))
        ax.set(xlabel='column (working-grid px)', ylabel='row (px)')
    removed = [r for r, out in zip(checked, in_river) if out]
    a.scatter(*to_px(land).T, s=10, c='black', ec='white', lw=.4, label=f'land vertices kept: {len(land)}')
    a.scatter(*to_px(removed).T, s=40, marker='x', c='#ff2d2d', lw=1.5, label=f'removed in the river: {len(removed)}')
    a.scatter(*to_px(bank).T, s=18, c='#ffd400', ec='black', lw=.4, label=f'bank vertices added: {len(bank)}')
    a.set(title='Before the support check and clustering')
    a.legend(loc='lower left', framealpha=.9)
    for kind, colour, name in (('land_order_three', 'black', 'land'), ('riverbank_two_way', '#ffd400', 'bank')):
        rows = [r for r in medoids if r['candidate_type'] == kind]
        b.scatter(*to_px(rows).T, s=34, c=colour, ec='white' if colour == 'black' else 'black', lw=.6,
                  label=f'{name}: {len(rows)}')
    b.set(title=f'Database vertices after the R = {args.radius:g} px support check and tau_s = {args.tau:g} px '
                f'CC medoids ({len(medoids)})')
    b.legend(loc='lower left', framealpha=.9)
    fig.suptitle(f'{Path(args.reference).name}: river-interior vertices removed, river-bank vertices added '
                 f'(blue: river interior); Otsu on {"valid pixels without the river" if args.otsu_without_river else "valid pixels"} '
                 f'= {threshold:.2f}, {len(hulls)} canopy hulls', fontweight='bold')
    fig.savefig(output / 'river_bank_vertices.png', dpi=130)
    plt.close(fig)
    return output, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--reference', required=True, type=lambda p: Path(p).resolve())
    parser.add_argument('--tau', type=float, default=20)
    parser.add_argument('--radius', type=float, default=80)
    parser.add_argument('--core-px', type=float, default=20, help='river core clearance (20 px = 4 m)')
    parser.add_argument('--shore-px', type=float, default=10, help='shore band kept as bank (10 px = 2 m)')
    parser.add_argument('--otsu-without-river', action='store_true',
                        help='canopy Otsu threshold on valid pixels outside the river (default: all valid pixels)')
    output, counts = run(parser.parse_args())
    print(output)
    print(counts)


if __name__ == '__main__':
    main()
