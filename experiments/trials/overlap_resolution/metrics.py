"""Independent raster/vector correctness and separate loss accounting."""
import numpy as np
import shapely

from .common import area_tolerance, pixel_cells


def family_report(geometries):
    ids = sorted(geometries)
    geoms = [geometries[k] for k in ids]
    tree = shapely.STRtree(geoms)
    overlaps, touches = [], []
    for i, geom in enumerate(geoms):
        for j in tree.query(geom, predicate="intersects"):
            if j <= i:
                continue
            area = float(geom.intersection(geoms[j]).area)
            pair = dict(region_a=ids[i], region_b=ids[j], area_m2=area)
            (overlaps if area > area_tolerance(min(geom.area, geoms[j].area)) else touches).append(pair)
    union_area = float(shapely.union_all(geoms).area)
    return dict(valid_regions=sum(g.is_valid and not g.is_empty for g in geoms),
                overlapping_pairs=len(overlaps), touching_pairs=len(touches),
                pair_overlap_area_m2=sum(p["area_m2"] for p in overlaps),
                excess_multiplicity_area_m2=max(0., sum(g.area for g in geoms) - union_area),
                union_area_m2=union_area, overlaps=overlaps, touches=touches)


def evaluate(prepared, labels, ambiguous, outputs, *, represented_union=None):
    grid = prepared.grid
    if labels.shape != grid.shape or ambiguous.shape != grid.shape:
        raise ValueError("result arrays must match the grid")
    original = prepared.original_labels
    changed = int(np.count_nonzero((original > 0) & (labels != original)))
    bad_ownership = np.zeros(grid.shape, bool)
    known = np.isin(labels, [0, *prepared.originals])
    bad_ownership |= ~known
    for window in prepared.windows:
        ident = window.region_id
        owned = labels == ident
        allowed = np.zeros(grid.shape, bool)
        allowed[window.rows, window.cols] = window.eligible
        bad_ownership |= owned & ~allowed
    rows = []
    original_loss, unauthorized = 0., 0.
    for ident, source in sorted(prepared.originals.items()):
        output = outputs.get(ident)
        if output is None or output.is_empty:
            raise ValueError(f"missing output region {ident}")
        lost = float(source.difference(output).area)
        outside = float(output.difference(prepared.hulls[ident]).area)
        original_loss += lost
        unauthorized += outside
        rows.append(dict(region_id=ident, original_area_m2=float(source.area),
                         hull_area_m2=float(prepared.hulls[ident].area), output_area_m2=float(output.area),
                         original_lost_m2=lost, hull_area_removed_m2=float(prepared.hulls[ident].difference(output).area),
                         added_canopy_m2=float(output.difference(source).area), outside_own_hull_m2=outside,
                         original_iou=float(source.intersection(output).area / source.union(output).area),
                         output_valid=bool(output.is_valid), retained_pixels=int(np.count_nonzero(labels == ident))))
    output_union = shapely.union_all(list(outputs.values()))
    hull_union = prepared.hull_union
    unassigned = hull_union.difference(output_union)
    if represented_union is None:
        represented_union = pixel_cells(prepared.coverage > 0, grid).intersection(hull_union).union(prepared.original_union)
    raster_loss = float(hull_union.difference(represented_union).area)
    ambiguity_geometry = pixel_cells(ambiguous, grid).intersection(hull_union).difference(prepared.original_union)
    ambiguity_loss = float(unassigned.intersection(ambiguity_geometry).area)
    boundary_loss = max(0., float(unassigned.area) - raster_loss - ambiguity_loss)
    family = family_report(outputs)
    tolerance = area_tolerance(hull_union.area)
    report = dict(original_pixels_changed=changed, invalid_owner_pixels=int(bad_ownership.sum()),
                  remaining_raster_overlaps=0,  # one integer owner per pixel by construction
                  remaining_vector_overlap_pairs=family["overlapping_pairs"],
                  valid_outputs=family["valid_regions"], retained_ids=sorted(outputs),
                  original_canopy_loss_m2=original_loss, unauthorized_expansion_m2=unauthorized,
                  original_area_m2=float(prepared.original_union.area), hull_union_area_m2=float(hull_union.area),
                  output_union_area_m2=float(output_union.area), unassigned_vector_area_m2=float(unassigned.area),
                  hull_union_retention=1. if hull_union.is_empty else float(output_union.intersection(hull_union).area / hull_union.area),
                  rasterization_loss_m2=raster_loss, ambiguous_expansion_loss_m2=ambiguity_loss,
                  assignment_boundary_loss_m2=boundary_loss,
                  ambiguity_pixels=int(ambiguous.sum()),
                  unassigned_hull_pixels=int(np.count_nonzero((prepared.coverage > 0) & (labels == 0))),
                  assigned_expansion_pixels=int(np.count_nonzero((labels > 0) & (original == 0))),
                  area_tolerance_m2=tolerance, family=family,
                  passed=bool(changed == 0 and not bad_ownership.any()
                              and original_loss <= tolerance and unauthorized <= tolerance
                              and family["overlapping_pairs"] == 0
                              and family["valid_regions"] == len(prepared.originals)
                              and outputs.keys() == prepared.originals.keys()))
    return report, rows, represented_union
