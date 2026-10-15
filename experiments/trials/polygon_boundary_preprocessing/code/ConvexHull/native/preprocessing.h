#pragma once

#include <array>
#include <cstddef>
#include <optional>
#include <string>
#include <vector>

namespace canopy_hull {
using Vertex = std::array<double, 2>;

struct TransformResult {
  std::string status = "ok";
  std::string reason;
  bool input_valid = false;
  bool output_valid = false;
  std::vector<Vertex> vertices;
  std::size_t n_vertices_before = 0;
  std::size_t n_vertices_after = 0;
  double validation_us = 0.0;
  double preparation_us = 0.0;
  std::optional<double> algorithm_us;
  std::optional<double> native_export_us;
};

struct BenchmarkResult {
  std::string status = "ok";
  std::string reason;
  bool input_valid = false;
  double validation_us = 0.0;
  double preparation_us = 0.0;
  std::optional<double> median_us;
  std::optional<double> p90_us;
  std::vector<double> samples_us;
  std::size_t iterations_per_sample = 0;
  std::size_t warmups = 0;
  std::size_t samples = 0;
  double min_sample_ms = 0.0;
};

struct BackendInfo {
  std::string cgal_version;
  std::string kernel;
  std::string compiler;
  std::string compiler_version;
  long cpp_standard;
  std::string build_type;
  std::string clock;
  double clock_period_ns;
};

TransformResult transform_polygon(const std::vector<Vertex>& input);
BenchmarkResult benchmark_polygon(const std::vector<Vertex>& input,
                                  std::size_t warmups, std::size_t samples,
                                  double min_sample_ms);
BackendInfo backend_info();
}  // namespace canopy_hull
