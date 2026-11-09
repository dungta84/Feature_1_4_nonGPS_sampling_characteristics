"""Score frozen Feature 4 candidate predictions against the DJI camera GPS proxy."""

import argparse
from collections import Counter
from dataclasses import asdict
from importlib import import_module
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image

from core.common import read_json, write_json
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.localization_figures import comparison_figures, position_maps, query_pair
from experiments.rung_sac.localize_queries import QUERY_COUNT, verify_freeze, write_csv
from experiments.rung_sac.reference_grid import ReferenceGrid, read_reference


statistics = import_module('experiments.hcmut_feature 4.src.m3_metrics').statistics


def gps_positions(folder, expected_names):
    result = subprocess.run(
        ['exiftool', '-j', '-n', '-G1', '-ext', 'JPG', '-Composite:GPSLongitude',
         '-Composite:GPSLatitude', str(folder)], check=True, capture_output=True, encoding='utf-8')
    rows = json.loads(result.stdout)
    positions = {Path(row['SourceFile']).name: np.array(
        [row['Composite:GPSLongitude'], row['Composite:GPSLatitude']], dtype=float) for row in rows}
    if (len(rows) != len(expected_names) or set(positions) != expected_names
            or any(not np.isfinite(p).all() or (np.abs(p) > [180, 90]).any() for p in positions.values())):
        raise ValueError('Expected one valid WGS 84 camera GPS position for every frozen query')
    return positions


def local_distance_m(first, second, grid):
    """Horizontal WGS 84 local metric at the reference mid-latitude."""
    delta_native = grid.lon_lat_to_native(first) - grid.lon_lat_to_native(second)
    scale = np.asarray(grid.analysis_size_wh) / grid.native_size_wh * grid.analysis_spacing_m
    return float(np.linalg.norm(delta_native * scale))


def prediction_rows(run, queries, reference):
    manifest = verify_freeze(run)
    inference = run / 'inference'
    config = read_json(inference / 'config.json')
    rows = [json.loads(line) for line in (inference / 'predictions.jsonl').read_text(encoding='utf-8').splitlines()]
    source_images = {p.name: p for p in queries.iterdir() if p.is_file() and p.suffix.lower() == '.jpg'}
    expected_pairs = {(name, tau) for name in source_images for tau in config['taus_px']}
    if (len(source_images) != QUERY_COUNT or len(rows) != len(expected_pairs)
            or manifest['prediction_count'] != len(rows) or manifest['gps_position_read'] is not False
            or {(row['image'], row['tau_s_px']) for row in rows} != expected_pairs
            or any(row['radius_px'] != config['radius_px'] for row in rows)
            or sha256(reference) != config['reference_sha256']):
        raise ValueError('Frozen run, reference or query identities differ')
    hashes = {name: sha256(path) for name, path in source_images.items()}
    for row in rows:
        prediction = inference / 'per_query' / Path(row['image']).stem / f'tau_{row["tau_s_px"]}px' / 'prediction.json'
        if row['source_sha256'] != hashes[row['image']] or row != read_json(prediction):
            raise ValueError(f'Frozen prediction or source image differs: {row["image"]}')
    return rows, manifest, config


def score_row(prediction, gps, grid, dem_grid, diagnostics):
    lon, lat = gps
    position = prediction['predicted_candidate_position']
    row = dict(image=prediction['image'], tau_s_px=prediction['tau_s_px'], status=prediction['status'],
               gps_camera_lon_deg=float(lon), gps_camera_lat_deg=float(lat), angle_ccw_deg=None,
               query_candidate_id=None, reference_candidate_id=None, distance=None,
               predicted_lon_deg=None, predicted_lat_deg=None, orthomosaic_col_px=None,
               orthomosaic_row_px=None, dem_col_px=None, dem_row_px=None, proxy_error_m='inf',
               query_preprocessing_seconds=diagnostics['query_preprocessing_seconds'],
               matching_seconds=diagnostics['matching_seconds'])
    if position is None:
        return row
    coords = np.array(position['wgs84_lon_lat'])
    native = grid.lon_lat_to_native(coords)
    dem_native = dem_grid.lon_lat_to_native(coords)
    for xy, frame in ((native, grid), (dem_native, dem_grid)):
        if ((xy < 0) | (xy >= frame.native_size_wh)).any():
            raise ValueError(f'Prediction falls outside a display raster: {row["image"]}')
        np.testing.assert_allclose(frame.native_to_lon_lat(xy), coords, atol=1e-11, rtol=0)
    np.testing.assert_allclose(native, position['orthomosaic_ul_px'], atol=0.001, rtol=0)
    best = prediction['best_pair']
    row.update(angle_ccw_deg=best['angle_ccw_deg'], query_candidate_id=best['query_id'],
               reference_candidate_id=best['reference_id'], distance=best['distance'],
               predicted_lon_deg=float(coords[0]), predicted_lat_deg=float(coords[1]),
               orthomosaic_col_px=float(native[0]), orthomosaic_row_px=float(native[1]),
               dem_col_px=float(dem_native[0]), dem_row_px=float(dem_native[1]),
               proxy_error_m=local_distance_m(coords, gps, grid))
    return row


def timing(values):
    return dict(median=float(np.median(values)), p90=float(np.percentile(values, 90)))


