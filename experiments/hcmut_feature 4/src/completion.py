"""Inspect completed geometry artifacts, compute diagnostics and write a fresh report.

Never calls segmentation, candidate generation, descriptors, query processing or
dataset preparation. The extraction implementation and original runs are unchanged.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import time
import xml.etree.ElementTree as ET

import numpy as np

from .common import DATASET, OUTPUT, PROJECT, REPOSITORY, contained, isolation, new_run, read_json, sha, write_json
from . import m2_io


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as source:
        return list(csv.DictReader(source))


def statistics(values):
    values = np.asarray(values, dtype=float)
    if not len(values) or not np.isfinite(values).all():
        raise ValueError('Expected nonempty finite diagnostic values')
    return dict(count=len(values), min=float(values.min()), median=float(np.median(values)),
                p90=float(np.percentile(values, 90)), max=float(values.max()))


def inspect(run_id, test_run_id):
    started = time.perf_counter()
    for ident in (run_id, test_run_id):
        if not re.fullmatch(r'[a-z]+_[0-9a-f]{10}', ident):
            raise ValueError('Unsafe run identifier')
    paths = {name: OUTPUT/name/run_id for name in ('metadata', 'vertices', 'diagnostics', 'figures', 'gvd')}
    manifest = read_json(paths['metadata']/'manifest.json')
    summary = read_json(paths['diagnostics']/'verification.json')
    snapshot = read_json(paths['metadata']/'config_snapshot.json')
    if not manifest.get('complete') or summary['status'] != 'passed' or summary['stage'] != 'full':
        raise ValueError('Completed full-analysis result required')
    for name, digest in manifest['artifacts'].items():
        if sha(contained(PROJECT/name)) != digest:
            raise ValueError(f'Changed artifact: {name}')
    for name, digest in manifest['source_hashes'].items():
        if not m2_io.source_ok(name, digest):
            raise ValueError(f'Extraction source changed since run: {name}')
    if sha(DATASET/'BK_Dien_Hong_Merged/BKHCM_Dien_Hong.png') != summary['source_sha256']:
        raise ValueError('Original reference bytes changed')
    execution = read_json(OUTPUT/'metadata'/test_run_id/'execution.json')
    suites = list(ET.parse(OUTPUT/'diagnostics'/test_run_id/'pytest.xml').getroot().iter('testsuite'))
    tests = {key: sum(int(s.attrib.get(key, '0')) for s in suites) for key in ('tests', 'failures', 'errors', 'skipped')}
    if execution['exit_code'] or any(tests[key] for key in ('failures', 'errors', 'skipped')):
        raise ValueError('Required verification tests did not all pass')
    raw = read_csv(paths['vertices']/'raw_detections.csv')
    retained = read_csv(paths['vertices']/'retained_vertices.csv')
    rejected = read_csv(paths['vertices']/'rejected_candidates.csv')
    reasons = dict(Counter(r['reject_reason'] for r in rejected))
    if len(raw) != len(retained)+len(rejected) or reasons != summary['rejected_reason_counts']:
        raise ValueError('Candidate accounting mismatch')
    residuals = statistics([float(r['tie_residual']) for r in retained])
    gaps = statistics([float(r['fourth_gap']) for r in retained])
    tolerance = snapshot['config']['tie_tolerance_analysis_px']*summary['analysis_gsd_m']
    if residuals['max'] > tolerance or gaps['min'] <= tolerance:
        raise ValueError('Retained residual/gap acceptance failed')
    steps = {}
    for step in (2., 1., .5):
        rows = [r for r in raw if float(r['step_analysis_px']) == step]
        ids = {r['vertex_id'] for r in rows if r['status'] in ('retained', 'duplicate')}
        steps[str(step)] = dict(raw_seed_attempts=len(rows), retained_unique_vertices_seen=len(ids))
    seen = Counter(len(json.loads(r['discovered_grid_steps'])) for r in retained)
    _, out = new_run('completion')
    masked_figure = masked_cells(paths, snapshot, out['figures'])
    frame = snapshot['frame']
    prepared = contained(snapshot['prepared'])
    if sha(prepared/'rgb.npy') != frame['image_sha256'] or sha(prepared/'valid.npy') != frame['mask_sha256']:
        raise ValueError('Reusable prepared reference cache changed')
    checks = dict(completed_prior_run_reused=True, full_gvd_recomputed=False, complete_manifest_checksums=True,
        extraction_sources_unchanged=True, original_reference_hash_unchanged=True,
        raw_rejected_retained_accounting=True, all_retained_residuals_and_gaps_pass=True,
        coordinate_and_all_site_checks='passed by referenced 21-test execution',
        numerical_global_analysis_completed=True, exhaustive_native_resolution_gvd_verified=False,
        surveyed_geographic_accuracy_verified=False, milestone_2_started=False)
    result = dict(run_id=run_id, test_run_id=test_run_id, status='passed_for_declared_0p20m_global_analysis',
        scope='Milestone 1 numerical full-reference approximation; not native/exhaustive GVD',
        extraction=summary, tests=tests, retained_tie_residual_m=residuals, retained_fourth_gap_m=gaps,
        accepted_residual_max_m=tolerance, per_grid=steps,
        retained_discovered_on_number_of_grids={str(k): v for k, v in sorted(seen.items())}, checks=checks,
        masked_gvd_figure=str(masked_figure), artifacts_verified=len(manifest['artifacts']),
        inspection_seconds=time.perf_counter()-started, inspector_sha256=sha(Path(__file__)),
        frozen_manifest_sha256=sha(paths['metadata']/'manifest.json'),
        test_execution_sha256=sha(OUTPUT/'metadata'/test_run_id/'execution.json'))
    write_json(out['diagnostics']/'completion.json', result)
    report = render_report(result, paths, snapshot, out)
    with (out['diagnostics']/'completion_report.md').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(report)
    write_json(out['metadata']/'manifest.json', dict(complete=True,
        inspected_run_manifest_sha256=result['frozen_manifest_sha256'], artifacts={
            p.relative_to(PROJECT).as_posix(): sha(p) for folder in out.values() for p in folder.rglob('*') if p.is_file()}))
    print(report)
    print('COMPLETION_REPORT', out['diagnostics']/'completion_report.md')
    return out


def masked_cells(paths, snapshot, folder):
    """New diagnostic view of cached ownership; does not regenerate a GVD."""
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt
    frame = snapshot['frame']
    valid = np.load(OUTPUT/'segmentation'/paths['metadata'].name/'valid_mask.npy', mmap_mode='r')
    with np.load(paths['gvd']/'global_nearest_site_step_2.npz', allow_pickle=False) as saved:
        labels, xs, ys = saved['labels'], saved['xs_analysis_px'], saved['ys_analysis_px']
    skip = max(1, int(np.ceil(max(labels.shape)/1400)))
    xx, yy = np.meshgrid(xs[::skip], ys[::skip])
    # Queries include image edges: exclude exact exterior edge samples and
    # map cell centers by the same lower-left -> array convention as extraction.
    cols = np.floor(xx).astype(int)
    rows = np.floor(frame['size_wh'][1]-yy).astype(int)
    inside = (rows >= 0) & (rows < valid.shape[0]) & (cols >= 0) & (cols < valid.shape[1])
    mask = np.zeros(inside.shape, bool)
    mask[inside] = valid[rows[inside], cols[inside]]
    shown = np.ma.masked_where(~mask, labels[::skip, ::skip])
    fig, ax = plt.subplots(figsize=(10, 11), constrained_layout=True)
    gsd = frame['gsd_m']
    ax.imshow(shown, origin='lower', extent=(0, frame['size_wh'][0]*gsd, 0, frame['size_wh'][1]*gsd),
              interpolation='nearest', cmap='tab20')
    ax.set(title='Cached global nearest-set cells, restricted to reviewed valid domain\nSampled field; boundary curves and vertex enumeration are not exhaustive',
           xlabel='Local east (m)', ylabel='Local north (m)')
    path = folder/'gvd_cells_valid_domain.png'
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def render_report(result, paths, snapshot, out):
    s, residual, gap = result['extraction'], result['retained_tie_residual_m'], result['retained_fourth_gap_m']
    lines = ['# Milestone 1 completion and continuation audit', '',
        '**Completed: declared 0.20m global numerical analysis. Native-resolution/exhaustive GVD remains unverified.**', '',
        f'Original process completed successfully before continuation. Reused run `{s["run_id"]}`; no second full instance, segmentation or grid search was started.', '',
        '## Executed method', '',
        'One global Lab/Otsu crown watershed, globally separated original labels, and unchanged convex hull compact sets. Complete labelled contours are extracted in bounding boxes; these are not independently segmented tiles. All nearest-site sampling/refinement uses the same global polygon-set universe. No centroid substitution, halo cutoff or spatial medoid clustering.', '',
        'Reused: gvd_uav.image_io.segment_rgb; uav_localization.separate_touching/masks_to_regions; canopy_regions.region_geometry; core/hull_distance nearest_hull_labels, junction_seeds, refine_seeds and existing all-site geometry validation.', '',
        '## Counts and coverage', '',
        '| Measurement | Result |', '|---|---:|',
        f'| Compact sets / rejected site geometries | {s["compact_set_count"]} / {s["rejected_site_count"]} |',
        f'| Raw seed/refinement detections | {s["raw_seed_attempt_count"]} |',
        f'| Unique retained strict order-three vertices | {s["retained_vertex_count"]} |',
        f'| Rejected or duplicate records | {s["rejected_or_duplicate_count"]} |',
        f'| Higher-order ambiguous detections (included in rejected) | {s["higher_order_ambiguous_count"]} |',
        f'| Analysis raster | {snapshot["frame"]["size_wh"][0]} x {snapshot["frame"]["size_wh"][1]}, {s["processed_pixels"]:,} pixels |',
        f'| Reviewed valid analysis domain | {s["processed_valid_pixels"]:,} pixels; {s["processed_valid_area_m2"]:.2f} m2 |',
        '| Native original R dimensions | 24,708 x 29,878 pixels |', '',
        'Entire projected R extent was visited at 0.20m/pixel. Invalid padding/holes and output pixels with <99% valid support are excluded. This is not a claim that all native valid pixels or small native features survive resampling.', '',
        '| Non-retained reason | Count |', '|---|---:|']
    lines += [f'| {reason} | {count} |' for reason, count in sorted(s['rejected_reason_counts'].items())]
    lines += ['', 'Duplicates are repeated discoveries of the same active triple within 0.001 analysis pixel; they are not additional distinct vertices. Higher-order counts are raw detections, not a unique higher-order vertex count.', '',
        '| Grid step (analysis px) | Raw seeds | Distinct retained vertices seen |', '|---:|---:|---:|']
    lines += [f'| {step} | {values["raw_seed_attempts"]} | {values["retained_unique_vertices_seen"]} |' for step, values in result['per_grid'].items()]
    lines += ['', 'Discovery multiplicity across the three grids: '+json.dumps(result['retained_discovered_on_number_of_grids'], sort_keys=True)+'. Keys are number of grids; values count retained vertices. This describes discovery overlap, not a completeness certificate.', '',
        '## Numerical and geographic verification', '',
        f'- Retained tie residual min/median/P90/max: {residual["min"]:.9g} / {residual["median"]:.9g} / {residual["p90"]:.9g} / {residual["max"]:.9g} m.',
        f'- Configured tie tolerance: {result["accepted_residual_max_m"]:.9g} m (0.001 analysis pixel).',
        f'- Minimum retained fourth-nearest gap d4-d3: {gap["min"]:.9g} m; all exceed tolerance.',
        f'- All {s["retained_georeferenced_count"]} retained vertices have original R pixel-edge x/y, lon/lat and EPSG:32648 E/N.',
        f'- Recorded native/map round-trip maximum: {s["geography"]["max_roundtrip_utm_error_m"]:.9g} m.',
        f'- {s["batch_seam_samples"]} direct all-global-site checks around internal row-batch boundaries passed; no independently computed geometry tiles.',
        f'- {result["artifacts_verified"]} frozen artifact checksums and original source hash passed again.',
        f'- Tests: {result["tests"]["tests"]} passed, zero failures/errors/skips; `{result["test_run_id"]}`. This includes all retained geometry checks, all retained native/UTM mappings, analytic/nonconvex/CGAL controls, isolation, and real pilot ID/position determinism.', '',
        '## Runtime and resources', '',
        f'- Full run function: {s["total_seconds"]:.3f}s ({s["total_seconds"]/60:.2f} minutes), excluding import startup/final manifest hashing.',
        f'- Segmentation {s["segmentation_seconds"]:.3f}s; compact-set contours {s["site_extraction_seconds"]:.3f}s; numerical search {s["detection_seconds"]:.3f}s.',
        f'- Main process peak working set: {s["process_peak_rss_bytes"]:,} bytes ({s["process_peak_rss_bytes"]/1024**3:.3f} GiB). Separate geospatial helper process peaks are recorded in validation/preparation reports; this is not an aggregate system peak.', '',
        '## Files and reproduction', '',
        f'- Frozen geometry manifest: `{paths["metadata"].relative_to(PROJECT).as_posix()}/manifest.json`.',
        f'- Raw/rejected/retained CSVs: `{paths["vertices"].relative_to(PROJECT).as_posix()}/`.',
        f'- Full RGB/segmentation/sites/cells/distance and detail figures: `{paths["figures"].relative_to(PROJECT).as_posix()}/`.',
        f'- Extra valid-domain cell view: `{Path(result["masked_gvd_figure"]).relative_to(PROJECT).as_posix()}`.', '',
        'From repository root, inspect cached completion without recomputing geometry:', '', '```powershell',
        f'& \'.\\experiments\\experiments\\hcmut_feature 4\\scripts\\inspect_completed.ps1\' -RunId {s["run_id"]} -TestRunId {result["test_run_id"]}',
        '& \'.\\experiments\\experiments\\hcmut_feature 4\\scripts\\run.ps1\' test', '```', '',
        'See README.md for validation, preparation, pilot and optional fresh full-run commands. Existing preparation and full-run outputs remain intact.', '',
        '## Limitations and handoff', '',
        'Native R has 738,225,624 pixels; one float64 RGB array alone needs 16.5 GiB, before Lab/watershed intermediates. Native-resolution segmentation/GVD was not attempted by this execution. The fixed 0.20m global analysis is the explicit memory-bounded approximation.', '',
        'Finite-grid discovery can miss small cells, near-degenerate and higher-order vertices. The counts differ by grid and do not prove convergence or mathematical completeness. Convex hulls can overlap; singular/higher-order detections remain diagnostics. Vegetation segmentation can include non-tree structures. Invalid white areas affect global Otsu before masking. Boundary-constrained pairwise vertices are not implemented. Geographic arithmetic does not establish surveyed accuracy.', '',
        'All new artifacts are inside experiments/hcmut_feature 4/. Original reference and previous benchmark were not modified. No descriptors, gallery crops, query images or DenseUAV were processed. Milestone 2 was not started. No commit or push.', '']
    return '\n'.join(lines)


def main():
    isolation()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--test-run-id', required=True)
    args = parser.parse_args()
    inspect(args.run_id, args.test_run_id)


if __name__ == '__main__':
    main()
