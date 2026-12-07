import importlib.util
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput

NODE_PATH = Path(__file__).resolve().parent.parent / "CompressionResult.py"


def load_node_module():
    spec = importlib.util.spec_from_file_location("CompressionResult", NODE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["CompressionResult"] = module
    spec.loader.exec_module(module)
    return module


module = load_node_module()
CompressionResult = module.CompressionResult


def payload(tmp_path, *, smaller=True, retried=False, audio=True):
    path = tmp_path / "compressed.mp4"
    path.write_bytes(b"fake mp4")
    gif_path = tmp_path / "keyframes.gif"
    gif_path.write_bytes(b"fake gif")
    before = {"bytes": 100 * 1024 * 1024, "width": 1920, "height": 1080, "fps": 30.0, "duration": 60.0}
    after = {
        "bytes": 20 * 1024 * 1024 if smaller else 120 * 1024 * 1024,
        "width": 1280, "height": 720, "fps": 24.0, "duration": 60.0,
        "video_codec": "hevc", "audio_codec": "aac" if audio else "", "has_audio": audio, "bitrate": 2000000,
    }
    video = {
        "video_path": str(path), "media": "runs/test/media/CompressVideo/compressed.mp4", "poster": "poster.png",
        "mime": "video/mp4", "before": before, "after": after, "retried": retried,
        "retry_reason": "首次输出未小于源文件" if retried else "", "crf_used": 36 if retried else 32,
        "smaller_than_source": smaller, "plan": {"audio_bitrate": "96k"},
    }
    gif = {
        "gif_path": str(gif_path), "gif_media": "runs/test/media/KeyframeGif/keyframes.gif",
        "gif_bytes": 3 * 1024 * 1024, "frame_count": 12, "duration": 18.0,
        "width": 960, "height": 600, "under_limit": True,
    }
    return {
        "CompressVideo": StepRunOutput(card={}, derived=video),
        "CompressionPlan": StepRunOutput(card={}, derived={"plan": {}}),
        "KeyframeGif": StepRunOutput(card={}, derived=gif),
    }


def test_identity():
    node = CompressionResult()
    meta = node.step_meta()
    assert meta["id"] == "CompressionResult"
    assert meta["dependencies"] == ["CompressVideo", "CompressionPlan", "KeyframeGif"]
    assert CompressionResult.INPUT_REQUIRED is False


def test_report_and_video_card(tmp_path):
    output = CompressionResult().process_input("", payload(tmp_path), {})
    assert output.card["kind"] == "video"
    assert output.card["label"] == "压缩完成"
    assert output.card["width"] == 1280
    assert output.card["gif_media"] == "runs/test/media/KeyframeGif/keyframes.gif"
    assert output.derived["kept_percent"] == 20.0
    assert output.derived["saved_bytes"] == 80 * 1024 * 1024
    assert output.derived["gif_bytes"] == 3 * 1024 * 1024
    assert output.derived["gif_under_limit"] is True
    assert "100.00 MB → 20.00 MB" in output.derived["report"]
    assert "GIF：12 帧 · 3.00 MB · 18.0s · 960×600（<15MB）" in output.derived["report"]
    assert "HEVC (H.265) · CRF 32 · AAC 96k" in output.derived["report"]
    assert "重试：否" in output.derived["report"]


def test_retry_is_reported(tmp_path):
    output = CompressionResult().process_input("", payload(tmp_path, retried=True), {})
    assert output.derived["retried"] is True
    assert "重试：是" in output.derived["report"]
    assert "CRF 36" in output.derived["report"]


def test_not_smaller_is_reported_honestly(tmp_path):
    output = CompressionResult().process_input("", payload(tmp_path, smaller=False), {})
    assert output.derived["smaller_than_source"] is False
    assert "未减小" in output.derived["report"]
    assert output.derived["saved_bytes"] < 0


def test_no_audio_has_no_audio_note(tmp_path):
    output = CompressionResult().process_input("", payload(tmp_path, audio=False), {})
    assert "AAC" not in output.derived["report"]


def test_missing_result_file_rejected(tmp_path):
    deps = payload(tmp_path)
    Path(deps["CompressVideo"].derived["video_path"]).unlink()
    with pytest.raises(FileNotFoundError, match="压缩结果文件不存在"):
        CompressionResult().process_input("", deps, {})


def test_missing_gif_rejected(tmp_path):
    deps = payload(tmp_path)
    Path(deps["KeyframeGif"].derived["gif_path"]).unlink()
    with pytest.raises(FileNotFoundError, match="关键帧 GIF 不存在"):
        CompressionResult().process_input("", deps, {})
