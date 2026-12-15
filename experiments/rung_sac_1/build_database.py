"""Rung Sac demo 1 (48 queries): reference database with the river handling of `rung_sac_2`,
white areas of image R removed before every Otsu threshold.

Same steps as `rung_sac_2.build_database` (river interior removed, river-bank vertices as a second
type, canopy Otsu without the river, CC medoids per type), with one addition:

0. Usable pixels = alpha-valid pixels that are not white. Image R is a narrow strip whose surroundings
   are white NoData; white pixels (every RGB channel >= `white_min_rgb` on the working grid) would pull
   the Lab Otsu threshold down, so they are dropped from the mask used for Otsu, canopy hulls, the river,
   bank edges and the descriptor-disk support check.

Default pair tau_s = 20 px, R = 80 px (configs/pairs.json). Output under runs/database/run*/.
"""

import argparse
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np

from core.common import read_json, write_json
from experiments.algo_1.river_tree_research.code.main_river import extract_main_river
from experiments.rung_sac.build_database import create_run, raw_vertices, sha256, valid_otsu
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference
from experiments.rung_sac.river_bank_vertices import bank_vertices, canopy_and_hulls
from experiments.rung_sac.water_vertex_audit import zone_of
from experiments.rung_sac_2 import build_database as rs2
from experiments.rung_sac_2.build_database import TYPES, build_pair

HERE = Path(__file__).resolve().parent
RUNS_ROOT = HERE / 'runs' / 'database'


def load_settings(path):
    values = rs2.load_settings(path)
    if not 0 < values.get('white_min_rgb', 0) <= 255:
        raise ValueError('white_min_rgb must be in 1..255')
    return values


def usable_mask(rgb, alpha_valid, white_min):
    """Alpha-valid pixels minus white ones (all channels >= white_min)."""
    white = alpha_valid & (rgb.min(axis=2) >= white_min)
    return alpha_valid & ~white, int(white.sum())


def candidates(reference, settings):
    """`rung_sac_2.build_database.candidates` on the usable (non-white) mask."""
    grid, rgb, alpha_valid = read_reference(reference)  # rgb is 255 (white) outside alpha
    valid, white_in_alpha = usable_mask(rgb, alpha_valid, settings['white_min_rgb'])
    if not valid.any():
        raise ValueError('No usable pixels in image R')
    image_hash = sha256(reference)
    whole = valid_otsu(rgb, np.ones_like(valid))  # diagnostic only: white NoData included
    first = valid_otsu(rgb, valid)
    canopy, hulls = canopy_and_hulls(rgb, valid, first)
    water = valid & ~canopy
    if settings.get('river', True):
        masks, river_stats = extract_main_river(water, settings['river_core_px'], settings['river_shore_px'])
        interior, river = masks['excluded_main_river'], masks['main_river_expanded']
    else:  # image R without a river: no interior removal, no bank vertices
        interior = river = np.zeros_like(valid)
        river_stats = dict(status='disabled_no_river', wide_core_components=0)
    threshold = first
    if settings['otsu_without_river'] and river.any():
        threshold = valid_otsu(rgb, valid & ~river)
        canopy, hulls = canopy_and_hulls(rgb, valid, threshold)
    checked, _, hull_count, reused = raw_vertices(image_hash, rgb, valid, RUNS_ROOT / 'raw_vertices', threshold)
    if hull_count != len(hulls):
        raise ValueError(f'Hull count mismatch: {hull_count} in raw_vertices, {len(hulls)} for the bank')
    h = valid.shape[0]
    in_river = zone_of(checked, np.where(interior, 0, 2), h) == 0
    land = [dict(row, candidate_type=TYPES[0]) for row, out in zip(checked, in_river) if not out]
    removed = [row for row, out in zip(checked, in_river) if out]
    bank, bank_px = [], 0
    if river.any():
        land_or_river = valid & ~(water & ~river)
        bank, bank_px = bank_vertices(river, land_or_river, hulls, ANALYSIS_GSD_M,
                                      max(r['index'] for r in checked) + 1)
        if any(zone_of([b], np.where(interior, 0, 2), h)[0] == 0 for b in bank):
            raise ValueError('A bank vertex lies in the river interior')
    info = dict(alpha_valid_px=int(alpha_valid.sum()), white_in_alpha_px=white_in_alpha,
                white_nodata_px=int((~alpha_valid).sum()), usable_px=int(valid.sum()),
                otsu_whole_image=whole, otsu_valid=first, otsu_used=threshold, hulls=len(hulls),
                river_status=river_stats['status'], river_wide_cores=river_stats['wide_core_components'],
                raw=len(checked), raw_reused=reused, removed_in_river=len(removed), land=len(land),
                bank=len(bank), bank_pixels=bank_px, river_interior_px=int(interior.sum()),
                river_with_shore_px=int(river.sum()))
    return dict(grid=grid, rgb=rgb, valid=valid, hash=image_hash, interior=interior, river=river,
                land=land, bank=bank, removed=removed, info=info)


