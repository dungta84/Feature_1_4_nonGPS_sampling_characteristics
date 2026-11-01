"""Move a selected, reviewed run unchanged to Phase 02. Explicit invocation only.

    --run outputs/run --method random_walker --review docs/VISUAL_REVIEW.md

Selection metadata stays OUTSIDE the frozen run. Code/tools are not promoted.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from .artifacts import ROOT, STUDY, file_hash, fresh_directory, hashes_under, write_json

PHASE02 = ROOT / "experiments/algo_1/testing/02_segmentation/runs/trials/river_tree_segmentation"


def publish_result(source: Path, method: str, review: Path) -> Path:
    if source.is_symlink():
        raise ValueError("Run symlinks are not supported for byte-preserving relocation")
    source = source.resolve()
    outputs = (STUDY / "outputs").resolve()
    if not source.is_relative_to(outputs) or source == outputs:
        raise ValueError("Only a run inside this study's outputs may be moved")
    if method not in ("baseline", "random_walker"):
        raise ValueError("Select baseline or random_walker explicitly")
    if not review.is_file():
        raise ValueError("A nonempty visual review file is required")
    review_bytes = review.read_bytes()
    if not review_bytes.decode("utf-8").strip():
        raise ValueError("A nonempty visual review file is required")
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    summary = json.loads((source / "summary.json").read_text(encoding="utf-8"))
    if not manifest.get("complete") or not summary.get("complete"):
        raise ValueError("Cannot publish an incomplete run")
    if hashes_under(source, excluded=("manifest.json",)) != manifest["files"]:
        raise ValueError("Source artifact hashes do not match its completion manifest")
    if source.is_symlink() or any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError("Run symlinks are not supported for byte-preserving relocation")
    before = hashes_under(source)
    destination = fresh_directory(PHASE02, "report")
    bundle = destination / "run"
    relocation = {"source": source.relative_to(ROOT).as_posix(),
                  "target": bundle.relative_to(ROOT).as_posix(), "selected_method": method,
                  "review_source": str(review.resolve()), "review_sha256": file_hash(review),
                  "files_sha256_before": before, "relocation_verified": False,
                  "pipeline_integration": False}
    write_json(destination / "relocation.json", relocation)
    shutil.move(str(source), str(bundle))
    after = hashes_under(bundle)
    if after != before:
        raise RuntimeError(f"Relocation hash mismatch; preserve both evidence and destination: {destination}")
    (destination / "visual_review.md").write_bytes(review_bytes)
    relocation.update(files_sha256_after=after, relocation_verified=True)
    write_json(destination / "relocation.json", relocation)
    (destination / "summary.md").write_text(
        f"# Selected river / tree result\n\nMethod: {method}. Code remains experimental.\n\n"
        "[Frozen comparison](run/summary.md) · [Visual review](visual_review.md) · "
        "[Relocation hashes](relocation.json)\n", encoding="utf-8")
    # The README links to this small status document; never rewrite the run.
    status = STUDY / "docs/PHASE02_RESULT.md"
    status.parent.mkdir(parents=True, exist_ok=True)
    report_link = Path(os.path.relpath(destination / "summary.md", status.parent)).as_posix()
    status.write_text(f"# Kết quả đã chọn cho Phase 02\n\nPhương pháp: `{method}`.\n\n"
                      f"[Bundle báo cáo và kiểm tra hash]({report_link}).\n\n"
                      "Code/công cụ vẫn ở folder nghiên cứu; chưa tích hợp lọc descriptor.\n", encoding="utf-8")
    readme = STUDY / "README.md"
    if readme.is_file():
        old_link = source.relative_to(STUDY).as_posix()
        new_link = Path(os.path.relpath(bundle, STUDY)).as_posix()
        text = readme.read_text(encoding="utf-8")
        readme.write_text(text.replace(f"({old_link}/", f"({new_link}/"), encoding="utf-8")
    # The index generator only changes the ignored local index, never a run.
    subprocess.run([sys.executable, "-B", str(ROOT / "experiments/algo_1/testing/code/index_results.py")],
                   cwd=ROOT, check=True)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="Path relative to this research folder")
    parser.add_argument("--method", choices=("baseline", "random_walker"), required=True)
    parser.add_argument("--review", type=Path, required=True, help="Visual review relative to this research folder")
    args = parser.parse_args()
    source = args.run if args.run.is_absolute() else STUDY / args.run
    review = args.review if args.review.is_absolute() else STUDY / args.review
    print(publish_result(source, args.method, review))


if __name__ == "__main__":
    main()
