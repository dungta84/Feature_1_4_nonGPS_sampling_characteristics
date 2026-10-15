#include "preprocessing.h"

#include <CGAL/Exact_predicates_exact_constructions_kernel.h>
#include <CGAL/Polygon_2.h>
#include <CGAL/ch_melkman.h>
#include <CGAL/number_utils.h>
#include <CGAL/version.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <iterator>
#include <set>
#include <stdexcept>
#include <utility>

namespace canopy_hull {
namespace {
using Kernel = CGAL::Exact_predicates_exact_constructions_kernel;
using Point = Kernel::Point_2;
using Polygon = CGAL::Polygon_2<Kernel>;
using Clock = std::chrono::steady_clock;

double elapsed_us(Clock::time_point start) {
  return std::chrono::duration<double, std::micro>(Clock::now() - start).count();
}

struct PreparedInput {
  std::vector<Point> points;
  TransformResult result;
};

void canonicalize(std::vector<Point>& points) {
  const Polygon polygon(points.begin(), points.end());
  if (polygon.orientation() == CGAL::CLOCKWISE)
    std::reverse(points.begin(), points.end());
  const auto minimum = std::min_element(
      points.begin(), points.end(), Kernel().less_xy_2_object());
  std::rotate(points.begin(), minimum, points.end());
}

PreparedInput prepare(const std::vector<Vertex>& input) {
  PreparedInput prepared;
  auto& result = prepared.result;
  const auto validation_start = Clock::now();
  auto vertices = input;
  // The API accepts one GeoJSON-style closing duplicate, and no other repairs.
  if (vertices.size() > 1 && vertices.front() == vertices.back())
    vertices.pop_back();
  result.n_vertices_before = vertices.size();
  const auto invalid = [&](const char* status, const char* reason) {
    result.status = status;
    result.reason = reason;
    result.validation_us = elapsed_us(validation_start);
  };

  for (const auto& vertex : vertices) {
    if (!std::isfinite(vertex[0]) || !std::isfinite(vertex[1])) {
      invalid("invalid_nonfinite_coordinates", "Coordinates must be finite.");
      return prepared;
    }
  }
  const std::set<Vertex> distinct(vertices.begin(), vertices.end());
  if (distinct.size() < 3) {
    invalid("invalid_insufficient_vertices", "At least three distinct vertices are required.");
    return prepared;
  }
  if (distinct.size() != vertices.size()) {
    invalid("invalid_repeated_vertices", "Repeated vertices remain after removing one closing duplicate.");
    return prepared;
  }
  prepared.points.reserve(vertices.size());
  for (const auto& vertex : vertices)
    prepared.points.emplace_back(vertex[0], vertex[1]);
  bool all_collinear = true;
  for (std::size_t index = 2; index < prepared.points.size(); ++index) {
    if (CGAL::orientation(prepared.points[0], prepared.points[1],
                          prepared.points[index]) != CGAL::COLLINEAR) {
      all_collinear = false;
      break;
    }
  }
  if (all_collinear) {
    invalid("invalid_degenerate", "All vertices are collinear.");
    return prepared;
  }
  const Polygon polygon(prepared.points.begin(), prepared.points.end());
  if (!polygon.is_simple()) {
    invalid("invalid_not_simple", "The closed boundary self-intersects or touches itself.");
    return prepared;
  }
  if (polygon.area() == 0) {
    invalid("invalid_degenerate", "The exact polygon area is zero.");
    return prepared;
  }
  result.input_valid = true;
  result.validation_us = elapsed_us(validation_start);
  const auto preparation_start = Clock::now();
  canonicalize(prepared.points);
  result.preparation_us = elapsed_us(preparation_start);
  return prepared;
}

void run_melkman(const std::vector<Point>& prepared, std::vector<Point>& output) {
  CGAL::ch_melkman(prepared.begin(), prepared.end(), std::back_inserter(output));
}

bool validate_output(const std::vector<Point>& hull,
                     const std::vector<Point>& original) {
  if (hull.size() < 3) return false;
  const Polygon polygon(hull.begin(), hull.end());
  if (!polygon.is_simple() || polygon.area() == 0 || !polygon.is_convex())
    return false;
  for (const auto& point : original) {
    if (polygon.bounded_side(point) == CGAL::ON_UNBOUNDED_SIDE)
      return false;
  }
  return true;
}

// Sum only call intervals. Buffer reset, validation, canonicalization and
// coordinate export are outside the timed intervals; clock-call cost remains.
double timed_batch(const std::vector<Point>& input, std::vector<Point>& output,
                   std::size_t iterations) {
  double total_us = 0.0;
  for (std::size_t iteration = 0; iteration < iterations; ++iteration) {
    output.clear();
    const auto start = Clock::now();
    run_melkman(input, output);
    total_us += elapsed_us(start);
  }
  return total_us;
}

double quantile(std::vector<double> values, double fraction) {
  std::sort(values.begin(), values.end());
  const double position = fraction * static_cast<double>(values.size() - 1);
  const auto lower = static_cast<std::size_t>(position);
  const auto upper = std::min(lower + 1, values.size() - 1);
  return values[lower] + (values[upper] - values[lower]) * (position - lower);
}
}  // namespace

TransformResult transform_polygon(const std::vector<Vertex>& input) {
  auto prepared = prepare(input);
  auto result = std::move(prepared.result);
  if (!result.input_valid) return result;
  std::vector<Point> hull;
  hull.reserve(prepared.points.size());
  try {
    const auto algorithm_start = Clock::now();
    run_melkman(prepared.points, hull);
    result.algorithm_us = elapsed_us(algorithm_start);
    const auto output_validation_start = Clock::now();
    result.output_valid = validate_output(hull, prepared.points);
    result.validation_us += elapsed_us(output_validation_start);
    if (!result.output_valid) {
      result.status = "invalid_output";
      result.reason = "Melkman output is not a valid convex polygon covering the input.";
      return result;
    }
    const auto normalization_start = Clock::now();
    canonicalize(hull);
    result.preparation_us += elapsed_us(normalization_start);
    const auto export_start = Clock::now();
    result.vertices.reserve(hull.size());
    for (const auto& point : hull)
      result.vertices.push_back({CGAL::to_double(point.x()), CGAL::to_double(point.y())});
    result.native_export_us = elapsed_us(export_start);
    result.n_vertices_after = result.vertices.size();
  } catch (const std::exception& exception) {
    result.status = "native_error";
    result.reason = exception.what();
    result.output_valid = false;
    result.vertices.clear();
    result.n_vertices_after = 0;
  }
  return result;
}

BenchmarkResult benchmark_polygon(const std::vector<Vertex>& input,
                                  std::size_t warmups, std::size_t samples,
                                  double min_sample_ms) {
  if (samples == 0 || !std::isfinite(min_sample_ms) || min_sample_ms <= 0.0)
    throw std::invalid_argument("samples must be positive and min_sample_ms finite and positive");
  auto prepared = prepare(input);
  BenchmarkResult result;
  result.status = prepared.result.status;
  result.reason = prepared.result.reason;
  result.input_valid = prepared.result.input_valid;
  result.validation_us = prepared.result.validation_us;
  result.preparation_us = prepared.result.preparation_us;
  result.warmups = warmups;
  result.samples = samples;
  result.min_sample_ms = min_sample_ms;
  if (!result.input_valid) return result;
  std::vector<Point> hull;
  hull.reserve(prepared.points.size());
  try {
    for (std::size_t iteration = 0; iteration < warmups; ++iteration) {
      hull.clear();
      run_melkman(prepared.points, hull);
    }
    // Validate once even with zero warmups, before collecting measurements.
    hull.clear();
    run_melkman(prepared.points, hull);
    const auto output_validation_start = Clock::now();
    const bool output_valid = validate_output(hull, prepared.points);
    result.validation_us += elapsed_us(output_validation_start);
    if (!output_valid) {
      result.status = "invalid_output";
      result.reason = "Melkman output failed exact validation.";
      return result;
    }
    constexpr std::size_t max_iterations = 1u << 24;
    const double target_us = min_sample_ms * 1000.0;
    std::size_t iterations = 1;
    while (timed_batch(prepared.points, hull, iterations) < target_us) {
      if (iterations >= max_iterations)
        throw std::runtime_error("Benchmark calibration exceeded the iteration safety limit.");
      iterations *= 2;
    }
    result.iterations_per_sample = iterations;
    result.samples_us.reserve(samples);
    for (std::size_t sample = 0; sample < samples; ++sample)
      result.samples_us.push_back(timed_batch(prepared.points, hull, iterations) / iterations);
    result.median_us = quantile(result.samples_us, 0.5);
    result.p90_us = quantile(result.samples_us, 0.9);
  } catch (const std::exception& exception) {
    result.status = "native_error";
    result.reason = exception.what();
    result.samples_us.clear();
    result.median_us.reset();
    result.p90_us.reset();
  }
  return result;
}

BackendInfo backend_info() {
  BackendInfo info;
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
  info.clock_period_ns = 1e9 * static_cast<double>(Clock::period::num) / Clock::period::den;
  return info;
}
}  // namespace canopy_hull
