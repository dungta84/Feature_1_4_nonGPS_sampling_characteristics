"""Render existing production segmentation methods without changing their algorithms.

Run from the repository root with the verified .venv312 interpreter.
All outputs go into a fresh, explicitly selected run directory.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import numpy as np
from PIL import Image
from skimage import measure
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.colors import hsv_to_rgb
from gvd_uav.image_io import SegmentationParams, load_rgb, segment_rgb
from gvd_uav.canopy_regions import find_canopy_regions

ROOT = Path(__file__).resolve().parents[4]
EXPERIMENT = Path(__file__).resolve().parents[1]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf8')


def tint(rgb, labels):
    highest = int(labels.max())
    hues = np.mod(np.arange(highest + 1) * 0.618033988749895 + 0.10, 1.0)
    colors = hsv_to_rgb(np.c_[hues, np.full(highest + 1, .80), np.ones(highest + 1)])
    result = rgb.copy()
    active = labels > 0
    result[active] = .77 * rgb[active] + .23 * colors[labels[active]]
    return result


def pixel_xy(ring, shape, gsd, origin):
    return np.c_[(ring[:, 0] - origin[0]) / gsd - .5,
                 shape[0] - (ring[:, 1] - origin[1]) / gsd - .5]


def render_overlay(path, rgb, labels, regions, title, mode, gsd, origin):
    H, W = labels.shape
    fig = plt.figure(figsize=(W / 100., H / 100.), dpi=150)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.imshow(tint(rgb, labels), interpolation='nearest')
    if mode == 'segmentation':
        for k in np.unique(labels):
            if k <= 0:
                continue
            contours = measure.find_contours(np.pad((labels == k).astype(np.uint8), 1), .5)
            for rc in contours:
                rc = rc - 1
                ax.plot(rc[:, 1], rc[:, 0], color='white', lw=.65, alpha=.88)
    else:
        for geom in regions.geoms.values():
            polygons = list(geom.geoms) if geom.geom_type == 'MultiPolygon' else [geom]
            for polygon in polygons:
                xy = pixel_xy(np.asarray(polygon.exterior.coords), labels.shape, gsd, origin)
                ax.plot(xy[:, 0], xy[:, 1], color='white', lw=.65, alpha=.90)
                for hole in polygon.interiors:
                    xy = pixel_xy(np.asarray(hole.coords), labels.shape, gsd, origin)
                    ax.plot(xy[:, 0], xy[:, 1], color='#ff75dc', lw=.85, alpha=.95)
    for k, geom in regions.geoms.items():
        point = geom.representative_point()
        xy = pixel_xy(np.array([[point.x, point.y]]), labels.shape, gsd, origin)[0]
        text = ax.text(xy[0], xy[1], str(k), color='white', fontsize=6.5, ha='center', va='center', weight='bold')
        text.set_path_effects([pe.withStroke(linewidth=1.8, foreground='black')])
    label_count = len(np.unique(labels[labels > 0]))
    subtitle = f'{label_count} labels before separation' if mode == 'segmentation' else f'{regions.K} compact sets after separation'
    ax.text(.018, .982, title + '\n' + subtitle, transform=ax.transAxes, va='top', color='white', fontsize=11,
            bbox={'facecolor':'black', 'alpha':.78, 'edgecolor':'none', 'pad':6})
    ax.set_xlim(-.5, W-.5)
    ax.set_ylim(H-.5, -.5)
    ax.axis('off')
    fig.savefig(path, dpi=150)
    plt.close(fig)


def make_comparison(path, rgb, method_outputs, filename, title):
    fig, axs = plt.subplots(2, 2, figsize=(12, 14.5), constrained_layout=True)
    axs[0, 0].imshow(rgb)
    axs[0, 0].set_title('Original RGB', fontsize=15)
    for ax, (folder, name, count) in zip(axs.flat[1:], method_outputs):
        ax.imshow(Image.open(folder / 'figures' / filename))
        ax.set_title(f'{name} | {count} compact sets', fontsize=15)
    for ax in axs.flat:
        ax.axis('off')
    fig.suptitle(title, fontsize=18)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', type=Path, default=EXPERIMENT / 'configs' / 'default.json')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding='utf-8-sig'))
    image = ROOT / config['image']
    rgb = load_rgb(str(image))
    gsd = float(config['gsd_m_per_px'])
    run = args.out.resolve() if args.out else ROOT / 'experiments/algorithm_1/testing/phase_02_segmentation/runs/trials' / ('run_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    run.mkdir(parents=True, exist_ok=False)
    (run / 'comparison').mkdir()
    (run / 'original').mkdir()
    Image.fromarray(np.rint(rgb * 255).astype(np.uint8)).save(run / 'original' / 'original_rgb.png')
    write_json(run / 'config.json', config)
    summary = {'image':str(image), 'sha256':hashlib.sha256(image.read_bytes()).hexdigest(),
               'image_shape_hwc':list(rgb.shape), 'gsd_m_per_px':gsd, 'gsd_note':config['gsd_note'], 'methods':{}}
    method_outputs=[]
    audit = ROOT / 'experiments/algorithm_1/testing/phase_03_compact_sets/runs/trials/segmentation_comparison/sources/baseline'
    audit_names={'hsv_components':'hsv_components','lab_components':'lab_components','lab_watershed':'lab_crowns'}
    previous=json.loads((audit/'metrics'/'audit.json').read_text(encoding='utf8')) if (audit/'metrics'/'audit.json').exists() else None
    for method, values in config['methods'].items():
        folder=run/method
        for sub in ['figures','geometry','metrics']:
            (folder/sub).mkdir(parents=True)
        params=SegmentationParams(veg_feature=values['veg_feature'], region_mode=values['region_mode'])
        segmented=segment_rgb(rgb,gsd,params)
        regions=find_canopy_regions(segmented.raster)
        retained=regions.labels.copy()
        retained[~np.isin(retained,regions.ids())]=0
        assert retained.shape == rgb.shape[:2]
        assert all(g.is_valid and not g.is_empty for g in regions.geoms.values())
        if previous and summary['sha256']==previous['source']['sha256']:
            assert regions.K==previous['baseline'][audit_names[method]]['K']
        render_overlay(folder/'figures'/'segmentation_overlay.png',rgb,segmented.raster.labels,regions,values['title'],'segmentation',gsd,segmented.raster.origin)
        render_overlay(folder/'figures'/'compact_sets_overlay.png',rgb,retained,regions,values['title'],'compact_sets',gsd,segmented.raster.origin)
        Image.fromarray(segmented.canopy.astype(np.uint8)*255).save(folder/'figures'/'vegetation_mask.png')
        np.savez_compressed(folder/'geometry'/'labels_and_mask.npz',labels_before_separation=segmented.raster.labels,
                            labels_after_separation=retained,canopy_mask=segmented.canopy)
        regions.to_geojson(str(folder/'geometry'/'compact_sets.geojson'))
        metrics={'title':values['title'],'K':regions.K,'canopy_pixels':int(segmented.canopy.sum()),
                 'labelled_canopy_pixels':int((segmented.raster.labels>0).sum()),'retained_label_pixels':int((retained>0).sum()),
                 'coverage_of_clean_canopy_percent':float(100*(retained>0).sum()/max(1,segmented.canopy.sum())),
                 'veg_threshold':float(segmented.veg_threshold),'region_report':regions.report}
        write_json(folder/'metrics'/'parameters.json',asdict(params))
        write_json(folder/'metrics'/'summary.json',metrics)
        summary['methods'][method]=metrics
        old=audit/'figures'/f'{audit_names[method]}.png'
        if old.exists():
            shutil.copy2(old,folder/'figures'/'previous_audit_overview.png')
        method_outputs.append((folder,values['title'],regions.K))
        print(f'{method}: {regions.K} compact sets; coverage {metrics["coverage_of_clean_canopy_percent"]:.3f}%',flush=True)
    make_comparison(run/'comparison'/'segmentation_comparison.png',rgb,method_outputs,'segmentation_overlay.png','Three existing segmentation methods on the original image')
    make_comparison(run/'comparison'/'compact_set_comparison.png',rgb,method_outputs,'compact_sets_overlay.png','Compact sets actually prepared for GVD')
    write_json(run/'summary.json',summary)
    rows=['# Segmentation comparison output','',f'Original image: `{config["image"]}`.',
          f'GSD: {gsd} m/px, assumed for comparison; not independently measured.','',
          '- `comparison/segmentation_comparison.png`: original RGB plus all three segmentation overlays.',
          '- `comparison/compact_set_comparison.png`: original RGB plus the compact sets after separation.',
          '- Each method folder contains `figures/`, `geometry/`, and `metrics/`.',
          '- Colors identify local region labels. IDs do not correspond between methods.',
          '- `segmentation_overlay.png` shows labels before separation. Unlabelled pixels retain original RGB.',
          '- `compact_sets_overlay.png` shows retained compact sets after separation/filtering; holes are outlined in pink.',
          '- `previous_audit_overview.png` is an unchanged copy of the earlier compact-set audit figure.',
          '- No production segmentation or GVD algorithms were changed.','', '## Counts','', '| Method | Compact sets | Clean mask coverage |','|---|---:|---:|']
    for key,m in summary['methods'].items():
        rows.append(f'| {m["title"]} | {m["K"]} | {m["coverage_of_clean_canopy_percent"]:.3f}% |')
    (run/'README.md').write_text('\n'.join(rows)+'\n',encoding='utf8')
    print('OUTPUT_RUN='+str(run),flush=True)


if __name__=='__main__':
    main()
