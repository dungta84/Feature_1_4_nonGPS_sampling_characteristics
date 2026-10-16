"""Plain RGB queries preserve decoded reference pixels and isolate ground truth."""
import json
from pathlib import Path
import runpy

import numpy as np
from PIL import Image
import pytest

from gvd_uav.image_io import generate_query, load_rgb


@pytest.fixture
def reference(tmp_path):
    rgb = np.random.default_rng(42).integers(0, 256, (13, 19, 3), dtype=np.uint8)
    path = tmp_path / "reference.png"
    Image.fromarray(rgb).save(path)
    return path, rgb


@pytest.mark.parametrize("window", [(3, 2, 7, 5), (0, 0, 19, 13), (18, 12, 1, 1)])
def test_lossless_crop_and_metadata(reference, tmp_path, window):
    path, rgb = reference
    original = path.read_bytes()
    x0, y0, width, height = window
    output = tmp_path / "queries" / "query.png"
    metadata = generate_query(path, x0, y0, width, height, output)
    with Image.open(output) as image:
        assert image.format == "PNG" and image.mode == "RGB"
        np.testing.assert_array_equal(np.asarray(image), rgb[y0:y0 + height, x0:x0 + width])
    assert metadata == {"x0": x0, "y0": y0, "width": width, "height": height,
                        "center_x": x0 + width / 2, "center_y": y0 + height / 2}
    assert json.loads(output.with_suffix(".json").read_text()) == metadata
    assert path.read_bytes() == original


def test_jpeg_reference_is_saved_without_further_loss(reference, tmp_path):
    _, rgb = reference
    path = tmp_path / "reference.jpg"
    Image.fromarray(rgb).save(path, quality=85)
    decoded = load_rgb(str(path))
    output = tmp_path / "query.png"
    generate_query(path, 2, 3, 9, 4, output)
    np.testing.assert_array_equal(load_rgb(str(output)), decoded[3:7, 2:11])


@pytest.mark.parametrize("window", [
    (-1, 0, 3, 2), (0, -1, 3, 2), (0, 0, 0, 2), (0, 0, 3, 0),
    (0, 0, -3, 2), (0, 0, 3, -2), (18, 0, 2, 2), (0, 12, 2, 2),
    (20, 0, 1, 1), (0.5, 0, 3, 2), (0, 0, 3.0, 2), (True, 0, 3, 2),
])
def test_invalid_window_writes_nothing(reference, tmp_path, window):
    path, _ = reference
    output = tmp_path / "new" / "query.png"
    with pytest.raises(ValueError):
        generate_query(path, *window, output)
    assert not output.parent.exists()


def test_requires_lossless_output(reference, tmp_path):
    path, _ = reference
    with pytest.raises(ValueError, match=".png"):
        generate_query(path, 0, 0, 3, 2, tmp_path / "query.jpg")
    assert not (tmp_path / "query.jpg").exists()


@pytest.mark.parametrize("suffix", [".png", ".json"])
def test_existing_outputs_are_preserved(reference, tmp_path, suffix):
    path, _ = reference
    output = tmp_path / "query.png"
    existing = output.with_suffix(suffix)
    existing.write_bytes(b"preserve me")
    with pytest.raises(FileExistsError):
        generate_query(path, 0, 0, 3, 2, output)
    assert existing.read_bytes() == b"preserve me"
    assert not output.with_suffix(".json" if suffix == ".png" else ".png").exists()


def test_reference_cannot_be_overwritten(reference):
    path, _ = reference
    original = path.read_bytes()
    with pytest.raises(ValueError, match="reference"):
        generate_query(path, 0, 0, 3, 2, path)
    assert path.read_bytes() == original


def test_ground_truth_is_separate_from_rgb_processing(reference, tmp_path, monkeypatch):
    from gvd_uav import image_io
    def forbidden(*args, **kwargs):
        pytest.fail("crop generation must not segment the reference")
    monkeypatch.setattr(image_io, "segment_rgb", forbidden)
    path, _ = reference
    output = tmp_path / "query.png"
    generate_query(path, 2, 3, 7, 4, output)
    before = load_rgb(str(output))
    output.with_suffix(".json").write_text('{"center_x": 999, "center_y": 999}')
    np.testing.assert_array_equal(load_rgb(str(output)), before)


def test_generate_query_cli(reference, tmp_path, capsys):
    path, rgb = reference
    script = Path(__file__).resolve().parents[1] / "experiments" / "algorithm_1" / "phase_01_input" / "code" / "generate_query.py"
    main = runpy.run_path(str(script))["main"]
    output = tmp_path / "query.png"
    assert main(["--reference", str(path), "--x0", "2", "--y0", "3",
                 "--width", "7", "--height", "4", "--out", str(output)]) == 0
    assert json.loads(capsys.readouterr().out)["center_x"] == 5.5
    with Image.open(output) as image:
        np.testing.assert_array_equal(np.asarray(image), rgb[3:7, 2:9])
