"""Try original convex hulls directly with the unchanged CGAL contract, no EDT.

Unsupported intersecting boundaries are reported as a failed attempt, never as
an empty candidate set. Validation is always enabled; production is unchanged.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from shapely.plotting import plot_polygon

from experiments.algorithm_1.phase_05_candidates.code.run_lab_hull_edt import to_regions, validate_vertices
from experiments.overlap_resolution.common import load_geometries
from experiments.overlap_resolution.metrics import family_report
from gvd_uav.image_io import load_rgb
from gvd_uav.voronoi_wrapper import region_voronoi_vertices

ROOT = Path(__file__).resolve().parents[4]
DEFAULT_SOURCE = ROOT / 'experiments/algorithm_1/testing/phase_05_candidates/runs/trials/run_20261014_222936_729740_lab_hull_edt'


def attempt_candidates(hulls, extent, tolerance):
    """Use the existing engine with its boundary checks; do not resolve overlaps."""
    try:
        result = region_voronoi_vertices(to_regions(hulls), bbox=extent, validate=True)
    except ValueError as exc:
        if 'intersect' not in str(exc) or 'pairwise disjoint' not in str(exc):
            raise
        return dict(status='rejected_intersecting_hull_boundaries', error=str(exc),
                    native_vertex_count=None, validated_candidate_count=None, candidates=None)
    checked = validate_vertices(result, hulls, extent, tolerance)
    valid = [r for r in checked if r['valid']]
    return dict(status='candidates_generated', error=None, native_vertex_count=len(result),
                validated_candidate_count=len(valid), candidates=checked)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-run', type=Path, default=DEFAULT_SOURCE)
    args = parser.parse_args(argv)
    source = args.source_run.resolve()
    paths = [source / p for p in ('metrics/summary.json', 'geometry/original.geojson', 'geometry/hulls.geojson')]
    summary = json.loads(paths[0].read_text(encoding='utf-8'))
    image = ROOT / summary['config']['image']
    protected = [p for p in source.rglob('*') if p.is_file()] + [image]
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
    if hashes[image.relative_to(ROOT).as_posix()] != summary['image_sha256']:
        raise ValueError('Source RGB hash mismatch')
    original, hulls = (load_geometries(p) for p in paths[1:])
    if set(original) != set(hulls):
        raise ValueError('Original and hull IDs differ')
    for ident, hull in hulls.items():
        if (hull.is_empty or not hull.is_valid or hull.geom_type != 'Polygon'
                or hull.symmetric_difference(original[ident].convex_hull).area > 1e-9):
            raise ValueError(f'Invalid or inconsistent source hull: {ident}')
    rgb = load_rgb(str(image))
    gsd = float(summary['config']['gsd_m_per_px'])
    h, w = rgb.shape[:2]
    extent = (0, w*gsd, 0, h*gsd)
    report = family_report(hulls)
    result = attempt_candidates(hulls, extent, summary['config']['tie_tolerance_px']*gsd)
    run = ROOT / 'experiments/algorithm_1/testing/phase_05_candidates/runs/trials' / datetime.now(
        timezone(timedelta(hours=7))).strftime('run_%Y%m%d_%H%M%S_%f_lab_hull_no_edt')
    run.mkdir(parents=True, exist_ok=False)
    for name in ('figures', 'geometry', 'metrics', 'logs'):
        (run/name).mkdir()
    # Byte-for-byte copy: no EDT, inset, clipping, merging, or hull removal.
    shutil.copyfile(paths[2], run/'geometry/hulls_no_edt.geojson')
    fig, ax = plt.subplots(figsize=(10, 12), constrained_layout=True)
    ax.imshow(rgb, extent=extent, origin='upper')
    outlines = [r for reg in to_regions(hulls) for r in reg.rings]
    ax.add_collection(LineCollection([list(r)+[r[0]] for r in outlines], colors='yellow', linewidths=.8))
    ids = sorted(hulls)
    for i, a in enumerate(ids):
        for b in ids[i+1:]:
            intersection = hulls[a].intersection(hulls[b])
            if intersection.area > 0:
                plot_polygon(intersection, ax=ax, add_points=False, facecolor='red', edgecolor='red', alpha=.5)
    ax.set(xlim=extent[:2], ylim=extent[2:], aspect='equal', xlabel='x (m, right)', ylabel='y (m, up)',
           title=f'No EDT: {len(hulls)} original convex hulls; {report["overlapping_pairs"]} overlapping pairs\n'
                 'Yellow = hull boundaries; red = overlap area; no candidates generated'
                 if result['candidates'] is None else 'No EDT: original convex hulls and generated candidates')
    if result['candidates']:
        points = [r for r in result['candidates'] if r['valid']]
        ax.scatter([r['x_m'] for r in points], [r['y_m'] for r in points], c='cyan', edgecolors='white', s=25)
    fig.savefig(run/'figures/hulls_no_edt.png', dpi=170)
    plt.close(fig)
    unchanged = all(hashlib.sha256((ROOT/p).read_bytes()).hexdigest() == digest for p, digest in hashes.items())
    if not unchanged:
        raise AssertionError('Source changed')
    record = dict(source_run=source.relative_to(ROOT).as_posix(), image_shape=list(rgb.shape),
                  assumed_gsd_m_per_px=gsd, used_edt=False, applied_inset=False, parent_ids_preserved=True,
                  hull_file_byte_identical=hashlib.sha256((run/'geometry/hulls_no_edt.geojson').read_bytes()).hexdigest()
                      == hashes[paths[2].relative_to(ROOT).as_posix()],
                  input_sha256=hashes, inputs_unchanged=unchanged, family=report, **result)
    (run/'metrics/summary.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8')
    (run/'logs/command.json').write_text(json.dumps(dict(interpreter=sys.executable, argv=sys.argv), indent=2)+'\n', encoding='utf-8')
    lines = ['# Convex hull without EDT: direct candidate-generation attempt', '',
             f'Status: **{result["status"]}**.', '',
             f'{len(hulls)} original convex hulls; {report["overlapping_pairs"]} overlapping pairs; {report["touching_pairs"]} touching pairs.',
             'Hull coordinates and original parent IDs preserved byte-for-byte. No EDT, inward offset, clipping or merging.',
             '', f'CGAL response: `{result["error"]}`.', '',
             'Candidate count is unavailable, not zero: the existing wrapper rejects intersecting boundaries before the native engine runs.'
             if result['candidates'] is None else f'Validated candidates: {result["validated_candidate_count"]}.',
             'No candidate GeoJSON is fabricated when the input contract is rejected. No filtering or Phase 06 is run.',
             '', 'Continuing with unchanged overlapping hulls requires a separately evaluated overlap-capable candidate extractor.',
             'Disabling validation is not a valid workaround: the native traits assume non-intersecting boundary segments.',
             '', 'Original source run and image hashes unchanged. GSD is assumed 0.1 m/px; no localization claim.',
             '', '![Hulls and overlap](figures/hulls_no_edt.png)']
    (run/'summary.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(run)
    print(result['status'], result['error'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
