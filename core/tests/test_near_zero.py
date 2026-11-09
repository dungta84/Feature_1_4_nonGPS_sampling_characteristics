import numpy as np

from core.run_descriptor import NEAR_ZERO_FRACTION, near_zero


def test_near_zero_drops_zero_and_tiny_vegetation_mass_only():
    radius = 10.0
    limit = NEAR_ZERO_FRACTION * np.pi * radius**2
    geom = np.zeros((3, 64))
    geom[1, 0] = 0.5 * limit
    geom[2, 3] = 2.0 * limit
    assert near_zero(geom, radius).tolist() == [True, True, False]
    assert near_zero(geom, radius, fraction=0).tolist() == [True, False, False]
