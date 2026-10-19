"""Run one reference database against independently detected, named RGB crops."""
import argparse
import csv
from dataclasses import asdict
from importlib import import_module
from pathlib import Path
import re
import shutil
import sys
import traceback

import numpy as np
from PIL import Image, ImageDraw

from experiments.algo_1.common import long_path, read_json, sha256, write_json
from experiments.algo_1.run_end_to_end import DEFAULTS, crop_rectangle, resolved_config
from experiments.algo_1.run_pipeline import run_pipeline
from gvd_uav.image_io import SegmentationParams, generate_query

localization = import_module('experiments.algo_1.08_localization.code.run_algorithm_1')
evaluate_crop = import_module('experiments.algo_1.08_localization.code.evaluation').evaluate_crop
plot_localization = import_module('experiments.algo_1.08_localization.code.visualization').plot_localization
HERE = Path(__file__).resolve().parent
CSV_COLUMNS = ['name', 'status', 'x0', 'y0', 'width', 'height', 'center_x', 'center_y',
               'predicted_center_x_px', 'predicted_center_y_px', 'candidate_reference_x_px',
               'candidate_reference_y_px', 'image_center_error_px', 'candidate_error_px', 'error', 'output']


def safe_name(name):
    if (not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', name)
            or name.upper() in {'CON', 'PRN', 'AUX', 'NUL',
                                *(f'COM{i}' for i in range(1, 10)),
                                *(f'LPT{i}' for i in range(1, 10))}):
        raise ValueError('Names must contain only letters, digits, underscore or hyphen, and be valid on Windows')
    return name


def contained(case, relative):
    path = (case/relative).resolve()
    if not path.is_relative_to(case) or path == case:
        raise ValueError(f'Path escapes case: {relative}')
    return path


def load_case(case, *, validate_crops=True):
    """Validate reference/parameters and optionally all crops before creating output."""
    case = Path(case).resolve(strict=True)
    config_path = contained(case, 'config.json')
    config = read_json(config_path)
    if not isinstance(config, dict) or set(config)-{'reference', 'parameters', 'crops'}:
        raise ValueError('Config accepts reference, parameters and crops only')
    image_name = config.get('reference')
    if not isinstance(image_name, str) or not image_name or Path(image_name).is_absolute():
        raise ValueError('reference must be a relative image path inside the case')
    reference = contained(case, image_name)
    if reference.is_relative_to(case/'output') or reference.is_relative_to(case/'crops'):
        raise ValueError('reference must be outside generated output and crops folders')
    protected = {str(p): sha256(p) for p in (reference, config_path)}
    with Image.open(long_path(reference)) as image:
        size = list(image.size)
        mode = image.mode
    crops = config.get('crops') if validate_crops else []
    if not isinstance(crops, list) or (validate_crops and not crops):
        raise ValueError('crops must be a nonempty list')
    names = set()
    for crop in crops:
        if not isinstance(crop, dict) or set(crop) != {'name', 'x0', 'y0', 'width', 'height'}:
            raise ValueError('Each crop requires name, x0, y0, width, height')
        name = safe_name(crop['name'])
        if name.casefold() in names:
            raise ValueError(f'Duplicate crop name: {name}')
        names.add(name.casefold())
        values = [crop[k] for k in ('x0', 'y0', 'width', 'height')]
        if any(isinstance(value, bool) or not isinstance(value, int) for value in values):
            raise ValueError('Crop coordinates and dimensions must be integers, not booleans')
        crop_rectangle(size, crop=values)
        contained(case, f'crops/{name}/output')
    contained(case, 'output')
    parameters = config.get('parameters', {})
    if not isinstance(parameters, dict) or set(parameters)-set(DEFAULTS):
        raise ValueError(f'parameters accepts {sorted(DEFAULTS)} only')
    validated = resolved_config(dict(parameters, reference=str(reference),
                                     crop=[crops[0][k] for k in ('x0', 'y0', 'width', 'height')] if crops else [0, 0, 1, 1]))
    return dict(case=case, reference=reference, reference_size_wh=size, reference_mode=mode,
                parameters={k: validated[k] for k in DEFAULTS}, crops=crops, input_sha256=protected)


