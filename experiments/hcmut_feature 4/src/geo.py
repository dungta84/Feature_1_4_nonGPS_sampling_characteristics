"""Explicit subprocess projection bridge; no sys.path or environment installations."""
import json
import subprocess

from .common import DATASET, REPOSITORY


def request_geo(action, **kwargs):
    interpreter = DATASET/'.hcmut_eval_v2_cache/venv/Scripts/python.exe'
    if not interpreter.is_file():
        raise FileNotFoundError('Existing dataset preparation interpreter unavailable')
    result = subprocess.run([str(interpreter), '-B', '-m', 'experiments.hcmut_feature 4.src.geo_backend'],
        input=json.dumps(dict(action=action, **kwargs)), text=True, capture_output=True, cwd=REPOSITORY)
    if result.returncode:
        raise RuntimeError('Read-only raster/projection bridge failed:\n'+result.stderr)
    return json.loads(result.stdout)
