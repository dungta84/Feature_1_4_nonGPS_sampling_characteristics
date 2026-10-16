"""No-EDT candidate experiment on unchanged overlapping convex hulls.

Sample nearest continuous hull distances, refine junctions numerically and audit
against every hull. This does not invoke EDT or modify production algorithms.
"""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
from PIL import Image

from experiments.algorithm_1.phase_05_candidates.code.hull_distance_candidates import search_candidates
from experiments.algorithm_1.phase_05_candidates.code.run_lab_hull_no_edt import DEFAULT_SOURCE
from experiments.algorithm_1.phase_05_candidates.code.run_lab_hull_edt import to_regions
from experiments.overlap_resolution.common import load_geometries
from experiments.overlap_resolution.metrics import family_report

ROOT = Path(__file__).resolve().parents[4]
OUTPUT_ROOT = ROOT/'experiments/algorithm_1/testing/phase_05_candidates/runs/trials'


def snapshot(paths):
    files = set()
    for path in paths:
        files.update((p for p in path.rglob('*') if p.is_file()) if path.is_dir() else [path])
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n',encoding='utf-8')


def geojson(records):
    return dict(type='FeatureCollection', features=[dict(type='Feature',properties=r,
                geometry=dict(type='Point',coordinates=[r['x_m'],r['y_m']])) for r in records])


