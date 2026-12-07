import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput

NODE_PATH = Path(__file__).resolve().parent.parent / "CompressVideo.py"


def load_node_module():
    spec = importlib.util.spec_from_file_location("CompressVideo", NODE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["CompressVideo"] = module
    spec.loader.exec_module(module)
    return module


module = load_node_module()
CompressVideo = module.CompressVideo


def make_video(path, *, audio=False, duration=1):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100"]
    cmd += ["-t", str(duration), "-c:v", "libx264", "-pix_fmt", "yuv420p"]
    if audio:
        cmd += ["-c:a", "aac", "-shortest"]
    cmd += [str(path)]
    subprocess.run(cmd, check=True, timeout=30)
    return path


def plan_for(path, has_audio=False):
    return {
        "mode": "maximum", "source_path": str(path), "source_bytes": path.stat().st_size if path.exists() else 1,
        "source_width": 320, "source_height": 240, "display_width": 320, "display_height": 240,
        "rotation": 0, "source_fps": 30.0, "source_duration": 1.0,
        "source_video_codec": "h264", "source_audio_codec": "aac" if has_audio else "",
        "has_audio": has_audio, "source_bitrate": 500000,
        "target_width": 320, "target_height": 240, "target_fps": 10.0,
        "crf": 32, "codec": "hevc", "audio_bitrate": "64k" if has_audio else None,
        "scale_required": False, "fps_required": True, "start_seconds": 0.0,
        "trim_duration": None, "trim_clamped": False, "long_edge": 1440,
    }


def deps(path, has_audio=False):
    return {
        "CompressionPlan": StepRunOutput(card={}, derived={"plan": plan_for(path, has_audio)}),
        "VideoInput": StepRunOutput(card={}, derived={"source_bytes": path.stat().st_size}),
    }


def session(tmp_path):
    return {"__flowx_workflow_root__": str(tmp_path), "__flowx_request_id__": "test-run"}


def test_identity():
    node = CompressVideo()
    meta = node.step_meta()
    assert meta["id"] == "CompressVideo"
    assert meta["dependencies"] == ["VideoInput", "CompressionPlan"]
    assert CompressVideo.INPUT_REQUIRED is False


def test_compresses_real_video(tmp_path):
    path = make_video(tmp_path / "source.mp4")
    output = CompressVideo().process_input("", deps(path), session(tmp_path))
    assert isinstance(output, StepRunOutput)
    assert Path(output.derived["video_path"]).is_file()
    assert output.derived["bytes"] > 0
    assert output.derived["after"]["duration"] > 0
    assert output.derived["after"]["width"] == 320
    assert output.derived["after"]["fps"] == 10
    assert output.derived["after"]["has_audio"] is False
    assert output.card["kind"] == "video"
    assert output.card["media"].startswith("runs/test-run/media/CompressVideo/")


def test_keeps_audio(tmp_path):
    path = make_video(tmp_path / "source.mp4", audio=True)
    output = CompressVideo().process_input("", deps(path, has_audio=True), session(tmp_path))
    assert output.derived["after"]["has_audio"] is True
    assert output.derived["after"]["audio_codec"] == "aac"


def test_retries_when_output_not_smaller(tmp_path, monkeypatch):
    path = make_video(tmp_path / "source.mp4")
    calls = []

    class FakeAsset:
        def __init__(self, crf):
            self.bytes_size = 999999 if crf == 32 else 10
            self.abspath = path
            self.relpath = "fake.mp4"
            self.poster_relpath = None
            self.mime = "video/mp4"

    class FakeSpace:
        def ffmpeg(self, args, *, stem, ext, timeout):
            crf = int(args[args.index("-crf") + 1])
            calls.append(crf)
            return FakeAsset(crf)

    monkeypatch.setattr(module, "media_space", lambda *a, **k: FakeSpace())
    monkeypatch.setattr(module, "_verify_output", lambda p: {
        "width": 320, "height": 240, "fps": 10.0, "duration": 1.0,
        "video_codec": "hevc", "audio_codec": "", "has_audio": False, "bitrate": 1000,
    })
    output = CompressVideo().process_input("", deps(path), session(tmp_path))
    assert calls == [32, 36]
    assert output.derived["retried"] is True
    assert output.derived["crf_used"] == 36
    assert output.derived["smaller_than_source"] is True


def test_missing_source_rejected(tmp_path):
    path = tmp_path / "missing.mp4"
    deps_ok = {
        "CompressionPlan": StepRunOutput(card={}, derived={"plan": {**plan_for(path), "source_path": str(path)}}),
        "VideoInput": StepRunOutput(card={}, derived={"source_bytes": 100}),
    }
    with pytest.raises(FileNotFoundError, match="源视频不存在"):
        CompressVideo().process_input("", deps_ok, session(tmp_path))


def test_odd_source_dimensions_are_scaled_even(tmp_path):
    plan = plan_for(tmp_path / "x.mp4")
    plan.update({"display_width": 641, "display_height": 361, "target_width": 642, "target_height": 362, "scale_required": False})
    args = module._ffmpeg_args(plan, 32)
    video_filter = args[args.index("-vf") + 1]
    assert "scale=642:362" in video_filter
