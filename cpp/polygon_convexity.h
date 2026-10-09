#pragma once

#include <array>
#include <cstddef>
#include <optional>
#include <string>
#include <vector>

namespace gvd {

// Classification only: inputs are copied; no vertices are snapped or simplified.
struct PolygonConvexityResult {
  std::size_t n_vertices = 0;
  std::optional<std::size_t> n_distinct_vertices;
  bool is_valid = false;
  std::optional<bool> is_convex;
  std::optional<std::size_t> n_reflex_vertices;
  std::optional<double> area;
  std::string validation_status;
  std::string reason;
  bool closing_vertex_removed = false;
  std::optional<std::string> original_winding;
  bool orientation_reversed = false;
  double validation_time_us = 0.0;
  std::optional<double> convexity_time_us;
  std::optional<double> reflex_time_us;
};

PolygonConvexityResult classify_polygon(
    const std::vector<std::array<double, 2>>& vertices);

struct ConvexityBackendInfo {
  std::string cgal_version;
  std::string kernel;
  std::string compiler;
  std::string compiler_version;
  long cpp_standard;
  std::string build_type;
  std::string clock;
};

ConvexityBackendInfo convexity_backend_info();

}  // namespace gvd
