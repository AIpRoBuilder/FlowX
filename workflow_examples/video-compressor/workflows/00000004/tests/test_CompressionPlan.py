import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput

NODE_PATH = Path(__file__).resolve().parent.parent / "CompressionPlan.py"


def load_node_module():
    spec = importlib.util.spec_from_file_location("CompressionPlan", NODE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["CompressionPlan"] = module
    spec.loader.exec_module(module)
    return module


module = load_node_module()
CompressionPlan = module.CompressionPlan


def make_video(path, *, audio=True, size="320x240", rate=30, duration=1):
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"testsrc=size={size}:rate={rate}",
    ]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100"]
    cmd += ["-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p"]
    if audio:
        cmd += ["-c:a", "aac", "-shortest"]
    cmd += [str(path)]
    subprocess.run(cmd, check=True, timeout=30)
    return path


def settings(**overrides):
    base = {
        "mode": "balanced", "width": None, "fps": None, "crf": None, "codec": None,
        "audio_bitrate": None, "start_seconds": None, "duration_seconds": None,
    }
    base.update(overrides)
    return base


def probe(width=640, height=360, rate="30/1", duration="2.0", rotation=None, audio=True):
    video = {
        "codec_type": "video", "codec_name": "h264", "width": width, "height": height,
        "avg_frame_rate": rate, "r_frame_rate": rate, "bit_rate": "800000", "tags": {},
    }
    if rotation is not None:
        video["side_data_list"] = [{"rotation": rotation}]
    streams = [video]
    if audio:
        streams.append({"codec_type": "audio", "codec_name": "aac", "bit_rate": "128000"})
    return {"streams": streams, "format": {"duration": duration, "bit_rate": "1000000", "size": "250000"}}


def test_identity():
    node = CompressionPlan()
    meta = node.step_meta()
    assert meta["id"] == "CompressionPlan"
    assert meta["dependencies"] == ["VideoInput", "CompressionSettings"]
    assert CompressionPlan.INPUT_REQUIRED is False


def test_plan_is_built_from_real_video(tmp_path):
    path = make_video(tmp_path / "clip.mp4")
    deps = {
        "VideoInput": StepRunOutput(card={}, derived={"video_path": str(path), "source_bytes": path.stat().st_size}),
        "CompressionSettings": StepRunOutput(card={}, derived={"settings": settings()}),
    }
    output = CompressionPlan().process_input("", deps, {})
    plan = output.derived["plan"]
    assert plan["target_width"] == 320
    assert plan["target_height"] == 240
    assert plan["target_fps"] == 24
    assert plan["crf"] == 30
    assert plan["has_audio"] is True
    assert plan["audio_bitrate"] == "96k"
    assert output.derived["before"]["duration"] > 0
    assert "balanced" in output.card["summary"]


def test_maximum_mode_caps_fps_and_crf():
    built = module._build_plan(probe(rate="60/1"), settings(mode="maximum"), "/tmp/x.mp4", 1000)
    assert built["plan"]["target_fps"] == 10
    assert built["plan"]["crf"] == 32
    assert built["plan"]["audio_bitrate"] == "64k"


def test_rotation_swaps_display_and_keeps_long_edge():
    built = module._build_plan(
        probe(width=1920, height=1080, rotation=90), settings(mode="maximum", width=1440), "/tmp/x.mp4", 1000
    )
    plan = built["plan"]
    assert plan["display_width"] == 1080
    assert plan["display_height"] == 1920
    assert plan["target_width"] == 810
    assert plan["target_height"] == 1440
    assert plan["target_width"] % 2 == 0 and plan["target_height"] % 2 == 0


def test_small_video_is_not_upscaled():
    built = module._build_plan(probe(width=640, height=360), settings(mode="quality", width=2560), "/tmp/x.mp4", 1000)
    assert (built["plan"]["target_width"], built["plan"]["target_height"]) == (640, 360)
    assert built["plan"]["scale_required"] is False


def test_trim_is_clamped():
    built = module._build_plan(
        probe(duration="5.0"), settings(start_seconds=4.0, duration_seconds=10), "/tmp/x.mp4", 1000
    )
    assert built["plan"]["trim_duration"] == 1.0
    assert built["plan"]["trim_clamped"] is True


def test_start_beyond_duration_rejected():
    with pytest.raises(ValueError, match="start_seconds"):
        module._build_plan(probe(duration="3.0"), settings(start_seconds=5), "/tmp/x.mp4", 1000)


def test_audio_only_rejected():
    fake = {"streams": [{"codec_type": "audio"}], "format": {"duration": "3.0"}}
    with pytest.raises(ValueError, match="没有视频流"):
        module._build_plan(fake, settings(), "/tmp/x.mp4", 1000)


def test_missing_source_rejected():
    deps = {
        "VideoInput": StepRunOutput(card={}, derived={"video_path": "/no/such/file.mp4", "source_bytes": 1}),
        "CompressionSettings": StepRunOutput(card={}, derived={"settings": settings()}),
    }
    with pytest.raises(FileNotFoundError, match="源视频不存在"):
        CompressionPlan().process_input("", deps, {})
