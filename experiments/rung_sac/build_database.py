"""Build a Feature 4 reference database for one Rừng Sác parameter pair."""

import argparse
from collections import Counter
import csv
from dataclasses import asdict
from hashlib import file_digest, sha256 as hash_bytes
from importlib import import_module
from importlib.metadata import version
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy import ndimage as ndi
from skimage import color, filters

from core.common import descriptor_config, new_run_path, paper_example_fields, read_json, write_json
from gvd_uav import _gvd_engine, canopy_regions, image_io
from gvd_uav.canopy_regions import find_canopy_regions
from gvd_uav.image_io import SegmentationParams, segment_rgb
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference


ROOT = Path(__file__).resolve().parents[2]
RUNS_ROOT = ROOT / 'experiments/rung_sac/runs/database'
GRID_STEPS_PX = (2, 1, 0.5)
KERNEL_ROOT = 'core'
MODULES = ('hull_distance', 'filter', 'descriptor', 'database')
PACKAGES = ('gvd-uav', 'Pillow', 'numpy', 'scipy', 'scikit-image', 'shapely')
gvd, selection, descriptor, database = (import_module(f'{KERNEL_ROOT}.{name}') for name in MODULES)


def load_config(path):
    values = read_json(path)
    if (not isinstance(values, dict) or set(values) != {'tau_s_px', 'radius_px'}
            or any(type(value) is not int or value <= 0 for value in values.values())):
        raise ValueError('Config requires positive integer tau_s_px and radius_px')
    tau, radius = values['tau_s_px'], values['radius_px']
    folder_name = f'tau_s_{tau}px_R_{radius}px'
    if path.parent.name != folder_name:
        raise ValueError(f'Config must be in a folder named {folder_name}')
    return descriptor_config(tau, radius), folder_name


def create_run(parent):
    parent.mkdir(parents=True, exist_ok=True)
    while True:
        run = new_run_path(parent, 'run')
        try:
            run.mkdir()
        except FileExistsError:
            continue
        return run


def sha256(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def support_rejection(center, valid, edges):
    h, w = valid.shape
    x, y = center
    radius = edges[-1]
    if not (radius <= x <= w - radius and radius <= y <= h - radius):
        return 'image_edge'
    _, samples, _, _ = descriptor.descriptor_samples(center, valid, valid, edges)
    return None if samples.size and samples.all() else 'nodata'


def write_locations(path, grid, arrays):
    native = grid.analysis_to_native(arrays['centers_px'])
    lon_lat = grid.native_to_lon_lat(native)
    delta = np.max(np.abs(grid.lon_lat_to_native(lon_lat) - native))
    if delta >= 0.001:
        raise ValueError('WGS 84 round-trip error exceeds 0.001 native pixel')
    ids = arrays['candidate_ids'].tolist()
    with path.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['candidate_id', 'native_col_px', 'native_row_px', 'longitude_deg', 'latitude_deg'])
        writer.writerows(zip(ids, *native.T, *lon_lat.T))
    with path.open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    if [int(row['candidate_id']) for row in rows] != ids:
        raise ValueError('Coordinate table IDs do not match the database')
    return float(delta)


def valid_otsu(rgb, valid):
    """Otsu threshold of segment_rgb's Lab feature, taken from valid pixels only.

    White NoData inside the histogram pulls the threshold down until nearly every
    valid pixel counts as canopy and the crowns merge into a few large regions.
    """
    feature = ndi.gaussian_filter(-color.rgb2lab(rgb.astype(float) / 255)[..., 1],
                                  SegmentationParams().feature_sigma_m / ANALYSIS_GSD_M)
    return float(filters.threshold_otsu(feature[valid]))


def raw_vertices(image_hash, rgb, valid, cache_root, veg_threshold=None):
    """Canopy hulls and validated raw GVD vertices: the stage that tau_s and R do not affect.

    The result is saved under `cache_root` and reused by later builds of the same
    reference. The key covers the image bytes, grid settings and every code file and
    package version this stage runs, so a change in any of them recomputes.
    `veg_threshold` replaces the whole-image Otsu threshold on the Lab feature.
    """
    sources = (gvd, selection, image_io, canopy_regions, _gvd_engine)
    key = json.loads(json.dumps(dict(
        source_sha256=image_hash, analysis_gsd_m=ANALYSIS_GSD_M, grid_steps_px=GRID_STEPS_PX,
        code_sha256={m.__name__: sha256(Path(m.__file__)) for m in sources},
        versions={p: version(p) for p in PACKAGES})))
    if veg_threshold is not None:  # absent for whole-image Otsu, so earlier caches stay valid
        key['veg_threshold'] = float(veg_threshold)
    path = cache_root / (hash_bytes(json.dumps(key, sort_keys=True).encode()).hexdigest()[:16] + '.json')
    if path.is_file():
        saved = read_json(path)
        if saved['key'] == key:
            print(f'Reusing {len(saved["checked"]):,} raw vertices from {path.name}', flush=True)
            return saved['checked'], saved['passes'], saved['hull_count'], True

    segmentation = segment_rgb(rgb.astype(float) / 255, ANALYSIS_GSD_M, SegmentationParams(
        veg_feature='lab', region_mode='crowns', veg_threshold=veg_threshold))
    segmentation.raster.labels[~valid] = 0
    canopy = find_canopy_regions(segmentation.raster)
    hulls = {ident: geom.convex_hull for ident, geom in canopy.geoms.items()}
    extent = segmentation.raster.extent()
    del segmentation, canopy
    if len(hulls) < 3:
        raise ValueError(f'Only {len(hulls)} canopy regions; at least three are required')
    print(f'Searching for GVD vertices from {len(hulls):,} canopy hulls', flush=True)

    raw, passes, grid_artifacts = gvd.union_candidates(hulls, extent, ANALYSIS_GSD_M, GRID_STEPS_PX)
    del grid_artifacts
    checked = selection.revalidate(raw, hulls, extent, 0.001 * ANALYSIS_GSD_M)
    if any(not row['valid'] for row in checked):
        raise ValueError('A raw vertex failed the Algorithm 1 geometric checks')
    cache_root.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(key=key, hull_count=len(hulls), passes=passes, checked=checked),
                               allow_nan=False, default=lambda value: value.item()), encoding='utf-8')
    return checked, passes, len(hulls), False


