"""Locate a saved or external RGB crop against an existing reference database."""
import argparse
from pathlib import Path
import shutil

from PIL import Image

from experiments.algo_1.common import new_run_path, long_path, read_json, write_json, sha256, descriptor_config
from experiments.reference_query_workspace.run import (
    HERE, safe_name, contained, load_case, localization, without_reference, manifest,
)


def locate_crop(case, database_run, *, crop=None, crop_run='run', query=None,
                name='external', ground_truth=None, evaluate=False):
    spec = load_case(case, validate_crops=False)
    if (crop is None) == (query is None):
        raise ValueError('Choose one named --crop or external --query')
    if evaluate and (crop is None or ground_truth is not None):
        raise ValueError('--evaluate requires a named crop and cannot be combined with --ground-truth')
    database_folder = contained(spec['case'], f'database/{safe_name(database_run)}')
    report = read_json(database_folder/'summary.json')
    if report.get('schema') != 'workspace_reference_database_v1' or report['status'] not in ('ready', 'no_reference_candidates'):
        raise ValueError('Database run is incomplete or unsupported')
    parameters = report['parameters']
    if report['descriptor_config'] != descriptor_config(parameters['tau_s'], parameters['radius']):
        raise ValueError('Database descriptor configuration mismatch')
    if sha256(spec['reference']) != report['source_reference_sha256']:
        raise ValueError('Current reference differs from the database source; rebuild the database')
    reference = long_path(database_folder/'input/reference.png')
    if sha256(reference) != report['normalized_reference_sha256']:
        raise ValueError('Database reference snapshot was modified')
    if crop is not None:
        safe_name(crop)
        source = contained(spec['case'], f'crops/{crop}/input/{safe_name(crop_run)}')
        crop_metadata = read_json(source/'metadata.json')
        query = long_path(source/'query.png')
        if (crop_metadata['source_reference_sha256'] != report['source_reference_sha256']
                or crop_metadata['normalized_reference_sha256'] != report['normalized_reference_sha256']):
            raise ValueError('Crop and database were created from different references')
        if sha256(query) != crop_metadata['query_sha256']:
            raise ValueError('Saved crop bytes were modified')
        if evaluate:
            ground_truth = source/'ground_truth.json'
        parent = contained(spec['case'], f'crops/{crop}/output')
    else:
        query = long_path(query)
        parent = contained(spec['case'], f'queries/{safe_name(name)}/output')
    with Image.open(query) as image:
        size = list(image.size)
    if any(q > r for q, r in zip(size, report['reference_size_wh'])):
        raise ValueError('A same-scale crop cannot be larger than its reference')
    if ground_truth is not None:
        # Check the location only; evaluation opens the contents AFTER prediction.
        ground_truth = long_path(ground_truth)
        if not ground_truth.is_file():
            raise FileNotFoundError(ground_truth)
    destination = new_run_path(parent, 'run')
    folder = long_path(destination)
    folder.mkdir(parents=True, exist_ok=False)
    query_hash = sha256(query)
    if report['status'] == 'ready':
        pipeline = localization.run_localization(database=database_folder/'descriptors', query=query,
            ground_truth=ground_truth, lambda_g=parameters['lambda_g'], lambda_a=parameters['lambda_a'],
            gsd=parameters['gsd'], tau_s=parameters['tau_s'], top_k=parameters['top_k'], output=folder/'pipeline')
        result = read_json(pipeline/'summary.json')
    else:
        result = without_reference(query, reference, ground_truth, folder/'pipeline', parameters)
    if ground_truth is not None:
        (folder/'evaluation').mkdir()
        shutil.copyfile(ground_truth, folder/'evaluation/ground_truth.json')
    if sha256(query) != query_hash:
        raise ValueError('Query changed during localization')
    result.update(database_run=database_run, database_path=str(database_folder),
                  query_source=str(query), query_sha256=query_hash, query_size_wh=size,
                  reference_size_wh=report['reference_size_wh'], database_rebuilt=False)
    write_json(folder/'summary.json', result)
    manifest(folder)
    print(f'Localization: {destination}\nStatus: {result["status"]}', flush=True)
    if result.get('prediction'):
        print('Predicted center (upper-left pixels):',
              result['prediction']['image_center_extension']['reference_px_upper_left'], flush=True)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', required=True)
    parser.add_argument('--cases-root', type=Path, default=HERE/'cases')
    parser.add_argument('--database-run', required=True, help='explicit database run name, e.g. run or run_2')
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--crop', help='named crop previously exported with crop.py')
    source.add_argument('--query', type=Path, help='external RGB crop')
    parser.add_argument('--crop-run', default='run')
    parser.add_argument('--name', default='external', help='output name for an external query')
    parser.add_argument('--evaluate', action='store_true', help='evaluate a named crop using its saved ground truth')
    parser.add_argument('--ground-truth', type=Path, help='optional evaluation-only JSON')
    args = parser.parse_args(argv)
    try:
        case = contained(args.cases_root.resolve(), safe_name(args.case))
        folder = locate_crop(case, args.database_run, crop=args.crop, crop_run=args.crop_run,
            query=args.query, name=args.name, ground_truth=args.ground_truth, evaluate=args.evaluate)
    except (ValueError, TypeError, OSError, KeyError) as exc:
        parser.error(str(exc))
    return 0 if read_json(folder/'summary.json')['status'] == 'matched' else 2


if __name__ == '__main__':
    raise SystemExit(main())
