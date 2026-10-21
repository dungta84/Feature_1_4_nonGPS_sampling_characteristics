"""Preprocessing interfaces exclude query positions and require explicit inputs."""
import csv
import json

import numpy as np
from PIL import Image
import pytest

from experiments.hcmut_v2_feature4.gallery_index import file_sha256
from experiments.hcmut_v2_feature4.query_metadata import FIELDS, inspect_metadata
from experiments.hcmut_v2_feature4 import prepare_query


def source_dataset(root, count=112):
    (root/'metadata').mkdir()
    (root/'queries').mkdir()
    image = root/'queries/source.png'
    Image.fromarray(np.arange(16*32*3, dtype=np.uint8).reshape(16, 32, 3)).save(image)
    rows = [dict(zip(FIELDS, [f'q_{i}', 'queries/source.png', '32', '16', '1',
                              '90', '8.38', '22', '123.1', '-90', '0', 'FC3411']),
                 latitude='10.77', longitude='106.66', easting_m='681320', northing_m='1191100',
                 output_sha256=file_sha256(image)) for i in range(count)]
    write_manifest(root, rows)
    return rows


def write_manifest(root, rows):
    with (root/'metadata/queries.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def test_metadata_evidence_is_invariant_to_query_positions(tmp_path):
    rows = source_dataset(tmp_path)
    before = inspect_metadata(tmp_path)
    for row in rows:
        row.update(latitude='-60', longitude='-100', easting_m='0', northing_m='0')
    write_manifest(tmp_path, rows)
    after = inspect_metadata(tmp_path)
    assert before == after
    assert not before['calibrated_gsd_available'] and not before['verified_grid_heading_available']
    for row in before['queries']:
        assert not {'latitude', 'longitude', 'easting_m', 'northing_m'} & set(row)


def test_query_preparation_cli_uses_explicit_calibration_without_feature_inference(tmp_path, monkeypatch):
    source_dataset(tmp_path, count=1)
    source = tmp_path/'queries/source.png'
    before = file_sha256(source)
    monkeypatch.setattr(prepare_query, 'RUNS', tmp_path/'outputs')
    assert prepare_query.main(['--dataset-root', str(tmp_path), '--query-id', 'q_0',
        '--source-gsd', '.1', '--grid-heading', '90', '--calibration-note', 'synthetic known geometry']) == 0
    run, = (tmp_path/'outputs').iterdir()
    report = json.loads((run/'preprocessing.json').read_text(encoding='utf-8'))
    assert report['source_sha256'] == before == file_sha256(source)
    assert report['frame']['source_gsd_m_per_px'] == .1
    assert report['frame']['heading_clockwise_from_grid_north_deg'] == 90
    assert report['query_gps_used'] is report['localization_run'] is report['features_extracted'] is False
    assert not (run/'database.npz').exists()
    with pytest.raises(SystemExit):
        prepare_query.main(['--dataset-root', str(tmp_path), '--query-id', 'q_0'])