def reserve_run(case, crops):
    """Reserve one shared run name across reference and all crop output folders."""
    number = 1
    while True:
        name = 'run' if number == 1 else f'run_{number}'
        paths = [contained(case, f'output/{name}')]
        paths += [contained(case, f'crops/{c["name"]}/output/{name}') for c in crops]
        if not any(p.exists() for p in paths):
            try:
                long_path(paths[0]).mkdir(parents=True, exist_ok=False)
                return name, paths[0]
            except FileExistsError:
                pass
        number += 1


def draw_locations(reference, crops, destination):
    with Image.open(long_path(reference)) as source:
        image = source.convert('RGB')
    draw = ImageDraw.Draw(image)
    colors = ('#e63946', '#0077b6', '#2a9d8f', '#f77f00', '#8338ec')
    labels = []
    for index, crop in enumerate(crops):
        x, y, w, h = (crop[k] for k in ('x0', 'y0', 'width', 'height'))
        color = colors[index % len(colors)]
        draw.rectangle((x, y, x+w-1, y+h-1), outline=color, width=2)
        labels.append((color, f'{crop["name"]}: x0={x}, y0={y}, width={w}, height={h} px'))
    # Keep labels outside the reference so nearby/overlapping crops stay readable.
    legend_width = max(draw.textbbox((0, 0), label)[2]+32 for _, label in labels)
    canvas = Image.new('RGB', (max(image.width, legend_width), image.height+18*len(labels)+16), 'white')
    canvas.paste(image, (0, 0))
    legend = ImageDraw.Draw(canvas)
    for index, (color, label) in enumerate(labels):
        y = image.height+8+index*18
        legend.rectangle((8, y+2, 18, y+12), fill=color)
        legend.text((24, y), label, fill='black')
    destination = long_path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(destination)


def pipeline_config(image, parameters):
    return dict(image=str(image), tau_values_px=[parameters['tau_s']], radii_px=[parameters['radius']],
                gsd_m_per_px=parameters['gsd'], figures=True, audit=True,
                segmentation=asdict(SegmentationParams(veg_feature='lab', region_mode='crowns')))


def descriptor_folder(pipeline, parameters):
    return long_path(pipeline)/f'06_descriptor/tau_{parameters["tau_s"]:g}/R_{parameters["radius"]:g}'


def without_reference(query, reference, truth, output, parameters):
    """Still detect/query-describe independently when no reference database exists."""
    pipeline = run_pipeline(pipeline_config(query, parameters), output=output)
    with np.load(descriptor_folder(pipeline, parameters)/'descriptors.npz', allow_pickle=False) as saved:
        arrays = {key: saved[key] for key in ('candidate_ids', 'centers_px')}
    status = 'no_reference_candidates'
    write_json(pipeline/'prediction.json', dict(status=status, prediction=None))
    with Image.open(query) as image:
        query_rgb = np.asarray(image.convert('RGB'))
    with Image.open(reference) as image:
        reference_rgb = np.asarray(image.convert('RGB'))
    evaluation = evaluate_crop(None, read_json(truth) if truth is not None else None, list(query_rgb.shape[1::-1]), list(reference_rgb.shape[1::-1]))
    empty = dict(candidate_ids=np.empty(0, dtype=np.int64), centers_px=np.empty((0, 2)))
    (pipeline/'figures').mkdir()
    plot_localization(reference_rgb, query_rgb, arrays, empty, dict(status=status), None,
                      evaluation, pipeline/'figures/localization.png')
    result = dict(status=status, prediction=None, evaluation=evaluation, query_count=len(arrays['candidate_ids']),
                  ground_truth_used_for_inference=False, reference_centers_used_for_query_detection=False)
    write_json(pipeline/'localization_summary.json', result)
    return result


