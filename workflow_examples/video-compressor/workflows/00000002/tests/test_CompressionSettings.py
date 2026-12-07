import importlib.util
import sys
from pathlib import Path

import pytest

NODE_PATH = Path(__file__).resolve().parent.parent / "CompressionSettings.py"


def load_node_module():
    spec = importlib.util.spec_from_file_location("CompressionSettings", NODE_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["CompressionSettings"] = module
    spec.loader.exec_module(module)
    return module


module = load_node_module()
CompressionSettings = module.CompressionSettings


def test_identity():
    node = CompressionSettings()
    meta = node.step_meta()
    assert meta["id"] == "CompressionSettings"
    assert meta["dependencies"] == []
    assert CompressionSettings.INPUT_REQUIRED is True


def test_empty_uses_balanced_defaults():
    output = CompressionSettings().process_input("", {}, {})
    settings = output.derived["settings"]
    assert settings["mode"] == "balanced"
    assert settings["width"] is None
    assert settings["crf"] is None
    assert "默认" in output.card["summary"]


def test_mode_aliases():
    assert CompressionSettings().process_input("maximum", {}, {}).derived["mode"] == "maximum"
    assert CompressionSettings().process_input("最大压缩", {}, {}).derived["mode"] == "maximum"
    assert CompressionSettings().process_input("高画质", {}, {}).derived["mode"] == "quality"
    assert CompressionSettings().process_input(" MAX ", {}, {}).derived["mode"] == "maximum"


def test_json_overrides_are_normalized():
    text = '{"mode":"quality","width":1600,"fps":12,"crf":31,"codec":"H.265","audio_bitrate":"96K"}'
    settings = CompressionSettings().process_input(text, {}, {}).derived["settings"]
    assert settings == {
        "mode": "quality",
        "width": 1600,
        "fps": 12.0,
        "crf": 31,
        "codec": "hevc",
        "audio_bitrate": "96k",
        "start_seconds": None,
        "duration_seconds": None,
    }


def test_json_trim_and_integer_audio():
    settings = CompressionSettings().process_input(
        '{"start_seconds":1.5,"duration_seconds":12,"audio_bitrate":128}', {}, {}
    ).derived["settings"]
    assert settings["start_seconds"] == 1.5
    assert settings["duration_seconds"] == 12.0
    assert settings["audio_bitrate"] == "128k"


def test_unknown_mode_rejected():
    with pytest.raises(ValueError, match="未知压缩档位"):
        CompressionSettings().process_input("turbo", {}, {})


def test_unknown_key_rejected():
    with pytest.raises(ValueError, match="未知压缩参数"):
        CompressionSettings().process_input('{"fast":true}', {}, {})


def test_bad_crf_rejected():
    with pytest.raises(ValueError, match="crf 必须在"):
        CompressionSettings().process_input('{"crf":99}', {}, {})


def test_bad_json_rejected():
    with pytest.raises(ValueError, match="JSON 无法解析"):
        CompressionSettings().process_input('{"crf":', {}, {})


def test_bad_audio_rejected():
    with pytest.raises(ValueError, match="audio_bitrate"):
        CompressionSettings().process_input('{"audio_bitrate":"loud"}', {}, {})
