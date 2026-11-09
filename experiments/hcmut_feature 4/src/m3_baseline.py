"""Audit saved DenseUAV notebook evidence; never execute notebook cells."""
from __future__ import annotations
import json
from pathlib import Path
import re
import zipfile

from .common import DATASET,sha


def output_text(cell):
    result=[]
    for output in cell.get('outputs',[]):
        value=output.get('text',output.get('data',{}).get('text/plain',''))
        result.append(''.join(value) if isinstance(value,list) else str(value))
    return '\n'.join(result)


def notebook_evidence(root):
    path=DATASET/'Comparison/DenseUAV/DenseUAV_Baseline_Evaluation.ipynb'
    book=json.loads(path.read_text(encoding='utf-8'))
    cells=[]
    for index,cell in enumerate(book['cells']):
        if cell['cell_type']!='code':continue
        source=''.join(cell['source'])
        if any(token in source for token in ('HCMUT V2 ZERO-SHOT EVALUATION','Mean Error:',
            'Success@{threshold}m','nearest_gt','DenseUAV_V2_features.pt','load_state_dict',
            'preprocess = transforms.Compose','head_pool','net_119.pth')):
            cells.append(dict(index=index,execution_count=cell.get('execution_count'),
                              source=source,output=output_text(cell)))
    def containing(token):
        return next((c for c in cells if token in c['source'] and c['output']),None)
    error=containing('Mean Error:')
    success=containing('Success@{threshold}m')
    geographic=containing('HCMUT V2 ZERO-SHOT EVALUATION')
    identity=next((c for c in cells if 'nearest_gt' in c['source'] and 'recall_1' in c['source'] and c['output']),None)
    metrics={}
    if error:
        for key,label in (('mean_m','Mean Error'),('median_m','Median Error'),('p90_m','P90 Error'),('max_m','Max Error')):
            match=re.search(re.escape(label)+r':\s*([\d.]+)\s*m',error['output'])
            if match:metrics[key]=float(match.group(1))
    thresholds={}
    if success:
        for threshold,percent,count,denom in re.findall(r'Success@(10|20|50)m:\s*([\d.]+)%\s*\((\d+)/(\d+)\)',success['output']):
            count,denom=int(count),int(denom)
            if denom!=112 or abs(100*count/denom-float(percent))>.011:
                raise ValueError('Inconsistent saved DenseUAV count/percentage')
            thresholds[threshold]=dict(count=count,denominator=denom,fraction=count/denom,reported_percent=float(percent))
    spatial={}
    if geographic:
        for threshold,r1,r5 in re.findall(r'Threshold:\s*(10|20|50) m.*?Recall@1:\s*([\d.]+)%.*?Recall@5:\s*([\d.]+)%',geographic['output'],re.S):
            spatial[threshold]=dict(recall_at_1_percent=float(r1),recall_at_5_percent=float(r5))
    identity_metrics={}
    if identity:
        identity_metrics={k:float(v) for k,v in re.findall(r'Recall@(1|5):\s*([\d.]+)%',identity['output'])}
    # Inventory archive member names only; do not unpack datasets or execute code.
    archives=[]
    for archive in sorted(DATASET.glob('*.zip')):
        with zipfile.ZipFile(archive) as saved:
            matches=[n for n in saved.namelist() if any(t in n.lower() for t in
                ('denseuav_v2_features','denseuav_per_query','denseuav_top5','denseuav_all_matches','denseuav_hcmut_v2_metrics'))]
            archives.append(dict(path=str(archive),matching_members=matches))
    return dict(status='saved_notebook_aggregate_evidence',notebook=str(path),notebook_sha256=sha(path),
        query_count_documented=112,gallery_count_documented=393,per_query_predictions_available=False,
        query_identity_set_verified_against_embeddings=False,checkpoint_hash_available=False,
        denseuav_inference_rerun=False,metrics=metrics,success_at_m=thresholds,
        geographic_spatial_recall=spatial,exact_nearest_gallery_id_recall_percent=identity_metrics,
        identity_recall_definition='exact nearest-gallery-center identity, distinct from spatial success',
        prediction_target='top-ranked fixed gallery center',
        known_configuration=dict(checkpoint='Bancie baseline/net_119.pth',head_pool='global',
            input_size_wh=[224,224],resize='bicubic',normalization='ImageNet RGB',
            aggregation='original plus horizontal flip; L2 normalization; cosine similarity',
            model_code_revision='not pinned in saved notebook'),
        referenced_features_path='Google Drive IVS-TranTuanNghia/UAV/UAV_Research/DenseUAV_V2_features.pt',
        source_cells=cells,archive_inventory=archives,
        limitation='Aggregate evidence only; no full per-query pairing, split scores or checkpoint provenance certification')
