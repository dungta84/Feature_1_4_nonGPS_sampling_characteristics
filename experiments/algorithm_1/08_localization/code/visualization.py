"""Static evidence for candidate lookup and the optional crop-centre extension."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import ConnectionPatch, Rectangle
import numpy as np


def plot_localization(reference_rgb, query_rgb, query, reference, matching,
                      prediction, evaluation, path):
    rh, rw = reference_rgb.shape[:2]
    qh, qw = query_rgb.shape[:2]
    fig, (axq, axr) = plt.subplots(1, 2, figsize=(14, 10), constrained_layout=True)
    for ax, rgb, width, height in ((axq, query_rgb, qw, qh), (axr, reference_rgb, rw, rh)):
        ax.imshow(rgb, extent=(0, width, 0, height), origin='upper')
        ax.set(xlabel='x (px, sang phải)', ylabel='y (px, hướng lên)', aspect='equal')
    for points, ids, ax, color in (
            (query['centers_px'], query['candidate_ids'], axq, '#00ffff'),
            (reference['centers_px'], reference['candidate_ids'], axr, '#ffe66d')):
        if len(ids):
            ax.scatter(*points.T, s=28, c=color, edgecolors='black', linewidths=.4)
            for ident, point in zip(ids, points):
                ax.annotate(str(ident), point, xytext=(4, 4), textcoords='offset points',
                            color=color, fontsize=8,
                            bbox=dict(facecolor='black', alpha=.4, edgecolor='none', pad=.7))
    axq.set_title(f'Query RGB độc lập: {qw}×{qh}; {len(query["candidate_ids"])} candidates')
    axr.set_title(f'Reference: {len(reference["candidate_ids"])} candidates; tọa độ pixel')
    if prediction:
        candidate = prediction['candidate']
        q = candidate['query_px_lower_left']
        r = candidate['reference_px_lower_left']
        for ax, point in ((axq, q), (axr, r)):
            ax.scatter(*point, marker='*', s=220, c='#ff4757', edgecolors='white',
                       linewidths=1, zorder=5, label='Candidate được chọn')
        fig.add_artist(ConnectionPatch(q, r, coordsA='data', coordsB='data', axesA=axq,
                                       axesB=axr, color='#ff4757', lw=1.4, alpha=.85))
        extension = prediction['image_center_extension']
        axr.add_patch(Rectangle(extension['footprint_ref_lower_left_xywh'][:2], qw, qh,
                                fill=False, edgecolor='#00ffff', linewidth=2,
                                label='Footprint dự đoán (extension)'))
        axr.scatter(*extension['reference_px_lower_left'], marker='x', s=110,
                    c='#00ffff', linewidths=2, label='Tâm dự đoán (extension)', zorder=6)
        axq.scatter(qw/2, qh/2, marker='+', s=90, c='white', label='Tâm query')
        title = (f'Query {candidate["query_id"]} → Reference {candidate["reference_id"]}; '
                 f'D = {candidate["distance"]:.6f}; {matching["status"]}')
    else:
        title = f'Không có prediction: {matching["status"]}'
    if evaluation.get('ground_truth_center_px_lower_left') is not None:
        center = evaluation['ground_truth_center_px_lower_left']
        axr.scatter(*center, marker='+', s=140, c='#7fff00', linewidths=2,
                    label='Tâm thật (chỉ evaluation)', zorder=7)
        axr.add_patch(Rectangle(np.asarray(center)-[qw/2, qh/2], qw, qh,
                                fill=False, edgecolor='#7fff00', linestyle='--', lw=1.5,
                                label='Footprint thật'))
        if prediction:
            title += f'; sai số tâm = {evaluation["image_center_error_px"]:.3f} px'
    for ax, width, height in ((axq, qw, qh), (axr, rw, rh)):
        ax.set(xlim=(0, width), ylim=(0, height))
        if ax.get_legend_handles_labels()[0]:
            ax.legend(loc='lower left', fontsize=8, framealpha=.9)
    fig.suptitle(title, fontsize=12)
    fig.savefig(path, dpi=160)
    plt.close(fig)
