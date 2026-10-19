"""Raw block weighted Euclidean distances; weights must be supplied explicitly."""
import numpy as np
from experiments.algorithm_1.common import compatible_configs


def weighted_distances(query, reference, *, lambda_g, lambda_a, query_config, reference_config):
    if not compatible_configs(query_config, reference_config):
        raise ValueError('Reference/query configuration mismatch')
    if any(isinstance(v, (bool, np.bool_)) or not np.isscalar(v)
           or not np.isfinite(v) or v <= 0 for v in (lambda_g, lambda_a)):
        raise ValueError('Explicit finite positive block weights required')
    for blocks in (query, reference):
        for key in ('W_geom', 'W_app'):
            a = np.asarray(blocks[key])
            if a.ndim != 2 or a.shape[1] != 64 or not len(a) or not np.isfinite(a).all():
                raise ValueError('Invalid descriptor block')
        if blocks['W_geom'].shape != blocks['W_app'].shape:
            raise ValueError('Block lengths disagree')
    with np.errstate(over='raise', invalid='raise'):
        squared = sum(weight*np.sum((query[key][:, None, :]-reference[key][None, :, :])**2, axis=-1)
                      for key, weight in (('W_geom', lambda_g), ('W_app', lambda_a)))
        return np.sqrt(squared)
