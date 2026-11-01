import json

import numpy as np
from PIL import Image
import pytest

from experiments.algo_1.river_tree_research.code import publish_result as publication
from experiments.algo_1.river_tree_research.code import run_experiment as runner
from experiments.algo_1.river_tree_research.code.artifacts import hashes_under, write_json
from experiments.algo_1.river_tree_research.code.river_trees import ResearchConfig


def test_failure_leaves_traceback_without_success_manifest(tmp_path, monkeypatch):
    image = tmp_path / "grey.png"
    Image.fromarray(np.full((30, 30, 3), 120, np.uint8)).save(image)
    monkeypatch.setattr(runner, "STUDY", tmp_path)

    def fail(*args):
        raise ValueError("Automatic markers require both river and tree seeds after erosion")

    monkeypatch.setattr(runner, "segment_scene", fail)
    with pytest.raises(ValueError, match="both river and tree"):
        runner.run_experiment(ResearchConfig(image=str(image)))
    run = tmp_path / "outputs/run"
    assert json.loads((run / "failure.json").read_text())["complete"] is False
    assert "ValueError" in (run / "failure.log").read_text()
    assert not (run / "manifest.json").exists()


def test_complete_run_exports_original_resolution_masks_and_frozen_sources(tmp_path, monkeypatch):
    image = tmp_path / "scene.png"
    rgb = np.full((100, 120, 3), (140, 127, 107), dtype=np.uint8)
    rgb[15:85, 12:48] = (38, 140, 30)
    rgb[20:80, 75:110] = (38, 140, 30)
    Image.fromarray(rgb).save(image)
    monkeypatch.setattr(runner, "STUDY", tmp_path)
    run = runner.run_experiment(ResearchConfig(image=str(image)))
    summary = json.loads((run / "summary.json").read_text())
    assert summary["complete"] and summary["png_roundtrip_verified"]
    assert summary["method_selected"] is None
    manifest = json.loads((run / "manifest.json").read_text())
    assert manifest["files"] == hashes_under(run, excluded=("manifest.json",))
    with Image.open(run / "masks/random_walker_labels.png") as mask:
        assert mask.size == (120, 100) and set(np.unique(mask)) == {1, 2}
    assert (run / "figures/comparison.png").is_file()
    assert (run / "source_snapshot/image_io.py").is_file()


def completed_bundle(study):
    run = study / "outputs/run"
    run.mkdir(parents=True)
    write_json(run / "summary.json", {"complete": True})
    (run / "original.bin").write_bytes(bytes(range(256)))
    write_json(run / "manifest.json", {"complete": True, "files": hashes_under(run)})
    return run


def test_publish_preserves_all_bytes_and_separates_selection_metadata(tmp_path, monkeypatch):
    study = tmp_path / "study"
    source = completed_bundle(study)
    review = study / "review.md"
    review.write_text("Visual comparison reviewed; select Random Walker for reporting.", encoding="utf-8")
    (study / "README.md").write_text("[Result](outputs/run/summary.md)", encoding="utf-8")
    before = hashes_under(source)
    monkeypatch.setattr(publication, "STUDY", study)
    monkeypatch.setattr(publication, "ROOT", tmp_path)
    monkeypatch.setattr(publication, "PHASE02", tmp_path / "testing/02_segmentation/runs/trials")
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: None)
    target = publication.publish_result(source, "random_walker", review)
    assert not source.exists()
    assert hashes_under(target / "run") == before
    relocation = json.loads((target / "relocation.json").read_text())
    assert relocation["files_sha256_before"] == relocation["files_sha256_after"]
    assert relocation["relocation_verified"] and not relocation["pipeline_integration"]
    assert "selected_method" not in json.loads((target / "run/summary.json").read_text())
    assert (study / "docs/PHASE02_RESULT.md").is_file()
    assert "(outputs/run/" not in (study / "README.md").read_text()
    assert "/run/summary.md)" in (study / "README.md").read_text()


def test_review_inside_source_is_preserved_during_move(tmp_path, monkeypatch):
    source = completed_bundle(tmp_path)
    review = source / "review.md"
    review.write_text("Reviewed.", encoding="utf-8")
    write_json(source / "manifest.json", {"complete": True,
               "files": hashes_under(source, excluded=("manifest.json",))})
    monkeypatch.setattr(publication, "STUDY", tmp_path)
    monkeypatch.setattr(publication, "ROOT", tmp_path)
    monkeypatch.setattr(publication, "PHASE02", tmp_path / "testing")
    monkeypatch.setattr(publication.subprocess, "run", lambda *a, **k: None)
    target = publication.publish_result(source, "baseline", review)
    assert (target / "visual_review.md").read_text() == "Reviewed."


def test_publish_rejects_modified_artifacts_without_moving_them(tmp_path, monkeypatch):
    source = completed_bundle(tmp_path)
    review = tmp_path / "review.md"
    review.write_text("review", encoding="utf-8")
    (source / "original.bin").write_bytes(b"changed")
    monkeypatch.setattr(publication, "STUDY", tmp_path)
    with pytest.raises(ValueError, match="hashes"):
        publication.publish_result(source, "random_walker", review)
    assert source.exists()


def test_publish_rejects_outside_research_outputs(tmp_path, monkeypatch):
    # Pytest's own tmp directory intentionally lives INSIDE real outputs.
    # Give this test a separate study to exercise an actually outside path.
    monkeypatch.setattr(publication, "STUDY", tmp_path / "different_study")
    with pytest.raises(ValueError, match="inside this study"):
        publication.publish_result(tmp_path, "random_walker", tmp_path / "review.md")
