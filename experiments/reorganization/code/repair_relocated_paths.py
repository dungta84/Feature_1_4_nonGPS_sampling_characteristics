"""Repair experiment entry points and links after the authorized artifact move."""
from pathlib import Path
import hashlib
import json
import os
import re

ROOT = Path(__file__).resolve().parents[3]
RUN = ROOT / "experiments/reorganization/runs/run_20261011_120631_295716"
MANIFEST = json.loads((RUN / "metrics/relocation_manifest.json").read_text(encoding="utf-8"))
if (RUN / "metrics/path_repairs.json").exists():
    raise SystemExit("Paths have already been repaired; this is a one-time relocation utility.")
CHANGES = []


def sha(data):
    return hashlib.sha256(data).hexdigest()


def edit(path, transform, reason):
    path = ROOT / path
    before = path.read_bytes()
    text = before.decode("utf-8-sig").replace("\r\n", "\n")
    updated = transform(text)
    if updated == text:
        return
    newline = "\r\n" if b"\r\n" in before else "\n"
    after = updated.replace("\n", newline).encode("utf-8")
    if before.startswith(b"\xef\xbb\xbf"):
        after = b"\xef\xbb\xbf" + after
    path.write_bytes(after)
    CHANGES.append(dict(path=path.relative_to(ROOT).as_posix(), reason=reason,
                        before_sha256=sha(before), after_sha256=sha(after)))


UAV = "experiments/uav_localization"
CONVEX = "experiments/convex_partition"
OUTPUTS = UAV + "/results"


def relocate_strings(text):
    for move in sorted(MANIFEST["moves"], key=lambda m: len(m["old"]), reverse=True):
        text = text.replace(move["old"], move["new"])
        if "/" in move["old"]:
            text = text.replace(move["old"].replace("/", "\\"), move["new"].replace("/", "\\"))
    return text


for name in ("benchmark_convex_partition.py", "generate_partition_fixtures.py", "plot_convexity_fixture.py"):
    edit(f"{CONVEX}/code/{name}",
         lambda t: relocate_strings(t).replace("Path(__file__).resolve().parents[1]", "Path(__file__).resolve().parents[3]"),
         "Repair repository root after moving experiment script")

edit(f"{CONVEX}/code/generate_partition_fixtures.py",
     lambda t: t.replace("from pathlib import Path", "from pathlib import Path\nfrom datetime import datetime")
                .replace('DEFAULT = ROOT / "tests/fixtures/partition/partition_cases.geojson"',
                         'DEFAULT = (ROOT / "experiments/convex_partition/runs" /\n'
                         '           datetime.now().strftime("run_%Y%m%d_%H%M%S_%f") /\n'
                         '           "geometry/partition_cases.geojson")'),
     "Default experimental fixture generation to a fresh experiment run")

for name in ("run_crop_rotate_scale.py", "run_pipeline_steps.py", "run_real_image.py", "run_voronoi_consistency.py", "evaluate_fixed_heading.py", "generate_query.py", "run_uav_localization.py"):
    def repair_uav(text, name=name):
        text = relocate_strings(text)
        if name == "generate_query.py":
            return text
        text = text.replace("from pathlib import Path", "from pathlib import Path\nfrom datetime import datetime")
        setup = ('ROOT = Path(__file__).resolve().parents[3]\n'
                 'EXPERIMENT = ROOT / "experiments/uav_localization"\n'
                 'RUN_ID = datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")\n')
        if name == "run_uav_localization.py":
            text = text.replace('OUT = Path(__file__).resolve().parent / "output"',
                                setup + 'OUT = EXPERIMENT / "runs/synthetic_localization" / RUN_ID')
        else:
            text = text.replace("HERE = Path(__file__).resolve().parent", setup + 'HERE = ROOT / "examples"')
            if name == "evaluate_fixed_heading.py":
                text = text.replace('default=HERE.parent / "results" / "fixed_heading"',
                                    'default=EXPERIMENT / "runs/fixed_heading" / RUN_ID')
            else:
                group = {"run_crop_rotate_scale.py": "crop_rotate_scale", "run_pipeline_steps.py": "pipeline_steps",
                         "run_real_image.py": "real_image", "run_voronoi_consistency.py": "voronoi_consistency"}[name]
                text = re.sub(r'OUT = HERE / "output[^"\n]*"',
                              f'OUT = EXPERIMENT / "runs/{group}" / RUN_ID', text)
        if name == "run_crop_rotate_scale.py":
            text = text.replace('OUT = OUT.parent / f"output_crops_{args.veg}_{args.regions}"',
                                'OUT = EXPERIMENT / f"runs/crop_rotate_scale_{args.veg}_{args.regions}" / RUN_ID')
        if name == "run_voronoi_consistency.py":
            text = text.replace("    import sys\n    sys.path.insert(0, str(HERE))\n", "")
        return text
    edit(f"{UAV}/code/{name}", repair_uav,
         "Keep input image path and route new experiment outputs to timestamped runs")

for name in ("rerun_tests.py", "verify_results.py", "write_index.py"):
    edit(f"{CONVEX}/{name}", relocate_strings, "Repair relocated experiment paths")

edit(f"{UAV}/tex-examples/make_tex_tables.py",
     lambda t: t.replace('EX = HERE.parent / "examples"', 'EX = HERE.parent / "results"'),
     "Read archived experiment output from its new location")

