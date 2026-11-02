"""Resumable batch of unchanged M2 inference, with no ground-truth access."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

import numpy as np

from .common import PROJECT, REPOSITORY, contained, read_json, sha, write_csv, write_json
from . import m2_io, m3_io


def task_key(image):
    return image.parent.name+'__'+image.stem


def initialize(reuse_run=None):
    from .m2_query import select_development
    protocol, cfg = read_json(m3_io.PROTOCOL), m2_io.config()
    root = m2_io.dataset_root()
    images, development = select_development(root,cfg)
    if len(images) != protocol['query_count'] or len({task_key(p) for p in images}) != 112:
        raise ValueError('Expected exactly 112 unique query JPEG keys')
    database = contained(PROJECT/protocol['database'])
    # A null reuse_pilot means every query is extracted fresh (e.g. new R/tau_s settings).
    pilot = contained(PROJECT/protocol['reuse_pilot']) if protocol['reuse_pilot'] else None
    m2_io.verify_manifest(database,allow_adapter_drift=True)
    if pilot: m2_io.verify_manifest(pilot,allow_adapter_drift=True)
    if read_json(database/'summary.json')['config'] != cfg:
        raise ValueError('M2 settings changed since database extraction')
    m2_io.m1_inputs(cfg)
    reusable = {r['query_path']:str(pilot/'per_query'/r['query_id'])
                for r in m3_io.jsonl(pilot/'predictions.jsonl')} if pilot else {}
    reused_previous=[]
    orchestration_changes={}
    if reuse_run is not None:
        prior=contained(reuse_run)
        prior_plan=read_json(prior/'inference_plan.json')
        if (prior_plan['m2_config']!=cfg or prior_plan['protocol']!=protocol
                or prior_plan['database_manifest_sha256']!=sha(database/'manifest.json')):
            raise ValueError('Previous M3 run uses different parameters or reference')
        # Adapter fixes may change orchestration; the consumed algorithms must match.
        for name,digest in prior_plan['source_sha256'].items():
            current=sha(m2_io.source_file(name))
            if current!=digest:
                if name.startswith(('experiments/','python/')):
                    raise ValueError('Previous M3 algorithm bytes changed: '+name)
                orchestration_changes[name]=dict(previous_sha256=digest,current_sha256=current)
        for task in prior_plan['tasks']:
            child=prior/'per_query'/task['query_id']
            if check_completed(child,task):
                reusable[task['image']]=str(child)
                reused_previous.append(task['query_id'])
    folder = m3_io.fresh('m3_benchmark')
    for name in ('per_query','frozen_predictions','logs'):
        (folder/name).mkdir()
    tasks = [dict(query_id=task_key(p),image=str(p),relative_image_path=p.relative_to(root).as_posix(),
        image_sha256=sha(p),split='development' if p in development else 'remainder',
        cached=reusable.get(str(p))) for p in images]
    write_json(folder/'inference_plan.json',dict(protocol=protocol,m2_config=cfg,
        protocol_sha256=sha(m3_io.PROTOCOL),m2_config_sha256=sha(m2_io.CONFIG),
        dataset_root=str(root),database=str(database),database_manifest_sha256=sha(database/'manifest.json'),
        reuse_pilot=str(pilot) if pilot else None,reuse_manifest_sha256=sha(pilot/'manifest.json') if pilot else None,
        source_sha256=m3_io.sources(),tasks=tasks,ground_truth_read=False,
        previous_m3_run=str(reuse_run) if reuse_run else None,previous_m3_completed_queries_reused=reused_previous,
        previous_inference_plan_sha256=sha(Path(reuse_run)/'inference_plan.json') if reuse_run else None,
        orchestration_changes_since_previous_plan=orchestration_changes,
        dependency_archive_provenance=read_json(PROJECT/'src/compat/provenance.json') if (PROJECT/'src/compat/provenance.json').exists() else None,
        started_utc=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(),
        python=sys.version, cpu_count=os.cpu_count()))
    print('M3_RUN',folder,flush=True)
    return folder


def failure_prediction(task, exc):
    from .m2_query import position_contract
    return position_contract(dict(query_id=task['query_id'],query_path=task['image'],
        query_sha256=task['image_sha256'],status='processing_exception',matching_status='processing_exception',
        center_status='unavailable',reason=str(exc),matched_reference_vertex_utm=None,
        estimated_query_center_utm=None,query_candidate_count=0,reference_vertex_id=None,
        best_distance=None,distance_gap=None,exact_minimum_tie_count=0,top_matches=[],
        GPS_used=False,ground_truth_read=False))


def worker(run,index):
    # Each process inherits bounded caches; no metadata manifest/GT is opened.
    from .m2_query import process_query
    run=contained(run)
    plan=read_json(run/'inference_plan.json')
    task=plan['tasks'][index]
    child=contained(run/'per_query'/task['query_id'])
    if (child/'completion.json').exists():
        raise FileExistsError('Query already completed; scheduler must reuse it')
    child.mkdir(exist_ok=True)
    started=time.perf_counter()
    database=Path(plan['database'])
    with np.load(database/'reference_descriptors.npz',allow_pickle=False) as data:
        reference={k:data[k] for k in data.files}
    schema=read_json(database/'descriptor_schema.json')
    prepared=Path(read_json(PROJECT/'outputs/milestone_1/metadata'/plan['m2_config']['m1_run_id']/'config_snapshot.json')['prepared'])
    reference_rgb=np.load(prepared/'rgb.npy',mmap_mode='r')
    inputs=task['image_sha256']
    if sha(task['image']) != inputs:
        raise ValueError('Query source bytes changed')
    try:
        prediction,diagnostic=process_query(Path(task['image']),child,reference,schema,plan['m2_config'],
            plan['database_manifest_sha256'],reference_rgb,
            cached=Path(task['cached']) if task['cached'] else None)
        name='prediction.json'
    except Exception as exc:
        prediction=failure_prediction(task,exc)
        write_json(child/'failure_prediction.json',prediction)
        write_json(child/'exception.json',dict(error=str(exc),traceback=traceback.format_exc()))
        diagnostic={}
        name='failure_prediction.json'
    files={p.relative_to(child).as_posix():sha(p) for p in sorted(child.rglob('*'))
           if p.is_file() and p.name!='worker.log'}
    write_json(child/'completion.json',dict(complete=True,query_id=task['query_id'],prediction_file=name,
        image_sha256=inputs,artifacts=files,seconds_in_worker=time.perf_counter()-started,
        inference_seconds=diagnostic.get('elapsed_seconds'),
        peak_main_process_rss_bytes=diagnostic.get('peak_main_process_rss_bytes'),
        cached_query_pipeline=bool(task['cached']),status=prediction['status']))
    return prediction['status']


def check_completed(child,task):
    path=child/'completion.json'
    if not path.exists():
        return False
    meta=read_json(path)
    if meta.get('complete') is not True or meta['image_sha256'] != task['image_sha256']:
        raise ValueError('Invalid query checkpoint')
    for name,digest in meta['artifacts'].items():
        target=(child/name).resolve()
        if not target.is_relative_to(child) or sha(target)!=digest:
            raise ValueError('Changed query checkpoint artifact')
    return True


def dispatch(run,index):
    plan=read_json(run/'inference_plan.json')
    task=plan['tasks'][index]
    child=run/'per_query'/task['query_id']
    if check_completed(child,task):
        return dict(query_id=task['query_id'],checkpoint_reused=True,status=read_json(child/'completion.json')['status'])
    # Keep any interrupted partial attempt intact; move nothing and overwrite nothing.
    if child.exists():
        raise RuntimeError('Incomplete query directory exists; inspect before retrying: '+str(child))
    child.mkdir()
    scratch=child/'runtime'
    scratch.mkdir()
    env=dict(os.environ)
    for key in ('CPL_TMPDIR','JOBLIB_TEMP_FOLDER'):
        env[key]=str(scratch)
    for key,part in (('MPLCONFIGDIR','mpl'),('XDG_CACHE_HOME','xdg'),('NUMBA_CACHE_DIR','numba'),('PYTHONPYCACHEPREFIX','bytecode')):
        env[key]=str(scratch/part)
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        env[key]=str(plan['protocol']['worker_blas_threads'])
    command=[sys.executable,'-B','-m','hcmut_feature 4.scripts.milestone3','worker','--run',str(run),'--index',str(index)]
    started=time.perf_counter()
    with (child/'worker.log').open('x',encoding='utf-8') as log:
        result=subprocess.run(command,cwd=REPOSITORY,env=env,stdout=log,stderr=subprocess.STDOUT)
    if result.returncode or not check_completed(child,task):
        raise RuntimeError(f'Worker failed outside inference exception handler: {task["query_id"]}; inspect worker.log')
    return dict(query_id=task['query_id'],checkpoint_reused=False,child_wall_seconds=time.perf_counter()-started,
                status=read_json(child/'completion.json')['status'])


def infer(run=None,reuse_run=None):
    run=contained(run) if run else initialize(reuse_run)
    if (run/'prediction_manifest.json').exists():
        m3_io.require_prediction_freeze(run)
        print('Existing complete frozen predictions reused:',run,flush=True)
        return run
    plan=read_json(run/'inference_plan.json')
    for name,digest in plan['source_sha256'].items():
        if sha(m2_io.source_file(name))!=digest:
            raise ValueError('Inference source changed since plan freeze: '+name)
    if sha(m2_io.CONFIG)!=plan['m2_config_sha256'] or sha(m3_io.PROTOCOL)!=plan['protocol_sha256']:
        raise ValueError('Frozen parameters/protocol changed')
    m2_io.verify_manifest(plan['database'],allow_adapter_drift=True)
    started=time.perf_counter()
    reused=sum(check_completed(run/'per_query'/t['query_id'],t) for t in plan['tasks'])
    with (run/'logs/progress.jsonl').open('a',encoding='utf-8') as log:
        with ThreadPoolExecutor(max_workers=plan['protocol']['workers']) as pool:
            futures=[pool.submit(dispatch,run,i) for i in range(len(plan['tasks']))]
            for number,future in enumerate(as_completed(futures),1):
                event=dict(done=number,total=len(futures),seconds=time.perf_counter()-started,**future.result())
                log.write(json.dumps(event)+'\n');log.flush()
                print(f'{number}/112 {event["query_id"]}: {event["status"]}; wall {event["seconds"]:.1f}s',flush=True)
    predictions=[]
    for task in plan['tasks']:
        child=run/'per_query'/task['query_id']
        check_completed(child,task)
        completion=read_json(child/'completion.json')
        record=read_json(child/completion['prediction_file'])
        record.update(relative_image_path=task['relative_image_path'],split=task['split'])
        if record['ground_truth_read'] or record['GPS_used']:
            raise ValueError('Forbidden inference metadata flag')
        predictions.append(record)
    with (run/'frozen_predictions/predictions.jsonl').open('x',encoding='utf-8') as out:
        for row in predictions:
            out.write(json.dumps(row,allow_nan=False)+'\n')
    fields=['query_id','relative_image_path','split','status','matching_status','reference_vertex_id',
        'predicted_candidate_position','estimated_query_center','candidate_position_status',
        'query_candidate_count','best_distance','exact_minimum_tie_count','query_sha256']
    write_csv(run/'frozen_predictions/predictions.csv',predictions,fields)
    write_json(run/'inference_summary.json',dict(query_count=len(predictions),ground_truth_read=False,
        wall_seconds_this_invocation=time.perf_counter()-started,previous_checkpoints_reused=reused,
        m2_query_pipelines_reused=sum(bool(t['cached']) for t in plan['tasks']),reference_database_rebuilt=False))
    m3_io.freeze_manifest(run,'prediction_manifest.json',schema='hcmut_m3_prediction_freeze_v1',
        query_count=112,query_keys=[t['query_id'] for t in plan['tasks']],ground_truth_read=False,
        query_center_policy='null unless trustworthy independent geometry; current run unknown',
        reference_manifest_sha256=plan['database_manifest_sha256'],source_sha256=plan['source_sha256'])
    print('M3_FROZEN_PREDICTIONS',run,flush=True)
    return run