def select(checked, valid, config):
    """Vertices whose descriptor disk is fully valid, and their CC-medoid assignments."""
    supported, rejected = [], Counter()
    for row in checked:
        center = (row['x_m'] / ANALYSIS_GSD_M, row['y_m'] / ANALYSIS_GSD_M)
        reason = support_rejection(center, valid, config['ring_edges_px'])
        if reason is None:
            supported.append(row)
        else:
            rejected[reason] += 1
    clusters, assignments = selection.cluster_candidates(supported, config['tau_s_px'], ANALYSIS_GSD_M)
    return supported, rejected, clusters, assignments


def build(reference, config_path, runs_root=RUNS_ROOT, use_valid_otsu=False):
    started = perf_counter()
    config, name = load_config(config_path)
    image_hash = sha256(reference)
    grid, rgb, valid = read_reference(reference)
    if not valid.any():
        raise ValueError('No opaque pixels in the reference analysis grid')
    print(f'Analysis grid: {grid.analysis_size_wh}; {valid.sum():,} valid pixels', flush=True)

    threshold = valid_otsu(rgb, valid) if use_valid_otsu else None
    checked, passes, hull_count, reused = raw_vertices(image_hash, rgb, valid, runs_root / 'raw_vertices', threshold)
    print(f'Found {len(checked):,} raw vertices; checking descriptor support', flush=True)

    edges = config['ring_edges_px']
    supported, rejected, clusters, assignments = select(checked, valid, config)
    retained = [row for row in assignments if row['retained']]
    if not retained:
        raise ValueError(f'No candidates with valid descriptor support ({len(checked)} raw, {dict(rejected)})')

    centers = np.array([[row['x_m'], row['y_m']] for row in retained]) / ANALYSIS_GSD_M
    records = [
        dict(candidate_id=row['index'], center_px=center.tolist(), source_properties=dict(
            candidate_type=row['candidate_type'], active_region_ids=row['active_region_ids']))
        for row, center in zip(retained, centers)
    ]
    phi, appearance = paper_example_fields(rgb)
    vectors = [descriptor.compute_integral_descriptor(center, phi, appearance, edges) for center in centers]
    w_geom, w_app, combined = (np.stack(block) for block in zip(*vectors))
    nonzero = int(np.count_nonzero(np.any(combined != 0, axis=1)))
    if not nonzero:
        raise ValueError('All reference descriptors are zero')
    if image_hash != sha256(reference):
        raise ValueError('Reference changed while building the database')

    run = create_run(runs_root / (name + ('_valid_otsu' if use_valid_otsu else '')))
    folder = run / 'database'
    arrays, metadata = database.write_database(
        folder, dict(candidate_ids=np.array([row['index'] for row in retained]),
                     centers_px=centers, W_geom=w_geom, W_app=w_app, S=combined),
        dict(config=config, reference_image_id=reference.name,
             image_size_wh=list(grid.analysis_size_wh), source_sha256=image_hash), records)
    location_path = run / 'candidate_coordinates.csv'
    roundtrip = write_locations(location_path, grid, arrays)
    artifact_hashes = {
        path.relative_to(run).as_posix(): sha256(path)
        for path in (folder / 'metadata.json', folder / 'reference_candidates.csv',
                     folder / 'reference_descriptors.npz', location_path)
    }
    report = dict(status='ready', reference=reference.name, source_sha256=image_hash,
                  config=config, analysis_gsd_nominal_m=ANALYSIS_GSD_M, grid=asdict(grid), crs='EPSG:4326',
                  valid_analysis_pixel_count=int(valid.sum()), grid_steps_px=GRID_STEPS_PX, passes=passes,
                  veg_threshold=threshold, canopy_hull_count=hull_count, raw_vertex_count=len(checked), raw_vertices_reused=reused,
                  supported_vertex_count=len(supported), support_rejections=dict(rejected),
                  cluster_count=len(clusters), chained_cluster_count=sum(c['chained_beyond_threshold'] for c in clusters),
                  largest_cluster_size=max(c['size'] for c in clusters),
                  descriptor_count=metadata['count'], nonzero_descriptor_count=nonzero,
                  descriptor_dimension=metadata['dimension'], max_native_roundtrip_error_px=roundtrip,
                  kernel_sha256={m.__name__: sha256(Path(m.__file__)) for m in (gvd, selection, descriptor, database)},
                  versions={p: version(p) for p in PACKAGES},
                  artifact_sha256=artifact_hashes, elapsed_seconds=perf_counter() - started)
    write_json(run / 'summary.json', report)
    print(f'Database ready: {run} ({metadata["count"]:,} descriptors, {nonzero:,} nonzero)', flush=True)
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', required=True, type=Path)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--valid-otsu', action='store_true',
                        help='take the Otsu threshold from valid pixels only, as for the queries and crops')
    args = parser.parse_args()
    try:
        build(args.reference.resolve(), args.config.resolve(), use_valid_otsu=args.valid_otsu)
    except (OSError, ValueError) as exc:
        parser.exit(2, f'Build failed: {exc}\n')


if __name__ == '__main__':
    main()
