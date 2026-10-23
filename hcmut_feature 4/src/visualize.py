"""Run-derived overviews and vertex details; every image stays in M1 figures/."""
from __future__ import annotations

import numpy as np
import shapely
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection


def figures(rgb, labels, valid, sites, raw, retained, grid_path, folder, gsd):
    plt.switch_backend('Agg')
    h, w = labels.shape
    stride = max(1, int(np.ceil(max(w, h)/1500)))
    extent = (0, w*gsd, 0, h*gsd)
    outlines = [np.asarray(g.exterior.coords) for g in sites.values()]
    def base(title):
        fig, ax = plt.subplots(figsize=(11, 10), constrained_layout=True)
        ax.imshow(rgb[::stride, ::stride], extent=extent, origin='upper')
        ax.set(xlabel='Local east (m)', ylabel='Local north (m)', title=title, xlim=extent[:2], ylim=extent[2:])
        return fig, ax
    def save(fig, name):
        fig.savefig(folder/name, dpi=150)
        plt.close(fig)
    fig, ax = base(f'Reference RGB and {len(retained)} detected retained vertices\nNumerical discovery; analysis GSD {gsd:g}m, not exhaustive')
    if retained:
        xy = np.array([[r['x_m'], r['y_m']] for r in retained])
        ax.scatter(*xy.T, s=7, c='#ff304f', linewidths=.25, edgecolors='white')
    save(fig, 'reference_vertices_overview.png')
    fig, ax = plt.subplots(figsize=(11, 10), constrained_layout=True)
    mask = np.ma.masked_where(~valid[::stride, ::stride], labels[::stride, ::stride])
    ax.imshow(mask, origin='upper', extent=extent, cmap='tab20', interpolation='nearest')
    ax.set(title='One watershed label family; invalid reference domain masked', xlabel='Local east (m)', ylabel='Local north (m)')
    save(fig, 'segmentation_overview.png')
    fig, ax = base(f'{len(sites)} complete convex-hull compact sets; parent IDs preserved')
    ax.add_collection(LineCollection(outlines, colors='#ffda00', linewidths=.5))
    save(fig, 'compact_sets_overlay.png')
    with np.load(grid_path, allow_pickle=False) as saved:
        grid, xs, ys = saved['labels'], saved['xs_analysis_px'], saved['ys_analysis_px']
    skip = max(1, int(np.ceil(max(grid.shape)/1400)))
    preview = grid[::skip, ::skip]
    fig, ax = plt.subplots(figsize=(11, 10), constrained_layout=True)
    ax.imshow(preview, origin='lower', extent=extent, cmap='tab20', interpolation='nearest')
    ax.add_collection(LineCollection(outlines, colors='black', linewidths=.25))
    ax.set(title='Sampled nearest-compact-set cells (overview, not exact boundaries)', xlabel='Local east (m)', ylabel='Local north (m)')
    save(fig, 'gvd_cells_overview.png')
    ids = np.array(sorted(sites))
    geoms = np.array([sites[int(i)] for i in ids], dtype=object)
    # Every displayed distance is evaluated to its actual owning polygon set.
    xx, yy = np.meshgrid(xs[::skip]*gsd, ys[::skip]*gsd)
    distances = shapely.distance(geoms[np.searchsorted(ids, preview.ravel())], shapely.points(xx.ravel(), yy.ravel())).reshape(preview.shape)
    fig, ax = plt.subplots(figsize=(11, 10), constrained_layout=True)
    artist = ax.imshow(distances, origin='lower', extent=extent, cmap='viridis')
    ax.set(title='Nearest compact-set distance at sampled overview locations', xlabel='Local east (m)', ylabel='Local north (m)')
    fig.colorbar(artist, ax=ax, label='Distance to set (m)')
    save(fig, 'nearest_set_distance.png')
    selected = [retained[i] for i in sorted({0, len(retained)//2, len(retained)-1})] if retained else []
    for number, record in enumerate(selected):
        _detail(rgb, sites, record, gsd, folder/f'vertex_detail_{number:02d}.png')
    rejected = {}
    for record in raw:
        if record['reject_reason'] and record['reject_reason'] != 'duplicate_numerical_discovery':
            rejected.setdefault(record['reject_reason'], record)
    for number, (reason, record) in enumerate(sorted(rejected.items())[:4]):
        _detail(rgb, sites, record, gsd, folder/f'rejected_detail_{number:02d}.png', reason)


def _detail(rgb, sites, record, gsd, path, reason=None):
    h, w = rgb.shape[:2]
    x, y = record['x_m'], record['y_m']
    radius = max(12., 2*record['tie_distance'])
    lo, hi = np.maximum([0, 0], [x-radius, y-radius]), np.minimum([w*gsd, h*gsd], [x+radius, y+radius])
    c0, c1 = max(0, int(lo[0]/gsd)), min(w, int(np.ceil(hi[0]/gsd)))
    r0, r1 = max(0, int(h-hi[1]/gsd)), min(h, int(np.ceil(h-lo[1]/gsd)))
    fig, ax = plt.subplots(figsize=(9, 8), constrained_layout=True)
    ax.imshow(rgb[r0:r1, c0:c1], extent=(c0*gsd, c1*gsd, (h-r1)*gsd, (h-r0)*gsd), origin='upper')
    bounds = shapely.box(lo[0], lo[1], hi[0], hi[1])
    for ident, geometry in sites.items():
        if geometry.intersects(bounds):
            coords = np.asarray(geometry.exterior.coords)
            active = ident in (record['site_i'], record['site_j'], record['site_k'])
            ax.plot(*coords.T, color='#ffdb00' if active else 'cyan', lw=1.3 if active else .6)
            if active:
                center = geometry.representative_point()
                ax.text(center.x, center.y, str(ident), fontsize=9, color='black', bbox=dict(facecolor='white', alpha=.7, pad=1))
    ax.scatter([x], [y], c='red', marker='x', s=100)
    title = reason or record['vertex_id']
    ax.set(title=f'{title}\nTie residual {record["tie_residual"]:.3g}m; d4-d3={record["fourth_gap"]}',
           xlim=(lo[0], hi[0]), ylim=(lo[1], hi[1]), xlabel='Local east (m)', ylabel='Local north (m)')
    fig.savefig(path, dpi=160)
    plt.close(fig)
