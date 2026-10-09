// bindings.cpp -- pybind11 module `_gvd_engine` exposing the CGAL engine.
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <CGAL/version.h>

#include "generalized_voronoi_engine.h"
#include "polygon_convexity.h"
#include "polygon_partition.h"

namespace py = pybind11;
using Arr = py::array_t<double, py::array::c_style | py::array::forcecast>;

static py::dict classify_polygon(const Arr& vertices) {
  if (vertices.ndim() != 2 || vertices.shape(1) != 2)
    throw py::value_error("vertices must be an (n,2) array");
  const auto a = vertices.unchecked<2>();
  std::vector<std::array<double, 2>> input;
  input.reserve(static_cast<std::size_t>(a.shape(0)));
  for (py::ssize_t i = 0; i < a.shape(0); ++i) input.push_back({a(i, 0), a(i, 1)});
  gvd::PolygonConvexityResult result;
  {
    py::gil_scoped_release release;
    result = gvd::classify_polygon(input);
  }
  py::dict d;
  d["n_vertices"] = result.n_vertices;
  d["n_distinct_vertices"] = py::cast(result.n_distinct_vertices);
  d["is_valid"] = result.is_valid;
  d["is_convex"] = py::cast(result.is_convex);
  d["n_reflex_vertices"] = py::cast(result.n_reflex_vertices);
  d["area"] = py::cast(result.area);
  d["validation_status"] = result.validation_status;
  d["reason"] = result.reason;
  d["closing_vertex_removed"] = result.closing_vertex_removed;
  d["original_winding"] = py::cast(result.original_winding);
  d["orientation_reversed"] = result.orientation_reversed;
  d["validation_time_us"] = result.validation_time_us;
  d["convexity_time_us"] = py::cast(result.convexity_time_us);
  d["reflex_time_us"] = py::cast(result.reflex_time_us);
  return d;
}

static std::vector<std::array<double, 2>> partition_input(const Arr& vertices) {
  if (vertices.ndim() != 2 || vertices.shape(1) != 2)
    throw py::value_error("vertices must be an (n,2) array");
  const auto a = vertices.unchecked<2>();
  std::vector<std::array<double, 2>> input;
  input.reserve(static_cast<std::size_t>(a.shape(0)));
  for (py::ssize_t i = 0; i < a.shape(0); ++i) input.push_back({a(i, 0), a(i, 1)});
  return input;
}

static py::dict partition_polygon(const Arr& vertices, const std::string& algorithm) {
  const auto input = partition_input(vertices);
  gvd::PolygonPartitionResult result;
  {
    py::gil_scoped_release release;
    result = gvd::partition_polygon(input, algorithm);
  }
  const auto& c = result.input;
  py::dict d;
  d["algorithm"] = result.algorithm;
  d["partition_status"] = result.partition_status;
  d["reason"] = result.reason;
  d["n_vertices"] = c.n_vertices;
  d["is_valid"] = c.is_valid;
  d["is_convex"] = py::cast(c.is_convex);
  d["n_reflex_vertices"] = py::cast(c.n_reflex_vertices);
  d["area"] = py::cast(c.area);
  d["validation_status"] = c.validation_status;
  if (!c.is_valid) d["reason"] = c.reason;
  d["closing_vertex_removed"] = c.closing_vertex_removed;
  d["original_winding"] = py::cast(c.original_winding);
  d["orientation_reversed"] = c.orientation_reversed;
  d["cgal_partition_valid"] = result.cgal_partition_valid;
  d["pieces_valid"] = result.pieces_valid;
  d["raw_cgal_partition_valid"] = result.raw_cgal_partition_valid;
  d["output_boundary_vertices_inserted"] = result.output_boundary_vertices_inserted;
  d["exact_area_preserved"] = result.exact_area_preserved;
  d["no_new_vertices"] = result.no_new_vertices;
  d["validation_time_us"] = c.validation_time_us;
  d["convexity_time_us"] = py::cast(c.convexity_time_us);
  d["preparation_time_us"] = result.preparation_time_us;
  d["partition_time_us"] = result.partition_time_us;
  d["verification_time_us"] = result.verification_time_us;
  d["native_export_time_us"] = result.native_export_time_us;
  py::list pieces;
  for (const auto& piece : result.pieces) {
    py::dict p;
    p["vertices"] = piece.vertices;
    p["area"] = piece.area;
    pieces.append(p);
  }
  d["pieces"] = pieces;
  py::list diagnostic_pieces;
  for (const auto& piece : result.diagnostic_pieces) {
    py::dict p;
    p["vertices"] = piece.vertices;
    p["area"] = piece.area;
    diagnostic_pieces.append(p);
  }
  d["diagnostic_pieces"] = diagnostic_pieces;
  return d;
}

