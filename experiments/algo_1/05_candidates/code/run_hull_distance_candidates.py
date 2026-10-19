"""No-EDT candidate experiment on unchanged overlapping convex hulls.

Sample nearest continuous hull distances, refine junctions numerically and audit
against every hull. This does not invoke EDT or modify production algorithms.
"""
from experiments.algo_1.common import new_run_path
from importlib import import_module
import argparse
from collections import Counter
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

union_candidates = import_module('experiments.algo_1.05_candidates.code.hull_distance_candidates').union_candidates
from experiments.algo_1.common import long_path, read_json, resolve_history, positive_values, sha256
cluster_candidates = import_module('experiments.algo_1.05_candidates.code.filter_candidates').cluster_candidates
revalidate = import_module('experiments.algo_1.05_candidates.code.filter_candidates').revalidate
from gvd_uav.image_io import load_rgb, segment_rgb, SegmentationParams
from gvd_uav.canopy_regions import find_canopy_regions
from shapely.geometry import mapping
DEFAULT_SOURCE = Path(__file__).resolve().parents[4]/'experiments/algo_1/testing/05_candidates/runs/trials/run_lab_hull_edt'
to_regions = import_module('experiments.algo_1.04_gvd.code.geometry').to_regions
from experiments.trials.overlap_resolution.common import load_geometries
from experiments.trials.overlap_resolution.metrics import family_report

ROOT = Path(__file__).resolve().parents[4]
OUTPUT_ROOT = ROOT/'experiments/algo_1/testing/05_candidates/runs/trials'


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


def json_safe(value):
    if isinstance(value, dict):
        return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


