#include "preprocessing.h"

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

namespace py = pybind11;
using Array = py::array_t<double, py::array::c_style | py::array::forcecast>;

namespace {
std::vector<canopy_hull::Vertex> read_vertices(const Array& array) {
  if (array.ndim() != 2 || array.shape(1) != 2)
    throw py::value_error("vertices must be a numeric (N,2) array");
  const auto view = array.unchecked<2>();
  std::vector<canopy_hull::Vertex> vertices;
  vertices.reserve(static_cast<std::size_t>(view.shape(0)));
  for (py::ssize_t index = 0; index < view.shape(0); ++index)
    vertices.push_back({view(index, 0), view(index, 1)});
  return vertices;
}

py::dict transform(const Array& array) {
  const auto input = read_vertices(array);
  canopy_hull::TransformResult result;
  {
    py::gil_scoped_release release;
    result = canopy_hull::transform_polygon(input);
  }
  py::dict output;
  output["status"] = result.status;
  output["reason"] = result.reason;
  output["input_valid"] = result.input_valid;
  output["output_valid"] = result.output_valid;
  output["vertices"] = result.vertices;
  output["n_vertices_before"] = result.n_vertices_before;
  output["n_vertices_after"] = result.n_vertices_after;
  output["validation_us"] = result.validation_us;
  output["preparation_us"] = result.preparation_us;
  output["algorithm_us"] = py::cast(result.algorithm_us);
  output["native_export_us"] = py::cast(result.native_export_us);
  return output;
}

py::dict benchmark(const Array& array, py::ssize_t warmups, py::ssize_t samples,
                   double min_sample_ms) {
  if (warmups < 0 || samples <= 0)
    throw py::value_error("warmups must be nonnegative and samples positive");
  const auto input = read_vertices(array);
  canopy_hull::BenchmarkResult result;
  {
    py::gil_scoped_release release;
    result = canopy_hull::benchmark_polygon(
        input, static_cast<std::size_t>(warmups),
        static_cast<std::size_t>(samples), min_sample_ms);
  }
  py::dict output;
  output["status"] = result.status;
  output["reason"] = result.reason;
  output["input_valid"] = result.input_valid;
  output["validation_us"] = result.validation_us;
  output["preparation_us"] = result.preparation_us;
  output["median_us"] = py::cast(result.median_us);
  output["p90_us"] = py::cast(result.p90_us);
  output["samples_us"] = result.samples_us;
  output["iterations_per_sample"] = result.iterations_per_sample;
  output["warmups"] = result.warmups;
  output["samples"] = result.samples;
  output["min_sample_ms"] = result.min_sample_ms;
  output["clock"] = canopy_hull::backend_info().clock;
  output["clock_period_ns"] = canopy_hull::backend_info().clock_period_ns;
  output["timed_scope"] = "CGAL::ch_melkman only; output reset excluded; timer cost included";
  return output;
}

py::dict info() {
  const auto backend = canopy_hull::backend_info();
  py::dict output;
  output["method"] = "ConvexHull";
  output["algorithm"] = "CGAL::ch_melkman";
  output["cgal_version"] = backend.cgal_version;
  output["kernel"] = backend.kernel;
  output["compiler"] = backend.compiler;
  output["compiler_version"] = backend.compiler_version;
  output["cpp_standard"] = backend.cpp_standard;
  output["build_type"] = backend.build_type;
  output["clock"] = backend.clock;
  output["clock_period_ns"] = backend.clock_period_ns;
  output["input_coordinates"] = "float64, interpreted exactly as supplied";
  return output;
}
}  // namespace

PYBIND11_MODULE(_convex_hull, module) {
  module.doc() = "Independent exact-validated CGAL Melkman preprocessing";
  module.def("transform_polygon", &transform, py::arg("vertices"));
  module.def("benchmark_polygon", &benchmark, py::arg("vertices"),
             py::arg("warmups") = 5, py::arg("samples") = 31,
             py::arg("min_sample_ms") = 10.0);
  module.def("backend_info", &info);
}
