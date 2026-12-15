"""Rung Sac demo 2: reference databases for several (tau_s, R) pairs, river-interior vertices removed,
river-bank vertices added as a second candidate type.

Steps on image R (working grid 0.20 m/px), shared by every pair:
1. Water = valid pixels that are not canopy at the valid-pixel Otsu threshold. The wide river is
   `extract_main_river` (EDT core `river_core_px`, shore band `river_shore_px` kept as bank).
2. Canopy threshold: Otsu on valid pixels outside the river (`otsu_without_river`), so the river does
   not pull the threshold between water and forest. Hulls and raw order-three GVD vertices are those of
   `rung_sac.build_database` at that threshold.
3. Land vertices (`land_order_three`): raw vertices minus those in the river interior.
4. Bank vertices (`riverbank_two_way`): points b on the water edge where the nearest canopy hull changes
   from C_i to C_j, b in Gamma_R and B_ij (`rung_sac.river_bank_vertices.bank_vertices`).

Per pair: descriptor-disk support check (whole disk R on valid pixels), CC-medoid clustering at tau_s
(each type on its own when `cluster_types_separately`), raw 128D descriptors, database written in the
`rung_sac.build_database` format plus figures. Everything goes to a fresh run under runs/database/.
"""

import argparse
from collections import Counter
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Circle
import numpy as np

from core.common import descriptor_config, paper_example_fields, read_json, write_json
from experiments.algo_1.river_tree_research.code.main_river import extract_main_river
from experiments.rung_sac.build_database import (PACKAGES, create_run, database, descriptor, raw_vertices,
                                                 select, sha256, valid_otsu, write_locations)
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference
from experiments.rung_sac.river_bank_vertices import bank_vertices, canopy_and_hulls
from experiments.rung_sac.water_vertex_audit import zone_of

HERE = Path(__file__).resolve().parent
RUNS_ROOT = HERE / 'runs' / 'database'
TYPES = ('land_order_three', 'riverbank_two_way')
COLOURS = {'land_order_three': 'black', 'riverbank_two_way': '#ffd400'}
LABELS = {'land_order_three': 'land (order-three GVD)', 'riverbank_two_way': 'river bank (b in Gamma_R and B_ij)'}


def load_settings(path):
    values = read_json(path)
    for key in ('tau_s_px', 'radius_px'):
        if not values.get(key) or any(type(v) is not int or v <= 0 for v in values[key]):
            raise ValueError(f'{key} must be a list of positive integers')
    return values


def candidates(reference, settings):
    """River masks, canopy threshold, land and bank vertices of image R; independent of tau_s and R."""
    grid, rgb, valid = read_reference(reference)
    image_hash = sha256(reference)
    first = valid_otsu(rgb, valid)
    canopy, hulls = canopy_and_hulls(rgb, valid, first)
    water = valid & ~canopy
    masks = extract_main_river(water, settings['river_core_px'], settings['river_shore_px'])[0]
    interior, river = masks['excluded_main_river'], masks['main_river_expanded']
    threshold = first
    if settings['otsu_without_river']:  # the river stays the one found above; only the canopy threshold changes
        threshold = valid_otsu(rgb, valid & ~river)
        canopy, hulls = canopy_and_hulls(rgb, valid, threshold)
    checked, _, hull_count, reused = raw_vertices(image_hash, rgb, valid, RUNS_ROOT / 'raw_vertices', threshold)
    if hull_count != len(hulls):
        raise ValueError(f'Hull count mismatch: {hull_count} in raw_vertices, {len(hulls)} for the bank')
    h = valid.shape[0]
    in_river = zone_of(checked, np.where(interior, 0, 2), h) == 0
    land = [dict(row, candidate_type=TYPES[0]) for row, out in zip(checked, in_river) if not out]
    removed = [row for row, out in zip(checked, in_river) if out]
    # Gamma_R: river pixels next to valid non-water. `bank_vertices` treats every valid pixel outside the
    # river as land, so water outside the river mask is taken out of its `valid` argument; otherwise the
    # edge of the river mask inside open water would count as a bank.
    land_or_river = valid & ~(water & ~river)
    bank, bank_px = bank_vertices(river, land_or_river, hulls, ANALYSIS_GSD_M, max(r['index'] for r in checked) + 1)
    if any(zone_of([b], np.where(interior, 0, 2), h)[0] == 0 for b in bank):
        raise ValueError('A bank vertex lies in the river interior')
    info = dict(otsu_valid=first, otsu_used=threshold, hulls=len(hulls), raw=len(checked), raw_reused=reused,
                removed_in_river=len(removed), land=len(land), bank=len(bank), bank_pixels=bank_px,
                river_interior_px=int(interior.sum()), river_with_shore_px=int(river.sum()))
    return dict(grid=grid, rgb=rgb, valid=valid, hash=image_hash, interior=interior, river=river,
                land=land, bank=bank, removed=removed, info=info)