def run_candidates(*, image=None, source_run=None, raw_cache=None, taus=(), steps=(2, 1, .5),
                   gsd=.1, segmentation=None, output=None):
    if sum(x is not None for x in (image, source_run, raw_cache)) != 1:
        raise ValueError('Choose exactly one RGB image, saved hull source, or raw-candidate cache')
    steps = positive_values(list(steps), 'grid steps')
    taus = positive_values(list(taus), 'tau values') if taus else []
    positive_values([gsd], 'gsd')
    started = time.perf_counter()
    protected, cached, original, seg = [], None, None, None
    if image is not None:
        image = long_path(ROOT/image)
        rgb = load_rgb(str(image))
        params = SegmentationParams(**(segmentation or dict(veg_feature='lab', region_mode='crowns')))
        seg = segment_rgb(rgb, gsd, params)
        original = find_canopy_regions(seg.raster)
        hulls = {k: geom.convex_hull for k, geom in original.geoms.items()}
    else:
        source = resolve_history(raw_cache or source_run)
        meta = read_json(source/'metrics/summary.json')
        if raw_cache is not None:
            if meta.get('used_edt') or meta.get('spatial_filter_applied'):
                raise ValueError('Raw cache must be an unfiltered no-EDT candidate result')
            upstream = resolve_history(meta['source_run']) if 'reference_image' not in meta else source
            parent = read_json(upstream/'metrics/summary.json')
            image = long_path(ROOT/meta.get('reference_image', parent['config']['image']))
            gsd = meta['gsd_m_per_px']
            hull_path = source/'geometry/hulls_no_edt.geojson'
            cached = read_json(source/'metrics/candidates.json')
            for record in cached:
                if record.get('fourth_site_margin_m') is None:
                    record['fourth_site_margin_m'] = float('inf')
            if len(cached) != meta['raw_candidate_count']:
                raise ValueError('Cached raw count mismatch')
            protected.append(source/'metrics/candidates.json')
        else:
            image = long_path(ROOT/meta['config']['image'])
            gsd = meta['config']['gsd_m_per_px']
            hull_path = source/'geometry/hulls.geojson'
            originals = load_geometries(source/'geometry/original.geojson')
            protected.append(source/'geometry/original.geojson')
        hulls = load_geometries(hull_path)
        if raw_cache is None and (hulls.keys() != originals.keys() or any(not hulls[k].equals(originals[k].convex_hull) for k in hulls)):
            raise ValueError('Stored hulls differ from convex hulls of original regions')
        protected += [hull_path, source/'metrics/summary.json']
        expected = meta.get('image_sha256') or meta.get('input_sha256', {}).get(str(image).removeprefix('\\\\?\\').replace('\\', '/'))
        # Historical image hash is recorded with a repository-relative key.
        expected = expected or meta.get('input_sha256', {}).get(Path(str(image).removeprefix('\\\\?\\')).relative_to(ROOT).as_posix())
        if expected and sha256(image) != expected:
            raise ValueError('Source RGB hash mismatch')
        rgb = np.asarray(Image.open(image).convert('RGB'))
    protected.append(image)
    hashes = {str(p): sha256(p) for p in protected}
    positive_values([gsd], 'gsd')
    extent = (0, rgb.shape[1]*gsd, 0, rgb.shape[0]*gsd)
    if cached is not None:
        candidates, passes, artifacts = cached, [], []
    elif len(hulls) >= 3:
        candidates, passes, artifacts = union_candidates(hulls, extent, gsd, steps)
    else:
        candidates, passes, artifacts = [], [], []
    checked = revalidate(candidates, hulls, extent, .001*gsd) if candidates else []
    if any(not r['valid'] for r in checked):
        raise ValueError('Raw candidate failed unchanged geometric validation')
    run = long_path(output or new_run_path(OUTPUT_ROOT, 'run_candidates'))
    run.mkdir(parents=True, exist_ok=False)
    for name in ('figures', 'geometry', 'metrics', 'logs'):
        (run/name).mkdir()
    if image is not None and seg is not None:
        Image.fromarray(np.rint(rgb*255).astype(np.uint8)).save(run/'input.png')
        np.savez_compressed(run/'geometry/labels.npz', original_labels=seg.raster.labels, separated_labels=original.labels)
        write_json(run/'geometry/original.geojson', dict(type='FeatureCollection', features=[dict(
            type='Feature', properties=dict(region_id=int(k)), geometry=mapping(g)) for k, g in original.geoms.items()]))
    write_json(run/'geometry/hulls_no_edt.geojson', dict(type='FeatureCollection', features=[dict(
        type='Feature', properties=dict(region_id=int(k)), geometry=mapping(g)) for k, g in hulls.items()]))
    # Preserve exact saved hull bytes when reusing an upstream hull file.
    if raw_cache is not None or source_run is not None:
        shutil.copyfile(hull_path, run/'geometry/hulls_no_edt.geojson')
    write_json(run/'metrics/candidates.json', json_safe(candidates))
    write_json(run/'geometry/candidates.geojson', json_safe(geojson(candidates)))
    for step, attempts, labels, xs, ys in artifacts:
        np.savez_compressed(run/f'geometry/nearest_hull_owners_{step:g}px.npz', labels=labels, x_px=xs, y_px=ys)
        write_json(run/f'metrics/refinement_{step:g}px.json', json_safe(attempts))
    import csv
    results = []
    for tau in taus:
        clusters, assignments = cluster_candidates(checked, tau, gsd)
        records = [dict(candidate_id=r['index'], center_px=[r['x_m']/gsd, r['y_m']/gsd],
                        source_properties=json_safe(r)) for r in assignments if r['retained']]
        write_json(run/f'metrics/tau_{tau:g}.json', dict(tau_s_px=tau, retained_count=len(records),
                   records=records, clusters=clusters, assignments=json_safe(assignments)))
        with (run/f'metrics/candidates_tau_{tau:g}.csv').open('x', newline='', encoding='utf-8') as f:
            writer = csv.writer(f); writer.writerow(['candidate_id', 'x_px', 'y_px'])
            writer.writerows([r['candidate_id'], *r['center_px']] for r in records)
        results.append(dict(tau_s_px=tau, retained_count=len(records)))
        fig, ax = plt.subplots(figsize=(8, 9), constrained_layout=True)
        draw(ax, rgb, hulls, [r for r in assignments if r['retained']], gsd, f'tau_s={tau:g} px; {len(records)} retained')
        fig.savefig(run/f'figures/tau_{tau:g}.png', dpi=130); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 9), constrained_layout=True)
    draw(ax, rgb, hulls, candidates, gsd, f'{len(hulls)} hulls; {len(candidates)} raw no-EDT candidates')
    fig.savefig(run/'figures/candidates_no_edt.png', dpi=130); plt.close(fig)
    image_key = str(image).removeprefix('\\\\?\\')
    try: image_key = Path(image_key).relative_to(ROOT).as_posix()
    except ValueError: pass
    summary = dict(schema='candidate_bundle_v1', reference_image=image_key, image_sha256=sha256(image),
                   config=dict(image=image_key, gsd_m_per_px=gsd, segmentation=segmentation or dict(veg_feature='lab', region_mode='crowns')),
                   image_size_wh=[rgb.shape[1], rgb.shape[0]], gsd_m_per_px=gsd, hull_count=len(hulls),
                   raw_candidate_count=len(candidates), results=results, passes=passes,
                   status='completed' if len(hulls) >= 3 else 'insufficient_regions',
                   raw_cache_reused=raw_cache is not None, source_run=str(raw_cache or source_run or ''),
                   used_edt=False, spatial_filter_applied=False, parent_ids_preserved=True,
                   hull_file_byte_identical=(sha256(hull_path) == sha256(run/'geometry/hulls_no_edt.geojson')) if seg is None else None,
                   input_sha256=hashes, inputs_unchanged=all(sha256(p) == h for p, h in hashes.items()),
                   seconds=time.perf_counter()-started, certified_complete=False)
    if not summary['inputs_unchanged']: raise ValueError('Source changed during run')
    write_json(run/'metrics/summary.json', summary)
    write_json(run/'logs/command.json', dict(interpreter=sys.executable, argv=sys.argv))
    (run/'summary.md').write_text(f'# Candidate sweep\n\n{len(hulls)} hulls; {len(candidates)} raw vertices.\n'
        'Same no-EDT numerical method; original region IDs retained. No completeness certification.\n'+
        '\n'.join(f'- tau={r["tau_s_px"]:g}: {r["retained_count"]} retained' for r in results)+'\n', encoding='utf-8')
    write_json(run/'manifest.json', dict(complete=True, files={p.relative_to(run).as_posix(): sha256(p)
               for p in sorted(run.rglob('*')) if p.is_file()}))
    print(str(run), flush=True)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--source-run', type=Path)
    group.add_argument('--image', type=Path)
    group.add_argument('--raw-cache', type=Path)
    parser.add_argument('--steps-px', type=float, nargs='+', default=[2, 1, .5])
    parser.add_argument('--tau-s', type=float, nargs='+', default=[])
    parser.add_argument('--gsd', type=float, default=.1)
    args = parser.parse_args(argv)
    run_candidates(image=args.image, raw_cache=args.raw_cache,
                   source_run=args.source_run or (DEFAULT_SOURCE if args.image is None and args.raw_cache is None else None),
                   taus=args.tau_s, steps=args.steps_px, gsd=args.gsd)


if __name__ == '__main__':
    main()
