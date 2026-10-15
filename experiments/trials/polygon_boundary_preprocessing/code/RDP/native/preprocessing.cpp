#include "preprocessing.h"

#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>
#include <map>
#include <stdexcept>
#include <utility>

namespace rdp_experiment {
namespace {
using Clock = std::chrono::steady_clock;
double elapsed_us(Clock::time_point since) {
  return std::chrono::duration<double, std::micro>(Clock::now() - since).count();
}
using FloatKey = std::pair<float, float>;
struct Prepared {
  std::vector<cv::Point2f> points;
  std::map<FloatKey, Vertex> original;
  double max_conversion_error = 0.0;
};

Prepared prepare(const std::vector<Vertex>& vertices, double epsilon_m) {
  if (!std::isfinite(epsilon_m) || epsilon_m < 0.0)
    throw std::invalid_argument("epsilon_m must be finite and nonnegative");
  if (vertices.size() < 3)
    throw std::invalid_argument("RDP requires at least three input vertices");
  if (vertices.size() > static_cast<std::size_t>(std::numeric_limits<int>::max()))
    throw std::invalid_argument("contour exceeds OpenCV's integer vertex capacity");
  Vertex lower = vertices.front(), upper = lower;
  for (const auto& p : vertices) {
    for (int dim = 0; dim < 2; ++dim) {
      if (!std::isfinite(p[dim]))
        throw std::invalid_argument("input contains nonfinite coordinates");
      lower[dim] = std::min(lower[dim], p[dim]);
      upper[dim] = std::max(upper[dim], p[dim]);
    }
  }
  // Half-sum avoids overflow in (max + min); centering avoids losing small
  // local features on inputs with large projected/map-coordinate offsets.
  Vertex origin = {lower[0] / 2.0 + upper[0] / 2.0,
                   lower[1] / 2.0 + upper[1] / 2.0};
  Prepared result;
  result.points.reserve(vertices.size());
  for (const auto& p : vertices) {
    const double dx = p[0] - origin[0], dy = p[1] - origin[1];
    const float fx = static_cast<float>(dx), fy = static_cast<float>(dy);
    if (!std::isfinite(dx) || !std::isfinite(dy) ||
        !std::isfinite(fx) || !std::isfinite(fy))
      throw std::invalid_argument("centered coordinates cannot be represented as finite float32");
    if (!result.original.emplace(FloatKey{fx, fy}, p).second)
      throw std::invalid_argument("distinct input vertices collide after centered float32 conversion");
    result.points.emplace_back(fx, fy);
    result.max_conversion_error = std::max(result.max_conversion_error,
        std::hypot(static_cast<double>(fx) - dx, static_cast<double>(fy) - dy));
  }
  return result;
}

double quantile(const std::vector<double>& sorted, double fraction) {
  const double position = (sorted.size() - 1) * fraction;
  const auto lo = static_cast<std::size_t>(std::floor(position));
  const auto hi = static_cast<std::size_t>(std::ceil(position));
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (position - lo);
}
}  // namespace

Result simplify(const std::vector<Vertex>& vertices, double epsilon_m) {
  Result result;
  const auto preparation_start = Clock::now();
  Prepared prepared;
  try {
    prepared = prepare(vertices, epsilon_m);
  } catch (const std::invalid_argument& exc) {
    result.status = "invalid_conversion";
    result.reason = exc.what();
    result.preparation_us = elapsed_us(preparation_start);
    return result;
  }
  result.preparation_us = elapsed_us(preparation_start);
  result.conversion_error_m = prepared.max_conversion_error;
  std::vector<cv::Point2f> output;
  try {
    const auto algorithm_start = Clock::now();
    cv::approxPolyDP(prepared.points, output, epsilon_m, true);
    result.algorithm_us = elapsed_us(algorithm_start);
    const auto export_start = Clock::now();
    result.vertices.reserve(output.size());
    for (const auto& point : output) {
      auto found = prepared.original.find(FloatKey{point.x, point.y});
      if (found == prepared.original.end())
        throw std::runtime_error("approxPolyDP returned a vertex absent from the prepared contour");
      // Preserve original double coordinates exactly, not rounded float32.
      result.vertices.push_back(found->second);
    }
    result.succeeded = true;
    result.status = "ok";
    result.native_export_us = elapsed_us(export_start);
  } catch (const std::exception& exc) {
    result.status = "native_error";
    result.reason = exc.what();
  }
  return result;
}

Benchmark benchmark(const std::vector<Vertex>& vertices, double epsilon_m,
                    int warmups, int samples, double min_sample_ms) {
  Benchmark result;
  result.clock_period_ns = 1e9 * static_cast<double>(Clock::period::num) /
                          static_cast<double>(Clock::period::den);
  try {
    if (warmups < 0 || samples < 1 || !std::isfinite(min_sample_ms) || min_sample_ms <= 0.0)
      throw std::invalid_argument("benchmark needs warmups >= 0, samples >= 1 and finite min_sample_ms > 0");
    const auto prepared = prepare(vertices, epsilon_m);
    std::vector<cv::Point2f> output;
    for (int i = 0; i < warmups; ++i)
      cv::approxPolyDP(prepared.points, output, epsilon_m, true);
    auto batch = [&](std::size_t iterations) {
      auto start = Clock::now();
      for (std::size_t i = 0; i < iterations; ++i)
        cv::approxPolyDP(prepared.points, output, epsilon_m, true);
      return elapsed_us(start);
    };
    const double target_us = min_sample_ms * 1000.0;
    constexpr std::size_t iteration_limit = 10000000;
    std::size_t iterations = 1;
    // This calibration measures only prepared approxPolyDP calls. The output
    // vector is reused; conversion, validation, binding and export are excluded.
    while (batch(iterations) < target_us && iterations < iteration_limit)
      iterations = std::min(iteration_limit, iterations * 2);
    result.iterations_per_sample = iterations;
    result.samples_us.reserve(samples);
    for (int i = 0; i < samples; ++i)
      result.samples_us.push_back(batch(iterations) / iterations);
    auto sorted = result.samples_us;
    std::sort(sorted.begin(), sorted.end());
    result.median_us = quantile(sorted, 0.5);
    result.p90_us = quantile(sorted, 0.9);
    result.succeeded = true;
  } catch (const std::exception& exc) {
    result.reason = exc.what();
  }
  return result;
}
}  // namespace rdp_experiment
