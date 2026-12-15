// generalized_voronoi_engine.h
//
// CGAL compute engine for the generalized canopy-region Voronoi diagram of
// "Soft Area-Brightness Descriptors for Forest Canopy Characterization and
// GNSS-Denied UAV Localization" (Section 5.4, Definition 9.1, Theorem 9.6).
//
// Sites are closed planar regions C_1..C_K given by polygonal boundaries
// (outer rings + holes).  For a point x outside every region,
//     d_k(x) = dist(x, C_k) = dist(x, boundary(C_k)),
// so the region Voronoi diagram is the Euclidean segment Voronoi diagram of
// the boundary segments, each segment tagged with its region id.  It is
// computed with CGAL::Segment_Delaunay_graph_2 (exact filtered predicates).
//
// Output: order-3 generalized Voronoi vertices x* (three distinct regions at
// the common minimal distance rho*), with the quantities needed by the
// stability filter of Corollary 9.9: projections y_k, kappa(x*), margin m(x*).
#pragma once

#include <array>
#include <cstdint>
#include <vector>

namespace gvd {

// One closed polygonal ring (first vertex NOT repeated at the end).
struct Ring {
  std::vector<std::array<double, 2>> pts;
  int32_t region_id = -1;
  bool is_hole = false;
};

struct EngineOptions {
  // Vertices whose coordinates agree up to this tolerance (same units as the
  // input) are treated as one vertex (degenerate co-circular ties).
  double dedup_tol = 1e-9;
  // If true, also report vertices that fail the "unique three regions" test
  // (for diagnostics); they get kappa = 0, margin = 0.
  bool keep_degenerate = false;
  // Clipping box (xmin, xmax, ymin, ymax) for unbounded Voronoi edges (rays,
  // lines).  If xmin >= xmax the bounding box of the input enlarged by 10% is used.
  std::array<double, 4> bbox = {0.0, 0.0, 0.0, 0.0};
  // Sampling step (input length units) along the directrix for parabolic
  // arcs (point-segment bisectors); at most 256 points per arc.
  double parabola_step = 0.05;
  // A Voronoi vertex built in double precision is accepted if its distances to
  // the three sites agree to within this tolerance (relative to max(1, rho));
  // otherwise it is recomputed exactly (CORE::Expr) and checked again.
  double vertex_residual_tol = 1e-6;
};

// One edge of the generalized Voronoi diagram of the sets C_k: the part of
// the bisector {d_i = d_j <= d_l for all l} between two Voronoi vertices,
// sampled exactly on CGAL's primal (segment, ray, line or parabolic arc).
struct RegionVoronoiEdge {
  std::array<int32_t, 2> regions;              // (i, j), i < j
  std::vector<std::array<double, 2>> polyline; // clipped to the bbox
};

struct Order3Vertex {
  std::array<double, 2> x;                     // x*
  std::array<int32_t, 3> regions;              // (i, j, l), ascending
  double rho;                                  // rho* = d_i = d_j = d_l
  std::array<std::array<double, 2>, 3> proj;   // y_i, y_j, y_l (same order)
  double kappa;          // max over the 3 orderings of sigma_min(J): label-invariant (Prop. 9.3)
  double kappa_sorted;   // sigma_min(J) for (i,j,l) in ascending-label order, literal eq. (9.4)
  double margin;                               // m(x*), eq. (9.3); +inf if K == 3
};

struct EngineResult {
  std::vector<Order3Vertex> vertices;          // sorted lexicographically by x
  std::size_t num_sites = 0;                   // segments inserted
  std::size_t num_voronoi_vertices = 0;        // finite SDG faces
  // Edges of the Voronoi diagram of the SETS C_k (bisectors between two
  // distinct regions).  Edges between two sites of the same region (medial
  // axis inside/around one C_k) are not part of this diagram and are dropped.
  std::vector<RegionVoronoiEdge> region_edges;
  std::array<double, 4> bbox_used = {0.0, 0.0, 0.0, 0.0};
  std::size_t n_unbounded_parabolas_skipped = 0;
  std::size_t n_unreliable_vertices = 0;          // failed even after exact recomputation
  std::size_t n_exact_recomputed_vertices = 0;    // order-3 vertices recomputed with CORE::Expr
  std::size_t n_exact_recomputed_edge_endpoints = 0;
  std::size_t n_unreliable_edges_skipped = 0;
};

// Main entry point.  Deterministic: segments are inserted one by one in a
// canonical order (region id, then lexicographic endpoints).
EngineResult compute_region_voronoi(const std::vector<Ring>& rings,
                                    const EngineOptions& opt = EngineOptions());

// sigma_min of J = [(u_i-u_j)^T ; (u_j-u_l)^T] for the given order (exposed for testing)
double kappa_from_units(const std::array<double, 2>& ui,
                        const std::array<double, 2>& uj,
                        const std::array<double, 2>& ul);

// Label-invariant version: max_{orderings} sigma_min(J).  Reversing an
// ordering leaves sigma_min unchanged, so only the choice of the middle index
// matters (3 values).  Theorem 9.6 holds for every ordering, hence also for
// the maximising one.
double kappa_invariant(const std::array<double, 2>& ui,
                       const std::array<double, 2>& uj,
                       const std::array<double, 2>& ul);

}  // namespace gvd
