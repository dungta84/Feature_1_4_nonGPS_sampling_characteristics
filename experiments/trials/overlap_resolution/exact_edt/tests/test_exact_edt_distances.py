import numpy as np
import pytest

from experiments.trials.overlap_resolution.exact_edt.implementation import distance_map


@pytest.mark.parametrize("seed",range(10))
def test_edt_against_brute_force_euclidean(seed):
    rng=np.random.default_rng(seed)
    seeds=rng.random((5+seed%3,7))<.2; seeds[0,0]=True
    locations=np.argwhere(seeds)
    expected=np.empty(seeds.shape)
    for index in np.ndindex(seeds.shape):
        expected[index]=np.sqrt(np.min(np.sum((locations-np.asarray(index))**2,axis=1)))
    distances,counters=distance_map(seeds)
    np.testing.assert_allclose(distances,expected,rtol=0,atol=1e-12)
    assert counters["edt_calls"]==1


@pytest.mark.parametrize("shape",[(1,1),(1,9),(9,1),(3,3)])
def test_edt_border_and_all_seed_cases(shape):
    assert np.all(distance_map(np.ones(shape,bool))[0]==0)


def test_edt_diagonal_distance_is_not_manhattan():
    seeds=np.zeros((3,3),bool); seeds[0,0]=True
    assert distance_map(seeds)[0][2,2]==pytest.approx(np.sqrt(8))


@pytest.mark.parametrize("seeds",[np.zeros((3,3)),np.ones(3)])
def test_edt_rejects_invalid_seed_mask(seeds):
    with pytest.raises(ValueError): distance_map(seeds)
