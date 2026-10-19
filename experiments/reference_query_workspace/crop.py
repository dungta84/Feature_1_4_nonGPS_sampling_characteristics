"""Export a named, lossless crop and its evaluation-only ground truth."""
import argparse
from pathlib import Path
from PIL import Image

from experiments.algo_1.common import new_run_path, long_path, sha256, write_json
from experiments.algo_1.run_end_to_end import crop_rectangle
from experiments.reference_query_workspace.run import (
    HERE, safe_name, contained, load_case, draw_locations, manifest,
)
from gvd_uav.image_io import generate_query


def export_crop(case, name, x0, y0, width, height):
    spec = load_case(case, validate_crops=False)
    safe_name(name)
    rect = [x0, y0, width, height]
    if any(isinstance(v, bool) or not isinstance(v, int) for v in rect):
        raise ValueError('Crop coordinates and dimensions must be integer pixels')
    crop_rectangle(spec['reference_size_wh'], crop=rect)
    parent = contained(spec['case'], f'crops/{name}/input')
    destination = new_run_path(parent, 'run')
    folder = long_path(destination)
    folder.mkdir(parents=True, exist_ok=False)
    # Normalize exactly like the reference pipeline; preserve the source file.
    reference = folder/'reference.png'
    with Image.open(long_path(spec['reference'])) as source:
        source.convert('RGB').save(reference)
    query = folder/'query.png'
    generate_query(reference, *rect, query)
    query.with_suffix('.json').rename(folder/'ground_truth.json')
    draw_locations(reference, [dict(name=name, x0=x0, y0=y0, width=width, height=height)],
                   folder/'crop_location.png')
    if sha256(spec['reference']) != spec['input_sha256'][str(spec['reference'])]:
        raise ValueError('Reference changed while exporting crop')
    metadata = dict(name=name, run=destination.name, query_size_wh=[width, height],
                    reference_size_wh=spec['reference_size_wh'],
                    source_reference_sha256=sha256(spec['reference']),
                    normalized_reference_sha256=sha256(reference), query_sha256=sha256(query),
                    conversion='RGB PNG; no resize or rotation', ground_truth='ground_truth.json',
                    coordinate_units='pixels', coordinate_origin='upper-left; +x right; +y down')
    write_json(folder/'metadata.json', metadata)
    manifest(folder)
    print(f'Crop: {query}\nSize: {width} x {height} px\nGround truth: {folder/"ground_truth.json"}', flush=True)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', required=True)
    parser.add_argument('--cases-root', type=Path, default=HERE/'cases')
    parser.add_argument('--from-config', action='store_true', help='export every configured crop')
    parser.add_argument('--name')
    for key in ('x0', 'y0', 'width', 'height'):
        parser.add_argument('--'+key, type=int)
    args = parser.parse_args(argv)
    try:
        case = contained(args.cases_root.resolve(), safe_name(args.case))
        values = [args.name, args.x0, args.y0, args.width, args.height]
        if args.from_config:
            if any(v is not None for v in values):
                raise ValueError('--from-config cannot be combined with crop coordinates or --name')
            spec = load_case(case)
            for c in spec['crops']:
                export_crop(case, *(c[k] for k in ('name', 'x0', 'y0', 'width', 'height')))
        else:
            if any(v is None for v in values):
                raise ValueError('Provide --name --x0 --y0 --width --height, or --from-config')
            export_crop(case, *values)
    except (ValueError, TypeError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
