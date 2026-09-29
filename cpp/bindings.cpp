// bindings.cpp -- pybind11 module `_gvd_engine` exposing the CGAL engine.
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <CGAL/version.h>

#include "generalized_voronoi_engine.h"

namespace py = pybind11;
using Arr = py::array_t<double, py::array::c_style | py::array::forcecast>;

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
  m.attr("CGAL_VERSION") = CGAL_VERSION_STR;
}
