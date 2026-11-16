"""Render per-query candidate pairs and benchmark comparison plots."""

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.patches import Circle
import numpy as np
from PIL import Image

from experiments.rung_sac.old_pipeline.localize_queries import read_csv


COLORS = {20: '#087d79', 40: '#b84d27'}


def query_pair(figures, prediction, folder, reference):
    tau = prediction['tau_s_px']
    radius = prediction['radius_px']
    status = prediction['status']
    position = prediction['predicted_candidate_position']
    best = prediction['best_pair']
    angle = best['angle_ccw_deg'] if best else 0
    fig, (query_ax, map_ax) = plt.subplots(1, 2, figsize=(9, 4.3), layout='constrained')
    prepared = folder.parent / 'prepared_rgb.png'
    if prepared.is_file():
        with Image.open(prepared) as image:
            query = np.rot90(np.asarray(image.convert('RGB')), angle // 90)
        h, w = query.shape[:2]
        query_ax.imshow(query, extent=(0, w, 0, h))
        candidates = [r for r in read_csv(folder / 'candidates.csv') if int(r['angle_ccw_deg']) == angle]
        for row in candidates:
            x, y = float(row['x_work_ll_px']), float(row['y_work_ll_px'])
            selected = position is not None and int(row['candidate_id']) == best['query_id']
            query_ax.plot(x, y, '+' if selected else '.', color='#ffd54f' if selected else 'white',
                          ms=10 if selected else 3)
            if selected:
                query_ax.add_patch(Circle((x, y), radius, fill=False, color='#ffd54f', lw=1.4))
        query_ax.set(xlim=(0, w), ylim=(0, h), title=f'Query · xoay {angle}° · {len(candidates)} điểm')
    else:
        query_ax.text(.5, .5, 'Không chuẩn bị được ảnh', ha='center', transform=query_ax.transAxes)
    if position is not None:
        x, y = position['work_ll_px']
        h, w = reference.shape[:2]
        pad = radius * 1.35
        c0, c1 = max(0, int(x - pad)), min(w, int(x + pad + 1))
        r0, r1 = max(0, int(h - y - pad)), min(h, int(h - y + pad + 1))
        map_ax.imshow(reference[r0:r1, c0:c1], extent=(c0, c1, h - r1, h - r0))
        map_ax.plot(x, y, '+', color='#d72715', ms=11)
        map_ax.add_patch(Circle((x, y), radius, fill=False, color='#d72715', lw=1.3))
        map_ax.set(xlim=(c0, c1), ylim=(h - r1, h - r0), title=f'Đỉnh tham chiếu {position["reference_id"]}')
    else:
        label = 'Đồng hạng tối thiểu' if status == 'ambiguous' else 'Không có dự đoán'
        map_ax.text(.5, .5, label, ha='center', transform=map_ax.transAxes)
    for ax in (query_ax, map_ax):
        ax.set(xlabel='x (px)', ylabel='y (px, hướng lên)')
    fig.suptitle(f'{prediction["image"]}   ·   τₛ = {tau} px   ·   R = {radius:g} px', fontweight='bold')
    fig.savefig(figures / 'query_and_reference_candidate.png', dpi=115)
    plt.close(fig)


def comparison_figures(folder, rows, metrics):
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.1), layout='constrained')
    thresholds = (10, 20, 50)
    bar_width = .64 / len(metrics)
    for index, (tau, m) in enumerate(metrics.items()):
        label = f'τₛ = {tau} px'
        color = COLORS.get(tau, f'C{index % 10}')
        offset = (index - (len(metrics) - 1) / 2) * bar_width
        fractions = [100 * m['success_at_m'][str(t)]['fraction'] for t in thresholds]
        axes[0].bar(np.arange(3) + offset, fractions, bar_width, color=color, label=label)
        errors = sorted(float(r['proxy_error_m']) for r in rows
                        if r['tau_s_px'] == tau and r['proxy_error_m'] != 'inf')
        if errors:
            n = m['query_count']
            axes[1].step([0, *errors], 100 * np.arange(len(errors) + 1) / n,
                         where='post', color=color, label=label)
        runtime = m['ranking_runtime_seconds']
        axes[2].bar(np.arange(2) + offset,
                    [1000 * runtime[k] for k in ('median', 'p90')], bar_width, color=color, label=label)
    axes[0].set(title='Tỷ lệ thành công', xticks=range(3), xticklabels=thresholds,
                xlabel='Ngưỡng sai số (m)', ylabel='% trên 48 query')
    axes[1].set(title='CDF sai số proxy', xlabel='Sai số (m)', ylabel='% trên 48 query')
    axes[2].set(title='Thời gian xếp hạng 4 hướng', xticks=range(2), xticklabels=['Median', 'P90'], ylabel='ms/query')
    for ax in axes:
        ax.grid(axis='y', alpha=.25)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(loc='best', fontsize=8)
    fig.savefig(folder / 'comparison.png', dpi=155)
    plt.close(fig)


def position_maps(folder, rows, reference, grid, dem, dem_grid, taus):
    for name, image, frame, columns in (
        ('orthomosaic', reference, grid, ('orthomosaic_col_px', 'orthomosaic_row_px')),
        ('dem', dem, dem_grid, ('dem_col_px', 'dem_row_px')),
    ):
        w, h = frame.native_size_wh
        fig, axes = plt.subplots(1, len(taus), figsize=(3.75 * len(taus), 9),
                                 sharey=True, squeeze=False, layout='constrained')
        axes = axes[0]
        for index, (ax, tau) in enumerate(zip(axes, taus)):
            ax.imshow(image, extent=(0, w, h, 0))
            selected = [r for r in rows if r['tau_s_px'] == tau and r['status'] == 'matched']
            if selected:
                ax.scatter([r[columns[0]] for r in selected], [r[columns[1]] for r in selected],
                           s=22, color=COLORS.get(tau, f'C{index % 10}'), edgecolor='white', linewidth=.65)
            ax.set(xlim=(0, w), ylim=(h, 0), title=f'τₛ = {tau} px · {len(selected)}/48 dự đoán',
                   xlabel='Cột pixel gốc')
        axes[0].set_ylabel('Hàng pixel gốc')
        fig.suptitle('Vị trí đỉnh dự đoán trên ' + ('ảnh trực giao' if name == 'orthomosaic' else 'PNG DEM'))
        fig.savefig(folder / f'predictions_on_{name}.png', dpi=155)
        plt.close(fig)
