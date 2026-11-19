"""Pack the Rung Sac pipeline for a Linux workspace into two zips in a fresh run folder.

  code_and_runs.zip  tracked source needed by scale_search (and its figures and tests), the
                     build files of gvd_uav, the image R database run and the registration run
  dataset.zip        the 48 query JPEGs and image R, as Dataset/Rung_Sac/...

Both zips extract side by side, so `../Dataset/Rung_Sac` resolves from the repository root as here.
Run from the repository root:  .venv312/Scripts/python.exe -B -m experiments.rung_sac.workspace.make_bundle
"""

from pathlib import Path
import subprocess
import zipfile

from experiments.rung_sac.build_database import ROOT, create_run

REPO = ROOT.name
TRACKED = ('pyproject.toml', 'CMakeLists.txt', 'requirements.txt', 'README.md', 'cpp/', 'python/gvd_uav/', 'core/',
           'experiments/rung_sac/', 'experiments/hcmut_feature 4/src/',
           'experiments/trials/overlap_resolution/__init__.py', 'experiments/trials/overlap_resolution/common.py',
           'examples/rung-ngap-man-can-gio-viviu-14.jpg')  # sample image used by experiments/rung_sac/tests
SKIP = ('experiments/rung_sac/figures/', 'experiments/rung_sac/old_otsu/')
SKIP_SUFFIXES = ('.md', '.png', '.csv', '.svg')
RUNS = ('experiments/rung_sac/runs/database/tau_s_20px_R_80px_valid_otsu/run',
        'experiments/rung_sac/runs/localization/query_registration/run')
DATASET = ROOT.parent / 'Dataset' / 'Rung_Sac'


def tracked_files():
    names = subprocess.run(['git', 'ls-files', '-z', '--', *TRACKED], cwd=ROOT, check=True,
                           capture_output=True).stdout.decode('utf-8').split('\0')
    keep = [n for n in names if n and not n.startswith(SKIP)
            and not (n.startswith('experiments/rung_sac/') and n.endswith(SKIP_SUFFIXES))]
    if 'experiments/rung_sac/scale_search.py' not in keep or 'cpp/bindings.cpp' not in keep:
        raise ValueError('The tracked file list is missing the pipeline or the CGAL sources')
    return keep


def main():
    run = create_run(ROOT / 'experiments/rung_sac/runs/workspace_bundle')
    with zipfile.ZipFile(run / 'code_and_runs.zip', 'x', zipfile.ZIP_DEFLATED) as bundle:
        names = tracked_files()
        for name in names:
            bundle.write(ROOT / name, f'{REPO}/{name}')
        for folder in RUNS:
            files = [p for p in (ROOT / folder).rglob('*') if p.is_file()]
            if not files:
                raise FileNotFoundError(f'Run folder is empty or missing: {folder}')
            for path in files:
                bundle.write(path, f'{REPO}/{path.relative_to(ROOT).as_posix()}')
    images = sorted((DATASET / 'Rung_Sac_Demo').glob('*.JPG'))
    if len(images) != 48 or not (DATASET / 'Rung_Sac_demo.png').is_file():
        raise FileNotFoundError(f'Expected 48 JPEGs and Rung_Sac_demo.png under {DATASET}')
    with zipfile.ZipFile(run / 'dataset.zip', 'x', zipfile.ZIP_STORED) as bundle:  # JPEG/PNG do not compress
        for path in [*images, DATASET / 'Rung_Sac_demo.png']:
            bundle.write(path, f'Dataset/Rung_Sac/{path.relative_to(DATASET).as_posix()}')
    print(f'{len(names)} tracked files and {len(RUNS)} runs -> {run / "code_and_runs.zip"}')
    print(f'{len(images)} queries and image R -> {run / "dataset.zip"}')


if __name__ == '__main__':
    main()