def metric_summary(rows, manifest, taus):
    summary = {}
    for tau in taus:
        selected = [row for row in rows if row['tau_s_px'] == tau]
        if len(selected) != QUERY_COUNT:
            raise ValueError(f'Expected {QUERY_COUNT} rows for tau={tau}')
        metrics = statistics([float(row['proxy_error_m']) for row in selected])
        summary[tau] = dict(**metrics,
            status_counts=dict(Counter(r['status'] for r in selected)),
            winning_angle_counts=dict(Counter(r['angle_ccw_deg'] for r in selected if r['status'] == 'matched')),
            shared_preparation_runtime_seconds=timing([r['query_preprocessing_seconds'] for r in selected]),
            ranking_runtime_seconds=timing([r['matching_seconds'] for r in selected]),
            paired_inference_wall_seconds=manifest['inference_wall_seconds'])
    return summary


def format_report(metrics, radius):
    def error(value):
        return '∞' if value == 'inf' else '—' if value is None else f'{value:.2f}'

    lines = [
        f'# Rừng Sác — matching Feature 4 với R = {radius:g} px',
        '',
        'Matching trên 48 ảnh DJI dùng bốn hướng xoay CCW và khoảng cách Euclidean có trọng số 1 / 0,5. '
        'Sai số proxy là khoảng cách ngang từ đỉnh tham chiếu được chọn đến GPS camera. '
        'Tỉ lệ query ước tính từ cao độ tương đối và góc nhìn. Tâm ảnh hiệu chỉnh chưa được xác định.',
        '',
        '| τ_s | Vị trí hợp lệ | Success@10 m | Success@20 m | Success@50 m | Median / P90 mọi ảnh (m) |',
        '|---:|---:|---:|---:|---:|---:|',
    ]
    for tau, row in metrics.items():
        successes = [f'{row["success_at_m"][str(t)]["count"]}/48' for t in (10, 20, 50)]
        all_errors = row['all_queries']
        stats = f'{error(all_errors["median_m"])} / {error(all_errors["p90_m"])}'
        lines.append(f'| {tau} px | {row["prediction_count"]}/48 | ' + ' | '.join(successes) + f' | {stats} |')
    lines.extend(['', '| τ_s | Lỗi | Median / P90 hữu hạn (m) | Xếp hạng median / P90 (ms/query) |',
                  '|---:|---:|---:|---:|'])
    for tau, row in metrics.items():
        finite = row['finite_only']
        runtime = row['ranking_runtime_seconds']
        lines.append(f'| {tau} px | {row["failure_count"]} | {error(finite["median_m"])} / {error(finite["p90_m"])}'
                     f' | {1000 * runtime["median"]:.2f} / {1000 * runtime["p90"]:.2f} |')
    wall_seconds = next(iter(metrics.values()))['paired_inference_wall_seconds']
    lines.extend(['', f'Thời gian suy luận là {wall_seconds:.1f} giây. '
                  'Các lượt không có vị trí hợp lệ tính sai số ∞ trong bảng mọi ảnh. '
                  'DEM dùng để hiển thị vị trí qua WGS 84.', ''])
    return '\n'.join(lines)


def evaluate(args):
    predictions, manifest, config = prediction_rows(args.run, args.queries, args.reference)
    grid, reference, _ = read_reference(args.reference)
    if json.loads(json.dumps(asdict(grid))) != config['reference_grid']:
        raise ValueError('Reference geo metadata differs from the frozen database')
    with Image.open(args.dem) as image:
        dem_grid = ReferenceGrid.from_image(image)
        dem = np.array(image.convert('RGB').resize(dem_grid.analysis_size_wh, Image.Resampling.BOX))
    # The GPS read is gated on artifact/source identity verification above.
    gps = gps_positions(args.queries, {p['image'] for p in predictions})
    output = create_run(args.run / 'evaluation')
    figures = output / 'figures'
    figures.mkdir()
    rows = []
    for prediction in predictions:
        key = Path(prediction['image']).stem
        profile = f'tau_{prediction["tau_s_px"]}px'
        source = args.run / 'inference' / 'per_query' / key / profile
        destination = output / 'per_query' / key / profile
        destination.mkdir(parents=True)
        row = score_row(prediction, gps[prediction['image']], grid, dem_grid, read_json(source / 'diagnostics.json'))
        query_pair(destination, prediction, source, reference)
        rows.append(row)
        if len(rows) % 24 == 0:
            print(f'Evaluated {len(rows)}/{len(predictions)} predictions', flush=True)
    fields = list(rows[0])
    write_csv(output / 'per_query.csv', rows, fields)
    write_csv(output / 'failure_cases.csv', [row for row in rows if row['proxy_error_m'] == 'inf'], fields)
    metrics = metric_summary(rows, manifest, config['taus_px'])
    write_json(output / 'metrics.json', metrics)
    (output / 'report.md').write_text(format_report(metrics, config['radius_px']), encoding='utf-8')
    comparison_figures(figures, rows, metrics)
    position_maps(figures, rows, reference, grid, dem, dem_grid, config['taus_px'])
    verify_freeze(args.run)
    write_json(output / 'verification.json', dict(status='passed', prediction_count=len(predictions),
        prediction_manifest_sha256=sha256(args.run / 'prediction_manifest.json'), dem_sha256=sha256(args.dem),
        artifacts={p.relative_to(output).as_posix(): sha256(p) for p in output.rglob('*') if p.is_file()}))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'queries', 'reference', 'dem'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    try:
        print(f'GPS proxy evaluation: {evaluate(parser.parse_args())}')
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f'Evaluation failed: {exc}\n')


if __name__ == '__main__':
    main()
