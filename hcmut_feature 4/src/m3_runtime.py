"""M3 cache isolation without modifying system TEMP/TMP or import paths."""
from __future__ import annotations

import os
from uuid import uuid4

from .common import PROJECT, contained


def configure():
    scratch = contained(PROJECT/'outputs/m3_tmp'/('launch_'+uuid4().hex[:10]))
    scratch.mkdir(parents=True, exist_ok=False)
    for key, name in (
        ('MPLCONFIGDIR', 'matplotlib'), ('XDG_CACHE_HOME', 'xdg'),
        ('NUMBA_CACHE_DIR', 'numba'), ('JOBLIB_TEMP_FOLDER', 'joblib'),
        ('CPL_TMPDIR', 'gdal'),
    ):
        destination = scratch/name
        destination.mkdir()
        os.environ[key] = str(destination)
    os.environ.update(PYTHONDONTWRITEBYTECODE='1', GDAL_PAM_ENABLED='NO', PROJ_NETWORK='OFF')
    return scratch
