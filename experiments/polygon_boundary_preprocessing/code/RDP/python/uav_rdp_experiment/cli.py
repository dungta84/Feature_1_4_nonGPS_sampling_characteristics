"""Reproducible shape experiment; deliberately does not compute Voronoi."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
from PIL import Image
from shapely.geometry import Polygon, mapping
from .preprocessing import METHOD, transform_polygon, benchmark_polygon, backend_info
from .validation import source_records, polygon_from_result, family_report, guard_family
from .metrics import shape_metrics, aggregate
from .visualization import region_figure, overview, metric_figure

REPOSITORY = Path(__file__).resolve().parents[6]
EXPERIMENT = Path(__file__).resolve().parents[4]
METHOD_ROOT = Path(__file__).resolve().parents[2]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_safe(value):
    if isinstance(value, dict): return {str(k):json_safe(v) for k,v in value.items()}
    if isinstance(value, (list, tuple)): return [json_safe(v) for v in value]
    if isinstance(value, np.ndarray): return json_safe(value.tolist())
    if isinstance(value, np.generic): return json_safe(value.item())
    if isinstance(value, float) and not np.isfinite(value): return None
    if isinstance(value, Path): return str(value)
    return value


def write_json(path, document):
    Path(path).write_text(json.dumps(json_safe(document),indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')


def write_csv(path, rows):
    fields=sorted({k for row in rows for k in row if k not in ('vertices','samples_us')})
    with Path(path).open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields or ['region_id']);writer.writeheader()
        for row in rows:
            writer.writerow({key:json.dumps(json_safe(row[key]),ensure_ascii=False) if isinstance(row[key],(list,dict))
                             else json_safe(row[key]) for key in fields if key in row})


def geojson(geometries, *, restored=None, variant='', method=METHOD):
    return dict(type='FeatureCollection',features=[
        dict(type='Feature',properties=dict(region_id=ident,method=method,variant=variant,
                                            guarded_restored=ident in (restored or {}),
                                            restoration_reasons=(restored or {}).get(ident,[])),geometry=mapping(g))
        for ident,g in sorted(geometries.items())])


def resolve_source(value):
    path=Path(value)
    return path if path.is_absolute() else REPOSITORY/path


def validate_config(config):
    known={'geojson','image','gsd','region_ids','epsilons','epsilon_mode','warmups','samples','min_sample_ms',
           'hausdorff_densify','dpi','area_abs_tol_m2','area_rel_tol','figures'}
    if not isinstance(config,dict) or set(config)-known:
        raise ValueError(f'unknown configuration keys: {sorted(set(config)-known) if isinstance(config,dict) else "not an object"}')
    if not isinstance(config.get('geojson'),str) or not config['geojson']:
        raise ValueError('geojson must be a nonempty path string')
    if config.get('image') is not None and (not isinstance(config['image'],str) or not config['image']):
        raise ValueError('image must be a nonempty path string or null')
    for key in ('gsd','min_sample_ms','hausdorff_densify'):
        if type(config.get(key)) not in (int,float) or not np.isfinite(config[key]) or config[key]<=0:
            raise ValueError(f'{key} must be finite and positive')
    if config['hausdorff_densify']>1 or config['min_sample_ms']>1000:
        raise ValueError('hausdorff_densify must be <=1 and min_sample_ms <=1000')
    for key,minimum in (('warmups',0),('samples',1),('dpi',50)):
        if type(config.get(key)) is not int or config[key]<minimum:
            raise ValueError(f'{key} must be an integer >= {minimum}')
    for key in ('area_abs_tol_m2','area_rel_tol'):
        if type(config.get(key)) not in (int,float) or not np.isfinite(config[key]) or config[key]<0:
            raise ValueError(f'{key} must be finite and nonnegative')
    if not isinstance(config.get('region_ids'),list) or any(type(k) is not int for k in config['region_ids']):
        raise ValueError('region_ids must be a list of integers')
    if type(config.get('figures')) is not bool:
        raise ValueError('figures must be boolean')
    if config.get('epsilon_mode') not in ('pixels','metres','perimeter_ratio'):
        raise ValueError('epsilon_mode must be pixels, metres or perimeter_ratio')
    eps=config.get('epsilons')
    if not isinstance(eps,list) or not eps or any(type(e) not in (int,float) or not np.isfinite(e) or e<0 for e in eps):
        raise ValueError('epsilons must be a nonempty list of finite nonnegative numbers')
    if len(set(eps))!=len(eps): raise ValueError('epsilons must not contain duplicates')
    if config['epsilon_mode']=='perimeter_ratio' and any(e>1 for e in eps):
        raise ValueError('perimeter_ratio epsilon must be <=1')


def run_experiment(config, out):
    validate_config(config)
    out=Path(out).resolve()
    if out.exists(): raise FileExistsError(f'refusing to overwrite output: {out}')
    source=resolve_source(config['geojson']); source_bytes=source.read_bytes()
    document=json.loads(source_bytes)
    inputs=source_records(document,config['region_ids'])
    if not inputs: raise ValueError('no selected polygon records')
    originals={r['region_id']:Polygon(document['features'][r['feature_index']]['geometry']['coordinates'][0])
               for r in inputs if r['is_valid']}
    image_path=resolve_source(config['image']) if config.get('image') else None
    image_hash=sha256(image_path) if image_path else None
    rgb=np.asarray(Image.open(image_path).convert('RGB')) if image_path else None
    out.mkdir(parents=True)
    for folder in ('figures','geometry','metrics','logs'): (out/folder).mkdir()
    (out/'geometry/source.geojson').write_bytes(source_bytes)
    write_json(out/'metrics/config.json',config)
    all_rows=[]; variant_summaries={}; timing_samples={}
    wall_start=time.perf_counter(); figure_ms=0.; geometry_ms=0.
    variants=[('convex_hull',0.)] if METHOD=='ConvexHull' else [
        (f'epsilon_{format(float(e),".12g").replace(".","p")}_{config["epsilon_mode"]}',float(e)) for e in config['epsilons']]
    with (out/'logs/run.log').open('w',encoding='utf-8') as log:
        def progress(message):
            print(message,flush=True);log.write(message+'\n');log.flush()
        progress(f'{METHOD}: {len(inputs)} selected regions; {len(variants)} variant(s)')
        for variant,epsilon in variants:
            rows=[];raw={};failures={}
            if config['figures']: (out/'figures'/variant).mkdir()
            for index,input_record in enumerate(inputs):
                ident=input_record['region_id']
                if input_record['is_valid']:
                    ring=document['features'][input_record['feature_index']]['geometry']['coordinates'][0]
                    start=time.perf_counter()
                    result=transform_polygon(ring,region_id=ident,epsilon=epsilon,
                                             epsilon_mode=config['epsilon_mode'],gsd=config['gsd'])
                    elapsed=(time.perf_counter()-start)*1e6
                    row=dict(result,method=METHOD,variant=variant,preprocessing_us=elapsed)
                    row['n_edges_before']=row['n_vertices_before']
                    row['n_edges_after']=row['n_vertices_after'] if row['output_valid'] else None
                    output=polygon_from_result(result)
                    if output is not None: raw[ident]=output
                    else: failures[ident]=result.get('reason') or result.get('status')
                    metric_start=time.perf_counter()
                    row.update(shape_metrics(originals[ident],output,hausdorff_densify=config['hausdorff_densify']))
                    row['shape_metrics_us']=(time.perf_counter()-metric_start)*1e6
                    if output is not None and METHOD=='ConvexHull':
                        tol=max(config['area_abs_tol_m2'],config['area_rel_tol']*originals[ident].area)
                        row['hull_coverage_tolerance_m2']=tol
                        row['hull_covers_original_within_area_tolerance']=row['lost_area_m2']<=tol
                        if not row['hull_covers_original_within_area_tolerance']:
                            raise RuntimeError(f'hull lost original area: region {ident}')
                    timing=benchmark_polygon(ring,epsilon=epsilon,epsilon_mode=config['epsilon_mode'],gsd=config['gsd'],
                                             warmups=config['warmups'],samples=config['samples'],min_sample_ms=config['min_sample_ms'])
                    row['algorithm_median_us']=timing.get('median_us')
                    row['algorithm_p90_us']=timing.get('p90_us')
                    timing_samples[f'{variant}:{ident}']=timing
                    if config['figures']:
                        plot_start=time.perf_counter()
                        region_figure(originals[ident],output,row,out/'figures'/variant/f'region_{ident:03d}.png',dpi=config['dpi'])
                        figure_ms+=(time.perf_counter()-plot_start)*1000
                else:
                    row=dict(region_id=ident,feature_index=input_record['feature_index'],method=METHOD,variant=variant,
                             input_valid=False,output_valid=False,status=input_record['validation_status'],
                             reason=input_record['reason'],vertices=[],n_vertices_before=input_record['n_vertices'],n_vertices_after=0)
                    row.update(n_edges_before=None,n_edges_after=None)
                rows.append(row)
                if (index+1)%10==0 or index+1==len(inputs): progress(f'{variant}: {index+1}/{len(inputs)}')
            guard_start=time.perf_counter()
            guarded,restored,guard_report=guard_family(originals,raw,failures)
            guarding_ms=(time.perf_counter()-guard_start)*1000
            raw_report=family_report(raw)
            for row in rows:
                ident=row['region_id'];valid_ident=type(ident) is int
                row['guarded_restored']=valid_ident and ident in restored
                row['restoration_reasons']=restored.get(ident,[]) if valid_ident else []
                row['n_vertices_guarded']=len(guarded[ident].exterior.coords)-1 if valid_ident and ident in guarded else 0
                row['n_edges_guarded']=row['n_vertices_guarded']
            export_start=time.perf_counter()
            write_json(out/'geometry'/f'{variant}_raw.geojson',geojson(raw,variant=variant))
            write_json(out/'geometry'/f'{variant}_guarded.geojson',geojson(guarded,restored=restored,variant=variant))
            write_json(out/'geometry'/f'{variant}_diagnostics.json',[r for r in rows if not r['output_valid']])
            write_json(out/'metrics'/f'{variant}_family.json',dict(raw=raw_report,guarded=guard_report,restored=restored))
            write_csv(out/'metrics'/f'{variant}_pairs.csv',[dict(stage=stage,**pair) for stage,report in
                       (('raw',raw_report),('guarded',guard_report)) for pair in report.get('pairs',[])])
            geometry_ms+=(time.perf_counter()-export_start)*1000
            if config['figures']:
                plot_start=time.perf_counter()
                overview(originals,raw,out/'figures'/variant/'overview.png',method=METHOD,variant=variant,
                         rgb=rgb,gsd=config['gsd'],dpi=config['dpi'])
                metric_figure(rows,out/'figures'/variant/'shape_metrics.png',title=f'{METHOD}: {variant}',dpi=config['dpi'])
                figure_ms+=(time.perf_counter()-plot_start)*1000
            variant_summaries[variant]=dict(epsilon=epsilon,epsilon_mode=config['epsilon_mode'],**aggregate(rows),
                                          raw_family=raw_report,guarded_family=guard_report,guarding_ms=guarding_ms)
            all_rows.extend(rows)
            progress(f'{variant}: valid outputs {len(raw)}, restored {len(restored)}, raw overlaps {raw_report["n_overlapping_pairs"]}')
        write_csv(out/'metrics/regions.csv',all_rows)
        write_json(out/'metrics/regions.json',all_rows)
        write_json(out/'metrics/native_timing_samples.json',timing_samples)
        summary=dict(method=METHOD,scope='polygon shape only; no Voronoi evaluation',variants=variant_summaries,
                     total_wall_ms=(time.perf_counter()-wall_start)*1000,figure_export_ms=figure_ms,
                     geometry_export_ms=geometry_ms,baseline_family=family_report(originals),
                     hausdorff='GEOS discrete boundary Hausdorff; segment densify fraction '+str(config['hausdorff_densify']),
                     benchmark_scope='native algorithm on prepared points; excludes validation, conversion, serialization and plotting')
        write_json(out/'metrics/summary.json',summary)
        progress(f'Completed {METHOD}; output {out}')
    if source.read_bytes()!=source_bytes or (image_path and sha256(image_path)!=image_hash):
        raise RuntimeError('source input changed during experiment')
    manifest=dict(generated_at=datetime.now(timezone(timedelta(hours=7))).isoformat(),
                  source=str(source.resolve()),source_sha256=hashlib.sha256(source_bytes).hexdigest(),
                  image=str(image_path.resolve()) if image_path else None,image_sha256=image_hash,
                  repository=str(REPOSITORY),assumed_gsd_m_per_pixel=config['gsd'],
                  command=[sys.executable,*sys.argv],backend=backend_info(),
                  runtime=dict(python=platform.python_version(),platform=platform.platform(),numpy=np.__version__,
                               packages={name:version(name) for name in ('shapely','matplotlib','pillow','scipy',
                                        'scikit-image','pytest','pybind11','scikit-build-core','gvd-uav')},
                               geos=__import__('shapely').geos_version_string),
                  config=config,outputs_sha256={p.relative_to(out).as_posix():sha256(p) for p in sorted(out.rglob('*')) if p.is_file()})
    write_json(out/'metrics/manifest.json',manifest)
    return summary


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=METHOD_ROOT/'configs/default.json')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--geojson');parser.add_argument('--image');parser.add_argument('--gsd',type=float)
    parser.add_argument('--region-id',type=int,action='append')
    parser.add_argument('--epsilon',type=float,action='append')
    parser.add_argument('--epsilon-mode',choices=('pixels','metres','perimeter_ratio'))
    parser.add_argument('--warmups',type=int);parser.add_argument('--samples',type=int);parser.add_argument('--min-sample-ms',type=float)
    parser.add_argument('--no-image',action='store_true')
    parser.add_argument('--no-figures',action='store_true')
    args=parser.parse_args(argv)
    try:
        config=json.loads(args.config.read_text(encoding='utf-8'))
        for key in ('geojson','image','gsd','epsilon_mode','warmups','samples','min_sample_ms'):
            if getattr(args,key) is not None: config[key]=getattr(args,key)
        if args.region_id is not None:config['region_ids']=args.region_id
        if args.epsilon is not None:
            if METHOD!='RDP':raise ValueError('--epsilon applies only to RDP')
            config['epsilons']=args.epsilon
        if args.no_image:config['image']=None
        if args.no_figures:config['figures']=False
        out=args.out or EXPERIMENT/'results'/METHOD/datetime.now(timezone(timedelta(hours=7))).strftime('run_%Y_%m_%d_%H%M%S')
        summary=run_experiment(config,out)
        return 1 if any(v['n_failed_outputs'] or v['guarded_family']['status']!='ok' for v in summary['variants'].values()) else 0
    except (OSError,ValueError,RuntimeError) as exc:
        print(f'experiment error: {exc}',file=sys.stderr);return 2


if __name__=='__main__':raise SystemExit(main())
