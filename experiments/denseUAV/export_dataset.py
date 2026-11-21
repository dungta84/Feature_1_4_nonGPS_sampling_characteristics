"""Export one Rung Sac set for training and another for testing, in the DenseUAV folder format.

Default config: demo 1 trains, demo 2 tests (`configs/export.json`); `configs/export_reverse.json` swaps them.
The descriptions below use the default direction.

Training set (demo 1, 48 queries): one class per query. `drone/<class>/` holds the query rotated
north-up (360 - FlightYawDegree) and resampled to 0.20 m/px at the EXIF footprint scale, exactly the
geometry `rung_sac.scale_search` uses at multiple 1.00. `satellite/<class>/` holds square north-up crops
of image R (side = EXIF footprint width) centred on the camera GPS, plus `jitter_crops` crops shifted
uniformly by up to `jitter_m`. The camera GPS is a training label here.

Test set (demo 2, 14 queries): `query_drone/<id>/` with the same query geometry, and
`gallery_satellite/<tile>/` with square north-up tiles of image R on a regular grid over the whole image
(stride `stride_m`),
dropping tiles with less than `min_valid_fraction` valid pixels. The demo 2 camera GPS is NOT read
here; it is read only by `evaluate.py` after the predictions are frozen.

Folder names are integers because DenseUAV's `test.py` parses them with int(). Writes a fresh
runs/dataset/run*/ with the train and test folders named in the config, `gallery.csv`, `queries.csv`, `summary.json`
and `gallery_tiles.png`.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
from PIL import Image

from core.common import read_json, write_json
from experiments.rung_sac.audit_query_support import load_query, read_metadata
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.common import gps_positions, write_csv
from experiments.rung_sac.exif_calibration import north_up_angle
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M, read_reference
from experiments.rung_sac.vertex_localization import to_work
from experiments.rung_sac_2.scale_search import read_exif

HERE = Path(__file__).resolve().parent
RUNS_ROOT = HERE / 'runs' / 'dataset'


def query_geometry(folder):
    """Metadata rows, FlightYawDegree per image and the EXIF scale (analysis px per native px)."""
    metadata = read_metadata(folder)
    exif = {row['FileName']: row for row in read_exif(folder)}
    names = [Path(row['SourceFile']).name for row in metadata]
    if len(set(names)) != len(names) or set(names) != set(exif):
        raise ValueError(f'The two metadata reads disagree on the query images in {folder}')
    width = metadata[0]['File:ImageWidth']
    width_m = float(np.median([2 * r['RelativeAltitude'] * np.tan(np.radians(r['FOV']) / 2) for r in exif.values()]))
    return metadata, {n: exif[n]['FlightYawDegree'] for n in names}, width_m, width_m / ANALYSIS_GSD_M / width


def north_up_query(row, yaw, factor):
    """The query rotated north-up on the 0.20 m/px grid; white outside the photograph."""
    geometry = dict(native_size_wh=[row['File:ImageWidth'], row['File:ImageHeight']],
                    angle_ccw_deg=north_up_angle(yaw), px_per_native_px=factor)
    rgb, _, _, _ = load_query(row, geometry)
    return rgb


def crop(rgb, valid, center_xy, side):
    """Square crop of `side` px centred on a lower-left analysis point; white and invalid outside.

    Returns the crop and its fraction of valid pixels.
    """
    h, w = valid.shape
    x0 = int(round(center_xy[0] - side / 2))
    r0 = int(round(h - center_xy[1] - side / 2))
    out = np.full((side, side, 3), 255, dtype=np.uint8)
    inside = np.zeros((side, side), dtype=bool)
    rs, re_ = max(r0, 0), min(r0 + side, h)
    cs, ce = max(x0, 0), min(x0 + side, w)
    if rs < re_ and cs < ce:
        out[rs - r0:re_ - r0, cs - x0:ce - x0] = rgb[rs:re_, cs:ce]
        inside[rs - r0:re_ - r0, cs - x0:ce - x0] = valid[rs:re_, cs:ce]
    out[~inside] = 255
    return out, float(inside.mean())


def grid_centres(size_wh, stride):
    """Lower-left centres of a regular grid over the whole image, from one edge to the other.

    Tiles may extend past the image (white, invalid); `min_valid_fraction` decides which are kept, so
    queries photographed near the edge of image R still have nearby tiles.
    """
    axes = []
    for n in size_wh:
        values = list(np.arange(0, n, stride))
        if n - values[-1] > 1e-9:
            values.append(float(n))
        axes.append(np.asarray(values, dtype=float))
    xs, ys = np.meshgrid(*axes)
    return np.column_stack([xs.ravel(), ys.ravel()])


def lon_lat(grid, xy):
    return grid.native_to_lon_lat(grid.analysis_to_native(np.asarray(xy, dtype=float)))


def save(array, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(array).save(path)


def export_train(cfg, out):
    metadata, yaws, width_m, factor = query_geometry(Path(cfg['queries']))
    grid, rgb, valid = read_reference(Path(cfg['reference']))
    names = [Path(row['SourceFile']).name for row in metadata]
    gps = gps_positions(Path(cfg['queries']), set(names))
    side = int(round(width_m / ANALYSIS_GSD_M))
    jitter = cfg['jitter_m'] / ANALYSIS_GSD_M
    rng = np.random.default_rng(cfg['seed'])
    rows = []
    for k, (row, name) in enumerate(zip(metadata, names)):
        cls = f'{k:06d}'
        save(north_up_query(row, yaws[name], factor), out / 'drone' / cls / f'{Path(name).stem}.jpg')
        centre = to_work(grid, gps[name])
        shifts = [np.zeros(2)] + [rng.uniform(-jitter, jitter, 2) for _ in range(cfg['jitter_crops'])]
        fractions = []
        for j, shift in enumerate(shifts):
            tile, fraction = crop(rgb, valid, centre + shift, side)
            save(tile, out / 'satellite' / cls / f'crop_{j:02d}.png')
            fractions.append(fraction)
        rows.append(dict(class_id=cls, image=name, gps_x_work_px=centre[0], gps_y_work_px=centre[1],
                         valid_fraction_min=min(fractions)))
    write_csv(out / 'classes.csv', rows, list(rows[0]))
    return dict(queries=len(rows), tile_side_px=side, exif_width_m=width_m, exif_px_per_native_px=factor,
                satellite_crops_per_class=len(shifts), reference_sha256=sha256(Path(cfg['reference'])))


def export_test(cfg, out):
    metadata, yaws, width_m, factor = query_geometry(Path(cfg['queries']))
    grid, rgb, valid = read_reference(Path(cfg['reference']))
    side = int(round(width_m / ANALYSIS_GSD_M))
    queries = []
    for k, row in enumerate(metadata):
        name = Path(row['SourceFile']).name
        save(north_up_query(row, yaws[name], factor), out / 'query_drone' / f'{k:06d}' / f'{Path(name).stem}.jpg')
        queries.append(dict(query_id=k, image=name, flight_yaw_deg=yaws[name]))
    tiles = []
    for xy in grid_centres(grid.analysis_size_wh, cfg['stride_m'] / ANALYSIS_GSD_M):
        tile, fraction = crop(rgb, valid, xy, side)
        if fraction < cfg['min_valid_fraction']:
            continue
        tile_id = len(tiles)
        save(tile, out / 'gallery_satellite' / f'{tile_id:06d}' / f'tile_{tile_id:06d}.png')
        lon, lat = lon_lat(grid, xy)
        tiles.append(dict(tile_id=tile_id, center_x_work_px=float(xy[0]), center_y_work_px=float(xy[1]),
                          longitude_deg=float(lon), latitude_deg=float(lat), valid_fraction=fraction))
    return queries, tiles, dict(queries=len(queries), tiles=len(tiles), tile_side_px=side, exif_width_m=width_m,
                                exif_px_per_native_px=factor, stride_px=cfg['stride_m'] / ANALYSIS_GSD_M,
                                reference_sha256=sha256(Path(cfg['reference'])),
                                grid=dict(analysis_size_wh=list(grid.analysis_size_wh),
                                          analysis_spacing_m=list(grid.analysis_spacing_m)))


def figure(reference, tiles, side, path):
    grid, rgb, _ = read_reference(reference)
    fig, ax = plt.subplots(figsize=(9, 9 * rgb.shape[0] / rgb.shape[1]))
    ax.imshow(rgb)
    h = grid.analysis_size_wh[1]
    for t in tiles:
        x, y = t['center_x_work_px'], h - t['center_y_work_px']
        ax.add_patch(Rectangle((x - side / 2, y - side / 2), side, side, fill=False, lw=0.4, color='#ffd400'))
        ax.plot(x, y, '.', color='#ff2d2d', ms=3)
    ax.set_title(f'Test gallery on image R: {len(tiles)} north-up tiles, side {side} px')
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--config', type=lambda p: Path(p).resolve(), default=HERE / 'configs' / 'export.json')
    args = parser.parse_args()
    config = read_json(args.config)
    out = create_run(RUNS_ROOT / config.get('label', 'demo1_to_demo2'))
    train = export_train(config['train'], out / config['train']['name'])
    queries, tiles, test = export_test(config['test'], out / config['test']['name'])
    write_csv(out / 'queries.csv', queries, list(queries[0]))
    write_csv(out / 'gallery.csv', tiles, list(tiles[0]))
    figure(Path(config['test']['reference']), tiles, test['tile_side_px'], out / 'gallery_tiles.png')
    write_json(out / 'summary.json', dict(config=config, train=train, test=test))
    print(f'Written: {out}')


if __name__ == '__main__':
    main()