static py::dict benchmark_partition(const Arr& vertices, const std::string& algorithm,
                                    std::size_t warmups, std::size_t samples,
                                    double min_sample_ms) {
  const auto input = partition_input(vertices);
  gvd::PartitionBenchmark result;
  {
    py::gil_scoped_release release;
    result = gvd::benchmark_partition(input, algorithm, warmups, samples, min_sample_ms);
  }
  py::dict d;
  d["samples_us"] = result.samples_us;
  d["iterations_per_sample"] = result.iterations_per_sample;
  d["n_pieces"] = result.n_pieces;
  d["observed_clock_tick_us"] = result.observed_clock_tick_us;
  d["median_us"] = result.median_us;
  d["p90_us"] = result.p90_us;
  d["wall_ms"] = result.wall_ms;
  return d;
}

static py::dict convexity_backend_info() {
  const auto info = gvd::convexity_backend_info();
  py::dict d;
  d["cgal_version"] = info.cgal_version;
  d["kernel"] = info.kernel;
  d["compiler"] = info.compiler;
  d["compiler_version"] = info.compiler_version;
  d["cpp_standard"] = info.cpp_standard;
  d["build_type"] = info.build_type;
  d["clock"] = info.clock;
  return d;
}

static py::dict region_voronoi_vertices(const std::vector<Arr>& rings,
                                        const std::vector<int32_t>& region_ids,
                                        const std::vector<bool>& is_hole,
                                        double dedup_tol, bool keep_degenerate,
                                        std::vector<double> bbox, double parabola_step) {
  if (rings.size() != region_ids.size() || rings.size() != is_hole.size())
    throw std::invalid_argument("rings, region_ids and is_hole must have equal length");
  std::vector<gvd::Ring> in(rings.size());
  for (std::size_t r = 0; r < rings.size(); ++r) {
    auto a = rings[r].unchecked<2>();
    if (a.ndim() != 2 || a.shape(1) != 2) throw std::invalid_argument("each ring must be (n,2)");
    in[r].region_id = region_ids[r];
    in[r].is_hole = is_hole[r];
    for (py::ssize_t i = 0; i < a.shape(0); ++i) in[r].pts.push_back({a(i, 0), a(i, 1)});
  }
  gvd::EngineOptions opt;
  opt.dedup_tol = dedup_tol;
  opt.keep_degenerate = keep_degenerate;
  if (bbox.size() == 4) opt.bbox = {bbox[0], bbox[1], bbox[2], bbox[3]};
  opt.parabola_step = parabola_step;

  gvd::EngineResult res;
  {
    py::gil_scoped_release release;
    res = gvd::compute_region_voronoi(in, opt);
  }

  const py::ssize_t V = static_cast<py::ssize_t>(res.vertices.size());
  py::array_t<double> xy({V, py::ssize_t(2)}), rho(V), kappa(V), kappa_s(V), margin(V);
  py::array_t<double> proj({V, py::ssize_t(3), py::ssize_t(2)});
  py::array_t<int32_t> regions({V, py::ssize_t(3)});
  auto XY = xy.mutable_unchecked<2>(); auto RH = rho.mutable_unchecked<1>();
  auto KA = kappa.mutable_unchecked<1>(); auto KS = kappa_s.mutable_unchecked<1>(); auto MA = margin.mutable_unchecked<1>();
  auto PR = proj.mutable_unchecked<3>(); auto RG = regions.mutable_unchecked<2>();
  for (py::ssize_t v = 0; v < V; ++v) {
    const auto& o = res.vertices[v];
    XY(v, 0) = o.x[0]; XY(v, 1) = o.x[1];
    RH(v) = o.rho; KA(v) = o.kappa; KS(v) = o.kappa_sorted; MA(v) = o.margin;
    for (int k = 0; k < 3; ++k) {
      RG(v, k) = o.regions[k];
      PR(v, k, 0) = o.proj[k][0]; PR(v, k, 1) = o.proj[k][1];
    }
  }
  // edges of Vor{C_k}: pairs (E,2), offsets (E+1), points (P,2)
  const py::ssize_t E = static_cast<py::ssize_t>(res.region_edges.size());
  py::ssize_t P = 0;
  for (const auto& e : res.region_edges) P += static_cast<py::ssize_t>(e.polyline.size());
  py::array_t<int32_t> epairs({E, py::ssize_t(2)});
  py::array_t<int64_t> eoff(E + 1);
  py::array_t<double> epts({P, py::ssize_t(2)});
  auto EP = epairs.mutable_unchecked<2>(); auto EO = eoff.mutable_unchecked<1>();
  auto EX = epts.mutable_unchecked<2>();
  py::ssize_t k = 0;
  for (py::ssize_t e = 0; e < E; ++e) {
    EP(e, 0) = res.region_edges[e].regions[0]; EP(e, 1) = res.region_edges[e].regions[1];
    EO(e) = k;
    for (const auto& q : res.region_edges[e].polyline) { EX(k, 0) = q[0]; EX(k, 1) = q[1]; ++k; }
  }
  EO(E) = k;

  py::dict d;
  d["vertices"] = xy; d["regions"] = regions; d["rho"] = rho;
  d["projections"] = proj; d["kappa"] = kappa; d["kappa_sorted"] = kappa_s; d["margin"] = margin;
  d["edge_pairs"] = epairs; d["edge_offsets"] = eoff; d["edge_points"] = epts;
  d["bbox"] = std::vector<double>(res.bbox_used.begin(), res.bbox_used.end());
  d["num_sites"] = res.num_sites;
  d["num_voronoi_vertices"] = res.num_voronoi_vertices;
  d["n_unbounded_parabolas_skipped"] = res.n_unbounded_parabolas_skipped;
  d["n_unreliable_vertices"] = res.n_unreliable_vertices;
  d["n_exact_recomputed_vertices"] = res.n_exact_recomputed_vertices;
  d["n_exact_recomputed_edge_endpoints"] = res.n_exact_recomputed_edge_endpoints;
  d["n_unreliable_edges_skipped"] = res.n_unreliable_edges_skipped;
  return d;
}

