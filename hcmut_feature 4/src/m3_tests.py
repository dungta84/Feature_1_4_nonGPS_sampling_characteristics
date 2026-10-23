"""M3 verification runner with logs/scratch only inside this project."""
from __future__ import annotations
import os
import subprocess
import sys
from .common import PROJECT,REPOSITORY,write_json
from . import m3_io


def run_tests(run=None,evaluation=None):
    folder=m3_io.fresh('m3_tests')
    paths=[PROJECT/'tests/test_m2.py',PROJECT/'tests/test_m3.py',PROJECT/'tests/test_completion_report.py',
        # Revalidate immutable M1 geometry/artifacts, retaining its original
        # launcher and source hashes. M3's read-only coordinate check replaces
        # legacy CLI tests whose launcher requires TEMP/TMP redirection.
        *[str(PROJECT/'tests/test_milestone1.py')+'::'+name for name in (
            'test_analytical_order_three_vertex_and_fourth_site_gap',
            'test_four_way_tie_is_preserved_as_ambiguity',
            'test_distance_to_nonconvex_sets_is_not_centroid_distance',
            'test_numerical_detection_deterministic_global_ids_and_no_spatial_clustering',
            'test_invalid_domain_vertex_is_not_retained',
            'test_whole_label_objects_cross_io_boundaries_without_split_or_coordinate_shift',
            'test_batch_seams_use_all_global_sites_including_distant_neighbor')],
        *[str(PROJECT/'tests/test_real_artifacts.py')+'::'+name for name in (
            'test_completed_run_manifest_source_integrity_and_no_forbidden_stages',
            'test_real_global_sites_raw_accounting_and_independent_all_site_geometry',
            'test_real_pilot_candidate_ids_and_positions_reproduce_from_cached_sites')],
        REPOSITORY/'experiments/algo_1/05_candidates/tests/test_hull_no_edt.py',
        REPOSITORY/'experiments/algo_1/06_descriptor/tests/test_descriptor.py',
        REPOSITORY/'experiments/algo_1/06_descriptor/tests/test_bins.py',
        REPOSITORY/'experiments/algo_1/07_matching/tests/test_ranking.py']
    command=[sys.executable,'-B','-m','pytest','-v',*[str(p) for p in paths],
        '-p','no:cacheprovider','--basetemp='+str(folder/'tmp'),
        '--junitxml='+str(folder/'pytest.xml'),'--rootdir='+str(PROJECT)]
    env=dict(os.environ,HCMUT_M2_DATABASE=str(PROJECT/'outputs/m2_reference_db/run_0bdfeb70d2'),
             HCMUT_M2_PILOT=str(PROJECT/'outputs/m2_queries/run_99b82bc2cd'))
    if run:env['HCMUT_M3_RUN']=str(run.resolve())
    if evaluation:env['HCMUT_M3_EVALUATION']=str(evaluation.resolve())
    with (folder/'pytest.log').open('x',encoding='utf-8') as log:
        result=subprocess.run(command,cwd=REPOSITORY,env=env,stdout=log,stderr=subprocess.STDOUT)
    write_json(folder/'execution.json',dict(command=command,exit_code=result.returncode,
        scope='M2/M3, unchanged candidate/descriptor/matching kernels and M1 geometry/artifacts',
        legacy_coordinate_launcher='Not invoked: requires TEMP/TMP redirection; M3 checks all exported coordinates with read-only pyproj'))
    print((folder/'pytest.log').read_text(encoding='utf-8')[-7000:])
    print('M3_TESTS',folder,flush=True)
    return result.returncode
