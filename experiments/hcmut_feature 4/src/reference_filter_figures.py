"""Reference-only CC/medoid figures in local lower-left metres, +y up."""
from __future__ import annotations

import numpy as np


def render(rgb, valid, records, assignments, clusters, gsd, tau, destination):
    from matplotlib import pyplot as plt
    from matplotlib.colors import ListedColormap

    height, width = valid.shape
    extent = (0, width*gsd, 0, height*gsd)
    stride = max(1, int(np.ceil(max(width, height)/1800)))
    xy = np.array([[r['x_m'], r['y_m']] for r in records]).reshape(-1, 2)
    kept = np.array([[r['x_m'], r['y_m']] for r in assignments if r['retained']]).reshape(-1, 2)

    def background(ax):
        ax.imshow(rgb[::stride, ::stride], extent=extent, origin='upper')
        invalid = np.ma.masked_where(valid[::stride, ::stride], np.ones(valid[::stride, ::stride].shape))
        ax.imshow(invalid, extent=extent, origin='upper', cmap=ListedColormap(['#e6e9ed']), interpolation='nearest')
        ax.set(xlim=extent[:2], ylim=extent[2:], aspect='equal',
               xlabel='Local east (m)', ylabel='Local north (m)')

    fig, axes = plt.subplots(1, 2, figsize=(14, 9), constrained_layout=True)
    for ax in axes:
        background(ax)
    axes[0].scatter(*xy.T, s=5, color='#e11d48', linewidths=0, label=f'M1 vertices ({len(xy)})')
    axes[1].scatter(*xy.T, s=4, color='#64748b', alpha=.45, linewidths=0, label='Original vertices')
    axes[1].scatter(*kept.T, s=65, marker='*', color='#e11d48', edgecolors='white',
                    linewidths=.5, label=f'Retained medoids ({len(kept)})', zorder=4)
    axes[0].set_title(f'Before: {len(xy):,} valid M1 candidates')
    axes[1].set_title(f'After: {len(kept):,} original medoids')
    for ax in axes:
        ax.legend(loc='upper right', fontsize=8, framealpha=.95)
    fig.suptitle(f'Full reference R | CC + medoid | tau_s={tau:g} px = {tau*gsd:g} m\n'
                 f'Analysis GSD={gsd:g} m/px; candidate selection before descriptor support')
    fig.savefig(destination/'before_after.png', dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 10), constrained_layout=True)
    background(ax)
    if clusters:
        largest = min(clusters, key=lambda c: (-c['size'], c['cluster_id']))
        source = {r['index']: r for r in records}
        points = np.array([[source[i]['x_m'], source[i]['y_m']] for i in largest['member_indices']])
        rep = source[largest['representative_index']]
        ax.scatter(*xy.T, s=5, color='#64748b', alpha=.25, linewidths=0, label='Other M1 candidates')
        ax.scatter(*points.T, s=12, color='#0284c7', edgecolors='white', linewidths=.2,
                   label=f'Component members ({largest["size"]})')
        ax.scatter(rep['x_m'], rep['y_m'], marker='*', s=280, color='#e11d48',
                   edgecolors='white', linewidths=1, label='Original medoid', zorder=5)
        ax.annotate(rep['vertex_id'], (rep['x_m'], rep['y_m']), xytext=(8, 10),
                    textcoords='offset points', fontsize=8,
                    bbox=dict(facecolor='white', alpha=.9, edgecolor='#94a3b8'))
        pad = max(tau*gsd, .05*float(np.ptp(points, axis=0).max()))
        lo = np.maximum([0, 0], points.min(axis=0)-pad)
        hi = np.minimum([width*gsd, height*gsd], points.max(axis=0)+pad)
        ax.set(xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]),
               title=f'Largest connected component: {largest["size"]} original vertices\n'
                     f'Diameter={largest["diameter_px"]:.1f} px / {largest["diameter_m"]:.1f} m; '
                     f'tau_s={tau:g} px / {tau*gsd:g} m')
        ax.legend(loc='upper right', fontsize=9, framealpha=.95)
    else:
        ax.set_title('No input candidates / no connected component')
    fig.savefig(destination/'largest_component.png', dpi=180)
    plt.close(fig)