def medoids_for(rows_by_type, valid, config, separately):
    """Supported vertices, rejections and CC medoids; per type when `separately`."""
    groups = [rows_by_type[t] for t in TYPES] if separately else [rows_by_type[TYPES[0]] + rows_by_type[TYPES[1]]]
    supported, rejected, clusters, medoids = [], Counter(), [], []
    for rows in groups:
        s, r, c, a = select(rows, valid, config)
        supported += s
        rejected += r
        clusters += c
        medoids += [row for row in a if row['retained']]
    return supported, rejected, clusters, sorted(medoids, key=lambda row: row['index'])


def build_pair(cand, tau, radius, settings, batch, reference):
    started = perf_counter()
    config = descriptor_config(tau, radius)
    rows = {TYPES[0]: cand['land'], TYPES[1]: cand['bank']}
    supported, rejected, clusters, medoids = medoids_for(rows, cand['valid'], config,
                                                         settings['cluster_types_separately'])
    if not medoids:
        raise ValueError(f'No supported vertices for tau_s={tau}, R={radius}')
    centers = np.array([[r['x_m'], r['y_m']] for r in medoids]) / ANALYSIS_GSD_M
    records = [dict(candidate_id=r['index'], center_px=c.tolist(), source_properties=dict(
        candidate_type=r['candidate_type'], active_region_ids=list(r['active_region_ids'])))
        for r, c in zip(medoids, centers)]
    phi, appearance = paper_example_fields(cand['rgb'])
    edges = config['ring_edges_px']
    vectors = [descriptor.compute_integral_descriptor(c, phi, appearance, edges) for c in centers]
    w_geom, w_app, combined = (np.stack(block) for block in zip(*vectors))

    run = batch / f'tau_s_{tau}px_R_{radius}px'
    run.mkdir()
    folder = run / 'database'
    arrays, metadata = database.write_database(
        folder, dict(candidate_ids=np.array([r['index'] for r in medoids]), centers_px=centers,
                     W_geom=w_geom, W_app=w_app, S=combined),
        dict(config=config, reference_image_id=reference.name,
             image_size_wh=list(cand['grid'].analysis_size_wh), source_sha256=cand['hash']), records)
    location_path = run / 'candidate_coordinates.csv'
    roundtrip = write_locations(location_path, cand['grid'], arrays)
    count = lambda rs, t: sum(r['candidate_type'] == t for r in rs)
    counts = dict(supported_land=count(supported, TYPES[0]), supported_bank=count(supported, TYPES[1]),
                  medoid_land=count(medoids, TYPES[0]), medoid_bank=count(medoids, TYPES[1]),
                  medoid_total=len(medoids), support_rejections=dict(rejected),
                  chained_clusters=sum(c['chained_beyond_threshold'] for c in clusters))
    summary = dict(status='ready', reference=reference.name, source_sha256=cand['hash'], config=config,
                   analysis_gsd_nominal_m=ANALYSIS_GSD_M, grid=asdict(cand['grid']), crs='EPSG:4326',
                   weights=dict(lambda_g=settings['lambda_g'], lambda_a=settings['lambda_a']),
                   candidates=cand['info'], counts=counts, descriptor_count=metadata['count'],
                   nonzero_descriptor_count=int(np.count_nonzero(np.any(combined != 0, axis=1))),
                   max_native_roundtrip_error_px=roundtrip, versions={p: version(p) for p in PACKAGES},
                   artifact_sha256={p.relative_to(run).as_posix(): sha256(p) for p in (
                       folder / 'metadata.json', folder / 'reference_candidates.csv',
                       folder / 'reference_descriptors.npz', location_path)},
                   elapsed_seconds=perf_counter() - started)
    write_json(run / 'summary.json', summary)
    return dict(tau_s_px=tau, radius_px=radius, run=run, medoids=medoids, **counts)


