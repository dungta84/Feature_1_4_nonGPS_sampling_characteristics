#include "preprocessing.h"

#include <opencv2/core/version.hpp>
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <chrono>
#include <stdexcept>

namespace py = pybind11;
namespace {
using Array = py::array_t<double, py::array::c_style | py::array::forcecast>;
std::vector<rdp_experiment::Vertex> read_vertices(const Array& array) {
  if (array.ndim() != 2 || array.shape(1) != 2)
    throw std::invalid_argument("vertices must have shape (N,2)");
  auto view = array.unchecked<2>();
  std::vector<rdp_experiment::Vertex> result;
  result.reserve(array.shape(0));
  for (py::ssize_t i = 0; i < array.shape(0); ++i)
    result.push_back({view(i, 0), view(i, 1)});
  return result;
}
py::dict backend_info() {
  py::dict result;
  result["opencv_version"] = CV_VERSION;
  result["algorithm"] = "cv::approxPolyDP(closed=true)";
  result["coordinate_type"] = "centered float32; retained vertices map to original float64";
  result["cpp_standard"] = 17;
  result["build_type"] = RDP_BUILD_TYPE;
  result["clock"] = "std::chrono::steady_clock";
  result["clock_period_ns"] = 1e9 * static_cast<double>(std::chrono::steady_clock::period::num) /
                             static_cast<double>(std::chrono::steady_clock::period::den);
  result["clock_is_steady"] = std::chrono::steady_clock::is_steady;
#if defined(_MSC_VER)
  result["compiler"] = "MSVC";
  result["compiler_version"] = std::to_string(_MSC_FULL_VER);
#elif defined(__clang__)
  result["compiler"] = "Clang";
  result["compiler_version"] = __clang_version__;
#elif defined(__GNUC__)
  result["compiler"] = "GCC";
  result["compiler_version"] = __VERSION__;
#else
  result["compiler"] = "unknown";
  result["compiler_version"] = "unknown";
#endif
  return result;
}
}  // namespace

PYBIND11_MODULE(_rdp, module) {
  module.doc() = "Independent OpenCV closed-contour RDP preprocessing";
  module.def("backend_info", &backend_info);
  module.def("simplify", [](const Array& array, double epsilon_m) {
    const auto input = read_vertices(array);
    rdp_experiment::Result result;
    {
      py::gil_scoped_release release;
      result = rdp_experiment::simplify(input, epsilon_m);
    }
    auto export_start = std::chrono::steady_clock::now();
    py::dict record;
    record["succeeded"] = result.succeeded;
    record["status"] = result.status;
    record["reason"] = result.reason;
    record["vertices"] = result.vertices;
    record["preparation_us"] = result.preparation_us;
    record["algorithm_us"] = result.algorithm_us;
    record["conversion_error_m"] = result.conversion_error_m;
    record["native_export_us"] = result.native_export_us +
        std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - export_start).count();
    return record;
  }, py::arg("vertices"), py::arg("epsilon_m"));
  module.def("benchmark", [](const Array& array, double epsilon_m, int warmups,
                             int samples, double min_sample_ms) {
    const auto input = read_vertices(array);
    rdp_experiment::Benchmark result;
    {
      py::gil_scoped_release release;
      result = rdp_experiment::benchmark(input, epsilon_m, warmups, samples, min_sample_ms);
    }
    py::dict record;
    record["succeeded"] = result.succeeded;
    record["reason"] = result.reason;
    record["median_us"] = result.succeeded ? py::cast(result.median_us) : py::none();
    record["p90_us"] = result.succeeded ? py::cast(result.p90_us) : py::none();
    record["samples_us"] = result.samples_us;
    record["iterations_per_sample"] = result.iterations_per_sample;
    record["clock"] = "std::chrono::steady_clock";
    record["clock_period_ns"] = result.clock_period_ns;
    record["clock_is_steady"] = std::chrono::steady_clock::is_steady;
    record["measurement"] = "prepared approxPolyDP calls; reused output vector; excludes validation, conversion, binding and export";
    return record;
  }, py::arg("vertices"), py::arg("epsilon_m"), py::arg("warmups") = 5,
     py::arg("samples") = 31, py::arg("min_sample_ms") = 10.0);
}
