// generalized_voronoi_engine.cpp -- see header for the mathematical contract.
#include "generalized_voronoi_engine.h"

#include <CGAL/Simple_cartesian.h>
#include <CGAL/Segment_Delaunay_graph_2.h>
#include <CGAL/Segment_Delaunay_graph_filtered_traits_2.h>
#include <CGAL/Segment_Delaunay_graph_storage_traits_with_info_2.h>
#include <CGAL/squared_distance_2.h>
#include <CGAL/CORE_Expr.h>
#include <CGAL/Parabola_segment_2.h>
#include <CGAL/Segment_Delaunay_graph_traits_2.h>

#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <stdexcept>
#include <tuple>

namespace gvd {
namespace {

// ---------------------------------------------------------------- CGAL types
// Region-id set attached to each site. A site normally belongs to exactly one
// region; a set is needed only if identical sites from two regions merge.
using RegionSet = std::vector<int32_t>;

struct ConvertInfo {
  // endpoint of a segment site inherits the segment's regions
  RegionSet operator()(const RegionSet& info, bool /*is_src*/) const { return info; }
  // sub-segment created by an intersection keeps the supporting segment's info
  RegionSet operator()(const RegionSet& info0, const RegionSet& /*info1*/,
                       bool /*first*/) const { return info0; }
};

struct MergeInfo {
  RegionSet operator()(const RegionSet& a, const RegionSet& b) const {
    RegionSet r(a);
    r.insert(r.end(), b.begin(), b.end());
    std::sort(r.begin(), r.end());
    r.erase(std::unique(r.begin(), r.end()), r.end());
    return r;
  }
};

// Exact predicates (filtered: interval arithmetic, exact fallback),
// double constructions of Voronoi vertices (verified; see face_dual).
using K   = CGAL::Simple_cartesian<double>;
// The sites are the boundary segments of the pairwise-disjoint closed regions
// C_k of STEP 1, so no two segments cross: the "without intersections" traits
// apply.  Their exact fallback is division-free (Integral_domain_without_division_tag),
// which avoids the division by zero that the "with intersections" traits hit
// (Gmpq) on some near-degenerate configurations.
using Gt  = CGAL::Segment_Delaunay_graph_filtered_traits_without_intersections_2<K>;
using St  = CGAL::Segment_Delaunay_graph_storage_traits_with_info_2<
              Gt, RegionSet, ConvertInfo, MergeInfo>;
using SDG = CGAL::Segment_Delaunay_graph_2<Gt, St>;
using Point_2   = Gt::Point_2;
using Site_2    = Gt::Site_2;

using P2 = std::array<double, 2>;

// Access to the end points of CGAL's Parabola_segment_2 (protected members).
struct ParabolaArc : public CGAL::Parabola_segment_2<Gt> {
  explicit ParabolaArc(const CGAL::Parabola_segment_2<Gt>& b) : CGAL::Parabola_segment_2<Gt>(b) {}
  Gt::Point_2 end1() const { return this->p1; }
  Gt::Point_2 end2() const { return this->p2; }
};

// Exact construction of a Voronoi vertex (circumcentre of three sites) with
// CORE::Expr (closed under sqrt).  Used only when the double construction of
// the main traits fails the equidistance check (near-degenerate triples).
using EK  = CGAL::Simple_cartesian<CORE::Expr>;
using EGt = CGAL::Segment_Delaunay_graph_traits_2<EK, CGAL::Field_with_sqrt_tag>;

EGt::Site_2 to_exact(const Site_2& s) {
  auto ep = [](const Point_2& p) { return EGt::Point_2(EK::FT(CGAL::to_double(p.x())),
                                                       EK::FT(CGAL::to_double(p.y()))); };
  if (s.is_point()) return EGt::Site_2::construct_site_2(ep(s.point()));
  const auto sg = s.segment();
  return EGt::Site_2::construct_site_2(ep(sg.source()), ep(sg.target()));
}

double site_dist(const Site_2& s, const P2& x) {
  if (s.is_point()) {
    const Point_2 p = s.point();
    return std::hypot(x[0] - CGAL::to_double(p.x()), x[1] - CGAL::to_double(p.y()));
  }
  const auto sg = s.segment();
  const double ax = CGAL::to_double(sg.source().x()), ay = CGAL::to_double(sg.source().y());
  const double bx = CGAL::to_double(sg.target().x()), by = CGAL::to_double(sg.target().y());
  const double dx = bx - ax, dy = by - ay, L2 = dx * dx + dy * dy;
  double t = L2 > 0 ? ((x[0] - ax) * dx + (x[1] - ay) * dy) / L2 : 0.0;
  t = std::min(1.0, std::max(0.0, t));
  return std::hypot(x[0] - ax - t * dx, x[1] - ay - t * dy);
}

// Voronoi vertex dual to a finite face: double construction, verified by the
// equidistance residual; recomputed exactly if the check fails.
struct DualVertex { P2 x; bool exact_recomputed; bool reliable; };
// tol_abs: absolute equidistance tolerance; far: distance from the domain
// centre beyond which the double construction is not trusted (catastrophic
// cancellation in near-degenerate triples yields huge spurious circumcentres).
template <class FaceHandle>
DualVertex face_dual(const SDG& sdg, FaceHandle f, double tol_abs, const P2& centre, double far) {
  const Point_2 X = sdg.primal(f);
  P2 x{CGAL::to_double(X.x()), CGAL::to_double(X.y())};
  auto resid = [&](const P2& y) {
    double d[3], m = 0;
    for (int i = 0; i < 3; ++i) { d[i] = site_dist(f->vertex(i)->site(), y); m += d[i] / 3; }
    double r = 0;
    for (int i = 0; i < 3; ++i) r = std::max(r, std::fabs(d[i] - m));
    return std::pair<double, double>(r, m);
  };
  auto ok = [&](const P2& y) {
    return std::isfinite(y[0]) && std::isfinite(y[1]) &&
           std::hypot(y[0] - centre[0], y[1] - centre[1]) <= far && resid(y).first <= tol_abs;
  };
  if (ok(x)) return {x, false, true};
  // Exact recomputation is only attempted for non-degenerate triples: for two
  // exactly parallel segments or three collinear points the tangent circle is
  // at infinity and the exact construction divides by zero (GMP -> SIGFPE).
  {
    Site_2 t[3] = {f->vertex(0)->site(), f->vertex(1)->site(), f->vertex(2)->site()};
    std::vector<std::array<double, 4>> segs3;
    std::vector<P2> pts3;
    for (const auto& st : t) {
      if (st.is_point()) pts3.push_back({CGAL::to_double(st.point().x()), CGAL::to_double(st.point().y())});
      else {
        const auto sg = st.segment();
        segs3.push_back({CGAL::to_double(sg.source().x()), CGAL::to_double(sg.source().y()),
                         CGAL::to_double(sg.target().x()), CGAL::to_double(sg.target().y())});
      }
    }
    for (std::size_t a = 0; a < segs3.size(); ++a)
      for (std::size_t b = a + 1; b < segs3.size(); ++b) {
        const double ux = segs3[a][2] - segs3[a][0], uy = segs3[a][3] - segs3[a][1];
        const double vx = segs3[b][2] - segs3[b][0], vy = segs3[b][3] - segs3[b][1];
        if (std::fabs(ux * vy - uy * vx) <= 1e-12 * std::hypot(ux, uy) * std::hypot(vx, vy))
          return {x, false, false};                    // parallel pair: vertex at infinity
      }
    if (pts3.size() == 3) {
      const double o = (pts3[1][0] - pts3[0][0]) * (pts3[2][1] - pts3[0][1]) -
                       (pts3[1][1] - pts3[0][1]) * (pts3[2][0] - pts3[0][0]);
      if (o == 0.0) return {x, false, false};         // collinear points
    }
  }
  const EGt::Point_2 E = EGt().construct_svd_vertex_2_object()(
      to_exact(f->vertex(0)->site()), to_exact(f->vertex(1)->site()), to_exact(f->vertex(2)->site()));
  x = {CGAL::to_double(E.x()), CGAL::to_double(E.y())};
  // an exactly constructed far vertex is genuine; equidistance re-checked (relative)
  const auto rm = resid(x);
  return {x, true, std::isfinite(x[0]) && std::isfinite(x[1]) && rm.first <= 1e-9 * std::max(1.0, rm.second)};
}


// Nearest point of a site (point or open segment) to x.
P2 project_on_site(const Site_2& s, const Point_2& x) {
  if (s.is_point()) {
    const Point_2 p = s.point();
    return {CGAL::to_double(p.x()), CGAL::to_double(p.y())};
  }
  const auto seg = s.segment();
  const double ax = CGAL::to_double(seg.source().x()), ay = CGAL::to_double(seg.source().y());
  const double bx = CGAL::to_double(seg.target().x()), by = CGAL::to_double(seg.target().y());
  const double px = CGAL::to_double(x.x()), py = CGAL::to_double(x.y());
  const double dx = bx - ax, dy = by - ay;
  const double L2 = dx * dx + dy * dy;
  double t = L2 > 0 ? ((px - ax) * dx + (py - ay) * dy) / L2 : 0.0;
  t = std::min(1.0, std::max(0.0, t));
  return {ax + t * dx, ay + t * dy};
}

double seg_dist(const P2& p, const P2& a, const P2& b) {
  const double dx = b[0] - a[0], dy = b[1] - a[1];
  const double L2 = dx * dx + dy * dy;
  double t = L2 > 0 ? ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2 : 0.0;
  t = std::min(1.0, std::max(0.0, t));
  const double qx = a[0] + t * dx - p[0], qy = a[1] + t * dy - p[1];
  return std::sqrt(qx * qx + qy * qy);
}

// Even-odd point-in-ring test.
bool in_ring(const P2& p, const std::vector<P2>& r) {
  bool c = false;
  for (std::size_t i = 0, j = r.size() - 1; i < r.size(); j = i++) {
    if (((r[i][1] > p[1]) != (r[j][1] > p[1])) &&
        (p[0] < (r[j][0] - r[i][0]) * (p[1] - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]))
      c = !c;
  }
  return c;
}

}  // namespace

double kappa_from_units(const P2& ui, const P2& uj, const P2& ul) {
  // J = [a b; c d]
  const double a = ui[0] - uj[0], b = ui[1] - uj[1];
  const double c = uj[0] - ul[0], d = uj[1] - ul[1];
  const double fro2 = a * a + b * b + c * c + d * d;
  const double det = std::fabs(a * d - b * c);
  // singular values s1 >= s2: s1^2 + s2^2 = fro2, s1 * s2 = det
  const double disc = std::sqrt(std::max(0.0, fro2 * fro2 - 4.0 * det * det));
  const double s2sq = std::max(0.0, 0.5 * (fro2 - disc));
  return std::sqrt(s2sq);
}

double kappa_invariant(const P2& ui, const P2& uj, const P2& ul) {
  return std::max({kappa_from_units(uj, ui, ul),    // middle = i
                   kappa_from_units(ui, uj, ul),    // middle = j
                   kappa_from_units(ui, ul, uj)});  // middle = l
}

EngineResult compute_region_voronoi(const std::vector<Ring>& rings,
                                    const EngineOptions& opt) {
  EngineResult out;

  // ------------------------------------------------ canonical segment list
  struct Seg { int32_t rid; P2 a, b; };
  std::vector<Seg> segs;
  std::map<int32_t, std::vector<std::size_t>> rings_of_region;
  for (std::size_t r = 0; r < rings.size(); ++r) {
    const auto& R = rings[r];
    if (R.pts.size() < 3) throw std::invalid_argument("ring with < 3 vertices");
    rings_of_region[R.region_id].push_back(r);
    for (std::size_t i = 0; i < R.pts.size(); ++i) {
      P2 a = R.pts[i], b = R.pts[(i + 1) % R.pts.size()];
      if (a == b) continue;
      if (b < a) std::swap(a, b);
      segs.push_back({R.region_id, a, b});
    }
  }
  if (rings_of_region.size() < 3)
    throw std::invalid_argument("at least three distinct regions are required");
  std::sort(segs.begin(), segs.end(), [](const Seg& s, const Seg& t) {
    return std::tie(s.rid, s.a, s.b) < std::tie(t.rid, t.a, t.b);
  });
  segs.erase(std::unique(segs.begin(), segs.end(), [](const Seg& s, const Seg& t) {
    return s.rid == t.rid && s.a == t.a && s.b == t.b; }), segs.end());

  // ------------------------------------------------ CGAL segment Voronoi
  SDG sdg;
  for (const auto& s : segs) {
    Site_2 site = Site_2::construct_site_2(Point_2(s.a[0], s.a[1]), Point_2(s.b[0], s.b[1]));
    sdg.insert(site, RegionSet{s.rid});
  }
  out.num_sites = segs.size();
  out.num_voronoi_vertices = sdg.number_of_faces();

  // ------------------------------------------------ domain scale (tolerances, clipping)
  std::array<double, 4> bb = opt.bbox;
  if (!(bb[0] < bb[1] && bb[2] < bb[3])) {
    double x0 = std::numeric_limits<double>::infinity(), x1 = -x0, y0 = x0, y1 = -x0;
    for (const auto& sg : segs)
      for (const auto& q : {sg.a, sg.b}) {
        x0 = std::min(x0, q[0]); x1 = std::max(x1, q[0]);
        y0 = std::min(y0, q[1]); y1 = std::max(y1, q[1]);
      }
    const double mx = 0.1 * (x1 - x0), my = 0.1 * (y1 - y0);
    bb = {x0 - mx, x1 + mx, y0 - my, y1 + my};
  }
  out.bbox_used = bb;
  const P2 centre{0.5 * (bb[0] + bb[1]), 0.5 * (bb[2] + bb[3])};
  const double diag = std::hypot(bb[1] - bb[0], bb[3] - bb[2]);
  const double tol_abs = opt.vertex_residual_tol * diag;
  const double far = 1e3 * diag;

  // ------------------------------------------------ order-3 vertices
  const double inf = std::numeric_limits<double>::infinity();
  std::vector<Order3Vertex> raw;
  std::size_t n_unreliable = 0, n_exact = 0;
  for (auto f = sdg.finite_faces_begin(); f != sdg.finite_faces_end(); ++f) {
    const RegionSet* inf3[3];
    for (int i = 0; i < 3; ++i) inf3[i] = &f->vertex(i)->storage_site().info();
    // each of the three sites must belong to exactly one region, and the
    // three regions must be pairwise distinct (Definition 9.1)
    bool ok = true;
    for (int i = 0; i < 3; ++i) ok = ok && inf3[i]->size() == 1;
    if (!ok) continue;
    const int32_t r0 = (*inf3[0])[0], r1 = (*inf3[1])[0], r2 = (*inf3[2])[0];
    if (r0 == r1 || r1 == r2 || r0 == r2) continue;

    const DualVertex dv = face_dual(sdg, f, tol_abs, centre, far);
    if (dv.exact_recomputed) ++n_exact;
    if (!dv.reliable) { ++n_unreliable; continue; }
    const P2 x = dv.x;
    const Point_2 X(x[0], x[1]);

    // reject vertices lying inside a region (x* must be in Omega \ U C_k)
    bool inside = false;
    for (const auto& kv : rings_of_region) {
      int parity = 0;
      for (std::size_t r : kv.second) parity ^= in_ring(x, rings[r].pts) ? 1 : 0;
      if (parity) { inside = true; break; }
    }
    if (inside) continue;

    // order the triple ascending, with projections
    std::array<std::pair<int32_t, P2>, 3> tri;
    for (int i = 0; i < 3; ++i)
      tri[i] = {(*inf3[i])[0], project_on_site(f->vertex(i)->site(), X)};
    std::sort(tri.begin(), tri.end(), [](auto& a, auto& b) { return a.first < b.first; });

    Order3Vertex v;
    v.x = x;
    double rho = 0.0;
    std::array<P2, 3> u;
    for (int i = 0; i < 3; ++i) {
      v.regions[i] = tri[i].first;
      v.proj[i] = tri[i].second;
      const double dx = x[0] - tri[i].second[0], dy = x[1] - tri[i].second[1];
      const double di = std::sqrt(dx * dx + dy * dy);
      rho += di / 3.0;
      u[i] = {dx / di, dy / di};
    }
    if (!(rho > 0)) continue;
    v.rho = rho;
    v.kappa_sorted = kappa_from_units(u[0], u[1], u[2]);
    v.kappa = kappa_invariant(u[0], u[1], u[2]);

    // margin m(x*) = min_{k not in triple} d_k(x*) - rho*   (eq. 9.3)
    double dmin = inf;
    for (const auto& s : segs) {
      if (s.rid == v.regions[0] || s.rid == v.regions[1] || s.rid == v.regions[2]) continue;
      dmin = std::min(dmin, seg_dist(x, s.a, s.b));
    }
    v.margin = dmin - rho;
    raw.push_back(v);
  }

  out.n_unreliable_vertices = n_unreliable;
  out.n_exact_recomputed_vertices = n_exact;
  // ------------------------------------------------ dedup + canonical order
  std::sort(raw.begin(), raw.end(), [](const Order3Vertex& a, const Order3Vertex& b) {
    return std::tie(a.x, a.regions) < std::tie(b.x, b.regions);
  });
  for (const auto& v : raw) {
    bool dup = false;
    for (auto it = out.vertices.rbegin(); it != out.vertices.rend(); ++it) {
      if (v.x[0] - it->x[0] > opt.dedup_tol) break;
      if (std::fabs(v.x[1] - it->x[1]) <= opt.dedup_tol &&
          std::fabs(v.x[0] - it->x[0]) <= opt.dedup_tol) {
        // same geometric point reached by several faces: a 4+-region tie
        dup = true;
        it->margin = std::min(it->margin, 0.0);
        if (v.regions != it->regions) {
          it->kappa = std::min(it->kappa, v.kappa);
          it->kappa_sorted = std::min(it->kappa_sorted, v.kappa_sorted);
        }
        break;
      }
    }
    if (!dup) out.vertices.push_back(v);
  }
  if (!opt.keep_degenerate) {
    out.vertices.erase(std::remove_if(out.vertices.begin(), out.vertices.end(),
                        [&](const Order3Vertex& v) {
                          return !(v.margin > opt.dedup_tol * (1.0 + v.rho)); }),
                       out.vertices.end());
  }

  // ------------------------------------------------ edges of the diagram of the sets C_k
  // Liang-Barsky: parameter interval [t0, t1] of p + t d inside the bbox
  auto clip = [&](const P2& p, const P2& d, double t0, double t1, std::vector<P2>& pl) {
    const double P[4] = {-d[0], d[0], -d[1], d[1]};
    const double Q[4] = {p[0] - bb[0], bb[1] - p[0], p[1] - bb[2], bb[3] - p[1]};
    for (int k = 0; k < 4; ++k) {
      if (P[k] == 0.0) { if (Q[k] < 0) return; continue; }
      const double r = Q[k] / P[k];
      if (P[k] < 0) t0 = std::max(t0, r); else t1 = std::min(t1, r);
    }
    if (t0 > t1) return;
    pl.push_back({p[0] + t0 * d[0], p[1] + t0 * d[1]});
    pl.push_back({p[0] + t1 * d[0], p[1] + t1 * d[1]});
  };
  const double big = 1e12;
  auto tp = [](const Point_2& q) { return P2{CGAL::to_double(q.x()), CGAL::to_double(q.y())}; };
  // Exact point-segment bisector (parabola with focus F and directrix AB),
  // sampled between two points P, Q lying on it:
  //   X(s) = A + (sF + s) t + ((s^2 + d^2) / (2 d)) n,
  // t = unit direction of AB, n = unit normal towards F, d = dist(F, line AB).
  auto parabola = [&](const P2& F, const P2& A, const P2& B, const P2& P, const P2& Q,
                      std::vector<P2>& pl) {
    double tx = B[0] - A[0], ty = B[1] - A[1];
    const double L = std::hypot(tx, ty);
    if (L == 0) { pl = {P, Q}; return; }
    tx /= L; ty /= L;
    double nx = -ty, ny = tx;
    double d = (F[0] - A[0]) * nx + (F[1] - A[1]) * ny;
    if (d < 0) { nx = -nx; ny = -ny; d = -d; }
    if (d < 1e-12) { pl = {P, Q}; return; }                  // degenerate: straight piece
    const double sF = (F[0] - A[0]) * tx + (F[1] - A[1]) * ty;
    const double sP = (P[0] - A[0]) * tx + (P[1] - A[1]) * ty - sF;
    const double sQ = (Q[0] - A[0]) * tx + (Q[1] - A[1]) * ty - sF;
    // Restrict to the part that can meet the bbox: |X(s) - A| >= |sF + s|, so
    // |sF + s| > Rb = |A - centre| + half-diagonal implies X(s) outside the bbox.
    // (A far endpoint P or Q, e.g. from a near-degenerate vertex, is thus never
    // joined by a long chord.)
    const double cx = 0.5 * (bb[0] + bb[1]), cy = 0.5 * (bb[2] + bb[3]);
    const double Rb = std::hypot(A[0] - cx, A[1] - cy) + 0.5 * std::hypot(bb[1] - bb[0], bb[3] - bb[2]);
    const double lo = std::max(std::min(sP, sQ), -Rb - sF), hi = std::min(std::max(sP, sQ), Rb - sF);
    pl.clear();
    if (!(lo <= hi)) return;                                   // arc entirely outside the bbox
    const double nd = std::ceil((hi - lo) / opt.parabola_step) + 1.0;
    const int n = int(std::max(2.0, std::min(4096.0, nd)));
    const bool fwd = sP <= sQ;
    const bool keepP = fwd ? (lo == sP) : (hi == sP);          // P not clamped away
    const bool keepQ = fwd ? (hi == sQ) : (lo == sQ);
    for (int k = 0; k < n; ++k) {
      const double u = double(k) / (n - 1);
      const double s = fwd ? lo + (hi - lo) * u : hi - (hi - lo) * u;
      if (k == 0 && keepP) { pl.push_back(P); continue; }       // exact shared vertex
      if (k == n - 1 && keepQ) { pl.push_back(Q); continue; }
      const double h = (s * s + d * d) / (2 * d);
      pl.push_back({A[0] + (sF + s) * tx + h * nx, A[1] + (sF + s) * ty + h * ny});
    }
  };
  std::size_t n_skipped = 0, n_exact_edges = 0, n_skipped_unreliable_edges = 0;
  for (auto e = sdg.finite_edges_begin(); e != sdg.finite_edges_end(); ++e) {
    auto f = e->first; const int i = e->second;
    const auto va = f->vertex(SDG::ccw(i)), vb = f->vertex(SDG::cw(i));
    const auto& a = va->storage_site().info();
    const auto& b = vb->storage_site().info();
    if (a.size() != 1 || b.size() != 1 || a[0] == b[0]) continue;   // same set: not an edge of Vor{C_k}
    RegionVoronoiEdge E;
    E.regions = {std::min(a[0], b[0]), std::max(a[0], b[0])};
    // CGAL's primal of the edge: segment, ray, line or parabolic arc (CGAL
    // resolves the topology, including edges whose far vertex is at 'infinity').
    CGAL::Object o = sdg.primal(*e);
    auto g = f->neighbor(i);
    // verified (possibly exactly recomputed) Voronoi vertices at the edge ends
    DualVertex dF{{0, 0}, false, false}, dG{{0, 0}, false, false};
    if (!sdg.is_infinite(f)) { dF = face_dual(sdg, f, tol_abs, centre, far); n_exact_edges += dF.exact_recomputed; }
    if (!sdg.is_infinite(g)) { dG = face_dual(sdg, g, tol_abs, centre, far); n_exact_edges += dG.exact_recomputed; }
    Gt::Segment_2 sg; Gt::Ray_2 ry; Gt::Line_2 ln; CGAL::Parabola_segment_2<Gt> ps;
    if (CGAL::assign(sg, o)) {
      if (!dF.reliable || !dG.reliable) { ++n_skipped_unreliable_edges; continue; }
      clip(dF.x, {dG.x[0] - dF.x[0], dG.x[1] - dF.x[1]}, 0.0, 1.0, E.polyline);
    } else if (CGAL::assign(ry, o)) {
      const DualVertex& src = dF.reliable ? dF : dG;              // the finite end
      if (!src.reliable) { ++n_skipped_unreliable_edges; continue; }
      const auto dv = ry.direction().vector();
      clip(src.x, {CGAL::to_double(dv.x()), CGAL::to_double(dv.y())}, 0.0, big, E.polyline);
    } else if (CGAL::assign(ln, o)) {
      const auto dv = ln.direction().vector();
      clip(tp(ln.point(0)), {CGAL::to_double(dv.x()), CGAL::to_double(dv.y())}, -big, big, E.polyline);
    } else if (CGAL::assign(ps, o)) {
      if (!dF.reliable || !dG.reliable) { ++n_skipped_unreliable_edges; continue; }
      const Gt::Line_2 dl = ps.line();                         // directrix
      parabola(tp(ps.center()), tp(dl.point(0)), tp(dl.point(1)), dF.x, dG.x, E.polyline);
    } else {
      ++n_skipped;
    }
    if (E.polyline.size() >= 2) out.region_edges.push_back(std::move(E));
  }
  out.n_unbounded_parabolas_skipped = n_skipped;
  out.n_exact_recomputed_edge_endpoints = n_exact_edges;
  out.n_unreliable_edges_skipped = n_skipped_unreliable_edges;   // kept for API stability (0)
  std::sort(out.region_edges.begin(), out.region_edges.end(),
            [](const RegionVoronoiEdge& x, const RegionVoronoiEdge& y) {
              return std::tie(x.regions, x.polyline) < std::tie(y.regions, y.polyline); });
  return out;
}

}  // namespace gvd
