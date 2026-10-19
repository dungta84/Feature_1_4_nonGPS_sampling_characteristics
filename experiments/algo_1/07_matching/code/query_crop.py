"""Deterministic geometry-only selection of one three-center crop."""
from importlib import import_module
from itertools import combinations
import numpy as np

compute_integral_descriptor = import_module('experiments.algo_1.06_descriptor.code.descriptor').compute_integral_descriptor


def inside_crop(centers, image_height, rect):
    left, top, width, height = rect
    xy = np.asarray(centers, dtype=float)
    rows = image_height-xy[:, 1]
    return ((xy[:, 0] >= left) & (xy[:, 0] < left+width)
            & (rows >= top) & (rows < top+height))


def crop_coordinates(centers, image_height, rect):
    """Return lower-left/+y-up coordinates expected by the descriptor API."""
    left, top, width, height = rect
    return np.asarray(centers, dtype=float)-[left, image_height-(top+height)]


def select_crop(centers, ids, image_shape, radius=60):
    """Search triple support bounding boxes with 20,10,0 px extra context.

    Prefer greatest extra context, then smallest area, then candidate ID tuple,
    then rectangle tuple. No descriptors, ground-truth identities or scores enter.
    Integer bounds use floor/ceil plus one pixel for strict right/bottom support.
    """
    xy = np.asarray(centers, dtype=float)
    ids = np.asarray(ids)
    h, w = image_shape[:2]
    if (xy.shape != (len(ids), 2) or not np.isfinite(xy).all()
            or len(set(ids.tolist())) != len(ids) or radius <= 0
            or not np.isfinite(radius) or (xy < 0).any() or (xy >= [w, h]).any()):
        raise ValueError('Invalid candidates/image/radius')
    rows = np.c_[xy[:, 0], h-xy[:, 1]]
    eligible = np.flatnonzero(((rows > radius) & (rows < [w-radius, h-radius])).all(axis=1))
    examined = 0
    for padding in (20, 10, 0):
        valid = []
        for triple in combinations(eligible, 3):
            examined += 1
            points = rows[list(triple)]
            lower = np.floor(points.min(axis=0)-radius-padding).astype(int)
            upper = np.ceil(points.max(axis=0)+radius+padding).astype(int)+1
            lower = np.maximum(lower, 0)
            upper = np.minimum(upper, [w, h])
            rect = (*lower.tolist(), *(upper-lower).tolist())
            selected = np.flatnonzero(inside_crop(xy, h, rect))
            if len(selected) != 3 or set(selected) != set(triple):
                continue
            local = crop_coordinates(xy[selected], h, rect)
            if not ((local >= radius) & (local+radius < np.array(rect[2:]))).all():
                continue
            score = (rect[2]*rect[3], tuple(sorted(int(ids[i]) for i in selected)), rect)
            valid.append((score, rect, selected))
        if valid:
            _, rect, selected = min(valid, key=lambda item: item[0])
            selected = [int(i) for i in sorted(selected, key=lambda i: int(ids[i]))]
            return dict(rect=list(rect), indices=selected, candidate_ids=[int(ids[i]) for i in selected],
                        padding_px=padding, valid_rectangles_at_padding=len(valid), examined_triples=examined,
                        rule='max context padding in [20,10,0], min area, lexicographic IDs, rectangle')
    raise ValueError('No rectangle containing exactly three retained centers with full radius disks')


def compute_query(centers, phi, appearance, config):
    if phi is None or appearance is None:
        raise ValueError('Missing occupancy or appearance field')
    from experiments.algo_1.common import validate_config
    validate_config(config)
    blocks = [compute_integral_descriptor(c, phi, appearance, config['ring_edges_px'],
                                         config['sectors'], config['pixel_area_px2']) for c in centers]
    if not blocks:
        raise ValueError('No query candidates')
    return {key: np.array([b[i] for b in blocks]) for i, key in enumerate(('W_geom', 'W_app', 'S'))}