PYBIND11_MODULE(_gvd_engine, m) {
  m.doc() = "CGAL Segment_Delaunay_graph_2 engine for generalized canopy-region Voronoi vertices";
  m.def("region_voronoi_vertices", &region_voronoi_vertices,
        py::arg("rings"), py::arg("region_ids"), py::arg("is_hole"),
        py::arg("dedup_tol") = 1e-9, py::arg("keep_degenerate") = false,
        py::arg("bbox") = std::vector<double>(), py::arg("parabola_step") = 0.05);
  m.def("kappa_from_units", &gvd::kappa_from_units);
  m.def("kappa_invariant", &gvd::kappa_invariant);
  m.def("classify_polygon", &classify_polygon, py::arg("vertices"),
        "Validate and classify one hole-free polygon using exact CGAL geometry.");
  m.def("convexity_backend_info", &convexity_backend_info);
  m.def("partition_polygon", &partition_polygon, py::arg("vertices"),
        py::arg("algorithm") = "greene");
  m.def("benchmark_partition", &benchmark_partition, py::arg("vertices"),
        py::arg("algorithm") = "greene", py::arg("warmups") = 5,
        py::arg("samples") = 31, py::arg("min_sample_ms") = 10.0);
  m.attr("CGAL_VERSION") = CGAL_VERSION_STR;
}
