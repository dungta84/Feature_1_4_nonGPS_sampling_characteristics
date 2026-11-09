"""Rasterio/PROJ bridge in the existing dataset-preparation interpreter.

No dataset preparation entrypoint is invoked: those write into the dataset.
Read-only geotag decoding follows its reference_metadata implementation.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from PIL import Image
import psutil
import pyproj
import rasterio
from affine import Affine
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window

from .common import DATASET, contained, isolation, read_json, safe_json, sha, write_json

SOURCE = DATASET/'BK_Dien_Hong_Merged/BKHCM_Dien_Hong.png'
EVAL = DATASET/'HCMUT_DenseUAV_Eval_V2'
CACHE = DATASET/'.hcmut_eval_v2_cache'
TO_UTM = pyproj.Transformer.from_crs(4326, 32648, always_xy=True)
TO_GPS = pyproj.Transformer.from_crs(32648, 4326, always_xy=True)


def native_transform():
    Image.MAX_IMAGE_PIXELS = None
    with Image.open(SOURCE) as image:
        ex = image.getexif()
        scale, tie, keys = tuple(ex[33550]), tuple(ex[33922]), tuple(ex[34735])
        directory = {int(keys[i]): tuple(keys[i+1:i+4]) for i in range(4, len(keys), 4)}
        if directory[2048] != (0, 1, 4326) or directory[1025] != (0, 1, 1) or 34264 in ex:
            raise ValueError('Unexpected native geotags/coordinate convention')
        sx, sy = float(scale[0]), float(scale[1])
        i, j, _, x, y, _ = map(float, tie)
        return image.size, image.mode, Affine(sx, 0, x-i*sx, 0, -sy, y+j*sy)


def map_points(points, native, *, inverse=False):
    points = np.asarray(points, dtype=float).reshape(-1, 2)
    if not np.isfinite(points).all():
        raise ValueError('Non-finite geographic input')
    if inverse:
        lon, lat = TO_GPS.transform(points[:, 0], points[:, 1])
        col, row = (~native)*(np.asarray(lon), np.asarray(lat))
        return np.column_stack([col, row, lon, lat]).tolist()
    lon, lat = native*(points[:, 0], points[:, 1])
    east, north = TO_UTM.transform(lon, lat)
    return np.column_stack([lon, lat, east, north]).tolist()


def validate():
    started = time.perf_counter()
    size, mode, tr = native_transform()
    if size != (24708, 29878) or mode != 'RGB':
        raise ValueError('Unexpected original reference dimensions/channels')
    metadata = read_json(EVAL/'metadata/source_raster.json')
    if not np.array_equal(list(tr)[:6], metadata['transform']):
        raise ValueError('Decoded original geotags disagree with supplied metadata')
    with (EVAL/'metadata/source_inventory.csv').open(newline='', encoding='utf-8-sig') as stream:
        record = next(r for r in csv.DictReader(stream) if r['source_path'] == SOURCE.name)
    source_hash = sha(SOURCE)
    if source_hash != record['sha256']:
        raise ValueError('Original reference checksum mismatch')
    conversion = read_json(CACHE/'conversion_complete.json')
    raster_path = CACHE/'reference_2025_rgb.tif'
    if conversion['source_sha256'] != source_hash or sha(raster_path) != conversion['tiled_sha256']:
        raise ValueError('Existing lossless raster cache is not the validated source conversion')
    with rasterio.open(raster_path) as raster:
        if raster.shape != (size[1], size[0]) or raster.crs.to_epsg() != 4326 or raster.transform != tr:
            raise ValueError('Cached raster frame mismatch')
    mask_path = EVAL/'qa/coverage_mask.tif'
    mask_meta = read_json(EVAL/'metadata/coverage_mask.json')
    mask_hash = sha(mask_path)
    if mask_hash != mask_meta['mask_sha256']:
        raise ValueError('Reviewed reference validity mask checksum mismatch')
    with rasterio.open(mask_path) as mask:
        if mask.shape != (size[1], size[0]) or mask.transform != tr or mask.crs.to_epsg() != 4326:
            raise ValueError('Reviewed mask and original R frame differ')
    with (EVAL/'metadata/gallery.csv').open(newline='', encoding='utf-8-sig') as stream:
        galleries = list(csv.DictReader(stream))
    native_centers = [[float(g['source_center_col_edge']), float(g['source_center_row_edge'])] for g in galleries]
    mapped = np.array(map_points(native_centers, tr))
    expected = np.array([[float(g['easting_m']), float(g['northing_m'])] for g in galleries])
    gallery_error = float(np.max(np.abs(mapped[:, 2:]-expected)))
    back = np.array(map_points(expected, tr, inverse=True))[:, :2]
    roundtrip = float(np.max(np.abs(back-native_centers)))
    if gallery_error > 1e-6 or roundtrip > 1e-5:
        raise ValueError('Independent reference/gallery coordinate QC failed')
    checkpoints = [[0, 0], [size[0], 0], [size[0], size[1]], [0, size[1]], [size[0]/2, size[1]/2], [.5, .5]]
    qc = np.array(map_points(checkpoints, tr))
    native_back = np.array(map_points(qc[:, 2:], tr, inverse=True))[:, :2]
    return dict(status='passed', source_path=str(SOURCE), source_sha256=source_hash,
        source_bytes=SOURCE.stat().st_size, source_size_wh=size, native_crs='EPSG:4326', target_crs='EPSG:32648',
        native_affine=list(tr)[:6], pixel_convention='continuous upper-left pixel edges; centers col+.5,row+.5',
        georeference_provenance='original PNG eXIf ModelPixelScale/ModelTiepoint/GeoKeyDirectory, independently decoded',
        bounds_utm=metadata['bounds_utm'], reviewed_mask_path=str(mask_path), reviewed_mask_sha256=mask_hash,
        mask_native_valid_fraction=mask_meta['native_valid_fraction'], mask_rules=mask_meta['rule'],
        cached_raster=str(raster_path), cached_raster_sha256=conversion['tiled_sha256'],
        gallery_qc_count=len(galleries), gallery_qc_max_utm_error_m=gallery_error,
        gallery_qc_max_native_roundtrip_px=roundtrip,
        checkpoint_roundtrip_max_px=float(np.max(np.abs(native_back-checkpoints))),
        query_metadata_read=False, surveyed_accuracy_verified=False,
        available_memory_bytes=psutil.virtual_memory().available, total_memory_bytes=psutil.virtual_memory().total,
        versions=dict(rasterio=rasterio.__version__, pyproj=pyproj.__version__, numpy=np.__version__),
        seconds=time.perf_counter()-started)


def prepare(output, config, validation):
    """Only I/O windows; one common full-reference UTM pixel lattice."""
    started = time.perf_counter()
    output = contained(output)
    left, bottom, right, top = validation['bounds_utm']
    gsd = config['analysis_gsd_m']
    width, height = math.ceil((right-left)/gsd), math.ceil((top-bottom)/gsd)
    tr = from_origin(left, top, gsd, gsd)
    for name in ('rgb.npy', 'valid.npy'):
        if (output/name).exists():
            raise FileExistsError(output/name)
    rgb = np.lib.format.open_memmap(output/'rgb.npy', mode='w+', dtype='uint8', shape=(height, width, 3))
    valid = np.lib.format.open_memmap(output/'valid.npy', mode='w+', dtype='bool', shape=(height, width))
    with rasterio.open(validation['cached_raster']) as source, rasterio.open(validation['reviewed_mask_path']) as mask:
        with WarpedVRT(source, crs='EPSG:32648', transform=tr, width=width, height=height,
                      resampling=Resampling.bilinear) as warped:
            with WarpedVRT(mask, crs='EPSG:32648', transform=tr, width=width, height=height,
                          resampling=Resampling.average, src_nodata=None, nodata=0) as warped_mask:
                for r in range(0, height, 128):
                    count = min(128, height-r)
                    win = Window(0, r, width, count)
                    rgb[r:r+count] = warped.read([1, 2, 3], window=win).transpose(1, 2, 0)
                    valid[r:r+count] = warped_mask.read(1, window=win, out_dtype='float32') >= 255*config['valid_output_min_fraction']
                    rgb[r:r+count][~valid[r:r+count]] = 255
    rgb.flush()
    valid.flush()
    frame = dict(schema='hcmut_m1_analysis_frame_v1', size_wh=[width, height], analysis_affine=list(tr)[:6],
        native_affine=validation['native_affine'], native_size_wh=validation['source_size_wh'],
        source_sha256=validation['source_sha256'], gsd_m=gsd,
        valid_pixel_count=int(valid.sum()), pixel_count=width*height,
        analysis_valid_area_m2=float(valid.sum()*gsd**2), source_mask_valid_fraction=validation['mask_native_valid_fraction'],
        interpretation='whole-reference spatial coverage on reprojected 0.2m raster; not native-resolution-equivalent segmentation',
        image_sha256=sha(output/'rgb.npy'), mask_sha256=sha(output/'valid.npy'),
        seconds=time.perf_counter()-started)
    write_json(output/'frame.json', frame)
    return frame


def main():
    isolation()
    request = json.load(sys.stdin)
    with rasterio.Env(GDAL_PAM_ENABLED='NO', GDAL_CACHEMAX=128*1024*1024, GDAL_NUM_THREADS='2'):
        if request['action'] == 'validate':
            result = validate()
        elif request['action'] == 'prepare':
            result = prepare(request['output'], request['config'], request['validation'])
        elif request['action'] == 'map':
            result = map_points(request['points'], Affine(*request['native_affine']), inverse=request.get('inverse', False))
        else:
            raise ValueError('Unknown geo request')
    result = dict(result=result, process_peak_rss_bytes=psutil.Process().memory_info().peak_wset)
    print(json.dumps(safe_json(result), allow_nan=False))


if __name__ == '__main__':
    main()
