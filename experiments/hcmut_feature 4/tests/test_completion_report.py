"""Diagnostic summary validates inputs and cannot escape run identifiers."""
from importlib import import_module

import numpy as np
import pytest

completion = import_module('experiments.hcmut_feature 4.src.completion')


def test_diagnostic_quantiles_match_numpy():
    values = [0., 1e-12, 2e-10, 4e-9, 9e-8]
    result = completion.statistics(values)
    assert result['count'] == 5
    assert result['min'] == min(values) and result['max'] == max(values)
    assert result['median'] == np.median(values)
    assert result['p90'] == np.percentile(values, 90)


@pytest.mark.parametrize('values', [[], [1., float('nan')], [float('inf')]])
def test_nonfinite_diagnostics_are_rejected(values):
    with pytest.raises(ValueError, match='finite'):
        completion.statistics(values)


def test_unsafe_inspection_id_rejected_before_opening_or_writing_artifacts():
    with pytest.raises(ValueError, match='Unsafe'):
        completion.inspect('../../experiments', 'tests_02be5f3bbe')