def draw(ax, rgb, hulls, records, gsd, title):
    h, w = rgb.shape[:2]
    ax.imshow(rgb, extent=(0,w,0,h), origin='upper')
    lines = [np.vstack([r,r[0]])/gsd for region in to_regions(hulls) for r in region.rings]
    ax.add_collection(LineCollection(lines, colors='yellow', linewidths=.55))
    if records:
        xy = np.array([[r['x_m'],r['y_m']] for r in records])/gsd
        ax.scatter(*xy.T, c='#16c768', edgecolors='white', linewidths=.6, s=30, zorder=3)
    ax.set(xlim=(0,w), ylim=(0,h), aspect='equal', xlabel='x (px, right)', ylabel='y (px, up)', title=title)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-run', type=Path, default=DEFAULT_SOURCE)
    parser.add_argument('--steps-px', type=float, nargs='+', default=[2,1,.5])
    args = parser.parse_args()
    if any(not np.isfinite(s) or s <= 0 for s in args.steps_px):
        parser.error('Sampling steps must be finite and positive')
    source = args.source_run.resolve()
    meta = json.loads((source/'metrics/summary.json').read_text(encoding='utf-8'))
    image = ROOT/meta['config']['image']
    protected = [source, image]
    hashes = snapshot(protected)
    if hashes[image.relative_to(ROOT).as_posix()] != meta['image_sha256']:
        raise ValueError('Source image hash mismatch')
    hulls = load_geometries(source/'geometry/hulls.geojson')
    original = load_geometries(source/'geometry/original.geojson')
    if hulls.keys() != original.keys() or any(not hulls[k].equals(original[k].convex_hull) for k in hulls):
        raise ValueError('Stored hulls differ from convex hulls of original regions')
    rgb = np.asarray(Image.open(image).convert('RGB'))
    h,w = rgb.shape[:2]
    gsd = float(meta['config']['gsd_m_per_px'])
    extent = (0,w*gsd,0,h*gsd)
    run = OUTPUT_ROOT/datetime.now(
        timezone(timedelta(hours=7))).strftime('run_%Y%m%d_%H%M%S_%f_hull_distance_no_edt')
    run.mkdir(parents=True, exist_ok=False)
    for name in ('figures','geometry','metrics','logs'):
        (run/name).mkdir()
    print(run, flush=True)
    shutil.copyfile(source/'geometry/hulls.geojson', run/'geometry/hulls_no_edt.geojson')
    write_json(run/'logs/command.json', dict(interpreter=sys.executable,argv=sys.argv,cwd=str(Path.cwd())))
    candidates, passes = [], []
    for step in args.steps_px:
        started = time.perf_counter()
        found, attempts, labels, xs, ys = search_candidates(hulls, extent, gsd, step,
                                                          progress=lambda message: print(message,flush=True))
        new = 0
        for record in found:
            matches = [c for c in candidates if c['active_region_ids'] == record['active_region_ids']
                       and np.hypot(c['x_m']-record['x_m'],c['y_m']-record['y_m'])/gsd <= .001]
            if not matches:
                candidates.append(dict(record))
                new += 1
            elif record['tie_residual_m'] < matches[0]['tie_residual_m']:
                matches[0].update(record)
        key = f'{step:g}px'
        np.savez_compressed(run/f'geometry/nearest_hull_owners_{key}.npz', labels=labels, x_px=xs, y_px=ys)
        write_json(run/f'metrics/refinement_{key}.json',dict(candidates=found,attempts=attempts))
        entry = dict(step_px=step,grid_shape=list(labels.shape),seed_count=len(attempts),candidate_count=len(found),
                     new_in_union=new,union_count=len(candidates),elapsed_seconds=time.perf_counter()-started,
                     rejection_counts=dict(Counter(r['rejection_reason'] for r in attempts if r['rejection_reason'])))
        passes.append(entry)
        print(entry,flush=True)
    candidates.sort(key=lambda r:(r['x_m'],r['y_m'],r['active_region_ids']))
    for i,record in enumerate(candidates):
        record.update(index=i, candidate_type='numerically_refined_interior_order_three',
                      candidate_id_scope='this no-EDT run only; not historical CGAL candidate IDs')
    write_json(run/'geometry/candidates.geojson', geojson(candidates))
    write_json(run/'metrics/candidates.json', candidates)
    fig,ax = plt.subplots(figsize=(10,12),constrained_layout=True)
    draw(ax,rgb,hulls,candidates,gsd,f'All raw numerical candidates, no EDT, no spatial filtering: {len(candidates)} points')
    fig.savefig(run/'figures/candidates_no_edt.png',dpi=170)
    plt.close(fig)
    if snapshot(protected) != hashes:
        raise AssertionError('Source inputs/history changed')
    summary = dict(source_run=source.relative_to(ROOT).as_posix(),input_sha256=hashes,inputs_unchanged=True,
                   backend='experimental numerical nearest-hull distances + bounded least-squares refinement',
                   used_edt=False,applied_inset=False,merged_regions=False,parent_ids_preserved=True,
                   hull_file_byte_identical=hashlib.sha256((run/'geometry/hulls_no_edt.geojson').read_bytes()).hexdigest()
                     == hashes[(source/'geometry/hulls.geojson').relative_to(ROOT).as_posix()],
                   family=family_report(hulls),gsd_m_per_px=gsd,passes=passes,
                   raw_candidate_count=len(candidates),spatial_filter_applied=False,
                   max_tie_residual_px=max((r['tie_residual_m']/gsd for r in candidates),default=None),
                   min_fourth_margin_px=min((r['fourth_site_margin_m']/gsd for r in candidates),default=None),
                   tie_tolerance_px=.001,dedup_tolerance_px=.001,min_jacobian_singular_value=1e-8,
                   certified_complete=False)
    write_json(run/'metrics/summary.json',summary)
    lines = ['# Convex hull candidates without EDT', '',
             f'{len(hulls)} original convex hulls retained unchanged, including overlap; no EDT/inset/merge.',
             f'Raw numerically validated candidates: **{len(candidates)}**. No tau_s, NMS or CC selection applied.',
             '', 'Backend: float64 continuous polygon-distance evaluation with sampled junction seeds and bounded numerical refinement.',
             'CGAL cannot directly accept these intersecting hull boundaries; this output is not CGAL-certified.',
             '', '| Sampling step px | Seeds | Valid distinct candidates | New in accumulated union | Time seconds |',
             '|---|---|---|---|---|']
    for p in passes:
        lines.append(f'| {p["step_px"]} | {p["seed_count"]} | {p["candidate_count"]} | {p["new_in_union"]} | {p["elapsed_seconds"]:.3f} |')
    lines += ['', 'All retained numerical points pass distances to all 106 original hulls: outside union, three distinct nearest IDs,',
              'triple residual <=0.001 px and fourth-site gap >0.001 px. Nonisolated/numerically singular ties are excluded (Jacobian sigma_min <=1e-8).',
              'Roots are merged only for equal active-region triples within 0.001 px. Final raw output is the union of validated roots from all sampling passes.',
              'Sampled ownership is a diagnostic raster; it does not cut polygons or assign overlapping geometry to a single site for distance evaluation.',
              '', 'Candidate indices are new and local to this run; original region IDs and hull geometry are preserved.',
              'Grid refinement is a sensitivity check, not a proof of completeness. Thin Voronoi cells, near-degeneracies or missed seeds can cause omissions.',
              'No full continuous GVD edges/cells, boundary Gamma candidates, Phase 06 descriptors, weights or localization are constructed.',
              'GSD 0.1 m/px is assumed. Source segmentation limitations remain. Source hashes verified unchanged.',
              '', '![Raw no-EDT candidates](figures/candidates_no_edt.png)']
    (run/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(f'COMPLETE: {len(candidates)} raw numerical candidates; no spatial filtering',flush=True)


if __name__ == '__main__':
    main()
