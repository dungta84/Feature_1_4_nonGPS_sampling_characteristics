"""Compare completed, independently executed shape runs; no native recomputation."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
from shapely.geometry import shape
from .cli import write_json, write_csv, sha256
from .visualization import boundary, paint, setup, ADDED, LOST, ORIGINAL, OUTPUT


def compare_runs(hull_run, rdp_run, out):
    hull_run,rdp_run,out=map(lambda p:Path(p).resolve(),(hull_run,rdp_run,out))
    if out.exists(): raise FileExistsError(f'refusing to overwrite comparison: {out}')
    manifests=[json.loads((p/'metrics/manifest.json').read_text(encoding='utf-8')) for p in (hull_run,rdp_run)]
    if manifests[0]['source_sha256']!=manifests[1]['source_sha256']:
        raise ValueError('comparison requires identical source polygon bytes')
    for key in ('gsd','region_ids'):
        if manifests[0]['config'][key]!=manifests[1]['config'][key]:raise ValueError(f'incompatible comparison {key}')
    summaries=[json.loads((p/'metrics/summary.json').read_text(encoding='utf-8')) for p in (hull_run,rdp_run)]
    if [s['method'] for s in summaries]!=['ConvexHull','RDP']:raise ValueError('expected ConvexHull then RDP runs')
    rows=[];families=[]
    for source,summary in zip((hull_run,rdp_run),summaries):
        for variant,v in summary['variants'].items():
            stats=v['statistics'];before=stats['area_before_m2']['total'];after=stats['area_after_m2']['total']
            rows.append(dict(method=summary['method'],variant=variant,epsilon=v['epsilon'],epsilon_mode=v['epsilon_mode'],
                             input_polygons=v['n_input_regions'],valid_output_polygons=v['n_valid_outputs'],
                             vertices_before=v['vertices_before'],vertices_after=v['vertices_after_valid'],
                             vertex_reduction_pct=100*(1-v['vertices_after_valid']/v['vertices_before']) if v['vertices_before'] else None,
                             total_area_before_m2=before,total_valid_area_after_m2=after,
                             total_area_change_pct=100*(after-before)/before if before else None,
                             median_iou=stats['iou']['median'],median_hausdorff_boundary_m=stats['hausdorff_boundary_approx_m']['median'],
                             added_area_m2=stats['added_area_m2']['total'],lost_area_m2=stats['lost_area_m2']['total'],
                             overlapping_pairs=v['raw_family']['n_overlapping_pairs'],touching_pairs=v['raw_family']['n_touching_pairs'],
                             restored_regions=v['n_restored_regions'],guarded_vertices=v['vertices_guarded'],
                             guarded_status=v['guarded_family']['status'],
                             median_native_algorithm_us=stats['algorithm_median_us']['median'],
                             median_preprocessing_us=stats['preprocessing_us']['median']))
            doc=json.loads((source/'geometry'/f'{variant}_raw.geojson').read_text(encoding='utf-8'))
            families.append((summary['method'],variant,{f['properties']['region_id']:shape(f['geometry']) for f in doc['features']}))
    out.mkdir(parents=True)
    for folder in ('figures','metrics','logs'):(out/folder).mkdir()
    write_csv(out/'metrics/comparison.csv',rows)
    write_json(out/'metrics/comparison.json',dict(scope='shape only; no candidate stability conclusions',runs=[str(hull_run),str(rdp_run)],rows=rows))
    labels=[('Hull' if r['method']=='ConvexHull' else f"RDP {r['epsilon']:g} {r['epsilon_mode']}") for r in rows]
    fig,axes=plt.subplots(1,3,figsize=(15,4),layout='constrained')
    for ax,field,title in zip(axes,('vertices_after','median_iou','overlapping_pairs'),
                             ('Total raw valid vertices','Median IoU','Raw overlapping pairs')):
        ax.bar(range(len(rows)),[r[field] for r in rows],color=[OUTPUT if r['method']=='ConvexHull' else '#ed8b35' for r in rows])
        ax.set_xticks(range(len(rows)),labels,rotation=40,ha='right',fontsize=7);ax.set_title(title);ax.grid(axis='y',alpha=.2)
    fig.suptitle('Independent boundary preprocessing on the same 106 original regions')
    fig.savefig(out/'figures/summary.png',dpi=130);plt.close(fig)
    source=json.loads((hull_run/'geometry/source.geojson').read_text(encoding='utf-8'))
    selected=set(manifests[0]['config']['region_ids'])
    originals={f['properties']['region_id']:shape(f['geometry']) for f in source['features']
               if type(f['properties'].get('region_id')) is int and (not selected or f['properties']['region_id'] in selected)
               and f['geometry']['type']=='Polygon' and len(f['geometry']['coordinates'])==1}
    for ident,original in originals.items():
        panels=[('Original',original)]+[(('Hull' if method=='ConvexHull' else variant),geoms.get(ident)) for method,variant,geoms in families]
        cols=4;nrows=(len(panels)+cols-1)//cols
        fig,axes=plt.subplots(nrows,cols,figsize=(13,nrows*3.5),layout='constrained',squeeze=False)
        bounds=original.bounds
        for (label,geom),ax in zip(panels,axes.flat):
            setup(ax,bounds)
            if geom is not None:
                paint(ax,geom.difference(original),ADDED,.45);paint(ax,original.difference(geom),LOST,.65)
                boundary(ax,original,ORIGINAL,lw=.8);boundary(ax,geom,OUTPUT,lw=1.0)
                ax.set_title(f'{label}\n{len(geom.exterior.coords)-1} vertices; {geom.area:.3f} m²',fontsize=8)
            else:ax.set_title(label+'\nInvalid output',fontsize=8)
        for ax in list(axes.flat)[len(panels):]:ax.set_visible(False)
        fig.suptitle(f'Region {ident}: original / ConvexHull / RDP epsilon sweep; raw outputs')
        fig.savefig(out/'figures'/f'region_{ident:03d}_comparison.png',dpi=110);plt.close(fig)
    write_json(out/'metrics/manifest.json',dict(source_sha256=manifests[0]['source_sha256'],
                                               run_manifests_sha256={str(p/'metrics/manifest.json'):sha256(p/'metrics/manifest.json') for p in (hull_run,rdp_run)},
                                               outputs_sha256={p.relative_to(out).as_posix():sha256(p) for p in sorted(out.rglob('*')) if p.is_file()}))
    return rows


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hull-run',type=Path,required=True);parser.add_argument('--rdp-run',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True);args=parser.parse_args(argv)
    try:
        rows=compare_runs(args.hull_run,args.rdp_run,args.out)
        print(f'Comparison complete: {len(rows)} method/epsilon configurations; {args.out}');return 0
    except (OSError,ValueError,KeyError) as exc:
        print(f'comparison error: {exc}');return 2


if __name__=='__main__':raise SystemExit(main())
