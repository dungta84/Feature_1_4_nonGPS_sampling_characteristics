"""One-time phase organization; geometry and localization algorithms are unchanged."""
from pathlib import Path
import hashlib
import json
import os
import re

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "experiments/algorithm_1"
RUN = ROOT / "experiments/reorganization/runs/run_20261011_122742_404340"
MANIFEST = json.loads((RUN / "metrics/phase_relocation.json").read_text(encoding="utf-8"))
if (RUN / "metrics/path_repairs.json").exists():
    raise SystemExit("The phase organization has already been applied.")
CHANGES = []


def edit(path, transform, reason):
    path = ROOT / path
    before = path.read_bytes()
    text = before.decode("utf-8-sig").replace("\r\n", "\n")
    updated = transform(text)
    if updated == text:
        return
    newline = "\r\n" if b"\r\n" in before else "\n"
    after = updated.replace("\n", newline).encode("utf-8")
    path.write_bytes(after)
    CHANGES.append(dict(path=path.relative_to(ROOT).as_posix(), reason=reason,
                        before_sha256=hashlib.sha256(before).hexdigest(),
                        after_sha256=hashlib.sha256(after).hexdigest()))


def mapped(path, reverse=False):
    for move in sorted(MANIFEST["moves"], key=lambda m: len(m["new" if reverse else "old"]), reverse=True):
        src, dest = (move["new"], move["old"]) if reverse else (move["old"], move["new"])
        if path == src or path.startswith(src + "/"):
            return dest + path[len(src):]
    return path


def strings(text):
    for move in sorted(MANIFEST["moves"], key=lambda m: len(m["old"]), reverse=True):
        text = text.replace(move["old"], move["new"])
        text = text.replace(move["old"].replace("/", "\\"), move["new"].replace("/", "\\"))
    return text


