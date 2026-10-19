"""Shared case validation rejects invalid crops before any output is created."""
import json

import numpy as np
from PIL import Image
import pytest

from experiments.algo_1.common import read_json, write_json
from experiments.ref_query import common as workspace


def create_case(root, name='scene', size=(24, 20), crops=None):
    case = root/name
    case.mkdir(parents=True)
    rgb = np.random.default_rng(7).integers(0, 256, (size[1], size[0], 3), dtype=np.uint8)
    Image.fromarray(rgb).save(case/'reference.png')
    crops = crops or [dict(name='left', x0=1, y0=2, width=10, height=9),
                      dict(name='right', x0=12, y0=8, width=12, height=12)]
    (case/'config.json').write_text(json.dumps(dict(reference='reference.png', crops=crops)), encoding='utf-8')
    return case, rgb


@pytest.mark.parametrize('change', [
    lambda c: c['crops'].append(dict(c['crops'][0])),
    lambda c: c['crops'][1].update(name='LEFT'),
    lambda c: c['crops'][0].update(name='../escape'),
    lambda c: c['crops'][0].update(name='CON'),
    lambda c: c['crops'][0].update(width=0),
    lambda c: c['crops'][0].update(x0=-1),
    lambda c: c['crops'][0].update(x0=True),
    lambda c: c['crops'][0].update(width=2.5),
    lambda c: c['crops'][1].update(width=100),
    lambda c: c.update(parameters={'top_k': 0}),
    lambda c: c.update(parameters={'radius': -1}),
    lambda c: c.update(reference='../outside.png'),
])
def test_invalid_config_writes_nothing(tmp_path, change):
    case, _ = create_case(tmp_path)
    config = read_json(case/'config.json')
    change(config)
    write_json(case/'config.json', config)
    with pytest.raises((ValueError, FileNotFoundError)):
        workspace.load_case(case)
    assert not (case/'output').exists()
    assert not (case/'crops').exists()
