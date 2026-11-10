import json

import numpy as np
from PIL import Image

from core.common import read_json
from experiments.rung_sac import build_database
from experiments.rung_sac.build_database import ROOT, build


def reference_png(path, size=220):
    """A georeferenced RGBA crop of the Can Gio example at about 0.20 m per pixel."""
    with Image.open(ROOT / 'examples/rung-ngap-man-can-gio-viviu-14.jpg') as source:
        image = source.convert('RGBA').crop((300, 400, 300 + size, 400 + size))
    tags = Image.Exif()
    tags[33550] = (1.8e-6, 1.8e-6, 0.0)
    tags[33922] = (0.0, 0.0, 0.0, 106.9, 10.4, 0.0)
    tags[34735] = (1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, 1, 2048, 0, 1, 4326)
    image.save(path, exif=tags)
    return path


def config(folder, tau, radius):
    path = folder / f'tau_s_{tau}px_R_{radius}px' / 'config.json'
    path.parent.mkdir()
    path.write_text(json.dumps(dict(tau_s_px=tau, radius_px=radius)), encoding='utf-8')
    return path


def test_reused_raw_vertices_give_identical_database(tmp_path, monkeypatch):
    reference = reference_png(tmp_path / 'reference.png')
    runs = tmp_path / 'runs'
    first = read_json(build(reference, config(tmp_path, 20, 20), runs) / 'summary.json')

    def forbidden(*args, **kwargs):
        raise AssertionError('GVD search must not run when raw vertices are cached')
    monkeypatch.setattr(build_database.gvd, 'union_candidates', forbidden)
    second = read_json(build(reference, tmp_path / 'tau_s_20px_R_20px/config.json', runs) / 'summary.json')
    other = read_json(build(reference, config(tmp_path, 40, 20), runs) / 'summary.json')

    assert (first['raw_vertices_reused'], second['raw_vertices_reused'], other['raw_vertices_reused']) == (False, True, True)
    assert second['artifact_sha256'] == first['artifact_sha256']
    for key in ('canopy_hull_count', 'raw_vertex_count', 'passes', 'supported_vertex_count', 'descriptor_count'):
        assert second[key] == first[key]
    assert other['raw_vertex_count'] == first['raw_vertex_count']
    assert other['descriptor_count'] <= first['descriptor_count']


def test_changed_reference_recomputes_raw_vertices(tmp_path):
    runs = tmp_path / 'runs'
    build(reference_png(tmp_path / 'a.png'), config(tmp_path, 20, 20), runs)
    changed = reference_png(tmp_path / 'b.png', size=200)
    summary = read_json(build(changed, tmp_path / 'tau_s_20px_R_20px/config.json', runs) / 'summary.json')
    assert not summary['raw_vertices_reused']
    assert len(list((runs / 'raw_vertices').glob('*.json'))) == 2