# ---------------------------------------------------------------- figures

def base_image(cand):
    shown = np.where(cand['valid'][..., None], cand['rgb'], 255).astype(float)
    shown[cand['interior']] = .55 * shown[cand['interior']] + .45 * np.array([0, 120, 255])
    return shown.astype(np.uint8)


def to_px(rows, h):
    return np.array([[r['x_m'] / ANALYSIS_GSD_M, h - r['y_m'] / ANALYSIS_GSD_M] for r in rows]).reshape(-1, 2)


def figure_candidates(cand, path):
    h = cand['valid'].shape[0]
    fig, ax = plt.subplots(figsize=(13, 10.5), layout='constrained')
    ax.imshow(base_image(cand))
    ax.scatter(*to_px(cand['land'], h).T, s=9, c='black', ec='white', lw=.3,
               label=f'land vertices kept: {len(cand["land"])}')
    ax.scatter(*to_px(cand['removed'], h).T, s=42, marker='x', c='#ff2d2d', lw=1.6,
               label=f'removed in the river interior: {len(cand["removed"])}')
    ax.scatter(*to_px(cand['bank'], h).T, s=22, c=COLOURS[TYPES[1]], ec='black', lw=.4,
               label=f'river-bank vertices added: {len(cand["bank"])}')
    i = cand['info']
    ax.set(title=f'Image R candidates before the support check (blue: river interior). Canopy Otsu {i["otsu_used"]:.2f} '
                 f'(valid-pixel Otsu {i["otsu_valid"]:.2f}), {i["hulls"]} canopy hulls',
           xlabel='column (working-grid px, 0.20 m)', ylabel='row (px)')
    ax.legend(loc='lower left', framealpha=.92)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def draw_pair(ax, cand, result, disks=True):
    h = cand['valid'].shape[0]
    ax.imshow(base_image(cand))
    for t in TYPES:
        rows = [r for r in result['medoids'] if r['candidate_type'] == t]
        xy = to_px(rows, h)
        if disks and len(xy):
            ax.add_collection(PatchCollection([Circle(p, result['radius_px']) for p in xy], facecolor='none',
                                              edgecolor='white' if t == TYPES[0] else COLOURS[t], lw=.7, alpha=.85))
        ax.scatter(*xy.T, s=26, c=COLOURS[t], ec='white' if t == TYPES[0] else 'black', lw=.6,
                   label=f'{LABELS[t]}: {len(rows)}', zorder=3)
    ax.set_xlim(0, cand['valid'].shape[1])
    ax.set_ylim(h, 0)


def figure_pair(cand, result, path):
    fig, ax = plt.subplots(figsize=(13, 10.5), layout='constrained')
    draw_pair(ax, cand, result)
    ax.set(title=f'Database tau_s = {result["tau_s_px"]} px, R = {result["radius_px"]} px '
                 f'({result["radius_px"] * ANALYSIS_GSD_M:g} m): {result["medoid_total"]} vertices with descriptor disks',
           xlabel='column (working-grid px, 0.20 m)', ylabel='row (px)')
    ax.legend(loc='lower left', framealpha=.92)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def figure_grid(cand, results, taus, radii, path):
    fig, axes = plt.subplots(len(radii), len(taus), figsize=(6.2 * len(taus), 5.1 * len(radii)),
                             layout='constrained', squeeze=False)
    by = {(r['tau_s_px'], r['radius_px']): r for r in results}
    for i, radius in enumerate(radii):
        for j, tau in enumerate(taus):
            ax, res = axes[i, j], by[tau, radius]
            draw_pair(ax, cand, res, disks=False)
            ax.set_title(f'tau_s = {tau} px, R = {radius} px: {res["medoid_land"]} land + {res["medoid_bank"]} bank',
                         fontsize=11)
            ax.set_xticks([])
            ax.set_yticks([])
    handles = [plt.Line2D([], [], ls='', marker='o', mfc=COLOURS[t], mec='grey', label=LABELS[t]) for t in TYPES]
    fig.legend(handles=handles, loc='lower center', ncol=2, fontsize=11)
    fig.suptitle('Rung Sac demo 2 image R: database vertices for every (tau_s, R); blue = river interior (no vertices)',
                 fontweight='bold')
    fig.savefig(path, dpi=110)
    plt.close(fig)