PHASES = [
    dict(id=1, folder="phase_01_input", title="Input và tọa độ", paper_steps=[], roadmap="B0",
         inputs="Ảnh reference/query, nguồn ảnh, GSD hoặc tọa độ pixel, crop parameters.",
         outputs="RGB chuẩn hóa, image metadata, query PNG và ground-truth JSON riêng.",
         acceptance="Khai báo kích thước/kênh màu, gốc tọa độ, chiều y và đơn vị; không suy ra GPS từ crop.",
         production=[("image_io.py", "load_rgb; generate_query"), ("data_types.py", "GeoRaster.pixel_to_world"), ("reference_map.py", "DroneParams.gsd")],
         planned_files=["prepare_input.py"], tasks={"generate_query": "phase_01_input/code/generate_query.py"}),
    dict(id=2, folder="phase_02_segmentation", title="Segmentation và fields Φ, g", paper_steps=[1], roadmap="B1 (fields/labels)",
         inputs="RGB, segmentation parameters, observation domain Ω.",
         outputs="Vegetation/water masks, labels, Φ, g và segmentation overlay.",
         acceptance="Φ nằm trong [0,1], g không âm/hữu hạn; công thức field và scale được ghi rõ.",
         production=[("image_io.py", "SegmentationParams; SegmentedImage; segment_rgb; excess_green")],
         planned_files=["segmentation.py", "fields.py"], tasks={"compare_segmentations": "phase_02_segmentation/code/compare_segmentations.py"}),
    dict(id=3, folder="phase_03_compact_sets", title="Compact sets C_k", paper_steps=[1], roadmap="B1 (regions)",
         inputs="Labels/masks từ phase 02 và observation domain Ω.",
         outputs="C_k theo ID gốc, labels sau xử lý, compact-set GeoJSON và topology report.",
         acceptance="Nonempty compact sets; ID gốc được giữ; báo cáo holes/components/separation và diện tích bị đổi.",
         production=[("canopy_regions.py", "find_canopy_regions; region_geometry; CanopyRegions"), ("uav_localization.py", "separate_touching; masks_to_regions")],
         planned_files=["compact_sets.py", "validate_regions.py"], tasks={"audit_compact_sets": "phase_03_compact_sets/code/audit_compact_sets.py"}),
    dict(id=4, folder="phase_04_gvd", title="Generalized Voronoi", paper_steps=[2], roadmap="B2",
         inputs="C_k và Ω; các pieces phải được nhóm theo ID cha.",
         outputs="Distances/lower envelope, V_k, bisectors, ownership-consistency figures/metrics.",
         acceptance="Khoảng cách tới set, không tới centroid; convex pieces không thành sites độc lập; tolerances được ghi rõ.",
         production=[("region_voronoi.py", "generalized_voronoi_of_regions; RegionVoronoiDiagram"), ("voronoi_wrapper.py", "region_voronoi_vertices")],
         planned_files=["generalized_voronoi.py", "validate_ownership.py"], tasks={}),
    dict(id=5, folder="phase_05_candidates", title="Candidate extraction", paper_steps=[3], roadmap="B3",
         inputs="GVD/distance fields, C_k, optional prescribed boundary Γ.",
         outputs="Candidates với x,y,type,active_region_ids,tie_residual; candidate overlay.",
         acceptance="Interior ties có 3 ID gốc khác nhau, ngoài union; Γ candidates là nearest pairwise ties; kiểm tra residual và degeneracies.",
         production=[("uav_localization.py", "extract_candidates; interface_candidates; stability_filter; inside_domain"), ("voronoi_wrapper.py", "region_voronoi_vertices")],
         planned_files=["interior_candidates.py", "boundary_candidates.py", "candidate_validation.py"], tasks={}),
    dict(id=6, folder="phase_06_descriptor", title="Radial–angular descriptor", paper_steps=[4,5,6,7], roadmap="B4",
         inputs="Candidates, Φ, g, radius, radial/angular bins và pixel-area weights.",
         outputs="W_geom, W_app, S=W_geom⊕W_app, bin metadata và descriptor figures.",
         acceptance="Ví dụ paper: 4 rings ×16 sectors → N=64, S=128D; finite/nonnegative; disk∩Ω; không tự normalize.",
         production=[("uav_localization.py", "cell_index; sabd; normalize"), ("data_types.py", "SABDConfig")],
         planned_files=["bins.py", "integral_blocks.py", "descriptor.py"], tasks={}),
    dict(id=7, folder="phase_07_matching", title="Reference database và matching", paper_steps=[8], roadmap="B5 (database/matching)",
         inputs="Query/reference two-block descriptors, candidate IDs, reference positions/transforms, fixed positive λg, λa.",
         outputs="Versioned reference database, all-pairs/argmin match records, winner/runner-up diagnostics.",
         acceptance="Weighted Euclidean; weights cố định trước evaluation; raw two-block vectors; empty/ambiguous outcomes rõ ràng.",
         production=[("uav_localization.py", "build_reference_database; match_descriptors"), ("reference_map.py", "ReferenceMap.build; ReferenceMap.save; ReferenceMap.load")],
         planned_files=["reference_database.py", "weighted_matching.py"], tasks={}),
    dict(id=8, folder="phase_08_localization", title="Map position và evaluation", paper_steps=[9,10], roadmap="B5 (position), B6",
         inputs="Matched reference candidate và justified map position; ground truth dùng sau inference.",
         outputs="Returned candidate map position, predictions, evaluation figures, per-stage timing/failure logs.",
         acceptance="Truy vết query candidate → reference candidate → map position; image-center pose là extension riêng; same-image crop không chứng minh flight accuracy.",
         production=[("reference_map.py", "ReferenceMap.localize; ReferenceMap.overlay; LocalizationResult"), ("uav_localization.py", "localize"), ("pose.py", "match_pose")],
         planned_files=["localization.py", "evaluation.py", "run_algorithm_1.py"],
         tasks={"fixed_heading": "phase_08_localization/code/evaluate_fixed_heading.py", "pipeline_steps": "phase_08_localization/code/run_pipeline_steps.py", "real_image": "phase_08_localization/code/run_real_image.py", "crop_rotate_scale": "phase_08_localization/code/run_crop_rotate_scale.py", "synthetic_localization": "phase_08_localization/code/run_uav_localization.py", "voronoi_consistency": "phase_08_localization/code/run_voronoi_consistency.py"}),
]

