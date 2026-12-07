import importlib.util
import sys
from pathlib import Path

import pytest

from ag_ui_workflow.workflow_types import StepRunOutput

NODE_PATH = Path(__file__).resolve().parent.parent / "VideoInput.py"


def load_node_module():
    spec = importlib.util.spec_from_file_location("VideoInput", NODE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["VideoInput"] = module
    spec.loader.exec_module(module)
    return module


module = load_node_module()
VideoInput = module.VideoInput


def session(tmp_path):
    return {"__flowx_workflow_root__": str(tmp_path), "__flowx_request_id__": "test-run"}


def mp4_bytes(payload=b"video"):
    return b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + payload


def test_identity():
    node = VideoInput()
    meta = node.step_meta()
    assert meta["id"] == "VideoInput"
    assert meta["dependencies"] == []
    assert VideoInput.INPUT_REQUIRED is True


def test_accepts_single_mp4(tmp_path):
    data = mp4_bytes(b"x" * 64)
    output = VideoInput().process_input({"clip.mp4": data}, {}, session(tmp_path))
    assert isinstance(output, StepRunOutput)
    assert output.derived["file_name"] == "clip.mp4"
    assert output.derived["source_bytes"] == len(data)
    assert output.derived["container"] == "MP4"
    assert output.derived["format"] == "mp4"
    assert Path(output.derived["video_path"]).is_file()
    assert output.card["kind"] == "video"
    assert output.card["media"].startswith("runs/test-run/media/VideoInput/")


def test_rejects_multiple_files(tmp_path):
    with pytest.raises(ValueError, match="一次只能压缩一个视频"):
        VideoInput().process_input({"a.mp4": mp4_bytes(), "b.mp4": mp4_bytes()}, {}, session(tmp_path))


def test_rejects_empty_file(tmp_path):
    with pytest.raises(ValueError, match="为空"):
        VideoInput().process_input({"clip.mp4": b""}, {}, session(tmp_path))


def test_rejects_non_video_content(tmp_path):
    with pytest.raises(ValueError, match="ftyp"):
        VideoInput().process_input({"clip.mp4": b"not a video at all"}, {}, session(tmp_path))


def test_rejects_unsupported_extension(tmp_path):
    with pytest.raises(ValueError, match="不支持的视频扩展名"):
        VideoInput().process_input({"clip.txt": mp4_bytes()}, {}, session(tmp_path))


def test_rejects_oversized_file(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "MAX_BYTES", 10)
    with pytest.raises(ValueError, match="超过 2GB 上限"):
        VideoInput().process_input({"clip.mp4": mp4_bytes(b"x" * 64)}, {}, session(tmp_path))


def test_file_gate_accepts_filename_mapping():
    assert module._has_file_payload({"clip.mp4": b"data"}) is True
    assert module._has_file_payload({"clip.mp4": bytearray(b"data")}) is True
    assert module._has_file_payload({}) is False
    assert module._has_file_payload({"clip.mp4": "text"}) is False
    assert module._has_file_payload({"": b"data"}) is False
