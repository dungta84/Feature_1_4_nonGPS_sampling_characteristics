"""Vẽ hai kết quả tại cùng cửa sổ crop, không chạy lại thuật toán."""
import argparse
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image

from experiments.algorithm_1.common import (
    ROOT, long_path, read_json, sha256, write_json,
)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--query', required=True, help='Saved query folder with crop_metadata.json/crop.png')
    parser.add_argument('--detection', required=True, help='Candidate bundle or historical independent-crop run')
    parser.add_argument('--tau-s', type=float, default=60)
    args = parser.parse_args(argv)
    run = long_path(ROOT/args.detection)
    query = long_path(ROOT/args.query)
    meta = read_json(query/'crop_metadata.json')
    summary = read_json(run/'metrics/summary.json')
    historical = run/'metrics/assignments.json'
    assignments = read_json(historical) if historical.exists() else read_json(run/f'metrics/tau_{args.tau_s:g}.json')['assignments']
    image_path = ROOT/meta['reference_image_id']
    rgb = np.asarray(Image.open(image_path).convert('RGB'))
    l, t, w, h = [meta[k] for k in ('crop_left', 'crop_top', 'crop_width', 'crop_height')]
    crop = rgb[t:t+h, l:l+w]
    np.testing.assert_array_equal(crop, np.asarray(Image.open(query/'crop.png').convert('RGB')))
    detected_image = run/'inputs/crop.png' if (run/'inputs/crop.png').exists() else run/'input.png'
    np.testing.assert_array_equal(crop, np.asarray(Image.open(detected_image).convert('RGB')))
    figures = run/'figures'
    figures.mkdir(exist_ok=True)
    output = figures/f'so_sanh_crop_tau{args.tau_s:g}_anh_goc_va_tu_phat_hien.png'
    raw_crop = figures/f'crop_anh_goc_tau{args.tau_s:g}.png'
    evidence = figures/f'so_sanh_crop_tau{args.tau_s:g}_metadata.json'
    for path in (output, raw_crop, evidence):
        if path.exists():
            raise FileExistsError(path)
    Image.fromarray(crop).save(raw_crop)
    plt.rcParams['font.family'] = 'DejaVu Sans'
    fig, axes = plt.subplots(1, 2, figsize=(12, 9.2))
    fig.subplots_adjust(left=.07, right=.98, bottom=.28, top=.84, wspace=.23)
    for ax in axes:
        ax.imshow(crop, extent=(0, w, 0, h), origin='upper')
        ax.set(xlim=(0, w), ylim=(0, h), aspect='equal',
               xlabel='x trong crop (px)', ylabel='y trong crop (px, hướng lên)')
    ref = np.asarray(meta['crop_centers_px'])
    axes[0].scatter(*ref.T, c='#ff33de', marker='x', s=120, linewidths=2.2)
    for ident, point in zip(meta['candidate_ids'], ref):
        axes[0].annotate(f'Gốc {ident}', point, xytext=(8, 7), textcoords='offset points',
                         color='white', fontsize=11, weight='bold',
                         bbox=dict(facecolor='black', alpha=.55, edgecolor='none', pad=2))
    axes[0].set_title(f'Ảnh gốc: các đỉnh đã lọc với τₛ = {meta["config"]["tau_s_px"]:g} px\nCắt đúng vùng đã dùng · {len(ref)} đỉnh reference', fontsize=12, pad=12)
    gsd = summary['gsd_m_per_px']
    raw = np.array([[r['x_m'], r['y_m']] for r in assignments])/gsd
    keep = np.array([r['retained'] for r in assignments])
    axes[1].scatter(*raw.T, c='cyan', s=70, edgecolors='black', linewidths=.5)
    axes[1].scatter(*raw[keep].T, c='red', marker='+', s=190, linewidths=2.2)
    for record, point in zip(assignments, raw):
        label = f'Crop {record["index"]}' + (' (loại)' if not record['retained'] else '')
        axes[1].annotate(label, point, xytext=(8, 7), textcoords='offset points',
                         color='white', fontsize=10, weight='bold',
                         bbox=dict(facecolor='black', alpha=.55, edgecolor='none', pad=2))
    axes[1].set_title(f'Ảnh crop: tự phát hiện lại độc lập\n{summary["hull_count"]} convex hull → {len(raw)} đỉnh thô → {int(keep.sum())} đỉnh sau lọc', fontsize=12, pad=12)
    fig.suptitle('SO SÁNH ĐỈNH VORONOI TẠI CÙNG MỘT VÙNG ẢNH\n'
                 f'Crop: trái {l}, trên {t}, rộng {w}, cao {h} px · Không resize',
                 fontsize=15, weight='bold', y=.97)
    handles = [Line2D([], [], marker='x', color='#ff33de', ls='', markersize=10,
                       label='Hồng: đỉnh từ ảnh gốc'),
               Line2D([], [], marker='o', color='cyan', markeredgecolor='black', ls='', markersize=8,
                       label='Xanh: mọi đỉnh crop hợp lệ'),
               Line2D([], [], marker='+', color='red', ls='', markersize=12,
                       label=f'Đỏ: đỉnh crop giữ lại, τₛ = {args.tau_s:g} px')]
    fig.legend(handles=handles, loc='lower center', bbox_to_anchor=(.5, .105), ncol=1, frameon=False, fontsize=11)
    fig.text(.5, .045, 'Hai bên dùng cùng ảnh RGB và cùng hệ tọa độ. ID ảnh gốc và ID crop là hai bộ độc lập.\n'
             'Chấm xanh không có dấu đỏ là đỉnh bị loại sau lọc. R là bán kính descriptor, không dùng để tìm đỉnh.',
             ha='center', fontsize=10)
    fig.savefig(output, dpi=180)
    plt.close(fig)
    write_json(evidence, dict(crop_rectangle=[l,t,w,h], pixel_equality_verified=True,
                              reference_candidate_ids=meta['candidate_ids'],
                              crop_candidate_ids=[r['index'] for r in assignments],
                              retained_crop_ids=[r['index'] for r in assignments if r['retained']],
                              source_image=str(image_path), source_image_sha256=sha256(image_path),
                              query_metadata_sha256=sha256(query/'crop_metadata.json'),
                              assignment_sha256=sha256(historical if historical.exists() else run/f'metrics/tau_{args.tau_s:g}.json'),
                              figures={p.name:sha256(p) for p in (output,raw_crop)},
                              note='Visualization only; original run files and original manifest remain unchanged.'))
    print(str(output))


if __name__ == '__main__':
    main()