# Repair existing entry points without changing numerical algorithms.
for p in (BASE / "phase_08_localization/code").glob("*.py"):
    edit(p.relative_to(ROOT), lambda t: strings(t).replace("Path(__file__).resolve().parents[3]", "Path(__file__).resolve().parents[4]"), "Repair deeper phase location and fresh output root")
edit("experiments/algorithm_1/phase_02_segmentation/code/compare_segmentations.py",
     lambda t: t.replace("Path(__file__).resolve().parents[3]", "Path(__file__).resolve().parents[4]")
                .replace("ROOT / 'experiments' / 'compact_set_audit'", "ROOT / 'experiments' / 'algorithm_1' / 'phase_03_compact_sets' / 'runs'"),
     "Repair repository root and audit lookup after phase relocation")

for filename in ("README.md", "tests/test_fixed_heading.py", "tests/test_query_generation.py", "tests/test_polygon_convexity.py", "python/gvd_uav/polygon_convexity.py", "experiments/convex_partition/rerun_tests.py", "experiments/convex_partition/write_index.py", "docs/Task01_Convex_and_Algo1/README.md", "experiments/polygon_boundary_preprocessing/code/ConvexHull/configs/default.json", "experiments/polygon_boundary_preprocessing/code/RDP/configs/default.json"):
    def repair(t, filename=filename):
        t = strings(t)
        if filename == "tests/test_query_generation.py":
            t = t.replace('/ "experiments" / "uav_localization" / "code" / "generate_query.py"',
                          '/ "experiments" / "algorithm_1" / "phase_01_input" / "code" / "generate_query.py"')
        return t
    edit(filename, repair, "Repair references to relocated experiment scripts/data")

# Repair existing links while leaving dated prose and recorded run data intact.
docs = {ROOT / "README.md", *(ROOT / "docs").rglob("*.md"), *(ROOT / "experiments/convex_partition").rglob("*.md")}
docs.update(BASE.rglob("*.md"))
for p in sorted(docs):
    old_base = (ROOT / mapped(p.relative_to(ROOT).as_posix(), reverse=True)).parent
    def links(text, p=p, old_base=old_base):
        def replace(m):
            target = m.group(2)
            if re.match(r"^[a-zA-Z][\w+.-]*:", target) or target.startswith("#"):
                return m.group(0)
            plain, sep, anchor = target.partition("#")
            old_target = (old_base / plain).resolve()
            if not old_target.is_relative_to(ROOT):
                return m.group(0)
            new_target = ROOT / mapped(old_target.relative_to(ROOT).as_posix())
            if not new_target.exists():
                return m.group(0)
            relative = Path(os.path.relpath(new_target, p.parent)).as_posix()
            return m.group(1) + relative + ("/" if plain.endswith("/") else "") + (sep + anchor if sep else "") + ")"
        return re.sub(r"(!?\[[^\]\n]*\]\()([^\s)]+)\)", replace, text)
    edit(p.relative_to(ROOT), links, "Repair current link targets; preserve historical prose")

# Keep the original audit execution source in its historical log; expose a fresh-run copy.
original = BASE / "phase_03_compact_sets/runs/run_20261011_114057_5157/logs/audit_compact_sets.py"
audit = original.read_text(encoding="utf-8").replace("OUT=Path(__file__).parent.parent",
    'from uuid import uuid4\nROOT=Path(__file__).resolve().parents[4]\n'
    'OUT=ROOT/"experiments/algorithm_1/phase_03_compact_sets/runs"/("run_"+uuid4().hex[:10])\n'
    'OUT.mkdir(parents=True,exist_ok=False)\n'
    'for directory in ("figures","geometry","metrics","logs"):\n    (OUT/directory).mkdir()')
(BASE / "phase_03_compact_sets/code").mkdir(parents=True, exist_ok=True)
(BASE / "phase_03_compact_sets/code/audit_compact_sets.py").write_text(audit, encoding="utf-8")

