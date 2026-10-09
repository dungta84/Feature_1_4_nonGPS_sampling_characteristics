#include "polygon_convexity.h"

#include <CGAL/Exact_predicates_exact_constructions_kernel.h>
#include <CGAL/Polygon_2.h>
#include <CGAL/number_utils.h>
#include <CGAL/version.h>

#include <chrono>
#include <cmath>
#include <set>
#include <utility>

namespace gvd {
namespace {
using Kernel = CGAL::Exact_predicates_exact_constructions_kernel;
using Polygon = CGAL::Polygon_2<Kernel>;
using Clock = std::chrono::steady_clock;

double elapsed_us(Clock::time_point start) {
  return std::chrono::duration<double, std::micro>(Clock::now() - start).count();
}
}  // namespace

PolygonConvexityResult classify_polygon(
    const std::vector<std::array<double, 2>>& input) {
  const auto validation_start = Clock::now();
  PolygonConvexityResult result;
  auto vertices = input;
  if (vertices.size() > 1 && vertices.front() == vertices.back()) {
    vertices.pop_back();
    result.closing_vertex_removed = true;
  }
  result.n_vertices = vertices.size();
  auto invalid = [&](const char* status, const char* reason) {
    result.validation_status = status;
    result.reason = reason;
    result.validation_time_us = elapsed_us(validation_start);
    return result;
  };

  for (const auto& p : vertices) {
    if (!std::isfinite(p[0]) || !std::isfinite(p[1]))
      return invalid("invalid_nonfinite_coordinates",
                     "Coordinates must be finite; no geometry was repaired.");
  }
  // Exact equality of the supplied finite doubles; no tolerance or deduplication.
  const std::set<std::array<double, 2>> distinct(vertices.begin(), vertices.end());
  result.n_distinct_vertices = distinct.size();
  if (distinct.size() < 3)
    return invalid("invalid_insufficient_vertices",
                   "A polygon requires at least three distinct vertices.");
  if (distinct.size() != vertices.size())
    return invalid("invalid_repeated_vertices",
                   "Repeated vertices remain after removing one closing coordinate.");

  std::vector<Kernel::Point_2> points;
  points.reserve(vertices.size());
  for (const auto& p : vertices) points.emplace_back(p[0], p[1]);
  bool all_collinear = true;
  for (std::size_t i = 2; i < points.size(); ++i) {
    if (CGAL::orientation(points[0], points[1], points[i]) != CGAL::COLLINEAR) {
      all_collinear = false;
      break;
    }
  }
  if (all_collinear)
    return invalid("invalid_degenerate", "All vertices are collinear; area is zero.");

  Polygon polygon(points.begin(), points.end());
  if (!polygon.is_simple())
    return invalid("invalid_not_simple", "The polygon boundary self-intersects or touches.");
  const auto signed_area = polygon.area();
  if (signed_area == 0)
    return invalid("invalid_degenerate", "The polygon has zero exact signed area.");
  const auto absolute_area = signed_area < 0 ? -signed_area : signed_area;
  const double area = CGAL::to_double(absolute_area);
  if (!std::isfinite(area) || area <= 0.0)
    return invalid("invalid_area_range",
                   "Exact positive area cannot be reported as a finite positive float64.");
  result.area = area;
  result.original_winding = signed_area < 0 ? "CW" : "CCW";
  if (signed_area < 0) {
    polygon.reverse_orientation();
    result.orientation_reversed = true;
  }
  result.is_valid = true;
  result.validation_status = "valid";
  result.reason = "";
  result.validation_time_us = elapsed_us(validation_start);

  // Time only the CGAL convexity scan, after establishing its preconditions.
  const auto convexity_start = Clock::now();
  result.is_convex = polygon.is_convex();
  result.convexity_time_us = elapsed_us(convexity_start);

  const auto reflex_start = Clock::now();
  std::size_t reflex = 0;
  for (std::size_t i = 0; i < polygon.size(); ++i) {
    if (CGAL::orientation(polygon[(i + polygon.size() - 1) % polygon.size()],
                          polygon[i], polygon[(i + 1) % polygon.size()]) ==
        CGAL::RIGHT_TURN)
      ++reflex;
  }
  result.n_reflex_vertices = reflex;
  result.reflex_time_us = elapsed_us(reflex_start);
  return result;
}

ConvexityBackendInfo convexity_backend_info() {
  ConvexityBackendInfo info;
  info.cgal_version = CGAL_VERSION_STR;
  info.kernel = "CGAL::Exact_predicates_exact_constructions_kernel";
#if defined(__clang__)
  info.compiler = "Clang";
  info.compiler_version = __clang_version__;
#elif defined(_MSC_VER)
  info.compiler = "MSVC";
  info.compiler_version = std::to_string(_MSC_FULL_VER);
#elif defined(__GNUC__)
  info.compiler = "GCC";
  info.compiler_version = __VERSION__;
#else
  info.compiler = "unknown";
  info.compiler_version = "unknown";
#endif
#if defined(_MSVC_LANG)
  info.cpp_standard = _MSVC_LANG;
#else
  info.cpp_standard = __cplusplus;
#endif
#if defined(NDEBUG)
  info.build_type = "Release (NDEBUG)";
#else
  info.build_type = "Debug (NDEBUG absent)";
#endif
  info.clock = "std::chrono::steady_clock";
  return info;
}
}  // namespace gvd