edit("experiments/segmentation_comparison/code/compare_segmentations.py",
     lambda t: t.replace("ROOT / 'results' / 'compact_set_audit'", "ROOT / 'experiments' / 'compact_set_audit'"),
     "Repair compact-set audit provenance lookup")

for method in ("ConvexHull", "RDP"):
    edit(f"experiments/polygon_boundary_preprocessing/code/{method}/configs/default.json",
         lambda t: t.replace("examples/output_steps/", OUTPUTS + "/output_steps/"),
         "Read unchanged GeoJSON from the relocated output directory")

for name in ("test_fixed_heading.py", "test_polygon_convexity.py", "test_polygon_partition.py"):
    edit(f"tests/{name}", relocate_strings, "Repair regression references to moved experiment scripts/artifacts")
edit("tests/test_query_generation.py",
     lambda t: t.replace('/ "examples" / "generate_query.py"',
                         '/ "experiments" / "uav_localization" / "code" / "generate_query.py"'),
     "Repair moved query-generator entry point")

edit("README.md", relocate_strings, "Repair current usage and artifact paths")
edit("docs/Task01_Convex_and_Algo1/README.md",
     lambda t: t.replace("`results/convex_partition/", "`experiments/convex_partition/")
                .replace("`examples/output_steps/", "`" + OUTPUTS + "/output_steps/"),
     "Update current output navigation")


def map_path(path, reverse=False):
    for move in sorted(MANIFEST["moves"], key=lambda m: len(m["new" if reverse else "old"]), reverse=True):
        src, dest = (move["new"], move["old"]) if reverse else (move["old"], move["new"])
        if path == src or path.startswith(src + "/"):
            return dest + path[len(src):]
    return path


markdown = {ROOT / "README.md", *(ROOT / "docs").rglob("*.md")}
for move in MANIFEST["moves"]:
    dest = ROOT / move["new"]
    if dest.is_dir():
        markdown.update(dest.rglob("*.md"))
for folder in ("experiments/polygon_boundary_preprocessing/docs", "experiments/segmentation_comparison", "tests/fixtures"):
    markdown.update((ROOT / folder).rglob("*.md"))

for path in sorted(markdown):
    if not path.is_file():
        continue
    def repair_links(text, path=path):
        old_base = (ROOT / map_path(path.relative_to(ROOT).as_posix(), reverse=True)).parent
        def link(match):
            target = match.group(2)
            if re.match(r"^[a-zA-Z][\w+.-]*:", target) or target.startswith("#"):
                return match.group(0)
            plain, sep, anchor = target.partition("#")
            old_target = (old_base / plain).resolve()
            if not old_target.is_relative_to(ROOT):
                return match.group(0)
            new_target = ROOT / map_path(old_target.relative_to(ROOT).as_posix())
            if not new_target.exists():
                return match.group(0)  # Preserve already absent historical references.
            relative = Path(os.path.relpath(new_target, path.parent)).as_posix()
            if plain.endswith("/"):
                relative += "/"
            return match.group(1) + relative + (sep + anchor if sep else "") + ")"
        return re.sub(r"(!?\[[^\]\n]*\]\()([^\s)]+)\)", link, text)
    edit(path.relative_to(ROOT), repair_links, "Repair Markdown link targets; preserve historical prose and dates")

edit("AGENTS.md",
     lambda t: t.replace("- Store classification outputs under `results/convex_partition/check_convex/` and partition outputs under `results/convex_partition/partition/`, including partition convex controls. Use fresh per-run subdirectories, with figures, metrics, geometry and logs separated; never overwrite historical outputs. These generated paths are ignored by Git.",
                        "- The owner requested consolidation under `experiments/` on 2026-10-11. Keep all new experiment scripts, configurations, figures, metrics, geometry, logs and test artifacts there. Classification belongs under `experiments/convex_partition/check_convex/`; partition belongs under `experiments/convex_partition/partition/`, including convex controls. Use fresh per-run subdirectories; never overwrite historical outputs. See `experiments/README.md`.\n"
                        "- Develop and compare proposed changes inside `experiments/` first. Modify or reorganize production files only after the owner explicitly finalizes the approach. Relocation-related script/config/test/link repairs are authorized; geometry algorithms remain unchanged.\n"
                        "- Run new regression checks with `.venv312/Scripts/python.exe -B experiments/run_tests.py`; it keeps pytest logs, JUnit metrics, cache and temporary test files in a fresh `experiments/regression/runs/` directory without changing TEMP/TMP."),
     "Record the owner's experiment-first workflow and new artifact locations")

edit(".gitignore",
     lambda t: t.replace("# Local editor settings and credentials", 
                        "# Fresh experiment runs; source/configuration/docs remain reviewable\n"
                        "/experiments/**/runs/\n"
                        "/experiments/compact_set_audit/run_*/\n"
                        "/experiments/uav_localization/results/fixed_heading*/\n"
                        "/experiments/uav_localization/results/output_verification_*/\n\n"
                        "# Local editor settings and credentials"),
     "Keep new generated runs ignored while retaining experiment source and archived tracked artifacts")

(RUN / "metrics/path_repairs.json").write_text(json.dumps(CHANGES, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"edited_files": len({c['path'] for c in CHANGES}), "path_repair_records": len(CHANGES)}))
