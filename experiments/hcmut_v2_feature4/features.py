"""Compact orchestration of unchanged Feature 4 primitives, without matching."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from importlib import import_module
import time

import numpy as np

from experiments.algo_1.common import descriptor_config, paper_example_fields
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, segment_rgb

_base = 'experiments.algo_1.'
union_candidates = import_module(_base+'05_candidates.code.hull_distance_candidates').union_candidates
_filter = import_module(_base+'05_candidates.code.filter_candidates')
revalidate, cluster_candidates = _filter.revalidate, _filter.cluster_candidates
compute_integral_descriptor = import_module(_base+'06_descriptor.code.descriptor').compute_integral_descriptor


@dataclass(frozen=True)
class FeatureConfig:
    """Fixed before extraction: current ref_query pixel parameters at gallery GSD.

    R=tau=60px equals 11.71875m at the V2 scale. No tuning, normalization,
    geometric backend substitution, or clipped-disk rejection is performed.
    """
    gsd_m_per_px: float = .1953125
    tau_s_px: float = 60.
    radius_px: float = 60.
    steps_px: tuple[float, ...] = (2., 1., .5)

    def __post_init__(self):
        values = [self.gsd_m_per_px, self.tau_s_px, self.radius_px, *self.steps_px]
        if (not self.steps_px or len(set(self.steps_px)) != len(self.steps_px)
                or any(isinstance(v, (bool, np.bool_)) or not np.isscalar(v)
                       or not np.isfinite(v) or v <= 0 for v in values)):
            raise ValueError('GSD, tau, radius and distinct grid steps must be finite and positive')

    def as_dict(self):
        return dict(**asdict(self), descriptor=descriptor_config(self.tau_s_px, self.radius_px),
                    segmentation=asdict(SegmentationParams(veg_feature='lab', region_mode='crowns')),
                    boundary_policy='keep disk-intersect-image; flag clipped support',
                    overlap_policy='retain every (gallery_id,local_candidate_id); no geographic deduplication',
                    backend='existing numerical nearest-hull refinement; not certified complete CGAL GVD')


def empty_arrays():
    return dict(local_candidate_ids=np.empty(0, dtype=np.int64), centers_px=np.empty((0, 2)),
                W_geom=np.empty((0, 64)), W_app=np.empty((0, 64)), S=np.empty((0, 128)),
                boundary_limited=np.empty(0, dtype=bool))


def describe_candidates(rgb, records, config):
    """Apply existing fields/integrals; retain invalid-descriptor reasons by local ID."""
    phi, appearance = paper_example_fields(rgb)
    arrays, accepted, rejected = empty_arrays(), [], []
    h, w = rgb.shape[:2]
    edges = np.linspace(0, config.radius_px, 5)
    for record in records:
        ident = int(record['index'])
        center = np.array([record['x_m'], record['y_m']], dtype=np.float64)/config.gsd_m_per_px
        try:
            if center.shape != (2,) or not np.isfinite(center).all() or (center < 0).any() or (center >= [w, h]).any():
                raise ValueError('invalid candidate pixel coordinates')
            geom, app, vector = compute_integral_descriptor(center, phi, appearance, edges)
            if (geom.shape != (64,) or app.shape != (64,) or vector.shape != (128,)
                    or not np.isfinite(vector).all() or not np.isfinite(geom).all()
                    or not np.isfinite(app).all() or (geom < 0).any() or (app < 0).any()
                    or not np.array_equal(vector, np.r_[geom, app])):
                raise ValueError('invalid raw 64+64 descriptor')
        except (ValueError, FloatingPointError) as exc:
            rejected.append(dict(local_candidate_id=ident, reason='invalid_descriptor', error=str(exc)))
            continue
        r = config.radius_px
        clipped = not (r <= center[0] <= w-r and r <= center[1] <= h-r)
        accepted.append((ident, center, geom, app, vector, clipped))
    if accepted:
        arrays = {key: np.asarray([row[i] for row in accepted], dtype=dtype)
                  for i, (key, dtype) in enumerate([
                      ('local_candidate_ids', np.int64), ('centers_px', np.float64),
                      ('W_geom', np.float64), ('W_app', np.float64), ('S', np.float64),
                      ('boundary_limited', bool)])}
    return arrays, rejected


def extract_features(rgb, config=FeatureConfig()):
    """RGB uint8 -> lab crowns -> hulls -> numerical GVD -> medoids -> raw 128D.

    Calls the same primitives as ref_query. Omits figures, serialized ownership
    grids and full-image descriptor audits, which do not change feature values.
    Segmentation still uses EDT internally; candidate generation does not.
    """
    started = time.perf_counter()
    if not isinstance(rgb, np.ndarray) or rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3 or min(rgb.shape[:2]) < 1:
        raise ValueError('Expected nonempty HxWx3 RGB uint8 image')
    timings = {}
    tick = time.perf_counter()
    segmentation = segment_rgb(rgb.astype(np.float64)/255., config.gsd_m_per_px,
                               SegmentationParams(veg_feature='lab', region_mode='crowns'))
    regions = find_canopy_regions(segmentation.raster)
    hulls = {ident: geometry.convex_hull for ident, geometry in regions.geoms.items()}
    timings['segmentation_and_regions'] = time.perf_counter()-tick
    h, w = rgb.shape[:2]
    extent = (0, w*config.gsd_m_per_px, 0, h*config.gsd_m_per_px)
    tick = time.perf_counter()
    raw, passes = [], []
    if len(hulls) >= 3:
        raw, passes, artifacts = union_candidates(hulls, extent, config.gsd_m_per_px, config.steps_px)
        del artifacts  # same computation, no saved/retained ownership grids after search
    checked = revalidate(raw, hulls, extent, .001*config.gsd_m_per_px) if raw else []
    valid = [r for r in checked if r['valid']]
    invalid = [dict(local_candidate_id=int(r['index']), reason='invalid_order_three_geometry')
               for r in checked if not r['valid']]
    clusters, assignments = cluster_candidates(valid, config.tau_s_px, config.gsd_m_per_px)
    selected = [r for r in assignments if r['retained']]
    timings['candidates_and_clustering'] = time.perf_counter()-tick
    tick = time.perf_counter()
    arrays, invalid_descriptors = describe_candidates(rgb, selected, config)
    timings['descriptors'] = time.perf_counter()-tick
    removed = [dict(local_candidate_id=int(r['index']), reason='cc_medoid_not_representative',
                    representative_local_id=int(r['representative_index'])) for r in assignments if not r['retained']]
    reasons = Counter(r['reason'] for r in [*invalid, *removed, *invalid_descriptors])
    count = len(arrays['local_candidate_ids'])
    status = ('no_usable_regions' if len(hulls) < 3 else 'no_valid_candidates' if not valid
              else 'no_valid_descriptors' if not count else 'ready')
    report = dict(status=status, image_size_wh=[w, h], hull_count=len(hulls),
                  raw_candidate_count=len(raw), valid_candidate_count=len(valid),
                  selected_candidate_count=len(selected), descriptor_count=count,
                  boundary_limited_count=int(arrays['boundary_limited'].sum()),
                  zero_descriptor_count=int(np.count_nonzero(~np.any(arrays['S'], axis=1))),
                  rejection_counts=dict(reasons), rejections=[*invalid, *removed, *invalid_descriptors],
                  candidate_search_passes=passes, cluster_count=len(clusters),
                  candidate_records=selected, segmentation_threshold=float(segmentation.veg_threshold),
                  timings_seconds=dict(timings, total=time.perf_counter()-started),
                  certified_complete=False)
    return arrays, report
