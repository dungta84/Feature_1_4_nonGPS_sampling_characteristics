"""Pixel reference-candidate lookup plus an explicitly separate image-centre extension."""
import numpy as np


def image_size(size_wh):
    values = np.asarray(size_wh)
    if values.shape != (2,) or values.dtype.kind not in 'iu' or (values <= 0).any():
        raise ValueError('Image size must contain positive integer width and height')
    return values


def upper_left(point, height):
    """Pixel-edge coordinates: (x, y-up) -> (column, row-down), with no .5 shift."""
    point = np.asarray(point, dtype=float)
    if point.shape != (2,) or not np.isfinite(point).all() or not np.isfinite(height) or height <= 0:
        raise ValueError('Invalid point or image height')
    return [float(point[0]), float(height-point[1])]


def localize_match(winner, query_centers, reference_centers, query_size_wh, reference_size_wh):
    """Only matched rows and image dimensions enter prediction; no crop offsets/GT."""
    query_size = image_size(query_size_wh)
    reference_size = image_size(reference_size_wh)
    if winner is None:
        return None
    coordinates = []
    for points, row, size in ((query_centers, winner['query_row'], query_size),
                              (reference_centers, winner['reference_row'], reference_size)):
        points = np.asarray(points, dtype=float)
        if (points.ndim != 2 or points.shape[1] != 2 or not np.isfinite(points).all()
                or (points < 0).any() or (points >= size).any()
                or not isinstance(row, int) or row < 0 or row >= len(points)):
            raise ValueError('Invalid candidate coordinates or row mapping')
        coordinates.append(points[row])
    query, reference = coordinates
    centre = reference + query_size/2-query
    origin = reference-query
    return dict(
        georeferenced=False, coordinate_units='pixels',
        candidate=dict(query_id=winner['query_id'], reference_id=winner['reference_id'],
                       distance=winner['distance'],
                       query_px_lower_left=query.tolist(),
                       query_px_upper_left=upper_left(query, query_size[1]),
                       reference_px_lower_left=reference.tolist(),
                       reference_px_upper_left=upper_left(reference, reference_size[1])),
        image_center_extension=dict(
            reference_px_lower_left=centre.tolist(),
            reference_px_upper_left=upper_left(centre, reference_size[1]),
            footprint_ref_lower_left_xywh=[*origin.tolist(), *query_size.tolist()],
            assumptions=dict(same_scale=True, relative_rotation_degrees=0),
            formula='reference_candidate + query_image_center - query_candidate',
            part_of_algorithm_1=False))
