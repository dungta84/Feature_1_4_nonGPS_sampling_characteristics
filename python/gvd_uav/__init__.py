"""gvd_uav: CGAL generalized canopy-region Voronoi + SABD for GNSS-denied UAV localization."""
from .data_types import (Candidate, FilterConfig, GeoRaster, GVDVertices, MatchResult,
                         ReferenceEntry, Region, SABDConfig)
from .voronoi_wrapper import (CGAL_VERSION, kappa_from_units, kappa_invariant,
                              region_voronoi_vertices)
from . import uav_localization

__version__ = "0.1.0"
__all__ = ["Candidate", "FilterConfig", "GeoRaster", "GVDVertices", "MatchResult",
           "ReferenceEntry", "Region", "SABDConfig", "CGAL_VERSION", "kappa_from_units", "kappa_invariant",
           "region_voronoi_vertices", "uav_localization"]
