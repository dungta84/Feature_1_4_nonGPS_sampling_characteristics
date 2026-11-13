"""Score frozen crop rankings by overlap with each query's registered footprint.

A crop is relevant when the IoU of its footprint with the query's true footprint reaches
a threshold. R(K) asks for a relevant crop in the first K; SDM(K) weights exp(-d/scale)
by rank, with d the distance in metres from the true query centre to the crop centre.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np
from scipy.spatial import cKDTree
from scipy.special import comb
from shapely.geometry import Polygon

from core.common import read_json, write_json
from core.recall import recall_at_k, sdm_at_k
from experiments.rung_sac.build_database import create_run, sha256
from experiments.rung_sac.crop_gallery import load_gallery
from experiments.rung_sac.crop_retrieval import BLOCKS, METHODS, distances
from experiments.rung_sac.localize_queries import read_csv, verify_freeze, write_csv
from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M
from experiments.rung_sac.register_queries import PROTOCOL

KS = PROTOCOL['ks']
THRESHOLDS = PROTOCOL['iou_thresholds']
LABELS = dict(
    cu='Pipeline cũ (105 × 79 m, 4 góc)', cap_tot_nhat='Cặp đỉnh tốt nhất (Algorithm 1)',
    tb5='Trung bình 5 cặp tốt nhất', bo_phieu='Bỏ phiếu tịnh tiến',
    cap_tot_nhat_tho='Cặp đỉnh tốt nhất, ảnh nhỏ không gom cụm', tb5_tho='Trung bình 5 cặp, ảnh nhỏ không gom cụm',
    bo_phieu_tho='Bỏ phiếu tịnh tiến, ảnh nhỏ không gom cụm', luoi_day='Cùng vị trí trên lưới dày',
    doan_bua='Đoán bừa (kỳ vọng)', tran='Trần (xếp theo IoU thật)')


def rectangle(center, width, length, angle_ccw_deg):
    """Footprint of an image that becomes north-up when rotated CCW by the angle."""
    angle = np.radians(angle_ccw_deg)
    right = np.array([np.cos(angle), np.sin(angle)]) * width / 2
    up = np.array([-np.sin(angle), np.cos(angle)]) * length / 2
    center = np.asarray(center, dtype=float)
    return Polygon([center - right - up, center + right - up, center + right + up, center - right + up])


def iou(first, second):
    shared = first.intersection(second).area
    return shared / (first.area + second.area - shared)


def ranking_metrics(order, overlap, distance):
    """Metrics of one ranking: `order` holds crop columns, best first, for each query."""
    top = max(KS)
    ranked_iou = np.take_along_axis(overlap, order, axis=1)[:, :top]
    ranked_m = np.take_along_axis(distance, order, axis=1)[:, :top]
    best_rank = (order == overlap.argmax(axis=1)[:, None]).argmax(axis=1)
    return dict(
        recall={str(t): recall_at_k(list(1 - ranked_iou), KS, [1 - t])['recall'][float(1 - t)] for t in THRESHOLDS},
        strict_recall={k: float((best_rank < k).mean()) for k in KS},
        sdm=sdm_at_k(ranked_m, KS, PROTOCOL['sdm_scale_m']),
        iou_at_1=float(ranked_iou[:, 0].mean()), disjoint_at_1=int((ranked_iou[:, 0] == 0).sum()),
        median_m_at_1=float(np.median(ranked_m[:, 0])))


def chance_metrics(overlap, distance):
    """Expected metrics of a uniformly random ranking."""
    crops = overlap.shape[1]
    score = float(np.exp(-distance / PROTOCOL['sdm_scale_m']).mean())
    return dict(
        recall={str(t): {k: float(np.mean(1 - comb(crops - (overlap >= t).sum(axis=1), k) / comb(crops, k)))
                         for k in KS} for t in THRESHOLDS},
        strict_recall={k: k / crops for k in KS}, sdm={k: score for k in KS},
        iou_at_1=float(overlap.mean()), disjoint_at_1=float((overlap == 0).mean() * len(overlap)),
        median_m_at_1=None)


def same_point_ranks(queries, truth, calibration, gallery, config):
    """Rank of the dense node at each query vertex's true place among all nodes, and the miss of the best node.

    A vertex is placed on the map with its own query's registered centre, scale and angle.
    Vertices without a node within one grid step of that place are skipped.
    """
    nodes = gallery['dense_xy'].astype(float)
    tree = cKDTree(nodes)
    reference = {k: gallery[f'dense_{k}'] for k in BLOCKS}
    ranks, misses = [], []
    for number, row in enumerate(truth):
        pick = (queries['vertex_query'] == number) & queries['medoid']
        if not pick.any():
            continue
        angle = np.radians(float(row['angle_ccw_deg']) - calibration['angle_ccw_deg'])
        rotation = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        place = ([float(row['center_x_work_px']), float(row['center_y_work_px'])]
                 + float(row['scale']) / calibration['scale'] * queries['xy'][pick] @ rotation.T)
        gap, node = tree.query(place)
        distance = distances({k: queries[k][pick] for k in BLOCKS}, reference, config)
        for vertex in np.flatnonzero(gap <= PROTOCOL['dense_stride_px']):
            ranks.append(int((distance[vertex] < distance[vertex, node[vertex]]).sum()) + 1)
            misses.append(float(np.linalg.norm(nodes[distance[vertex].argmin()] - place[vertex])))
    return np.array(ranks), np.array(misses) * ANALYSIS_GSD_M


def vn(value, pattern='g'):
    """A number with a decimal comma, as the Vietnamese reports write it."""
    return format(value, pattern).replace('.', ',')


def table(metrics, names):
    main = str(THRESHOLDS[0])
    lines = ['| Cách matching | R(1) | R(5) | R(10) | SDM(1) | SDM(5) | SDM(10) | IoU hạng 1 | Hạng 1 không chồng lấn |',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name in names:
        row = metrics[name]
        cells = ([vn(100 * row['recall'][main][k], '.1f') for k in (1, 5, 10)]
                 + [vn(100 * row['sdm'][k], '.1f') for k in (1, 5, 10)])
        lines.append(f'| {LABELS[name]} | ' + ' | '.join(cells)
                     + f' | {vn(row["iou_at_1"], ".2f")} | {vn(row["disjoint_at_1"], ".3g")} |')
    return lines


def curves(path, metrics, names):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), layout='constrained')
    for name in names:
        style = dict(ls='--', color='gray') if name in ('doan_bua', 'tran') else dict(marker='o')
        axes[0].plot(KS, [100 * metrics[name]['recall'][str(THRESHOLDS[0])][k] for k in KS], label=LABELS[name], **style)
        axes[1].plot(KS, [100 * metrics[name]['sdm'][k] for k in KS], **style)
    axes[0].set(xlabel='K', ylabel='%', title=f'R(K), IoU ≥ {vn(THRESHOLDS[0])}', xticks=KS)
    axes[1].set(xlabel='K', ylabel='%', title=f'SDM(K), τ = {vn(PROTOCOL["sdm_scale_m"])} m', xticks=KS)
    fig.legend(loc='outside lower center', ncols=3, frameon=False, fontsize=8)
    fig.savefig(path, dpi=140)
    plt.close(fig)


def evaluate(args):
    verify_freeze(args.run)
    inference = args.run / 'inference'
    config = read_json(inference / 'config.json')
    gallery, summary = load_gallery(args.gallery)
    calibration = config['calibration']
    if summary['artifact_sha256'] != config['gallery_artifact_sha256']:
        raise ValueError('Gallery differs from the one that was ranked')
    with np.load(inference / 'similarity.npz') as data:
        scores = {name: data[name] for name in METHODS}
    with np.load(inference / 'queries.npz') as data:
        queries = {key: data[key] for key in data.files}
    frozen = read_csv(inference / 'queries.csv')
    names = [row['image'] for row in frozen]
    # Ground truth is read only after the frozen rankings were verified above.
    truth = read_csv(args.registration)
    if ([row['image'] for row in truth] != names
            or read_json(args.registration.with_name('calibration.json')) != calibration):
        raise ValueError('Registration does not belong to the calibration that was used')

    width = calibration['px_per_native_px'] * calibration['native_size_wh'][0]
    length = calibration['px_per_native_px'] * calibration['native_size_wh'][1]
    crops = [rectangle(center, width, length, calibration['angle_ccw_deg']) for center in gallery['crop_centers_px']]
    centers = np.array([[float(row['center_x_work_px']), float(row['center_y_work_px'])] for row in truth])
    footprints = [rectangle(center, float(row['width_px']), float(row['length_px']), float(row['angle_ccw_deg']))
                  for center, row in zip(centers, truth)]
    overlap = np.array([[iou(footprint, crop) for crop in crops] for footprint in footprints])
    distance = np.linalg.norm(centers[:, None] - gallery['crop_centers_px'][None], axis=2) * ANALYSIS_GSD_M

    orders = {name: np.argsort(-scores[name], axis=1, kind='stable') for name in METHODS}
    orders['tran'] = np.argsort(-overlap, axis=1, kind='stable')
    held_out = np.array([name not in calibration['calibration_images'] for name in names])
    metrics = {}
    for label, rows in (('all', np.ones(len(names), dtype=bool)), ('held_out', held_out)):
        metrics[label] = {name: ranking_metrics(order[rows], overlap[rows], distance[rows])
                          for name, order in orders.items()}
        metrics[label]['doan_bua'] = chance_metrics(overlap[rows], distance[rows])
    ranks, misses = same_point_ranks(queries, truth, calibration, gallery, config['descriptor'])
    diagnostic = dict(
        vertices=len(ranks), dense_nodes=len(gallery['dense_xy']), median_rank=float(np.median(ranks)),
        rank_1=int((ranks == 1).sum()), rank_within_10=int((ranks <= 10).sum()),
        best_node_within_2_m=int((misses <= 2).sum()), best_node_within_5_m=int((misses <= 5).sum()))
    positives = (overlap >= THRESHOLDS[0]).sum(axis=1)
    # The dense method also names a query centre directly; without one the error is infinite.
    dense_m = np.array([np.hypot(float(row['dense_x_work_px']) - x, float(row['dense_y_work_px']) - y)
                        * ANALYSIS_GSD_M if row['dense_x_work_px'] else np.inf
                        for row, (x, y) in zip(frozen, centers)])
    dense_center = dict(median_m=float(np.median(dense_m)), p90_m=float(np.percentile(dense_m, 90)),
                        **{f'within_{t}_m': int((dense_m <= t).sum()) for t in (1, 2, 5, 10)},
                        worst_image=names[int(dense_m.argmax())], worst_m=float(dense_m.max()))

    output = create_run(args.run / 'evaluation')
    per_query = []
    for number, name in enumerate(names):
        for method in METHODS:
            order = orders[method][number]
            relevant = np.flatnonzero(overlap[number, order] >= THRESHOLDS[0])
            per_query.append(dict(
                image=name, method=method, calibration_image=not held_out[number],
                top_crop_id=int(gallery['crop_ids'][order[0]]), iou_at_1=float(overlap[number, order[0]]),
                distance_m_at_1=float(distance[number, order[0]]),
                first_relevant_rank=int(relevant[0]) + 1 if len(relevant) else ''))
    write_csv(output / 'per_query.csv', per_query, list(per_query[0]))
    write_json(output / 'metrics.json', dict(
        metrics=metrics, same_point=diagnostic, dense_center=dense_center,
        query_count=len(names), held_out_count=int(held_out.sum()),
        crop_count=len(crops), relevant_crops_per_query=dict(
            min=int(positives.min()), median=float(np.median(positives)), max=int(positives.max())),
        iou_thresholds=THRESHOLDS, sdm_scale_m=PROTOCOL['sdm_scale_m'], ks=KS))
    order_names = [*METHODS, 'doan_bua', 'tran']
    curves(output / 'curves.png', metrics['all'], order_names)
    node_count = f'{diagnostic["dense_nodes"]:,}'.replace(',', '.')
    lines = [
        '# Rừng Sác — truy xuất ảnh nhỏ tâm đỉnh Voronoi', '',
        f'{len(names)} query, {len(crops)} ảnh nhỏ, τ_s = {PROTOCOL["tau_s_px"]} px, R = '
        f'{vn(config["descriptor"]["radius_px"])} px, trọng số {vn(config["weights"][0])} / {vn(config["weights"][1])}. '
        f'Query được hiệu chỉnh về tỉ lệ {vn(calibration["scale"], ".3f")} và góc '
        f'{vn(calibration["angle_ccw_deg"], ".2f")}° CCW. '
        f'Một ảnh nhỏ được tính là đúng khi IoU với vùng thật của query ≥ {vn(THRESHOLDS[0])}; mỗi query có '
        f'{int(positives.min())}–{int(positives.max())} ảnh nhỏ đúng (trung vị {vn(np.median(positives))}). '
        f'SDM dùng khoảng cách mét với τ = {vn(PROTOCOL["sdm_scale_m"])} m. Các cột R và SDM tính bằng %.', '',
        f'## Cả {len(names)} query', '', *table(metrics['all'], order_names), '',
        f'## {int(held_out.sum())} query không dùng để hiệu chỉnh', '', *table(metrics['held_out'], order_names), '',
        '## Descriptor tại cùng một điểm', '',
        f'{diagnostic["vertices"]} đỉnh query có nút lưới dày tại đúng vị trí thật. Trong '
        f'{node_count} nút của bản đồ, nút đúng đứng hạng 1 ở {diagnostic["rank_1"]} đỉnh và trong '
        f'10 hạng đầu ở {diagnostic["rank_within_10"]} đỉnh (hạng trung vị {vn(diagnostic["median_rank"])}). '
        f'Nút giống nhất cách vị trí thật không quá 2 m ở {diagnostic["best_node_within_2_m"]} đỉnh và không quá 5 m ở '
        f'{diagnostic["best_node_within_5_m"]} đỉnh.', '',
        '## Tâm query do cách lưới dày ước lượng', '',
        f'Sai số so với tâm thật: trung vị {vn(dense_center["median_m"], ".2f")} m, P90 '
        f'{vn(dense_center["p90_m"], ".2f")} m. '
        f'Không quá 1 m ở {dense_center["within_1_m"]}/{len(names)} query, không quá 5 m ở '
        f'{dense_center["within_5_m"]}/{len(names)}. Tệ nhất là {dense_center["worst_image"]} với '
        f'{vn(dense_center["worst_m"], ".1f")} m. Ở hàng này mỗi vị trí chỉ thuộc một ảnh nhỏ, nên các hạng sau hạng 1 '
        'không được sắp theo vị trí; SDM(5) và SDM(10) của nó không so được với các hàng khác.', '',
        '![R(K) và SDM(K)](curves.png)', '']
    (output / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    verify_freeze(args.run)
    write_json(output / 'verification.json', dict(
        status='passed', prediction_manifest_sha256=sha256(args.run / 'prediction_manifest.json'),
        registration_sha256=sha256(args.registration),
        artifacts={path.relative_to(output).as_posix(): sha256(path) for path in output.rglob('*') if path.is_file()}))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'gallery', 'registration'):
        parser.add_argument(f'--{key}', required=True, type=lambda path: Path(path).resolve())
    try:
        print(f'Retrieval evaluation: {evaluate(parser.parse_args())}')
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(2, f'Evaluation failed: {exc}\n')


if __name__ == '__main__':
    main()
