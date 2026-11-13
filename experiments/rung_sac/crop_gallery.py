"""Query-sized map crops centred on reference Voronoi vertices, described like a query.

Each crop has the canvas and footprint mask of a calibrated query and goes through the
same steps: Lab/Otsu on valid pixels, hulls, GVD, full-disk support, CC medoids and raw
128D blocks. A dense descriptor field over the whole map is saved alongside.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256 as hash_bytes
from itertools import repeat
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy import ndimage as ndi
from skimage import color, filters

from core.common import paper_example_fields, read_json, write_json
from gvd_uav.image_io import SegmentationParams
from experiments.rung_sac.audit_query_support import RADIUS_PX, footprint_mask
from experiments.rung_sac.build_database import RUNS_ROOT, create_run, descriptor, raw_vertices, select, sha256
from experiments.rung_sac.localize_queries import load_reference, write_csv
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference
from experiments.rung_sac.register_queries import PROTOCOL


def valid_otsu(rgb, valid):
    """Otsu threshold of segment_rgb's Lab feature, taken from valid pixels only.

    White NoData inside the histogram pulls the threshold down until nearly every
    valid pixel counts as canopy and the crowns merge into a few large regions.
    """
    feature = ndi.gaussian_filter(-color.rgb2lab(rgb.astype(float) / 255)[..., 1],
                                  SegmentationParams().feature_sigma_m / ANALYSIS_GSD_M)
    return float(filters.threshold_otsu(feature[valid]))


def blocks(points, phi, appearance, edges):
    """Raw W_geom and W_app, each (n, 64), at lower-left pixel-edge coordinates."""
    vectors = [descriptor.compute_integral_descriptor(p, phi, appearance, edges)[:2] for p in points]
    return [np.array(block).reshape(-1, 64) for block in zip(*vectors)] if vectors else [np.empty((0, 64))] * 2


def describe_image(rgb, valid, config, cache_root):
    """Supported raw vertices of one masked image and which of them are CC medoids.

    Positions are pixels from the image centre, x east and y north. An image with too
    few canopy hulls or an invalid vertex yields no vertices and a `failure` text.
    """
    result = dict(threshold=None, hulls=0, failure=None, xy=np.empty((0, 2)),
                  medoid=np.empty(0, dtype=bool), W_geom=np.empty((0, 64)), W_app=np.empty((0, 64)))
    try:
        if not valid.any():
            raise ValueError('No valid pixels')
        threshold = valid_otsu(rgb, valid)
        digest = hash_bytes(rgb.tobytes() + valid.tobytes()).hexdigest()
        checked, _, hulls, _ = raw_vertices(digest, rgb, valid, cache_root, veg_threshold=threshold)
    except ValueError as exc:
        return result | dict(failure=str(exc))
    supported, _, _, assignments = select(checked, valid, config)
    xy = np.array([[row['x_m'], row['y_m']] for row in supported]).reshape(-1, 2) / ANALYSIS_GSD_M
    w_geom, w_app = blocks(xy, *paper_example_fields(rgb), config['ring_edges_px'])
    # cluster_candidates returns one row per supported vertex, in the same index order.
    return result | dict(threshold=threshold, hulls=hulls, xy=xy - np.array(valid.shape[::-1]) / 2,
                         medoid=np.array([row['retained'] for row in assignments], dtype=bool),
                         W_geom=w_geom, W_app=w_app)


def dense_field(rgb, valid, config, stride):
    """128D blocks on a `stride` grid at every node whose whole disk lies on valid pixels."""
    h, w = valid.shape
    # A node is a pixel corner, 0.71 px from that pixel's centre; 1.5 px covers it.
    clear = ndi.distance_transform_edt(np.pad(valid, 1))[1:-1, 1:-1] >= config['radius_px'] + 1.5
    xs, ys = np.meshgrid(np.arange(0, w, stride), np.arange(stride, h + 1, stride))
    nodes = np.column_stack([xs.ravel(), ys.ravel()])[clear[h - ys.ravel(), xs.ravel()]]
    return nodes, *blocks(nodes, *paper_example_fields(rgb), config['ring_edges_px'])


def crop_windows(centers_px, mask, rgb, valid):
    """Masked crops around lower-left pixel centres, and the centres actually used.

    Corners are integer pixels, so a crop centre is at most half a pixel from its vertex.
    """
    (hc, wc), height = mask.shape, valid.shape[0]
    pad = max(mask.shape)
    padded_rgb = np.pad(rgb, ((pad, pad), (pad, pad), (0, 0)), constant_values=255)
    padded_valid = np.pad(valid, pad)
    tops = np.rint(np.column_stack([height - centers_px[:, 1] - hc / 2, centers_px[:, 0] - wc / 2])).astype(int)
    crops = []
    for top, left in tops + pad:
        window = np.s_[top:top + hc, left:left + wc]
        crop_valid = padded_valid[window] & mask
        crop_rgb = padded_rgb[window].copy()
        crop_rgb[~crop_valid] = 255
        crops.append((crop_rgb, crop_valid))
    return crops, np.column_stack([tops[:, 1] + wc / 2, height - tops[:, 0] - hc / 2])


def build(args):
    started = perf_counter()
    calibration = read_json(args.calibration)
    image_hash = sha256(args.reference)
    if calibration['reference_sha256'] != image_hash:
        raise ValueError('Calibration was made on another reference image')
    (arrays, config, _), database = load_reference(args.database, PROTOCOL['tau_s_px'], image_hash)
    _, rgb, valid = read_reference(args.reference)
    mask = footprint_mask(calibration['native_size_wh'], calibration['angle_ccw_deg'],
                          calibration['px_per_native_px'])
    crops, centers = crop_windows(arrays['centers_px'], mask, rgb, valid)

    folder = RUNS_ROOT / f'crop_gallery_tau_s_{PROTOCOL["tau_s_px"]}px_R_{RADIUS_PX}px'
    run = create_run(folder)
    described = []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for item in pool.map(describe_image, *zip(*crops), repeat(config), repeat(folder / 'raw_vertices')):
            described.append(item)
            if len(described) % 31 == 0:
                print(f'Described {len(described)}/{len(crops)} crops', flush=True)
    dense_xy, dense_geom, dense_app = dense_field(rgb, valid, config, PROTOCOL['dense_stride_px'])
    print(f'Dense field: {len(dense_xy):,} nodes', flush=True)

    np.savez_compressed(
        run / 'gallery.npz', crop_ids=arrays['candidate_ids'], crop_centers_px=centers,
        vertex_crop=np.repeat(np.arange(len(crops)), [len(item['xy']) for item in described]),
        **{key: np.concatenate([item[key] for item in described]) for key in ('xy', 'medoid', 'W_geom', 'W_app')},
        dense_xy=dense_xy, dense_W_geom=dense_geom, dense_W_app=dense_app)
    rows = [dict(crop_id=int(ident), center_x_work_px=float(x), center_y_work_px=float(y),
                 valid_fraction=float(crop_valid.sum() / mask.sum()), otsu_threshold=item['threshold'],
                 canopy_hulls=item['hulls'], supported_vertices=len(item['xy']),
                 medoids=int(item['medoid'].sum()), failure=item['failure'])
            for ident, (x, y), (_, crop_valid), item in zip(arrays['candidate_ids'], centers, crops, described)]
    write_csv(run / 'gallery.csv', rows, list(rows[0]))
    write_json(run / 'summary.json', dict(
        status='ready', config=config, calibration=calibration, reference_sha256=image_hash,
        database_artifact_sha256=database['artifact_sha256'], crop_count=len(crops), canvas_wh=list(mask.shape[::-1]),
        footprint_pixels=int(mask.sum()), failed_crops=sum(item['failure'] is not None for item in described),
        supported_vertices=sum(len(item['xy']) for item in described),
        medoids=sum(int(item['medoid'].sum()) for item in described),
        dense_nodes=len(dense_xy), dense_stride_px=PROTOCOL['dense_stride_px'],
        artifact_sha256={name: sha256(run / name) for name in ('gallery.npz', 'gallery.csv')},
        elapsed_seconds=perf_counter() - started))
    return run


def load_gallery(run):
    summary = read_json(run / 'summary.json')
    if summary['status'] != 'ready' or any(sha256(run / name) != value
                                           for name, value in summary['artifact_sha256'].items()):
        raise ValueError('Crop gallery is incomplete or was modified')
    with np.load(run / 'gallery.npz') as data:
        return {key: data[key] for key in data.files}, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('reference', 'database', 'calibration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    try:
        print(f'Crop gallery: {build(parser.parse_args())}')
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f'Gallery build failed: {exc}\n')


if __name__ == '__main__':
    main()
