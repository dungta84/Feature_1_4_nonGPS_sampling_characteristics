"""Read-only source inventory using Git, text and AST; never import audited scripts."""
from experiments.algo_1.common import new_run_path
import argparse
import ast
import csv
import hashlib
from importlib.util import resolve_name
import json
from pathlib import Path
import re
import subprocess

from experiments.algo_1.common import ROOT, long_path, write_json

BASE = 'experiments/algo_1/'
EXTENSIONS = {'.py': 'Python', '.cpp': 'C++', '.h': 'C++ header', '.hpp': 'C++ header'}
ACTIVE_PHASE_FILES = {
    1: {'generate_query.py'}, 2: set(), 3: set(), 4: {'geometry.py'},
    5: {'filter_candidates.py', 'hull_distance_candidates.py', 'run_hull_distance_candidates.py'},
    6: {'bins.py', 'descriptor.py', 'run_integral_descriptor.py'},
    7: {'reference_database.py', 'weighted_matching.py'},
    8: {'evaluation.py', 'localization.py', 'run_algorithm_1.py', 'visualization.py'},
}
COMPARISONS = {'compare_segmentations.py', 'run_hsv_crowns.py', 'plot_lab_hull_edt.py',
               'run_cc_medoid_convex_hull.py', 'run_lab_hull_edt.py', 'run_spatial_nms.py',
               'spatial_nms.py', 'run_partition_preview.py', 'query_crop.py',
               'run_single_crop.py', 'plot_crop_comparison_vi.py'}
COVERAGE = {
    1: 'RGB/crop and pixel coordinates; no geographic registration',
    2: 'Measurable fields available; known watershed canopy-coverage defect',
    3: 'Validated polygon sets/hulls with original IDs; restricted application model',
    4: 'Sampled nearest-set ownership/refinement; GVD completeness not certified',
    5: 'Numerical interior order-three subset; prescribed Gamma not implemented',
    6: 'Raw two-block pixel quadrature; fixed partition and explicit units',
    7: 'Weighted exhaustive argmin; database supports pixel coordinates only',
    8: 'Reference-candidate pixel lookup; centre is extension; no flight validation',
}


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def module_name(path):
    parts = list(Path(path).with_suffix('').parts)
    if parts[:1] == ['python']:
        parts.pop(0)
    if parts[-1:] == ['__init__']:
        parts.pop()
    return '.'.join(parts)


def analyze_file(path, text):
    """Text/AST inspection only, including scripts with top-level side effects."""
    path = Path(path)
    lines = text.splitlines()
    parts = path.parts
    phase = next((int(match.group(1)) for p in parts
                  if (match := re.fullmatch(r'(?:phase_)?(\d\d)_.+', p))), None)
    dependencies, functions, classes = [], 0, 0
    if path.suffix == '.py':
        tree = ast.parse(text, filename=path.as_posix())
        for node in ast.walk(tree):
            functions += isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            classes += isinstance(node, ast.ClassDef)
            if isinstance(node, ast.Import):
                dependencies.extend(alias.name for alias in node.names)
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                  and node.func.id == 'import_module' and node.args
                  and isinstance(node.args[0], ast.Constant)
                  and isinstance(node.args[0].value, str)):
                dependencies.append(node.args[0].value)
            elif isinstance(node, ast.ImportFrom):
                name = node.module or ''
                if node.level:
                    package = module_name(path).rsplit('.', 1)[0]
                    name = resolve_name('.'*node.level+name, package)
                if name:
                    dependencies.append(name)
                    dependencies.extend(name+'.'+a.name for a in node.names if a.name != '*')
    else:
        dependencies = re.findall(r'^\s*#include\s*[<"]([^>"]+)[>"]', text, flags=re.MULTILINE)
    is_test = path.name.startswith('test_') or 'tests' in parts
    if is_test:
        role = 'test'
    elif 'tex-examples' in parts:
        role = 'legacy_report_generator'
    elif phase and path.name in ACTIVE_PHASE_FILES.get(phase, set()):
        role = 'active_helper' if path.name == 'geometry.py' else 'active_pipeline'
    elif phase == 3:
        role = 'audit_script_with_top_level_execution' if path.name == 'audit_compact_sets.py' else 'audit'
    elif phase and path.name in COMPARISONS:
        role = 'comparison_or_controlled_experiment'
    elif phase:
        role = 'legacy_baseline'
    elif path.as_posix() in {BASE+n for n in ('common.py', 'run_pipeline.py', 'run_end_to_end.py')}:
        role = 'active_orchestration_or_shared'
    elif path.as_posix().startswith('python/gvd_uav/'):
        role = 'production_library_dependency_or_legacy'
    elif path.as_posix().startswith('cpp/'):
        role = 'native_engine'
    else:
        role = 'support_tool_or_other_experiment'
    return dict(path=path.as_posix(), phase=phase, role=role, language=EXTENSIONS[path.suffix],
                lines_total=len(lines), lines_nonblank=sum(bool(line.strip()) for line in lines),
                functions=functions if path.suffix == '.py' else None,
                classes=classes if path.suffix == '.py' else None, dependencies=sorted(set(dependencies)),
                related_tests=[], paper_coverage=COVERAGE.get(phase, 'Support/dependency; not standalone paper compliance'),
                normalized_text_sha256=hashlib.sha256(text.replace('\r\n', '\n').encode('utf-8')).hexdigest())


