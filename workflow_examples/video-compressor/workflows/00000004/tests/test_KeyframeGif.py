import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

from ag_ui_workflow.workflow_types import StepRunOutput

NODE_PATH = Path(__file__).resolve().parent.parent / "KeyframeGif.py"


def load_node_module():
    spec = importlib.util.spec_from_file_location("KeyframeGif", NODE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["KeyframeGif"] = module
    spec.loader.exec_module(module)
    return module


module = load_node_module()
KeyframeGif = module.KeyframeGif


def make_video(path, duration=4, rate=30):
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate={rate}",
        "-t", str(duration), "-c:v", "libx264", "-g", "10", "-keyint_min", "10",
        "-pix_fmt", "yuv420p", str(path),
    ]
    subprocess.run(cmd, check=True, timeout=60)
    return path


def deps(path, duration=4.0):
    plan = {
        "source_path": str(path), "source_duration": duration, "display_width": 640,
        "display_height": 360, "mode": "maximum", "source_fps": 30.0,
    }
    return {"CompressVideo": StepRunOutput(card={}, derived={"plan": plan, "video_path": str(path)})}


def session(tmp_path):
    return {"__flowx_workflow_root__": str(tmp_path), "__flowx_request_id__": "test-run"}


def test_identity():
    node = KeyframeGif()
    meta = node.step_meta()
    assert meta["id"] == "KeyframeGif"
    assert meta["dependencies"] == ["CompressVideo"]
    assert KeyframeGif.INPUT_REQUIRED is False


def test_generates_bounded_animated_gif(tmp_path):
    path = make_video(tmp_path / "source.mp4")
    output = KeyframeGif().process_input("", deps(path), session(tmp_path))
    gif_path = Path(output.derived["gif_path"])
    assert gif_path.is_file()
    assert output.derived["under_limit"] is True
    assert output.derived["gif_bytes"] < 15 * 1024 * 1024
    assert output.derived["frame_count"] >= 8
    with Image.open(gif_path) as image:
        assert image.format == "GIF"
        assert image.is_animated
        assert image.n_frames == output.derived["frame_count"]
        assert image.width == output.derived["width"]
    assert output.card["kind"] == "image"
    assert output.card["media"].startswith("runs/test-run/media/KeyframeGif/")


def test_adaptive_limit_is_respected(tmp_path, monkeypatch):
    path = make_video(tmp_path / "source.mp4", duration=3)
    monkeypatch.setattr(module, "MAX_BYTES", 250_000)
    output = KeyframeGif().process_input("", deps(path, duration=3.0), session(tmp_path))
    assert output.derived["gif_bytes"] < 250_000
    assert output.derived["target_width"] <= 960


def test_selects_even_keyframes():
    ffprobe = "/usr/local/bin/ffprobe"
    source = Path("/Users/xiechuxi/Desktop/截图/Screen Recording 2026-12-07 at 13.24.47.mov")
    if not source.is_file():
        pytest.skip("sample video unavailable")
    times = module._keyframe_times(ffprobe, source, 1175.83, 12)
    assert len(times) == 12
    assert times == sorted(times)
    assert times[0] < times[-1]


def test_missing_source_rejected(tmp_path):
    path = tmp_path / "missing.mp4"
    with pytest.raises(FileNotFoundError, match="源视频不存在"):
        KeyframeGif().process_input("", deps(path), session(tmp_path))
