import numpy as np

from experiments.rung_sac.reference_grid import ReferenceGrid
from experiments.rung_sac.vertex_localization import to_work


def test_gps_to_working_pixels_inverts_the_database_coordinates():
    grid = ReferenceGrid((11183, 36644), (1159, 3798), (106.878, 10.464), (1.9e-7, 1.9e-7), (.2, .2))
    work = np.array([412.3, 2871.6])
    lon_lat = grid.native_to_lon_lat(grid.analysis_to_native(work))
    np.testing.assert_allclose(to_work(grid, lon_lat), work, atol=1e-6)
