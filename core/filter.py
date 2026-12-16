"""Compare strict-distance connected clusters; retain one original medoid each."""
from core.common import new_run_path
from importlib import import_module
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
from scipy.sparse.csgraph import connected_components
from numbers import Integral
from shapely.geometry import shape

to_regions = import_module('core.geometry').to_regions
validate_vertices = import_module('core.geometry').validate_vertices
from gvd_uav.image_io import load_rgb


def load_geometries(path):
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    if document.get("type") != "FeatureCollection":
        raise ValueError("expected a GeoJSON FeatureCollection")
    result = {}
    for feature in document["features"]:
        ident = feature.get("properties", {}).get("region_id")
        validate_id(ident)
        if ident in result:
            raise ValueError(f"duplicate region_id {ident}")
        result[ident] = shape(feature["geometry"])
    return result


def validate_id(ident):
    if (not isinstance(ident, Integral) or isinstance(ident, (bool, np.bool_))
            or ident <= 0 or ident > np.iinfo(np.int64).max):
        raise ValueError("region IDs must be positive int64 integers; zero is background")


ROOT = Path(__file__).resolve().parents[1]


def revalidate(records, geometries, extent, tolerance):
    """Recheck source coordinates, preserving IDs and recording rejected input."""
    if len({r['index'] for r in records}) != len(records):
        raise ValueError('Duplicate candidate indices')
    checked = []
    for record in sorted(records, key=lambda r: r['index']):
        xy = np.array([[record['x_m'], record['y_m']]], dtype=float)
        ids = record['active_region_ids']
        if not np.isfinite(xy).all() or len(ids) != 3 or any(k not in geometries for k in ids):
            raise ValueError('Malformed candidate coordinate or active IDs')
        gvd = SimpleNamespace(vertices=xy, regions=np.array([ids]))
        result = validate_vertices(gvd, geometries, extent, tolerance)
        new = dict(record)
        if result:
            new.update({k:v for k,v in result[0].items() if k != 'index'})
            new['rejection_reason'] = None if new['valid'] else 'invalid_order_three_geometry'
        else:
            new.update(valid=False, rejection_reason='outside_interior_domain')
        checked.append(new)
    return checked


def cluster_candidates(records, threshold_px, gsd):
    if not np.isfinite(threshold_px) or threshold_px <= 0 or not np.isfinite(gsd) or gsd <= 0:
        raise ValueError('Threshold and GSD must be finite and positive')
    records = sorted(records, key=lambda r:r['index'])
    if len({r['index'] for r in records}) != len(records):
        raise ValueError('Duplicate candidate indices')
    if not records:
        return [], []
    xy = np.array([[r['x_m'],r['y_m']] for r in records], dtype=float)/gsd
    if not np.isfinite(xy).all():
        raise ValueError('Nonfinite coordinates')
    distances = np.linalg.norm(xy[:,None]-xy[None,:], axis=2)
    count, labels = connected_components(distances < threshold_px, directed=False)
    clusters, assignments = [], []
    for cid in range(count):
        members = np.flatnonzero(labels == cid)
        within = distances[np.ix_(members,members)]
        totals = within.sum(axis=1)
        # Exact equal totals use the prescribed deterministic tie breakers.
        choice = min(range(len(members)), key=lambda j:(float(totals[j]),
            records[members[j]]['tie_residual_m'], -records[members[j]]['fourth_site_margin_m'],
            records[members[j]]['index']))
        rep = members[choice]
        diameter = float(within.max())
        clusters.append(dict(cluster_id=cid, member_indices=[records[j]['index'] for j in members],
            representative_index=records[rep]['index'], size=len(members), diameter_px=diameter,
            chained_beyond_threshold=bool(diameter >= threshold_px),
            max_distance_to_representative_px=float(distances[members,rep].max()),
            mean_distance_to_representative_px=float(distances[members,rep].mean())))
        for j in members:
            assignments.append(dict(records[j], cluster_id=cid, representative_index=records[rep]['index'],
                retained=bool(j == rep), distance_to_representative_px=float(distances[j,rep])))
    return clusters, sorted(assignments,key=lambda r:r['index'])