def manifest(folder):
    folder = long_path(folder)
    write_json(folder/'manifest.json', dict(files={p.relative_to(folder).as_posix(): sha256(p)
               for p in sorted(folder.rglob('*')) if p.is_file() and p != folder/'manifest.json'}))


def summary_row(crop, output, result):
    prediction = result.get('prediction')
    center = prediction['image_center_extension']['reference_px_upper_left'] if prediction else [None, None]
    candidate = prediction['candidate']['reference_px_upper_left'] if prediction else [None, None]
    evaluation = result.get('evaluation', {})
    return dict(crop, center_x=crop['x0']+crop['width']/2, center_y=crop['y0']+crop['height']/2,
                status=result['status'], predicted_center_x_px=center[0], predicted_center_y_px=center[1],
                candidate_reference_x_px=candidate[0], candidate_reference_y_px=candidate[1],
                image_center_error_px=evaluation.get('image_center_error_px'),
                candidate_error_px=evaluation.get('candidate_error_px'), error=result.get('error', ''), output=output)


def run_validated(spec, *, prepare_only=False):
    case, crops, parameters = spec['case'], spec['crops'], spec['parameters']
    if any(sha256(path) != digest for path, digest in spec['input_sha256'].items()):
        raise ValueError('Case inputs changed after validation')
    name, destination = reserve_run(case, crops)
    run = long_path(destination)
    (run/'input').mkdir()
    reference = run/'input/reference.png'
    with Image.open(long_path(spec['reference'])) as image:
        image.convert('RGB').save(reference)
    write_json(run/'config.json', dict(reference=str(spec['reference']), parameters=parameters, crops=crops,
               reference_size_wh=spec['reference_size_wh'], reference_mode=spec['reference_mode'],
               conversion='RGB PNG; no resize or rotation', gsd_assumed=True))
    write_json(run/'command.json', dict(interpreter=sys.executable, argv=sys.argv))
    draw_locations(reference, crops, run/'figures/crops_overview.png')
    rows, crop_manifests = [], {}
    reference_error, reference_count, database = None, None, None
    if not prepare_only:
        try:
            pipeline = run_pipeline(pipeline_config(reference, parameters), output=run/'reference')
            descriptors = descriptor_folder(pipeline, parameters)
            reference_count = read_json(descriptors/'metadata.json')['retained_candidate_count']
            if reference_count:
                database = descriptors/'database'
        except Exception as exc:
            reference_error = f'{type(exc).__name__}: {exc}'
            (run/'reference_error.txt').write_text(traceback.format_exc(), encoding='utf-8')
    for crop in crops:
        crop_path = contained(case, f'crops/{crop["name"]}/output/{name}')
        folder = long_path(crop_path)
        folder.mkdir(parents=True, exist_ok=False)
        result = dict(status='prepared', prediction=None, evaluation={'status': 'not_run'})
        try:
            query = folder/'input/query.png'
            generate_query(reference, *(crop[k] for k in ('x0', 'y0', 'width', 'height')), query)
            (folder/'evaluation').mkdir()
            truth = folder/'evaluation/ground_truth.json'
            shutil.move(str(query.with_suffix('.json')), str(truth))
            draw_locations(reference, [crop], folder/'figures/crop_location.png')
            if not prepare_only:
                if reference_error:
                    result = dict(status='reference_error', error=reference_error, prediction=None)
                elif database is None:
                    result = without_reference(query, reference, truth, folder/'pipeline', parameters)
                else:
                    pipeline = localization.run_localization(database=database, query=query, ground_truth=truth,
                        lambda_g=parameters['lambda_g'], lambda_a=parameters['lambda_a'], gsd=parameters['gsd'],
                        tau_s=parameters['tau_s'], top_k=parameters['top_k'], output=folder/'pipeline')
                    result = read_json(pipeline/'summary.json')
            summary = dict(name=crop['name'], reference_size_wh=spec['reference_size_wh'],
                           query_size_wh=[crop['width'], crop['height']], crop=crop, **result)
        except Exception as exc:
            result = dict(status='error', error=f'{type(exc).__name__}: {exc}', prediction=None)
            summary = dict(name=crop['name'], crop=crop, **result)
            (folder/'error.txt').write_text(traceback.format_exc(), encoding='utf-8')
        write_json(folder/'summary.json', summary)
        manifest(folder)
        relative = crop_path.relative_to(case).as_posix()
        crop_manifests[relative+'/manifest.json'] = sha256(folder/'manifest.json')
        rows.append(summary_row(crop, relative, result))
        print(f'{case.name}/{crop["name"]}: {result["status"]}', flush=True)
    inputs_unchanged = all(sha256(path) == digest for path, digest in spec['input_sha256'].items())
    errors = reference_error is not None or not inputs_unchanged or any(r['status'] in ('error', 'reference_error') for r in rows)
    status = ('error' if errors else 'prepared' if prepare_only else
              'completed' if all(r['status'] == 'matched' for r in rows) else 'completed_with_unmatched')
    report = dict(schema='reference_crop_workspace_v1', case=case.name, run=name, status=status,
                  output=destination.relative_to(case).as_posix(), prepare_only=prepare_only,
                  reference_size_wh=spec['reference_size_wh'], reference_count=reference_count,
                  parameters=parameters, reference_error=reference_error,
                  coordinate_system='pixel edges; upper-left origin; +x right; +y down',
                  georeferenced=False, same_scale=True, relative_rotation_degrees=0,
                  ground_truth_used_for_inference=False, flight_accuracy_established=False,
                  input_sha256=spec['input_sha256'], inputs_unchanged=inputs_unchanged,
                  crop_manifests=crop_manifests, crops=rows)
    write_json(run/'summary.json', report)
    with (run/'summary.csv').open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    (run/'summary.md').write_text(
        f'# {case.name} / {name}\n\nStatus: {status}\n\n'
        'Coordinates: pixel edges, upper-left origin, +x right, +y down.\n'
        'See summary.csv and summary.json for each crop position, prediction and error.\n'
        'figures/crops_overview.png shows all configured rectangles.\n'
        'Each crop output has its input/query.png, evaluation/ground_truth.json, summary.json and pipeline/.\n'
        'Same-source, same-scale crops; these results do not establish flight accuracy.\n', encoding='utf-8')
    manifest(run)
    print(f'Case output: {destination}', flush=True)
    return report


