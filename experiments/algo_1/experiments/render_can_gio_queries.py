"""Render one explanatory figure per Can_Gio query from a finished run_can_gio_dataset batch.

Reads saved localization outputs only; nothing is recomputed. All coordinates are drawn in the
upper-left image convention (x right, y down), the same as metadata/queries.csv.
"""
from experiments.algo_1.common import new_run_path
import argparse
import csv
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
import numpy as np
from PIL import Image

from experiments.algo_1.common import ROOT, long_path, read_json, sha256, write_json
from experiments.algo_1.run_localization import OUTPUT_ROOT

DEFAULT_BATCH = 'experiments/algo_1/testing/08_localization/runs/trials/can_gio_dataset'
VERTEX_TOLERANCE_PX = 10
SUCCESS_PX = 50
GOOD, BAD, TRUE, PRED = '#00e676', '#ff1744', '#ffea00', '#00e5ff'


def load_query(sub, tau, H, query_h):
    ev = read_json(sub/'metrics/evaluation.json')
    pred = read_json(sub/'prediction.json')['prediction']
    left, top, width, height = ev['crop_reference_upper_left_xywh']
    with np.load(sub/f'query_descriptor/tau_{tau}/R_{tau}/descriptors.npz', allow_pickle=False) as f:
        ids, centers = f['candidate_ids'], f['centers_px']
    with (sub/'metrics/top_matches.csv').open(newline='', encoding='utf-8') as f:
        top1 = {int(m['query_row']): m for m in csv.DictReader(f) if m['rank'] == '1'}
    return ev, pred, (left, top, width, height), ids, centers, top1