def link_tests(records):
    modules = {module_name(r['path']): r['path'] for r in records if r['language'] == 'Python'}
    graph = {r['path']: {modules[n] for n in r['dependencies'] if n in modules} for r in records}
    by_path = {r['path']: r for r in records}
    for test in (r for r in records if r['role'] == 'test'):
        seen, pending = set(), list(graph[test['path']])
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            pending.extend(graph.get(name, ()))
        for name in seen:
            by_path[name]['related_tests'].append(test['path'])
    # This auditor is loaded by runpy in its regression, not a static import.
    dynamic_test = BASE+'testing/code/test_phase_01_03.py'
    dynamic_source = BASE+'03_compact_sets/code/validate_phase_01_03.py'
    if dynamic_test in by_path and dynamic_source in by_path:
        by_path[dynamic_source]['related_tests'].append(dynamic_test)
    # Native bindings have no Python import edge to the C++ translation units.
    native_tests = {
        'polygon_convexity': ['tests/test_polygon_convexity.py', 'tests/test_convexity_fixtures.py'],
        'polygon_partition': ['tests/test_polygon_partition.py'],
        'generalized_voronoi': ['tests/test_voronoi_wrapper.py', 'tests/test_regions_then_voronoi.py',
                                'tests/test_real_image_components.py'],
        'bindings': ['tests/test_polygon_convexity.py', 'tests/test_polygon_partition.py',
                     'tests/test_voronoi_wrapper.py'],
    }
    for record in records:
        if record['path'].startswith('cpp/'):
            for stem, tests in native_tests.items():
                if stem in Path(record['path']).stem:
                    record['related_tests'].extend(p for p in tests if p in by_path)
    for record in records:
        record['related_tests'] = sorted(set(record['related_tests']))


def inventory(revision=None):
    if revision:
        names = git('ls-tree', '-r', '--name-only', '-z', revision).decode('utf-8').split('\0')
    else:
        names = git('ls-files', '-z', '--cached', '--others', '--exclude-standard').decode('utf-8').split('\0')
    records = []
    for name in sorted(set(names)):
        if not name or Path(name).suffix not in EXTENSIONS:
            continue
        if revision:
            text = git('show', f'{revision}:{name}').decode('utf-8-sig')
        else:
            path = long_path(ROOT/name)
            if not path.is_file():
                continue
            text = path.read_text(encoding='utf-8-sig')
        records.append(analyze_file(name, text))
    link_tests(records)
    return records


def totals(records):
    phases = []
    for phase in range(1, 9):
        rows = [r for r in records if r['phase'] == phase]
        code = [r for r in rows if (f'/{phase:02d}_' in r['path'] or f'/phase_{phase:02d}_' in r['path'])
                and '/code/' in r['path'] and '/testing/' not in r['path']]
        tests = [r for r in rows if r['role'] == 'test']
        phases.append(dict(phase=phase, code_files=len(code), code_lines=sum(r['lines_total'] for r in code),
                           test_files=len(tests), test_lines=sum(r['lines_total'] for r in tests)))
    return dict(source_files=len(records), physical_lines=sum(r['lines_total'] for r in records),
                nonblank_lines=sum(r['lines_nonblank'] for r in records),
                python_files=sum(r['language'] == 'Python' for r in records), phases=phases)


def export_audit(output, baseline='f2e4e5c'):
    before, after = inventory(baseline), inventory()
    run = long_path(output)
    run.mkdir(parents=True, exist_ok=False)
    for label, records in (('before', before), ('after', after)):
        write_json(run/f'inventory_{label}.json', dict(
            revision=baseline if label == 'before' else 'working tree including intended untracked source',
            summary=totals(records), files=records))
        with (run/f'inventory_{label}.csv').open('x', newline='', encoding='utf-8-sig') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows({k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v
                              for k, v in record.items()} for record in records)
    changes = []
    old = {r['path']: r for r in before}
    for r in after:
        prior = old.get(r['path'])
        if prior is None or prior['normalized_text_sha256'] != r['normalized_text_sha256']:
            changes.append(dict(path=r['path'], before_lines=prior['lines_total'] if prior else 0,
                                after_lines=r['lines_total'], added=prior is None))
    write_json(run/'summary.json', dict(baseline=baseline, before=totals(before), after=totals(after),
        changes=changes, counting='Physical splitlines; nonblank counts include comments/docstrings.',
        method='Git tracked + unignored new source; text/AST only; no audited module imports.',
        limitations=['Static import links plus explicit native/runpy test links are not measured test coverage.',
                     'C++ includes are inventoried; no C++ parser/complexity proof is claimed.',
                     'File-level phase coverage describes scope, not certification.',
                     'Ignored runs/builds/environments and archived .py.txt copies are excluded.']))
    lines = ['# Source inventory', '', f'Baseline: {baseline}.',
        f'Before: {len(before)} source files; {totals(before)["physical_lines"]} physical lines.',
        f'After: {len(after)} source files; {totals(after)["physical_lines"]} physical lines.', '',
        'Full imports, related tests and paper-scope notes: inventory_after.csv / inventory_after.json.',
        'Counts include comments, docstrings and blank lines; import links are not coverage measurements.',
        '', '| File | Phase | Role | Total lines | Nonblank |', '|---|---:|---|---:|---:|']
    lines += [f'| `{r["path"]}` | {r["phase"] or "-"} | {r["role"]} | {r["lines_total"]} | {r["lines_nonblank"]} |'
              for r in after]
    (run/'inventory.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    print(f'Audit: {run}; {len(before)} -> {len(after)} source files', flush=True)
    return run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', default='f2e4e5c')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args(argv)
    default = new_run_path(ROOT/'experiments/algo_1/testing/08_localization/runs/trials', 'run_source_audit')
    export_audit(args.out or default, args.baseline)


if __name__ == '__main__':
    main()