def run_case(case, *, prepare_only=False):
    return run_validated(load_case(case), prepare_only=prepare_only)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--case', help='case folder name')
    selection.add_argument('--all', action='store_true', help='run all case folders with config.json')
    parser.add_argument('--cases-root', type=Path, default=HERE/'cases')
    parser.add_argument('--prepare-only', action='store_true', help='create crops and position reports without inference')
    args = parser.parse_args(argv)
    root = args.cases_root.resolve()
    try:
        if args.case:
            cases = [contained(root, safe_name(args.case))]
        else:
            cases = sorted(contained(root, safe_name(p.name)) for p in root.iterdir()
                           if p.is_dir() and (p/'config.json').is_file())
            if not cases:
                raise ValueError('No cases containing config.json found')
        specs = [load_case(case) for case in cases]
    except (ValueError, OSError, TypeError) as exc:
        parser.error(str(exc))
    code = 0
    for spec in specs:
        try:
            report = run_validated(spec, prepare_only=args.prepare_only)
            if report['status'] == 'error':
                code = 1
            elif report['status'] == 'completed_with_unmatched' and code == 0:
                code = 2
        except Exception as exc:
            print(f'{spec["case"].name}: {type(exc).__name__}: {exc}', file=sys.stderr)
            code = 1
    return code


if __name__ == '__main__':
    raise SystemExit(main())
