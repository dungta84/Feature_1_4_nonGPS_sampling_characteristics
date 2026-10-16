"""Comparable geometry metrics; no topology repair or Voronoi calculation."""
import numpy as np
import shapely


def shape_metrics(original, output, *, hausdorff_densify=0.25):
    base = dict(area_before_m2=float(original.area), perimeter_before_m=float(original.length))
    fields = ('area_after_m2','area_change_m2','area_change_pct','added_area_m2','lost_area_m2',
              'symmetric_difference_m2','iou','hausdorff_boundary_approx_m','perimeter_after_m')
    if output is None:
        return dict(base, **{key:None for key in fields})
    delta = output.area-original.area
    return dict(base, area_after_m2=float(output.area), area_change_m2=float(delta),
                area_change_pct=float(100*delta/original.area),
                added_area_m2=float(output.difference(original).area),
                lost_area_m2=float(original.difference(output).area),
                symmetric_difference_m2=float(original.symmetric_difference(output).area),
                iou=float(original.intersection(output).area/original.union(output).area),
                hausdorff_boundary_approx_m=float(shapely.hausdorff_distance(
                    original.boundary,output.boundary,densify=hausdorff_densify)),
                perimeter_after_m=float(output.length))


def finite_statistics(values):
    values = np.array([v for v in values if v is not None and np.isfinite(v)], dtype=float)
    if not len(values):
        return dict(min=None,median=None,p90=None,max=None,total=0.0)
    return dict(min=float(values.min()),median=float(np.median(values)),
                p90=float(np.percentile(values,90)),max=float(values.max()),total=float(values.sum()))


def aggregate(rows):
    fields = ('area_before_m2','area_after_m2','area_change_pct','added_area_m2','lost_area_m2',
              'symmetric_difference_m2','iou','hausdorff_boundary_approx_m',
              'algorithm_median_us','algorithm_p90_us','preprocessing_us','validation_us')
    return dict(n_input_regions=len(rows), n_valid_inputs=sum(bool(r.get('input_valid')) for r in rows),
                n_valid_outputs=sum(bool(r.get('output_valid')) for r in rows),
                n_failed_outputs=sum(not bool(r.get('output_valid')) for r in rows),
                n_restored_regions=sum(bool(r.get('guarded_restored')) for r in rows),
                vertices_before=sum(r.get('n_vertices_before') or 0 for r in rows),
                vertices_after_all=sum(r.get('n_vertices_after') or 0 for r in rows),
                vertices_after_valid=sum((r.get('n_vertices_after') or 0) for r in rows if r.get('output_valid')),
                vertices_guarded=sum(r.get('n_vertices_guarded') or 0 for r in rows),
                edges_before=sum(r.get('n_edges_before') or 0 for r in rows),
                edges_after_valid=sum(r.get('n_edges_after') or 0 for r in rows),
                edges_guarded=sum(r.get('n_edges_guarded') or 0 for r in rows),
                statistics={key:finite_statistics([r.get(key) for r in rows]) for key in fields})