def figsize(cand, width=9.0):
    """Same drawing as rung_sac_2, figure shaped to the tall strip of image R."""
    h, w = cand['valid'].shape
    return width, width * h / w * 0.93 + 1.2


def figure_candidates(cand, path):
    h = cand['valid'].shape[0]
    fig, ax = plt.subplots(figsize=figsize(cand), layout='constrained')
    ax.imshow(rs2.base_image(cand))
    ax.scatter(*rs2.to_px(cand['land'], h).T, s=6, c='black', ec='white', lw=.3,
               label=f'land vertices: {len(cand["land"])}')
    if cand['removed']:
        ax.scatter(*rs2.to_px(cand['removed'], h).T, s=42, marker='x', c='#ff2d2d', lw=1.6,
                   label=f'removed in the river interior: {len(cand["removed"])}')
    if cand['bank']:
        ax.scatter(*rs2.to_px(cand['bank'], h).T, s=22, c=rs2.COLOURS[TYPES[1]], ec='black', lw=.4,
                   label=f'river-bank vertices: {len(cand["bank"])}')
    i = cand['info']
    ax.set_title(f'Image R candidates before the support check\nCanopy Otsu {i["otsu_used"]:.2f} on non-white valid pixels '
                 f'(whole image with white: {i["otsu_whole_image"]:.2f}); {i["hulls"]} canopy hulls; no river',
                 fontsize=10)
    ax.set(xlabel='column (working-grid px, 0.20 m)', ylabel='row (px)')
    ax.legend(loc='upper right', framealpha=.92)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def figure_pair(cand, result, path):
    fig, ax = plt.subplots(figsize=figsize(cand), layout='constrained')
    rs2.draw_pair(ax, cand, result)
    ax.set_title(f'Database tau_s = {result["tau_s_px"]} px, R = {result["radius_px"]} px '
                 f'({result["radius_px"] * ANALYSIS_GSD_M:g} m):\n{result["medoid_total"]} vertices with descriptor disks',
                 fontsize=10)
    ax.set(xlabel='column (working-grid px, 0.20 m)', ylabel='row (px)')
    ax.legend(loc='upper right', framealpha=.92)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def report(cand, results, settings, reference):
    i = cand['info']
    w, h = cand['grid'].analysis_size_wh
    lines = ['# Rung Sac demo 1: reference database', '',
             f'Image R `{reference.name}`, working grid {w} x {h} px at {ANALYSIS_GSD_M} m/px.',
             f'White NoData outside the alpha mask {i["white_nodata_px"]:,} px ({100 * i["white_nodata_px"] / (w * h):.1f} % '
             f'of the grid); white pixels inside the alpha mask (all RGB >= {settings["white_min_rgb"]}) '
             f'{i["white_in_alpha_px"]:,} px. Usable pixels {i["usable_px"]:,}.',
             f'Lab Otsu: whole image with white {i["otsu_whole_image"]:.2f} (not used), usable pixels '
             f'{i["otsu_valid"]:.2f}, used for the canopy {i["otsu_used"]:.2f} '
             f'({"usable pixels without the river" if settings["otsu_without_river"] else "usable pixels"}); '
             f'{i["hulls"]} canopy hulls.',
             f'River: {i["river_status"]} ({i["river_wide_cores"]} wide cores), interior {i["river_interior_px"]:,} px '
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
    (batch / 'report.md').write_text(report(cand, results, settings, reference), encoding='utf-8')
    write_json(batch / 'summary.json', dict(
        reference=str(reference), source_sha256=cand['hash'], settings=settings, candidates=cand['info'],
        grid=asdict(cand['grid']),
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
