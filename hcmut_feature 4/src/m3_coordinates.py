"""Read-only projection verification with the existing dataset interpreter."""
from __future__ import annotations

import json
import subprocess

import numpy as np

from .common import DATASET, PROJECT, REPOSITORY, read_json
from . import m2_io


def verify():
    ident=m2_io.config()['m1_run_id']
    root=PROJECT/'outputs/milestone_1'
    frame=read_json(root/'metadata'/ident/'config_snapshot.json')['frame']
    rows=m2_io.rows(root/'geo'/ident/'retained_vertices_utm.csv')
    points=np.array([[float(r['x_px']),float(r['y_px'])] for r in rows])
    expected=np.array([[float(r['easting_m']),float(r['northing_m'])] for r in rows])
    # A separate read-only projection process; do not invoke the M1 preparation
    # entrypoint, alter its frozen sources, or redirect TEMP/TMP.
    script='''import json, sys
import numpy as np
import pyproj
from affine import Affine
request=json.load(sys.stdin)
points=np.asarray(request['points'])
native=Affine(*request['native'])
lon,lat=native*(points[:,0],points[:,1])
east,north=pyproj.Transformer.from_crs(4326,32648,always_xy=True).transform(lon,lat)
lon2,lat2=pyproj.Transformer.from_crs(32648,4326,always_xy=True).transform(east,north)
col,row=(~native)*(np.asarray(lon2),np.asarray(lat2))
print(json.dumps(dict(projected=np.column_stack([east,north]).tolist(),roundtrip=np.column_stack([col,row]).tolist())))
'''
    interpreter=DATASET/'.hcmut_eval_v2_cache/venv/Scripts/python.exe'
    result=subprocess.run([str(interpreter),'-B','-c',script],cwd=REPOSITORY,
        input=json.dumps(dict(points=points.tolist(),native=frame['native_affine'])),
        capture_output=True,text=True,check=True)
    actual=json.loads(result.stdout)
    coordinate_error=float(np.max(np.abs(np.asarray(actual['projected'])-expected)))
    roundtrip_error=float(np.max(np.abs(np.asarray(actual['roundtrip'])-points)))
    if coordinate_error>1e-6 or roundtrip_error>2e-7:
        raise ValueError('Native pixel/UTM coordinate verification failed')
    return dict(status='passed',vertex_count=len(rows),crs='EPSG:32648',
        max_axis_discrepancy_m=coordinate_error,tolerance_m=1e-6,
        max_roundtrip_axis_discrepancy_px=roundtrip_error,roundtrip_tolerance_px=2e-7,
        interpretation='coordinate arithmetic only, not surveyed map accuracy')
