"""Explicit infinity/failure scoring for proxy predictions; no inference code."""
from __future__ import annotations
import math
import numpy as np


def percentile(values,p):
    array=np.sort(np.asarray(values,dtype=float))
    if not len(array):
        return None
    index=(len(array)-1)*p/100
    lo,hi=math.floor(index),math.ceil(index)
    if np.isinf(array[hi]):
        return 'inf'
    return float(array[lo]+(array[hi]-array[lo])*(index-lo))


def statistics(values):
    values=np.asarray(values,dtype=float)
    if not len(values) or np.isnan(values).any() or (values<0).any():
        raise ValueError('Nonempty nonnegative errors required; failures are +infinity')
    finite=values[np.isfinite(values)]
    return dict(query_count=len(values),prediction_count=len(finite),failure_count=len(values)-len(finite),
        denominator_includes_failures=True,failure_error='inf',
        success_at_m={str(t):dict(count=int(np.count_nonzero(values<=t)),denominator=len(values),
                                  fraction=float(np.mean(values<=t))) for t in (10,20,50)},
        all_queries=dict(mean_m=float(values.mean()) if len(finite)==len(values) else 'inf',
            median_m=percentile(values,50),p90_m=percentile(values,90),max_m=float(values.max()) if len(finite)==len(values) else 'inf'),
        finite_only=dict(count=len(finite),mean_m=float(finite.mean()) if len(finite) else None,
            median_m=float(np.median(finite)) if len(finite) else None,
            p90_m=float(np.percentile(finite,90)) if len(finite) else None,
            max_m=float(finite.max()) if len(finite) else None))


def prediction_error(record,ground_truth):
    point=record.get('predicted_candidate_position')
    if record.get('matching_status')!='matched' or point is None:
        return math.inf
    point=np.asarray(point,dtype=float)
    target=np.asarray(ground_truth,dtype=float)
    if point.shape!=(2,) or target.shape!=(2,) or not np.isfinite(point).all() or not np.isfinite(target).all():
        raise ValueError('Invalid projected point')
    return math.hypot(float(point[0]-target[0]),float(point[1]-target[1]))


def query_path(value):
    return str(value).replace('\\','/').removeprefix('./')


def join_by_image(predictions,queries):
    by_path={query_path(q['image_path']):q for q in queries}
    if len(by_path)!=len(queries) or len({q['query_id'] for q in queries})!=len(queries):
        raise ValueError('Duplicate ground-truth IDs or image paths')
    if len({query_path(p['relative_image_path']) for p in predictions})!=len(predictions):
        raise ValueError('Duplicate prediction image paths')
    if {query_path(p['relative_image_path']) for p in predictions}!=set(by_path):
        raise ValueError('Prediction/GT image identity sets differ')
    return [(p,by_path[query_path(p['relative_image_path'])]) for p in predictions]
