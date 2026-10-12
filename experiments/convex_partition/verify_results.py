"""Read back every new dataset result and verify exported geometry/provenance."""
from pathlib import Path
import argparse
from collections import defaultdict
import csv
import hashlib
import json
import xml.etree.ElementTree as ET

from shapely.geometry import Polygon
from gvd_uav.polygon_convexity import classify_polygon
from gvd_uav.polygon_partition import verify_partition

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments/convex_partition"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def rows(path):
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-name", required=True)
    args = parser.parse_args()
    require(Path(args.run_name).name == args.run_name, "invalid run name")
    manifest_path = RESULTS / f"verification_{args.run_name}.json"
    evidence = read(manifest_path)
    require(evidence["status"] in ("commands_passed", "verified"), "commands did not pass")
    require(all(c["exit_code"] == 0 for c in evidence["commands"]), "failed execution")
    output = {name: ROOT / path for name, path in evidence["output_directories"].items()}
    checked = []
    for kind, count in (("non_convex", 106), ("convex", 20)):
        path = output[f"check_convex_{kind}"]
        summary = read(path / "metrics/convexity_summary.json")
        table = rows(path / "metrics/convexity_classification.csv")
        expected_convex = kind == "convex"
        require(len(table) == count and summary["counts"]["total"] == count, "classification count mismatch")
        require(summary["counts"]["valid"] == count and not summary["failures"], "classification failures")
        require(all(r["is_valid"] == "True" and r["is_convex"] == str(expected_convex) for r in table),
                "unexpected classification")
        require({int(r["region_id"]) for r in table} == set(range(1, count + 1)), "classification IDs changed")
        checked.append(dict(stage="check_convex", dataset=kind, counts=summary["counts"],
                            source_sha256=summary["dataset"]["sha256"]))
        source = read(Path(summary["dataset"]["path"]))
        originals = {f["properties"]["region_id"]: f["geometry"]["coordinates"][0] for f in source["features"]}
        for algorithm in ("greene", "hertel_mehlhorn"):
            backend_dir = output[f"partition_{kind}"] / algorithm
            partition = read(backend_dir / "metrics/partition_summary.json")
            parent_rows = rows(backend_dir / "metrics/partition_regions.csv")
            require(partition["counts"]["successful_partitions"] == count and not partition["failures"],
                    "partition failures")
            require(len(parent_rows) == count and all(r["is_partition_valid"] == "True" for r in parent_rows),
                    "partition CSV mismatch")
            require(partition["provenance"]["geojson_sha256"] == summary["dataset"]["sha256"],
                    "partition/classification used different inputs")
            require(all(r["is_partition_valid"] and r["cgal_partition_valid"] and r["exact_area_preserved"]
                        and r["no_new_vertices"] and r["independent_valid"] for r in partition["per_region"]),
                    "partition checks did not pass")
            features = read(backend_dir / "geometry/convex_pieces.geojson")["features"]
            require(len(features) == partition["counts"]["total_pieces"], "exported piece count mismatch")
            groups = defaultdict(list)
            seen = set()
            for feature in features:
                props = feature["properties"]
                parent, piece_id = props["parent_region_id"], props["piece_id"]
                require(parent in originals and (parent, piece_id) not in seen, "invalid/duplicate piece identity")
                seen.add((parent, piece_id))
                require(props["display_id"] == f"{parent}.{piece_id}" and props["algorithm"] == algorithm,
                        "exported parent labels changed")
                ring = feature["geometry"]["coordinates"][0]
                require(ring[0] == ring[-1], "output ring is not closed")
                source_vertices = {tuple(v) for v in originals[parent]}
                require(all(tuple(v) in source_vertices for v in ring), "export invented a new vertex")
                classification = classify_polygon(ring)
                require(classification["is_valid"] and classification["is_convex"], "exported piece not convex")
                groups[parent].append(dict(vertices=ring[:-1]))
            require(set(groups) == set(originals), "export lost an original parent")
            reread_checks = [verify_partition(originals[parent], pieces) for parent, pieces in groups.items()]
            require(all(r["independent_valid"] for r in reread_checks), "exported geometry coverage failed")
            if expected_convex:
                require(partition["counts"]["unchanged_convex"] == count and len(features) == count,
                        "convex input was divided")
                require(all(len(pieces) == 1 and Polygon(originals[parent]).equals(Polygon(pieces[0]["vertices"]))
                            for parent, pieces in groups.items()), "convex geometry changed")
            checked.append(dict(stage="partition", dataset=kind, algorithm=algorithm, counts=partition["counts"],
                                exported_piece_count=len(features), verified_exported_convex_pieces=len(features),
                                verified_parent_coverage=len(groups),
                                maximum_symmetric_difference_m2=max(r["symmetric_difference_area"] for r in reread_checks),
                                maximum_overlap_m2=max(r["overlap_area"] for r in reread_checks),
                                maximum_boundary_discrepancy_m=max(r["boundary_discrepancy"] for r in reread_checks)))
            print(f"Verified partition {kind}/{algorithm}: {count} parents, {len(features)} pieces", flush=True)
    suites = list(ET.parse(output["partition_non_convex"] / "metrics/pytest.xml").getroot().iter("testsuite"))
    regression = {key: sum(int(s.attrib.get(key, "0")) for s in suites)
                  for key in ("tests", "failures", "errors", "skipped")}
    require(regression["tests"] > 0 and regression["failures"] == 0 and regression["errors"] == 0,
            "regression suite failed")
    for source in evidence["sources"]:
        require(digest(ROOT / source["path"]) == source["sha256"], "original source changed")
    cleanup_path = RESULTS / "cleanup_old_logs_2026_10_09.json"
    cleanup = read(cleanup_path)
    # PowerShell 5 attaches provider metadata to Get-Content strings; keep plain text.
    for log in cleanup["removed_logs"]:
        for field in ("first_lines", "last_lines"):
            log[field] = [line.get("value", "") if isinstance(line, dict) else line for line in log[field]]
        require(not (RESULTS / log["path"]).exists(), "removed historical log was recreated")
    cleanup_path.write_text(json.dumps(cleanup, indent=2) + "\n", encoding="utf-8")
    folder_cleanup_path = RESULTS / "cleanup_pre_black_white_2026_10_09.json"
    authorized_removed = {}
    if folder_cleanup_path.exists():
        folder_cleanup = read(folder_cleanup_path)
        require(folder_cleanup["status"] == "complete", "folder cleanup incomplete")
        authorized_removed = {a["path"]: a["sha256"] for a in folder_cleanup["deleted_artifacts"]}
    preserved_count = 0
    removed_count = 0
    print("Checking remaining historical artifacts and authorized deletions", flush=True)
    for artifact in cleanup["preserved_artifacts"]:
        if artifact["path"] in authorized_removed:
            require(authorized_removed[artifact["path"]] == artifact["sha256"], "deleted artifact hash mismatch")
            require(not (RESULTS / artifact["path"]).exists(), "authorized removed artifact still exists")
            removed_count += 1
        else:
            require(digest(RESULTS / artifact["path"]) == artifact["sha256"], "old non-log artifact changed")
            preserved_count += 1
    if removed_count and "preserved_old_artifacts_at_initial_verification" not in evidence:
        evidence["preserved_old_artifacts_at_initial_verification"] = evidence.get("preserved_old_artifacts")
    evidence.update(status="verified", result_checks=checked, regression=regression,
                    deleted_old_logs=cleanup["removed_log_count"],
                    preserved_old_artifacts=preserved_count,
                    authorized_deleted_old_artifacts=removed_count,
                    original_sources_unchanged=True, remaining_old_non_log_artifacts_unchanged=True,
                    old_non_log_artifacts_unchanged=removed_count == 0)
    manifest_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(status=evidence["status"], regression=regression, results=checked), indent=2))


if __name__ == "__main__":
    main()
