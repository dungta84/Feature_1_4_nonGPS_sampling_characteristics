"""Shared implementation for the crop, database and locate command-line tools."""
from dataclasses import asdict
from importlib import import_module
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageDraw

from experiments.algo_1.common import long_path, read_json, sha256, write_json
from experiments.algo_1.run_end_to_end import DEFAULTS, crop_rectangle, resolved_config
from experiments.algo_1.run_pipeline import run_pipeline
from gvd_uav.image_io import SegmentationParams

localization = import_module('experiments.algo_1.08_localization.code.run_algorithm_1')
evaluate_crop = import_module('experiments.algo_1.08_localization.code.evaluation').evaluate_crop
plot_localization = import_module('experiments.algo_1.08_localization.code.visualization').plot_localization
HERE = Path(__file__).resolve().parent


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
