"""Show sampled nearest-set cells, CGAL bisectors and existing candidates clearly."""
import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import ListedColormap
import numpy as np
import shapely

from experiments.overlap_resolution.common import load_geometries
from experiments.algorithm_1.phase_05_candidates.code.run_lab_hull_edt import to_regions
from gvd_uav.image_io import load_rgb
from gvd_uav.voronoi_wrapper import region_voronoi_vertices

ROOT = Path(__file__).resolve().parents[4]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve()
    summary = json.loads((source/'metrics/summary.json').read_text(encoding='utf-8'))
    cfg = summary['config']
    image = ROOT/cfg['image']
    if hashlib.sha256(image.read_bytes()).hexdigest() != summary['image_sha256']:
        raise ValueError('Source image changed')
    rgb = load_rgb(str(image))
    h, w = rgb.shape[:2]
    gsd = cfg['gsd_m_per_px']
    extent = (0, w*gsd, 0, h*gsd)
    geoms = load_geometries(source/'geometry/handoff.geojson')
    candidates = json.loads((source/'metrics/candidates.json').read_text(encoding='utf-8'))
    xy = np.array([[r['x_m'], r['y_m']] for r in candidates if r['valid']])
    gvd = region_voronoi_vertices(to_regions(geoms), bbox=extent)
    # Plot-only raster preview. It does not define candidates or modify C_k.
    nx, ny = (w+3)//4, (h+3)//4
    xs = (np.arange(nx)+.5)*extent[1]/nx
    ys = (np.arange(ny)+.5)*extent[3]/ny
    xx, yy = np.meshgrid(xs, ys)
    points = shapely.points(xx, yy)
    best = np.full((ny,nx), np.inf)
    owners = np.zeros((ny,nx), np.int32)
    for i, (ident, geom) in enumerate(sorted(geoms.items())):
        distance = shapely.distance(geom, points)
        won = distance < best
        best[won] = distance[won]
        owners[won] = i
    rng = np.random.default_rng(2457)
    palette = plt.get_cmap('hsv')(np.linspace(0,1,len(geoms),endpoint=False))
    rng.shuffle(palette)
    palette[:,:3] = .65*palette[:,:3]+.35
    cmap = ListedColormap(palette)
    run = ROOT/'experiments/algorithm_1/testing/phase_04_gvd/runs/trials'/(
        'run_'+datetime.now(timezone(timedelta(hours=7))).strftime('%Y%m%d_%H%M%S_%f')+'_colored_gvd')
    run.mkdir(parents=True, exist_ok=False)
    for name in ('figures','metrics','geometry'):
        (run/name).mkdir()
    edges = list(gvd.edge_polylines())
    outlines = [np.vstack([ring,ring[0]]) for reg in to_regions(geoms) for ring in reg.rings]
    def draw(ax, photo):
        if photo:
            ax.imshow(rgb, extent=extent)
        ax.imshow(owners, origin='lower', extent=extent, cmap=cmap, vmin=0,
                  vmax=len(geoms)-1, alpha=.32 if photo else 1., interpolation='nearest')
        ax.add_collection(LineCollection(edges, colors='black', linewidths=2.2, zorder=3))
        ax.add_collection(LineCollection(edges, colors='#00ffff', linewidths=.85, zorder=4))
        ax.add_collection(LineCollection(outlines, colors='#ffff00' if photo else '#404040',
                                         linewidths=.8, zorder=5))
        ax.scatter(*xy.T, s=58, c='#ff153d', edgecolors='white', linewidths=1.3,
                   zorder=7, label=f'{len(xy)} order-three candidates')
        ax.legend(loc='lower right', fontsize=11, framealpha=.95)
        ax.set(xlim=extent[:2], ylim=extent[2:], aspect='equal')
        ax.axis('off')
    fig, axes = plt.subplots(1,2,figsize=(17,11), constrained_layout=True)
    draw(axes[0], True)
    draw(axes[1], False)
    axes[0].set_title('Photo + colored Voronoi cells + highlighted candidates', fontsize=14)
    axes[1].set_title('GVD: nearest-set cells and CGAL bisectors', fontsize=14)
    fig.suptitle('Phase 04: construct GVD  →  Phase 05: extract order-three candidates\n'
                 'Color = nearest parent region; cyan = CGAL bisector; red = validated candidate', fontsize=15)
    fig.savefig(run/'figures/colored_gvd_comparison.png', dpi=180)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(11,13), constrained_layout=True)
    draw(ax, True)
    ax.set_title(f'{len(xy)} Voronoi candidates — highlighted on the photo', fontsize=15)
    fig.savefig(run/'figures/highlighted_candidates.png', dpi=180)
    plt.close(fig)
    np.savez_compressed(run/'geometry/visualization_grid.npz', owner_indices=owners,
                        region_ids=np.array(sorted(geoms)), x_centers_m=xs, y_centers_m=ys)
    report = dict(source_run=source.relative_to(ROOT).as_posix(), original_ids=sorted(geoms),
                  candidates=len(xy), cgal_edges=len(edges), preview_shape=[ny,nx],
                  preview_cell_size_px=[w/nx,h/ny], color_method='nearest polygonal set at raster sample centers',
                  color_limit='Raster visualization only; boundaries have approximately 4 px display resolution.',
                  geometry_sha256=hashlib.sha256((source/'geometry/handoff.geojson').read_bytes()).hexdigest(),
                  phases_order=['phase_03_compact_sets','phase_04_gvd','phase_05_candidates'])
    (run/'metrics/summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    (run/'summary.md').write_text(f'''# Colored GVD preview

Input: `{report['source_run']}`. No segmentation or geometry changes.
{len(geoms)} original region IDs; {len(xy)} independently validated candidates from the source run.
Colors show nearest-set ownership sampled at approximately 4 px, for display only.
Cyan lines are CGAL bisectors; red circles with white borders are candidates.
The color grid is not an exact vector-cell export and does not recompute candidates.

Phase 03 constructs C_k; Phase 04 computes GVD; Phase 05 selects/validates its order-three vertices.
Engineering phase numbers differ from manuscript Algorithm 1 line numbers.
The preceding experiment called GVD before candidate validation inside one script.

![Colored cells and candidates](figures/colored_gvd_comparison.png)
![Highlighted candidates](figures/highlighted_candidates.png)
''',encoding='utf-8')
    print(run, flush=True)


if __name__ == '__main__':
    main()
