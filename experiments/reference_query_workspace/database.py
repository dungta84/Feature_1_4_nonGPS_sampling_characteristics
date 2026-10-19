"""Build a persistent reference descriptor database without processing any crop."""
import argparse
from pathlib import Path
import shutil

from PIL import Image

from experiments.algo_1.common import new_run_path, long_path, read_json, write_json, sha256, descriptor_config
from experiments.reference_query_workspace.run import (
    HERE, safe_name, contained, load_case, pipeline_config, descriptor_folder, run_pipeline, manifest,
)


def build_database(case):
    spec = load_case(case, validate_crops=False)
    parameters = spec['parameters']
    destination = new_run_path(contained(spec['case'], 'database'), 'run')
    folder = long_path(destination)
    (folder/'input').mkdir(parents=True, exist_ok=False)
    reference = folder/'input/reference.png'
    with Image.open(long_path(spec['reference'])) as source:
        source.convert('RGB').save(reference)
    pipeline = run_pipeline(pipeline_config(reference, parameters), output=folder/'pipeline')
    descriptors = descriptor_folder(pipeline, parameters)
    count = read_json(descriptors/'metadata.json')['retained_candidate_count']
    if count:
        shutil.copytree(descriptors/'database', folder/'descriptors')
    if sha256(spec['reference']) != spec['input_sha256'][str(spec['reference'])]:
        raise ValueError('Reference changed while building database')
    report = dict(schema='workspace_reference_database_v1', status='ready' if count else 'no_reference_candidates',
                  parameters=parameters, reference_size_wh=spec['reference_size_wh'], count=count,
                  source_reference_sha256=sha256(spec['reference']), normalized_reference_sha256=sha256(reference),
                  descriptor_config=descriptor_config(parameters['tau_s'], parameters['radius']),
                  radial_rings=4, angular_sectors=16, angular_sector_degrees=22.5,
                  cells=64, descriptor_dimension=128, normalized=False,
                  database='descriptors' if count else None, reference='input/reference.png')
    write_json(folder/'summary.json', report)
    manifest(folder)
    print(f'Database run: {destination}\nStatus: {report["status"]}; descriptors: {count}', flush=True)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', required=True)
    parser.add_argument('--cases-root', type=Path, default=HERE/'cases')
    args = parser.parse_args(argv)
    try:
        case = contained(args.cases_root.resolve(), safe_name(args.case))
        folder = build_database(case)
    except (ValueError, TypeError, OSError) as exc:
        parser.error(str(exc))
    return 0 if read_json(folder/'summary.json')['status'] == 'ready' else 2


if __name__ == '__main__':
    raise SystemExit(main())
