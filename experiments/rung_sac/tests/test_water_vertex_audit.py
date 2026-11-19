import numpy as np

from experiments.rung_sac.reference_grid import ANALYSIS_GSD_M
from experiments.rung_sac.water_vertex_audit import zone_of


def test_zone_reads_lower_left_metres_as_image_rows():
    zones = np.full((10, 10), 2)
    zones[8, 3] = 0  # row 8 from the top = 1.5 px above the bottom edge
    row = dict(x_m=3.5 * ANALYSIS_GSD_M, y_m=1.5 * ANALYSIS_GSD_M)
    assert zone_of([row], zones, 10).tolist() == [0]
    assert zone_of([dict(x_m=-5.0, y_m=99.0)], zones, 10).tolist() == [2]  # clipped into the grid
