"""Read-only source validation and labelled, fixed-point family guarding."""
from __future__ import annotations

import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union
from gvd_uav.polygon_convexity import classify_geojson


def source_records(document, region_ids=None):
    records = classify_geojson(document)
    selected = set(region_ids or [])
    known = {r['region_id'] for r in records if type(r['region_id']) is int}
    if selected - known:
        raise ValueError(f'unknown region IDs: {sorted(selected - known)}')
    return [r for r in records if not selected or (type(r['region_id']) is int and r['region_id'] in selected)]


def family_report(geometries):
    """Full set intersections detect containment as well as crossing/touching."""
    ids = sorted(geometries)
    geoms = [geometries[k] for k in ids]
    tree = shapely.STRtree(geoms)
    pairs = []
    for i, geom in enumerate(geoms):
        for j in sorted(tree.query(geom, predicate='intersects')):
            if j <= i:
                continue
            area = float(geom.intersection(geoms[j]).area)
            pairs.append(dict(region_a=ids[i], region_b=ids[j],
                              relation='overlap' if area > 0 else 'touch', area_m2=area))
    total_area = sum(g.area for g in geoms)
    union_area = unary_union(geoms).area if geoms else 0.0
    return dict(n_valid_regions=len(ids), n_overlapping_pairs=sum(p['relation']=='overlap' for p in pairs),
                n_touching_pairs=sum(p['relation']=='touch' for p in pairs),
                pairwise_disjoint=not pairs, sum_pair_overlap_area_m2=sum(p['area_m2'] for p in pairs),
                excess_multiplicity_area_m2=max(0.0, float(total_area-union_area)), pairs=pairs)


def guard_family(originals, transformed, output_failures=None):
    """Restore every affected transformed site; iterate after each restoration."""
    baseline = family_report(originals)
    if not baseline['pairwise_disjoint']:
        return {}, {}, dict(status='invalid_original_family', baseline=baseline, iterations=0)
    current, restored = {}, {}
    failures = output_failures or {}
    for ident, original in originals.items():
        candidate = transformed.get(ident)
        if candidate is None or not candidate.is_valid or candidate.is_empty or candidate.area <= 0:
            current[ident] = original
            restored[ident] = ['invalid_output: '+str(failures.get(ident, 'no valid output'))]
        else:
            current[ident] = candidate
    for iteration in range(len(originals)+1):
        report = family_report(current)
        if report['pairwise_disjoint']:
            return current, restored, dict(status='ok', iterations=iteration, **report)
        affected = {}
        for pair in report['pairs']:
            for ident, other in ((pair['region_a'],pair['region_b']), (pair['region_b'],pair['region_a'])):
                if ident not in restored and not current[ident].equals(originals[ident]):
                    affected.setdefault(ident, []).append(f"{pair['relation']}_with_region_{other}")
        if not affected:
            return current, restored, dict(status='unresolved_conflict', iterations=iteration, **report)
        for ident in sorted(affected):
            current[ident] = originals[ident]
            restored[ident] = sorted(set(affected[ident]))
    raise RuntimeError('guard fixed-point iteration bound exceeded')


def polygon_from_result(result):
    if not result.get('output_valid'):
        return None
    polygon = Polygon(result['vertices'])
    return polygon if polygon.is_valid and not polygon.is_empty and polygon.area > 0 else None
