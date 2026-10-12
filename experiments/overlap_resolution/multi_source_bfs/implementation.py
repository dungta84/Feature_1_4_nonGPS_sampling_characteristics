"""Label-aware multi-source FIFO BFS, streamed one region at a time.

All original pixels of a region seed its four-neighbor rectangular grid.
Keeping distinct region fronts avoids losing eligible runner-up labels when
the globally closest region does not cover a contested pixel with its hull.
"""
from collections import deque

import numpy as np

from ..common import resolve_candidates


def distance_map(seeds):
    seeds = np.asarray(seeds, dtype=bool)
    if seeds.ndim != 2 or not seeds.any():
        raise ValueError("BFS requires a 2D mask with at least one seed")
    h, w = seeds.shape
    distances = np.full(seeds.shape, -1, dtype=np.int32)
    distances[seeds] = 0
    queue = deque(int(i) for i in np.flatnonzero(seeds))
    flat = distances.ravel()
    checks = 0
    while queue:
        index = queue.popleft()
        row, col = divmod(index, w)
        following = int(flat[index]) + 1
        for neighbor in (index - w if row else -1,
                         index + w if row + 1 < h else -1,
                         index - 1 if col else -1,
                         index + 1 if col + 1 < w else -1):
            if neighbor >= 0:
                checks += 1
                if flat[neighbor] < 0:
                    flat[neighbor] = following
                    queue.append(neighbor)
    return distances, dict(queue_pushes=seeds.size, neighbor_checks=checks)


def resolve(prepared, *, ambiguity_px=2.):
    return resolve_candidates(prepared, distance_map, ambiguity_px=ambiguity_px,
                              metric="four-neighbor Manhattan distance (pixels)")
