#pragma once

#include "polygon_convexity.h"

namespace gvd {

struct PartitionPiece {
  std::vector<std::array<double, 2>> vertices;
  double area = 0;
};

struct PolygonPartitionResult {
  PolygonConvexityResult input;
  std::string algorithm;
  std::string partition_status;
  std::string reason;
  std::vector<PartitionPiece> pieces;
  std::vector<PartitionPiece> diagnostic_pieces;
  bool pieces_valid = false;
  bool raw_cgal_partition_valid = false;
  std::size_t output_boundary_vertices_inserted = 0;
  bool cgal_partition_valid = false;
  bool exact_area_preserved = false;
  bool no_new_vertices = false;
  double preparation_time_us = 0;
  double partition_time_us = 0;
  double verification_time_us = 0;
  double native_export_time_us = 0;
};

PolygonPartitionResult partition_polygon(
    const std::vector<std::array<double, 2>>& vertices,
    const std::string& algorithm);

struct PartitionBenchmark {
  std::vector<double> samples_us;
  std::size_t iterations_per_sample = 0;
  std::size_t n_pieces = 0;
  double observed_clock_tick_us = 0;
  double median_us = 0;
  double p90_us = 0;
  double wall_ms = 0;
};

PartitionBenchmark benchmark_partition(
    const std::vector<std::array<double, 2>>& vertices,
    const std::string& algorithm, std::size_t warmups,
    std::size_t samples, double min_sample_ms);
}  // namespace gvd
