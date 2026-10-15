#pragma once

#include <array>
#include <string>
#include <vector>

namespace rdp_experiment {
using Vertex = std::array<double, 2>;
struct Result {
  bool succeeded = false;
  std::string status;
  std::string reason;
  std::vector<Vertex> vertices;
  double preparation_us = 0.0;
  double algorithm_us = 0.0;
  double native_export_us = 0.0;
  double conversion_error_m = 0.0;
};
struct Benchmark {
  bool succeeded = false;
  std::string reason;
  std::vector<double> samples_us;
  std::size_t iterations_per_sample = 0;
  double median_us = 0.0;
  double p90_us = 0.0;
  double clock_period_ns = 0.0;
};
Result simplify(const std::vector<Vertex>& vertices, double epsilon_m);
Benchmark benchmark(const std::vector<Vertex>& vertices, double epsilon_m,
                    int warmups, int samples, double min_sample_ms);
}  // namespace rdp_experiment
