"""Error statistics with explicit failures: a failed query counts as an infinite error."""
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