for phase in PHASES:
    path = BASE / phase["folder"]
    for directory in ("code", "configs", "docs", "runs"):
        (path / directory).mkdir(parents=True, exist_ok=True)
    phase["algorithm_1_status"] = "not_implemented"
    phase["production_sources"] = [{"file": "python/gvd_uav/" + file, "symbols": symbols} for file, symbols in phase.pop("production")]
    phase["planned_files"] = ["code/" + file for file in phase["planned_files"]]
    contract = dict(phase_id=phase["id"], title=phase["title"], paper_steps=phase["paper_steps"], roadmap=phase["roadmap"],
                    algorithm_1_status=phase["algorithm_1_status"], inputs=phase["inputs"], outputs=phase["outputs"],
                    acceptance=phase["acceptance"], production_sources=phase["production_sources"],
                    planned_files=phase["planned_files"], baseline_tasks=phase["tasks"])
    (path / "configs/phase.json").write_text(json.dumps(contract, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    refs = "\n".join(f"- [{Path(ref['file']).name}](../../../../{ref['file']}): `{ref['symbols']}`." for ref in phase["production_sources"])
    steps = ", ".join(map(str, phase["paper_steps"])) or "Chuẩn bị offline/query, trước Algorithm 1"
    doc = (f"# Phase {phase['id']:02d} — {phase['title']}\n\n"
           f"Paper steps: **{steps}**. Implementation-plan mapping: **{phase['roadmap']}**.\n\n"
           f"Input: {phase['inputs']}\n\nOutput: {phase['outputs']}\n\nAcceptance: {phase['acceptance']}\n\n"
           "Algorithm 1 theo manuscript: **chưa triển khai**. Các task đã có là baseline/audit legacy, không phải chứng nhận compliance.\n\n"
           f"Các module sẽ triển khai trong experiment sau khi chốt contract: {', '.join('`'+f+'`' for f in phase['planned_files'])}.\n\n"
           f"## Production sources hiện tại\n\n{refs}\n\n"
           "Production functions chỉ được liên kết ở đây, không sao chép hoặc tách thuật toán trong lần sắp xếp này.\n")
    (path / "docs/CONTRACT.md").write_text(doc, encoding="utf-8")
    (path / "code/README.md").write_text(
        f"# Code — phase {phase['id']:02d}\n\nXem [contract](../docs/CONTRACT.md) và [config](../configs/phase.json).\n\n"
        + ("Script baseline hiện có: " + ", ".join('`'+Path(v).name+'`' for v in phase["tasks"].values()) + ".\n\n" if phase["tasks"] else "Chưa có script độc lập thực thi Algorithm 1 cho phase này.\n\n")
        + "Tên file dự kiến: " + ", ".join('`'+Path(f).name+'`' for f in phase["planned_files"]) + ". Đây là vị trí triển khai tiếp, không phải file đã hoàn thành.\n", encoding="utf-8")
    notice = (f"> **Phase {phase['id']:02d}: {phase['title']}.** Xem [contract](docs/CONTRACT.md), [code](code/), [config](configs/phase.json) và [phase index](../README.md). Algorithm 1 chưa được triển khai; script hiện có là baseline legacy.\n\n")
    if (path / "README.md").exists():
        edit((path / "README.md").relative_to(ROOT), lambda t, notice=notice: notice + strings(t), "Add current phase navigation to experiment README")
    else:
        (path / "README.md").write_text(f"# Phase {phase['id']:02d} — {phase['title']}\n\n" + notice + "Mỗi lượt mới vào `runs/<run_id>/{figures,metrics,geometry,logs}/`; không ghi đè archive.\n", encoding="utf-8")

(BASE / "phases.json").write_text(json.dumps(dict(schema_version=1, scope="phase organization and legacy baseline execution", production_reorganization=False, phases=PHASES), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
edit("AGENTS.md", lambda t: t.replace("See `experiments/README.md`.", "See `experiments/README.md`. Algorithm 1 experiments are organized into eight engineering phases under `experiments/algorithm_1/`; use its `phases.json` and per-phase contracts. Keep new phase code/config/docs/runs in the corresponding phase. Folder creation and legacy baselines do not establish Algorithm 1 compliance."), "Record phase-specific experiment locations")
(RUN / "metrics/path_repairs.json").write_text(json.dumps(CHANGES, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(dict(phases=len(PHASES), path_repair_records=len(CHANGES))))