def render(rgb, query_rgb, db_ids, db_centers, data, query_id, tau, path):
    H = rgb.shape[0]
    ev, pred, rect, ids, centers, top1 = data
    left, top, width, height = rect
    qh = query_rgb.shape[0]
    db = {int(i): (c[0], H-c[1]) for i, c in zip(db_ids, db_centers)}
    winner = pred['candidate']['query_id']
    error = ev['image_center_error_px']
    ok = error <= SUCCESS_PX
    vertices = []
    for row, (vid, c) in enumerate(zip(ids, centers)):
        q = (c[0], qh-c[1])                       # query pixels, y down
        true = (q[0]+left, q[1]+top)              # where this vertex really is in the reference
        m = top1[row]
        matched = db[int(m['reference_id'])]
        e = float(np.hypot(matched[0]-true[0], matched[1]-true[1]))
        vertices.append(dict(id=int(vid), q=q, true=true, ref_id=int(m['reference_id']), matched=matched,
                             distance=float(m['distance']), error=e, correct=e <= VERTEX_TOLERANCE_PX,
                             winner=int(vid) == winner))
    fig = plt.figure(figsize=(17, 10.5))
    grid = fig.add_gridspec(2, 2, width_ratios=[1, 1.7], height_ratios=[1, .36], hspace=.18, wspace=.08)
    axq, axr, axt = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1]), fig.add_subplot(grid[1, :])
    fig.suptitle(f'{query_id}  (tau_s = R = {tau} px)  —  '
                 + (f'ĐÚNG: tâm dự đoán lệch {error:.1f} px' if ok else f'SAI: tâm dự đoán lệch {error:.1f} px'),
                 fontsize=16, fontweight='bold', color='#1b5e20' if ok else '#b71c1c')

    # Left: the query exactly as the algorithm sees it.
    axq.imshow(query_rgb)
    for v in vertices:
        color = GOOD if v['correct'] else BAD
        axq.plot(*v['q'], marker='*' if v['winner'] else ('o' if v['correct'] else 'X'),
                 ms=22 if v['winner'] else 11, color=color, mec='black', mew=1.2)
        axq.annotate(f"Q{v['id']}", v['q'], xytext=(7, -7), textcoords='offset points', fontsize=11,
                     fontweight='bold', color='white', bbox=dict(boxstyle='round,pad=.15', fc='black', alpha=.6))
    axq.set_title(f'Ảnh query {width}×{height} px — {len(vertices)} đỉnh Voronoi (Q…)', fontsize=12)
    axq.set(xlabel='x (px)', ylabel='y (px, hướng xuống)')

    # Right: the reference, true crop vs predicted footprint, and where each vertex was matched.
    axr.imshow(rgb)
    axr.add_patch(Rectangle((left, top), width, height, fill=False, ec=TRUE, lw=3, ls='--'))
    center = pred['image_center_extension']['reference_px_upper_left']
    axr.add_patch(Rectangle((center[0]-width/2, center[1]-height/2), width, height, fill=False, ec=PRED, lw=3))
    axr.plot(*ev['ground_truth_center_px_upper_left'], '+', color=TRUE, ms=20, mew=3)
    axr.plot(*center, 'x', color=PRED, ms=16, mew=3)
    for v in vertices:
        color = GOOD if v['correct'] else BAD
        axr.plot(*v['true'], 'o', ms=7, color='white', mec='black')
        axr.annotate('', v['matched'], v['true'], arrowprops=dict(
            arrowstyle='-|>', color=color, lw=3.2 if v['winner'] else 1.4, alpha=1 if v['winner'] else .75,
            shrinkA=0, shrinkB=0, mutation_scale=18))
        axr.plot(*v['matched'], 's', ms=8, color=color, mec='black')
        axr.annotate(f"Q{v['id']}", v['true'], xytext=(5, 5), textcoords='offset points', fontsize=9,
                     color='white', fontweight='bold')
        axr.annotate(f"DB{v['ref_id']}", v['matched'], xytext=(5, -10), textcoords='offset points', fontsize=9,
                     color=color, fontweight='bold')
    axr.set(xlim=(0, rgb.shape[1]), ylim=(H, 0), xlabel='x (px)', ylabel='y (px, hướng xuống)')
    axr.set_title('Ảnh lớn (reference)', fontsize=12)
    axr.legend(handles=[
        Rectangle((0, 0), 1, 1, fill=False, ec=TRUE, ls='--', lw=2, label='Vị trí thật của query (+ = tâm thật)'),
        Rectangle((0, 0), 1, 1, fill=False, ec=PRED, lw=2, label='Vị trí dự đoán (x = tâm dự đoán)'),
        Line2D([], [], marker='o', ls='', color='white', mec='black', label='Vị trí thật của đỉnh Q'),
        Line2D([], [], color=GOOD, lw=2, marker='s', label=f'Q khớp đúng DB (lệch ≤ {VERTEX_TOLERANCE_PX} px)'),
        Line2D([], [], color=BAD, lw=2, marker='s', label='Q khớp nhầm DB (mũi tên tới chỗ nhầm)'),
        Line2D([], [], color='gray', lw=3.5, label='Mũi tên đậm = đỉnh thắng (★) quyết định kết quả'),
    ], loc='upper left', bbox_to_anchor=(1.01, 1), fontsize=10, framealpha=.95, borderaxespad=0)

    # Bottom: one plain-language row per vertex.
    axt.axis('off')
    header = ['Đỉnh', 'Vị trí thật (x, y)', 'Khớp với', 'Vị trí DB (x, y)', 'Lệch (px)', 'Khoảng cách D', 'Kết quả']
    rows = [[('★ ' if v['winner'] else '')+f"Q{v['id']}", f"({v['true'][0]:.0f}, {v['true'][1]:.0f})", f"DB{v['ref_id']}",
             f"({v['matched'][0]:.0f}, {v['matched'][1]:.0f})", f"{v['error']:.1f}", f"{v['distance']:.2f}",
             'đúng' if v['correct'] else 'nhầm'] for v in sorted(vertices, key=lambda v: v['distance'])]
    table = axt.table(cellText=rows, colLabels=header, loc='upper center', cellLoc='center')
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 1.25)
    for (r, c), cell in table.get_celld().items():
        if r == 0:
            cell.set_facecolor('#e0e0e0')
        elif c == 6:
            cell.set_facecolor('#c8e6c9' if rows[r-1][6] == 'đúng' else '#ffcdd2')
    axt.set_title('★ = đỉnh có D nhỏ nhất (đỉnh thắng). Tâm dự đoán = vị trí DB của ★ + (tâm query − vị trí ★ trong query). '
                  'D = khoảng cách descriptor 128D.', fontsize=10, loc='left')
    fig.savefig(path, dpi=110, bbox_inches='tight')
    plt.close(fig)
    return dict(query_id=query_id, error_px=error, success=ok, vertices=len(vertices),
                vertices_correct=sum(v['correct'] for v in vertices),
                winner=f"Q{winner}->DB{pred['candidate']['reference_id']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', default=DEFAULT_BATCH)
    parser.add_argument('--tau', type=int, default=40)
    args = parser.parse_args(argv)
    batch = long_path(ROOT/args.batch)
    config = read_json(batch/'config.json')
    rgb = np.asarray(Image.open(config['reference']).convert('RGB'))
    db = long_path(ROOT/config['databases'][str(args.tau)])
    with np.load(db/'reference_descriptors.npz', allow_pickle=False) as f:
        db_ids, db_centers = f['candidate_ids'], f['centers_px']
    folder = batch/f'tau_{args.tau}_R{args.tau}'
    run = long_path(new_run_path(OUTPUT_ROOT/'trials', f'can_gio_query_figures_tau{args.tau}'))
    (run/'figures').mkdir(parents=True)
    write_json(run/'config.json', dict(batch=str(batch), tau=args.tau, vertex_tolerance_px=VERTEX_TOLERANCE_PX,
               success_px=SUCCESS_PX, command=dict(interpreter=sys.executable, argv=sys.argv)))
    results = []
    for sub in sorted(p for p in folder.iterdir() if p.is_dir()):
        query_rgb = np.asarray(Image.open(sub/'input/query.png').convert('RGB'))
        data = load_query(sub, args.tau, rgb.shape[0], query_rgb.shape[0])
        results.append(render(rgb, query_rgb, db_ids, db_centers, data, sub.name, args.tau,
                              run/'figures'/f'{sub.name}.png'))
        print(sub.name, results[-1], flush=True)
    # Overview sheet: all queries in their true grid position.
    fig, axes = plt.subplots(4, 4, figsize=(14, 17))
    for ax, r in zip(axes.flat, results):
        ax.imshow(Image.open(run/'figures'/f"{r['query_id']}.png"))
        ax.set_title(f"{r['query_id']}: {'ĐÚNG' if r['success'] else 'SAI'} ({r['error_px']:.1f} px)",
                     color='#1b5e20' if r['success'] else '#b71c1c', fontsize=11, fontweight='bold')
        ax.axis('off')
    fig.tight_layout()
    fig.savefig(run/'overview.png', dpi=120)
    plt.close(fig)
    write_json(run/'summary.json', dict(tau=args.tau, results=results,
               success=sum(r['success'] for r in results), queries=len(results)))
    write_json(run/'manifest.json', dict(complete=True, files={p.relative_to(run).as_posix(): sha256(p)
               for p in sorted(run.rglob('*')) if p.is_file()}))
    print(str(run))
    return run


if __name__ == '__main__':
    main()
