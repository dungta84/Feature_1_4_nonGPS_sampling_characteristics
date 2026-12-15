#include "polygon_partition.h"

#include <CGAL/Exact_predicates_exact_constructions_kernel.h>
#include <CGAL/Partition_traits_2.h>
#include <CGAL/number_utils.h>
#include <CGAL/partition_2.h>
#include <CGAL/partition_is_valid_2.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <limits>
#include <list>
#include <map>
#include <set>
#include <stdexcept>

namespace gvd {
namespace {
using Kernel = CGAL::Exact_predicates_exact_constructions_kernel;
using Traits = CGAL::Partition_traits_2<Kernel>;
using Polygon = Traits::Polygon_2;
using Polygons = std::list<Polygon>;
using Clock = std::chrono::steady_clock;
double us(Clock::time_point start) {
  return std::chrono::duration<double, std::micro>(Clock::now() - start).count();
}
void check_algorithm(const std::string& algorithm) {
  if (algorithm != "greene" && algorithm != "hertel_mehlhorn")
    throw std::invalid_argument("algorithm must be greene or hertel_mehlhorn");
}
Polygon prepared(const std::vector<std::array<double, 2>>& input,
                 const PolygonConvexityResult& classification) {
  auto vertices = input;
  if (classification.closing_vertex_removed) vertices.pop_back();
  if (classification.orientation_reversed) std::reverse(vertices.begin(), vertices.end());
  Polygon polygon;
  for (const auto& p : vertices) polygon.push_back(Kernel::Point_2(p[0], p[1]));
  return polygon;
}
Polygons generate(const Polygon& polygon, bool convex,
                  const std::string& algorithm) {
  Polygons pieces;
  if (convex) pieces.push_back(polygon);
  else if (algorithm == "greene")
    CGAL::greene_approx_convex_partition_2(
        polygon.vertices_begin(), polygon.vertices_end(),
        std::back_inserter(pieces), Traits());
  else
    CGAL::approx_convex_partition_2(
        polygon.vertices_begin(), polygon.vertices_end(),
        std::back_inserter(pieces), Traits());
  return pieces;
}
double quantile(const std::vector<double>& sorted, double q) {
  const double index = q * (sorted.size() - 1);
  const auto lower = static_cast<std::size_t>(index);
  const auto upper = std::min(lower + 1, sorted.size() - 1);
  return sorted[lower] + (index - lower) * (sorted[upper] - sorted[lower]);
}
}  // namespace

PolygonPartitionResult partition_polygon(
    const std::vector<std::array<double, 2>>& vertices,
    const std::string& algorithm) {
  check_algorithm(algorithm);
  PolygonPartitionResult result;
  result.algorithm = algorithm;
  result.input = classify_polygon(vertices);  // Step A remains unchanged.
  if (!result.input.is_valid) {
    result.partition_status = "invalid_input";
    result.reason = result.input.reason;
    return result;
  }
  try {
    auto start = Clock::now();
    const Polygon polygon = prepared(vertices, result.input);
    result.preparation_time_us = us(start);
    start = Clock::now();
    Polygons pieces = generate(polygon, *result.input.is_convex, algorithm);
    result.partition_time_us = us(start);

    start = Clock::now();
    result.cgal_partition_valid = CGAL::convex_partition_is_valid_2(
        polygon.vertices_begin(), polygon.vertices_end(),
        pieces.begin(), pieces.end(), Traits());
    result.raw_cgal_partition_valid = result.cgal_partition_valid;
    // Greene can produce a T-junction: an existing vertex lies inside another
    // piece edge. The vertex-map validator expects conforming edge endpoints.
    // Subdivide OUTPUT edges at exactly collinear INPUT vertices, preserving
    // every represented set. This is explicit, outside the partition timer,
    // and does not remove/snap/move input vertices or accept a failed validator.
    // Group exact supporting lines and sorted endpoint sets. Cost is
    // O((n + E_out) log(n + E_out) + K) geometric operations, where K counts
    // inserted incidences. No all-pairs point/edge scan is performed.
    const bool raw_pieces_valid = std::all_of(pieces.begin(), pieces.end(), [](const auto& p) {
      return p.size() >= 3 && p.is_simple() && p.is_convex() && p.area() > 0;
    });
    if (!result.cgal_partition_valid && raw_pieces_valid) {
      using LineKey = std::array<Kernel::FT, 3>;
      const auto less = Kernel().less_xy_2_object();
      std::map<LineKey, std::set<Kernel::Point_2, Kernel::Less_xy_2>> line_points;
      auto key_of = [](const Kernel::Segment_2& edge) {
        const auto line = edge.supporting_line();
        LineKey key{line.a(), line.b(), line.c()};
        const auto divisor = key[0] != 0 ? key[0] : key[1];
        for (auto& value : key) value /= divisor;
        return key;
      };
      auto add_edges = [&](const Polygon& ring) {
        for (auto edge = ring.edges_begin(); edge != ring.edges_end(); ++edge) {
          auto& points = line_points[key_of(*edge)];
          points.insert(edge->source());
          points.insert(edge->target());
        }
      };
      add_edges(polygon);
      for (const auto& piece : pieces) add_edges(piece);
      for (auto& piece : pieces) {
        Polygon conforming;
        for (auto edge = piece.edges_begin(); edge != piece.edges_end(); ++edge) {
          std::vector<Kernel::Point_2> interior;
          const auto& points = line_points.at(key_of(*edge));
          const auto source = edge->source();
          const auto target = edge->target();
          const bool backwards = less(target, source);
          const auto low = backwards ? target : source;
          const auto high = backwards ? source : target;
          for (auto point = points.upper_bound(low); point != points.end() && less(*point, high); ++point)
            interior.push_back(*point);
          if (backwards) std::reverse(interior.begin(), interior.end());
          conforming.push_back(source);
          for (const auto& point : interior) conforming.push_back(point);
          result.output_boundary_vertices_inserted += interior.size();
        }
        piece = std::move(conforming);
      }
      result.cgal_partition_valid = CGAL::convex_partition_is_valid_2(
          polygon.vertices_begin(), polygon.vertices_end(),
          pieces.begin(), pieces.end(), Traits());
    }
    Kernel::FT sum_area(0);
    bool pieces_valid = !pieces.empty();
    std::set<std::array<double, 2>> original(vertices.begin(), vertices.end());
    result.no_new_vertices = true;
    for (const auto& piece : pieces) {
      pieces_valid = pieces_valid && piece.size() >= 3 && piece.is_simple() &&
                     piece.is_convex() && piece.area() > 0;
      sum_area += piece.area();
      for (const auto& point : piece)
        if (original.count({CGAL::to_double(point.x()), CGAL::to_double(point.y())}) == 0)
          result.no_new_vertices = false;
    }
    result.exact_area_preserved = sum_area == polygon.area();
    result.pieces_valid = pieces_valid;
    result.verification_time_us = us(start);
    if (!pieces_valid || !result.cgal_partition_valid ||
        !result.exact_area_preserved || !result.no_new_vertices) {
      result.partition_status = "verification_failed";
      result.reason = "CGAL partition=" + std::to_string(result.cgal_partition_valid) +
          "; positive simple convex pieces=" + std::to_string(pieces_valid) +
          "; exact area=" + std::to_string(result.exact_area_preserved) +
          "; original vertices=" + std::to_string(result.no_new_vertices);
      for (const auto& piece : pieces) {
        PartitionPiece diagnostic;
        diagnostic.area = CGAL::to_double(piece.area());
        for (const auto& p : piece)
          diagnostic.vertices.push_back({CGAL::to_double(p.x()), CGAL::to_double(p.y())});
        result.diagnostic_pieces.push_back(std::move(diagnostic));
      }
      return result;
    }

    start = Clock::now();
    for (const auto& piece : pieces) {
      PartitionPiece exported;
      exported.area = CGAL::to_double(piece.area());
      if (!std::isfinite(exported.area) || exported.area <= 0)
        throw std::runtime_error("piece area cannot be reported as finite positive float64");
      for (const auto& p : piece)
        exported.vertices.push_back({CGAL::to_double(p.x()), CGAL::to_double(p.y())});
      // Preserve convex input's working ring, including collinear vertices.
      // Nonconvex outputs get deterministic starts/order for stable piece IDs.
      if (!*result.input.is_convex)
        std::rotate(exported.vertices.begin(),
                    std::min_element(exported.vertices.begin(), exported.vertices.end()),
                    exported.vertices.end());
      result.pieces.push_back(std::move(exported));
    }
    if (!*result.input.is_convex)
      std::sort(result.pieces.begin(), result.pieces.end(),
                [](const PartitionPiece& a, const PartitionPiece& b) {
                  return a.vertices < b.vertices;
                });
    result.native_export_time_us = us(start);
    result.partition_status = *result.input.is_convex ? "unchanged_convex" : "partitioned";
  } catch (const std::exception& exc) {
    result.partition_status = "partition_failed";
    result.reason = exc.what();
    result.pieces.clear();
  }
  return result;
}

PartitionBenchmark benchmark_partition(
    const std::vector<std::array<double, 2>>& vertices,
    const std::string& algorithm, std::size_t warmups,
    std::size_t samples, double min_sample_ms) {
  check_algorithm(algorithm);
  if (samples < 1 || samples > 10000 || warmups > 10000 ||
      !std::isfinite(min_sample_ms) || min_sample_ms <= 0 || min_sample_ms > 1000)
    throw std::invalid_argument("invalid benchmark samples/warmups/min_sample_ms");
  const auto classification = classify_polygon(vertices);
  if (!classification.is_valid) throw std::invalid_argument(classification.reason);
  const Polygon polygon = prepared(vertices, classification);
  PartitionBenchmark result;
  const auto wall_start = Clock::now();
  // Observed positive tick, not a promise about timer accuracy.
  double tick = std::numeric_limits<double>::max();
  auto last = Clock::now();
  for (int i = 0; i < 10000; ++i) {
    auto now = Clock::now();
    const double elapsed = std::chrono::duration<double, std::micro>(now - last).count();
    if (elapsed > 0) tick = std::min(tick, elapsed);
    last = now;
  }
  result.observed_clock_tick_us = tick == std::numeric_limits<double>::max() ? 0 : tick;
  result.n_pieces = generate(polygon, *classification.is_convex, algorithm).size();
  auto block = [&](std::size_t count) {
    const auto start = Clock::now();
    for (std::size_t i = 0; i < count; ++i) {
      const auto pieces = generate(polygon, *classification.is_convex, algorithm);
      if (pieces.size() != result.n_pieces)
        throw std::runtime_error("non-deterministic partition piece count");
    }
    return us(start);
  };
  for (std::size_t i = 0; i < warmups; ++i) block(1);
  std::size_t iterations = 1;
  const double target = min_sample_ms * 1000;
  // Calibrate then retain at least target time per measured block.
  while (block(iterations) < target && iterations < (1u << 20)) iterations *= 2;
  for (;;) {
    result.samples_us.clear();
    bool short_block = false;
    for (std::size_t i = 0; i < samples; ++i) {
      const double duration = block(iterations);
      if (duration < target && iterations < (1u << 20)) { short_block = true; break; }
      result.samples_us.push_back(duration / iterations);
    }
    if (!short_block) break;
    iterations *= 2;
  }
  result.iterations_per_sample = iterations;
  auto sorted = result.samples_us;
  std::sort(sorted.begin(), sorted.end());
  result.median_us = quantile(sorted, 0.5);
  result.p90_us = quantile(sorted, 0.9);
  result.wall_ms = us(wall_start) / 1000;
  return result;
}
}  // namespace gvd