def report(cand, results, settings, reference):
    i = cand['info']
    lines = ['# Rung Sac demo 2: reference databases', '',
             f'Image R `{reference.name}`, working grid {cand["grid"].analysis_size_wh[0]} x '
             f'{cand["grid"].analysis_size_wh[1]} px at {ANALYSIS_GSD_M} m/px, {int(cand["valid"].sum()):,} valid pixels.',
             f'Canopy Otsu threshold {i["otsu_used"]:.2f} ({"valid pixels without the river" if settings["otsu_without_river"] else "valid pixels"}; '
             f'valid-pixel Otsu {i["otsu_valid"]:.2f}), {i["hulls"]} canopy hulls. River interior {i["river_interior_px"]:,} px '
             f'(core {settings["river_core_px"]} px, shore band {settings["river_shore_px"]} px).', '',
             f'Raw order-three vertices {i["raw"]}, removed in the river interior {i["removed_in_river"]}, '
             f'land kept {i["land"]}, river-bank vertices added {i["bank"]} (from {i["bank_pixels"]:,} bank pixels).',
             f'Clustering: {"each type separately" if settings["cluster_types_separately"] else "both types together"}.', '',
             '| tau_s (px) | R (px) | R (m) | Supported land | Supported bank | Database land | Database bank | Database total |',
             '|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in results:
        lines.append(f'| {r["tau_s_px"]} | {r["radius_px"]} | {r["radius_px"] * ANALYSIS_GSD_M:g} | {r["supported_land"]} | '
                     f'{r["supported_bank"]} | {r["medoid_land"]} | {r["medoid_bank"]} | {r["medoid_total"]} |')
    return '\n'.join(lines) + '\n'


def run(reference, settings_path):
    started = perf_counter()
    settings = load_settings(settings_path)
    cand = candidates(reference, settings)
    print(f'Candidates: {cand["info"]}', flush=True)
    batch = create_run(RUNS_ROOT)
    figures = batch / 'figures'
    figures.mkdir()
    figure_candidates(cand, figures / 'candidates_before_support.png')
    results = []
    for radius in settings['radius_px']:
        for tau in settings['tau_s_px']:
            res = build_pair(cand, tau, radius, settings, batch, reference)
            figure_pair(cand, res, figures / f'tau_s_{tau}px_R_{radius}px.png')
            print(f'tau_s={tau:>3} R={radius:>3}: {res["medoid_land"]} land + {res["medoid_bank"]} bank', flush=True)
            results.append(res)
    figure_grid(cand, results, settings['tau_s_px'], settings['radius_px'], figures / 'all_pairs.png')
    (batch / 'report.md').write_text(report(cand, results, settings, reference), encoding='utf-8')
    write_json(batch / 'summary.json', dict(
        reference=str(reference), source_sha256=cand['hash'], settings=settings, candidates=cand['info'],
        pairs=[{k: v for k, v in r.items() if k not in ('run', 'medoids')} | dict(folder=r['run'].name)
               for r in results], elapsed_seconds=perf_counter() - started))
    return batch


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--reference', required=True, type=lambda p: Path(p).resolve())
    parser.add_argument('--config', type=lambda p: Path(p).resolve(), default=HERE / 'configs' / 'pairs.json')
    args = parser.parse_args()
    try:
        print(f'Done: {run(args.reference, args.config)}')
    except (OSError, ValueError) as exc:
        parser.exit(2, f'Build failed: {exc}\n')


if __name__ == '__main__':
    main()
