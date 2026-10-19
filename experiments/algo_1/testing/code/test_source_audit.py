"""The inventory counts text and parses syntax without executing source modules."""
from experiments.algorithm_1.testing.code.audit_sources import analyze_file, link_tests, totals


def test_audit_does_not_execute_top_level_code_or_count_archival_text_as_python():
    row = analyze_file('experiments/algorithm_1/phase_03_compact_sets/code/audit_compact_sets.py',
                       'raise RuntimeError("must never execute")\n\n# comment\ndef f():\n    pass\n')
    assert row['lines_total'] == 5 and row['lines_nonblank'] == 4
    assert row['functions'] == 1 and row['role'] == 'audit_script_with_top_level_execution'
    assert 'restricted' in row['paper_coverage']


def test_relative_import_test_links_and_phase_code_totals():
    source = analyze_file('experiments/algorithm_1/phase_06_descriptor/code/descriptor.py',
                          'from .bins import assign_bins\ndef f(): pass\n')
    bins = analyze_file('experiments/algorithm_1/phase_06_descriptor/code/bins.py', 'def assign_bins(): pass\n')
    test = analyze_file('experiments/algorithm_1/phase_06_descriptor/tests/test_x.py',
                        'from experiments.algorithm_1.phase_06_descriptor.code.descriptor import f\n')
    records = [source, bins, test]
    link_tests(records)
    assert source['related_tests'] == bins['related_tests'] == [test['path']]
    count = totals(records)['phases'][5]
    assert count == dict(phase=6, code_files=2, code_lines=3, test_files=1, test_lines=1)


def test_cpp_include_inventory_is_not_a_python_import():
    record = analyze_file('cpp/polygon_partition.cpp', '#include "polygon_partition.h"\n#include <vector>\n')
    assert record['dependencies'] == ['polygon_partition.h', 'vector']
    assert record['language'] == 'C++' and record['role'] == 'native_engine'
