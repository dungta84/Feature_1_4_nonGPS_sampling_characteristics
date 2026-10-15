"""Independent convex-hull preprocessing; no production pipeline changes."""

from .preprocessing import METHOD, backend_info, benchmark_polygon, transform_polygon

__all__ = ["METHOD", "backend_info", "benchmark_polygon", "transform_polygon"]
