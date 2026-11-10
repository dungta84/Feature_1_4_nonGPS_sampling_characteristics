import heapq

import numpy as np
import pytest

from experiments.trials.overlap_resolution.multi_source_bfs.implementation import distance_map


def oracle(seeds):
    # Independent Dijkstra with a heap, rather than the implementation's FIFO queue.
    distances=np.full(seeds.shape,np.inf)
    heap=[]
    for row,col in np.argwhere(seeds):
        distances[row,col]=0; heapq.heappush(heap,(0,int(row),int(col)))
    while heap:
        d,row,col=heapq.heappop(heap)
        if d!=distances[row,col]: continue
        for rr,cc in ((row-1,col),(row+1,col),(row,col-1),(row,col+1)):
            if 0<=rr<seeds.shape[0] and 0<=cc<seeds.shape[1] and d+1<distances[rr,cc]:
                distances[rr,cc]=d+1; heapq.heappush(heap,(d+1,rr,cc))
    return distances


@pytest.mark.parametrize("seed",range(10))
def test_bfs_against_independent_shortest_paths(seed):
    rng=np.random.default_rng(seed)
    seeds=rng.random((5+seed%3,7))<.2; seeds[0,0]=True
    distances,counters=distance_map(seeds)
    assert np.array_equal(distances,oracle(seeds))
    assert counters["queue_pushes"]==seeds.size
    h,w=seeds.shape
    assert counters["neighbor_checks"]==2*((h-1)*w+(w-1)*h)


@pytest.mark.parametrize("shape",[(1,1),(1,9),(9,1),(3,3)])
def test_bfs_border_and_all_seed_cases(shape):
    seeds=np.ones(shape,bool)
    assert np.all(distance_map(seeds)[0]==0)
    seeds[:]=False; seeds[-1,-1]=True
    assert np.array_equal(distance_map(seeds)[0],oracle(seeds))


@pytest.mark.parametrize("seeds",[np.zeros((3,3)),np.ones(3)])
def test_bfs_rejects_invalid_seed_mask(seeds):
    with pytest.raises(ValueError): distance_map(seeds)
