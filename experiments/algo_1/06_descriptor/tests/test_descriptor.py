import numpy as np
from importlib import import_module
import pytest

compute_integral_descriptor = import_module('experiments.algo_1.06_descriptor.code.descriptor').compute_integral_descriptor
descriptor_samples = import_module('experiments.algo_1.06_descriptor.code.descriptor').descriptor_samples
from experiments.algo_1.common import paper_example_fields


def test_empty_dimensions_dtype_and_concatenation():
    phi = np.zeros((7, 9))
    a, b, s = compute_integral_descriptor((4.5, 3.5), phi, phi)
    assert a.shape == b.shape == (64,) and s.shape == (128,)
    assert a.dtype == b.dtype == s.dtype == np.float64
    assert not s.any()
    np.testing.assert_array_equal(s[:64], a)
    np.testing.assert_array_equal(s[64:], b)


@pytest.mark.parametrize('constant', [0., 1., 2.75, -2.])
def test_constant_appearance_and_pixel_area(constant):
    phi = np.random.default_rng(4).random((19, 23))
    a, b, s = compute_integral_descriptor((12, 10), phi, np.full_like(phi, constant), pixel_area=.01)
    np.testing.assert_allclose(b, constant*a, rtol=1e-14, atol=1e-14)
    assert a.sum() == pytest.approx(phi.sum()*.01)
    np.testing.assert_array_equal(s, np.r_[a, b])


def test_single_soft_pixel_and_no_voronoi_or_mask():
    phi = np.zeros((5, 5))
    phi[1, 2] = .5  # (2.5,3.5), one pixel above candidate.
    g = np.full_like(phi, 3)
    a, b, s = compute_integral_descriptor((2.5, 2.5), phi, g, pixel_area=2)
    assert np.flatnonzero(a).tolist() == [4]
    assert a[4] == 1 and b[4] == 3
    assert s.sum() == 4


def test_exact_radii_and_center_in_integrals():
    phi = np.zeros((1, 162))
    phi[0, [0, 39, 40, 80, 120, 159, 160]] = 1
    a, b, _ = compute_integral_descriptor((.5, .5), phi, np.ones_like(phi))
    assert a[[0, 16, 32, 48]].tolist() == [2, 1, 1, 2]
    assert a.sum() == 6  # Radius 160 excluded.
    np.testing.assert_array_equal(a, b)


def test_cardinal_sector_boundaries_in_image_rows():
    phi = np.zeros((5, 5))
    phi[2, 3], phi[1, 2], phi[2, 1], phi[3, 2] = .1, .2, .3, .4
    a, _, _ = compute_integral_descriptor((2.5, 2.5), phi, np.ones_like(phi))
    np.testing.assert_allclose(a[[0, 4, 8, 12]], [.1, .2, .3, .4])
    assert np.count_nonzero(a) == 4


def scalar_oracle(center, phi, g, edges, sectors, area):
    # Independent scalar oracle: image -> world, interval membership, accumulation.
    out = np.zeros((2, (len(edges)-1)*sectors))
    for row in range(phi.shape[0]):
        for col in range(phi.shape[1]):
            dx, dy = col+.5-center[0], phi.shape[0]-row-.5-center[1]
            radius = np.hypot(dx, dy)
            angle = np.arctan2(dy, dx) % (2*np.pi)
            for ring in range(len(edges)-1):
                if edges[ring] <= radius < edges[ring+1]:
                    sector = min(int(angle/(2*np.pi/sectors)), sectors-1)
                    cell = ring*sectors+sector
                    out[0, cell] += phi[row, col]*area
                    out[1, cell] += g[row, col]*phi[row, col]*area
    return out


@pytest.mark.parametrize('center', [(0., 0.), (1.2, 2.8), (18.5, 12.5), (-1., 5.), (100., 100.)])
def test_clipped_fractional_and_outside_against_scalar_oracle(center):
    rng = np.random.default_rng(51)
    phi, g = rng.random((13, 19)), rng.random((13, 19))*5
    edges = [0, 1, 3.5, 6, 9]
    a, b, s = compute_integral_descriptor(center, phi, g, edges, 8, .25)
    assert a.dtype == b.dtype == s.dtype == np.float64
    np.testing.assert_allclose([a, b], scalar_oracle(center, phi, g, edges, 8, .25), atol=1e-14)


def test_roi_only_and_input_arrays_unchanged():
    phi = np.ones((100, 110), dtype=np.float32)
    g = phi.copy()
    phi[0, 0] = np.nan  # Outside the ROI: never read by this local API.
    before_phi, before_g = phi.copy(), g.copy()
    cells, _, _, n = descriptor_samples((50.5, 50.5), phi, g, [0, 2, 4], 4)
    assert n == 8 and len(cells) < 8*8
    compute_integral_descriptor((50.5, 50.5), phi, g, [0, 2, 4], 4)
    np.testing.assert_array_equal(phi, before_phi)
    np.testing.assert_array_equal(g, before_g)


@pytest.mark.parametrize('bad', [-.1, 1.1, np.nan, np.inf])
def test_invalid_occupancy_in_roi(bad):
    phi = np.ones((3, 3)); phi[1, 1] = bad
    with pytest.raises(ValueError):
        compute_integral_descriptor((1.5, 1.5), phi, np.ones_like(phi))


@pytest.mark.parametrize('area', [0, -1, np.inf, np.nan, True, [1]])
def test_invalid_area(area):
    with pytest.raises(ValueError):
        compute_integral_descriptor((1, 1), np.ones((3, 3)), np.ones((3, 3)), pixel_area=area)


def test_invalid_shapes_center_appearance():
    phi = np.ones((3, 3))
    for center, g in [((1, np.nan), phi), ((1,), phi), ((1, 1), np.ones((2, 3))),
                      ((1, 1), np.full((3, 3), np.inf))]:
        with pytest.raises(ValueError):
            compute_integral_descriptor(center, phi, g)


def test_explicit_rgb_fields_and_signed_arithmetic():
    rgb = np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255], [100, 120, 100]]], dtype=np.uint8)
    phi, g = paper_example_fields(rgb)
    np.testing.assert_allclose(phi, [[0, 1, 0, 35/87]])
    np.testing.assert_allclose(g[0, :3], [.299, .587, .114])
    assert phi.dtype == g.dtype == np.float64