def write_json(path, value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def write_csv(path, records, fields):
    with path.open('w',newline='',encoding='utf-8') as stream:
        writer = csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore')
        writer.writeheader()
        for record in records:
            writer.writerow({k:json.dumps(record[k]) if isinstance(record.get(k),list) else record.get(k)
                             for k in fields})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=ROOT/'experiments/algo_1/configs/candidate_clustering.json')
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text(encoding='utf-8'))
    source = ROOT/cfg['source_run']
    summary = json.loads((source/'metrics/summary.json').read_text(encoding='utf-8'))
    inputs = [source/'metrics/candidates.json', source/'geometry/handoff.geojson', source/'metrics/summary.json',
              ROOT/summary['config']['image'], args.config.resolve()]
    hashes = {p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    if hashes[summary['config']['image']] != summary['image_sha256']:
        raise ValueError('Source image hash mismatch')
    rgb = load_rgb(str(inputs[3]))
    h,w = rgb.shape[:2]
    gsd = float(summary['config']['gsd_m_per_px'])
    extent = (0,w*gsd,0,h*gsd)
    geoms = load_geometries(inputs[1])
    original = json.loads(inputs[0].read_text(encoding='utf-8'))
    checked = revalidate(original,geoms,extent,cfg['tie_tolerance_px']*gsd)
    valid = [r for r in checked if r['valid']]
    run = new_run_path(ROOT/'experiments/algo_1/testing/05_candidates/runs/trials', 'run_candidate_clustering')
    run.mkdir(parents=True,exist_ok=False)
    for name in ('figures','metrics','geometry','logs'):
        (run/name).mkdir()
    write_json(run/'logs/command.json',dict(interpreter=sys.executable,argv=sys.argv,cwd=str(Path.cwd())))
    write_json(run/'metrics/revalidated_candidates.json',checked)
    outlines = [np.vstack([r,r[0]]) for reg in to_regions(geoms) for r in reg.rings]
    def draw(ax, assignments, title):
        ax.imshow(rgb,extent=extent)
        ax.add_collection(LineCollection(outlines,colors='#ffff00',linewidths=.55))
        if assignments:
            xy = np.array([[r['x_m'],r['y_m']] for r in assignments])
            ax.scatter(*xy.T,s=24,c=[r['cluster_id'] for r in assignments],cmap='turbo',
                       edgecolors='black',linewidths=.25,alpha=.8)
            reps = np.array([[r['x_m'],r['y_m']] for r in assignments if r['retained']])
            ax.scatter(*reps.T,s=72,c='#ff1744',edgecolors='white',linewidths=1.25,zorder=6)
        ax.set(xlim=extent[:2],ylim=extent[2:],aspect='equal',title=title)
        ax.axis('off')
    baseline = [dict(r,cluster_id=i,retained=True) for i,r in enumerate(valid)]
    fig, axes = plt.subplots(1,5,figsize=(25,8),constrained_layout=True)
    draw(axes[0],baseline,f'Baseline: {len(valid)} candidates')
    statistics = []
    for ax,threshold in zip(axes[1:],cfg['thresholds_px']):
        clusters, assignments = cluster_candidates(valid,threshold,gsd)
        retained = [r for r in assignments if r['retained']]
        assert len(assignments) == len(valid) and len(retained) == len(clusters)
        assert {r['index'] for r in assignments} == {r['index'] for r in valid}
        assert all(r['valid'] for r in revalidate(retained,geoms,extent,cfg['tie_tolerance_px']*gsd))
        distances = [r['distance_to_representative_px'] for r in assignments if not r['retained']]
        stats = dict(threshold_px=threshold,threshold_m=threshold*gsd,input_count=len(original),
            valid_count=len(valid),retained_count=len(retained),removed_by_clustering=len(valid)-len(retained),
            reduction_percent=100*(len(valid)-len(retained))/len(valid) if valid else 0.,
            largest_cluster=max((r['size'] for r in clusters),default=0),
            max_cluster_diameter_px=max((r['diameter_px'] for r in clusters),default=0.),
            chained_clusters=sum(r['chained_beyond_threshold'] for r in clusters),
            max_removed_distance_to_rep_px=max(distances,default=0.),
            mean_removed_distance_to_rep_px=float(np.mean(distances)) if distances else 0.,
            expected_count=cfg['expected_counts'][str(threshold)])
        stats['matches_expected_count'] = len(retained) == stats['expected_count']
        statistics.append(stats)
        name = f'tau_{threshold}px'
        write_json(run/f'metrics/{name}.json',dict(summary=stats,clusters=clusters,candidates=assignments))
        write_csv(run/f'metrics/{name}_candidates.csv',assignments,
            ['index','x_m','y_m','active_region_ids','cluster_id','representative_index','retained',
             'distance_to_representative_px','tie_residual_m','fourth_site_margin_m'])
        write_csv(run/f'metrics/{name}_clusters.csv',clusters,list(clusters[0]) if clusters else
                  ['cluster_id','member_indices','representative_index','size','diameter_px','chained_beyond_threshold'])
        write_json(run/f'geometry/{name}.geojson',dict(type='FeatureCollection',features=[dict(type='Feature',
            properties=r,geometry=dict(type='Point',coordinates=[r['x_m'],r['y_m']])) for r in retained]))
        title = f'{threshold} px: {len(retained)} retained\nLargest cluster: {stats["largest_cluster"]}'
        draw(ax,assignments,title)
        single,sax = plt.subplots(figsize=(10,12),constrained_layout=True)
        draw(sax,assignments,title)
        single.suptitle('Red/white = retained medoid; small colored points = cluster members')
        single.savefig(run/f'figures/{name}.png',dpi=170)
        plt.close(single)
    fig.suptitle('Same 173 source candidates: connected clustering at four thresholds\n'
                 'Red/white = original medoid retained; small colored points = members',fontsize=16)
    fig.savefig(run/'figures/candidate_filter_comparison.png',dpi=170)
    plt.close(fig)
    unchanged = all(hashlib.sha256(p.read_bytes()).hexdigest() == hashes[p.relative_to(ROOT).as_posix()] for p in inputs)
    assert unchanged, 'An input changed during execution'
    write_json(run/'metrics/summary.json',dict(config=cfg,gsd_m_per_px=gsd,input_sha256=hashes,
        source_input_count=len(original),revalidated_count=len(valid),rejected_count=len(checked)-len(valid),
        inputs_unchanged=unchanged,thresholds=statistics))
    write_csv(run/'metrics/comparison.csv',statistics,list(statistics[0]))
    lines = ['# Candidate clustering comparison','',f'Source: `{cfg["source_run"]}`.',
        f'{len(original)} source candidates, {len(valid)} valid after independent geometry recheck.',
        '','| Threshold px | Retained | Reduction % | Largest cluster | Chained clusters | Max diameter px |',
        '|---:|---:|---:|---:|---:|---:|']
    for s in statistics:
        lines.append(f'| {s["threshold_px"]} | {s["retained_count"]} | {s["reduction_percent"]:.2f} | '
            f'{s["largest_cluster"]} | {s["chained_clusters"]} | {s["max_cluster_diameter_px"]:.2f} |')
    lines += ['', 'Strict distance < threshold; connected components; original medoid per component.',
        'Medoid ties: lower tie residual, larger fourth-site margin, smaller original index.',
        'Paper Section 3 p.10 motivates spatial clustering; 120 px is specific to Section 4.2 p.12.',
        'The connected-component and medoid rules are explicit implementation choices.',
        f'Tie tolerance: {cfg["tie_tolerance_px"]} px. Assumed GSD: {gsd} m/px.',
        'Chaining can produce clusters whose diameter exceeds the threshold. No threshold is selected as best.',
        'No geometry, segmentation, descriptor or matching changes; source hashes verified unchanged.',
        'No claim of localization accuracy or candidate repeatability.',
        '', '![Comparison](figures/candidate_filter_comparison.png)']
    (run/'summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(run,flush=True)
    print([(s['threshold_px'],s['retained_count']) for s in statistics],flush=True)


if __name__ == '__main__':
    main()
