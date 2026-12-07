from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_LOG_DIR = Path(__file__).resolve().parent / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("CompressionSettings")
if not logger.handlers:
    _handler = logging.FileHandler(_LOG_DIR / "CompressionSettings.log", encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)

MODE_ALIASES = {
    "maximum": "maximum", "max": "maximum", "最大": "maximum", "最大压缩": "maximum",
    "balanced": "balanced", "balance": "balanced", "均衡": "balanced", "默认": "balanced",
    "quality": "quality", "high": "quality", "高画质": "quality", "高质量": "quality",
}
ALLOWED_KEYS = {
    "mode", "width", "fps", "crf", "codec", "audio_bitrate", "start_seconds", "duration_seconds",
}
AUDIO_RE = re.compile(r"^\s*(\d{2,4})\s*[kK]\s*$")


def _mode(value: Any) -> str:
    if value is None:
        return "balanced"
    if not isinstance(value, str):
        raise ValueError("mode 必须是字符串：maximum、balanced 或 quality")
    key = value.strip().lower()
    if key not in MODE_ALIASES:
        raise ValueError(f"未知压缩档位 {value!r}；可选 maximum、balanced、quality，留空使用 balanced")
    return MODE_ALIASES[key]


def _int(value: Any, name: str, *, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} 必须是整数")
    if value < minimum or value > maximum:
        raise ValueError(f"{name} 必须在 {minimum}..{maximum} 之间")
    return value


def _number(value: Any, name: str, *, positive: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} 必须是数字")
    parsed = float(value)
    if positive and parsed <= 0:
        raise ValueError(f"{name} 必须大于 0")
    if not positive and parsed < 0:
        raise ValueError(f"{name} 必须大于或等于 0")
    return parsed


def _audio(value: Any) -> str:
    if isinstance(value, bool):
        raise ValueError("audio_bitrate 必须是类似 96k 的码率")
    if isinstance(value, int):
        if not 32 <= value <= 512:
            raise ValueError("audio_bitrate 整数按 kbps 解释，必须在 32..512 之间")
        return f"{value}k"
    if not isinstance(value, str) or not AUDIO_RE.match(value):
        raise ValueError("audio_bitrate 必须是类似 96k 的码率（32k..512k）")
    kbps = int(AUDIO_RE.match(value).group(1))
    if not 32 <= kbps <= 512:
        raise ValueError("audio_bitrate 必须在 32k..512k 之间")
    return f"{kbps}k"


def _codec(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("codec 必须是 hevc 或 h264")
    key = value.strip().lower().replace(".", "")
    if key in {"hevc", "h265", "hvc1"}:
        return "hevc"
    if key in {"h264", "avc", "avc1"}:
        return "h264"
    raise ValueError(f"不支持的编码 {value!r}；可选 hevc 或 h264")


class CompressionSettings(WorkflowStepNode):
    STEP_ID = "CompressionSettings"
    TITLE = "压缩档位"
    PROMPT = (
        "选择压缩档位：maximum（最大压缩）/ balanced（均衡，默认）/ quality（高画质）。"
        "留空直接提交即使用 balanced。也可输入 JSON 覆盖参数，例如 "
        '{"mode":"balanced","width":1600,"fps":12,"crf":31,"codec":"hevc","audio_bitrate":"96k"}。'
    )
    DEPENDENCIES: list[str] = []
    INPUT_REQUIRED = True

    def __init__(self) -> None:
        super().__init__()
        self.setWaitFunc(self.wait_function)

    def wait_function(self) -> bool:
        param = self.get_workflow_param()
        with param.condition:
            if not param.can_run(self.STEP_ID, self.DEPENDENCIES):
                return True
            raw = param.inputs.get(self.STEP_ID)
            ready = isinstance(raw, str)
            param.set_state(self.STEP_ID, "running" if ready else "awaiting_input")
            return ready

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del dependency_results, session_state
        text = user_input.strip() if isinstance(user_input, str) else ""
        payload: dict[str, Any] = {}
        if text.startswith("{"):
            try:
                loaded = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(f"压缩设置 JSON 无法解析：{exc.msg}（第 {exc.lineno} 行）") from exc
            if not isinstance(loaded, dict):
                raise ValueError("压缩设置 JSON 必须是一个对象")
            unknown = sorted(set(loaded) - ALLOWED_KEYS)
            if unknown:
                raise ValueError(f"未知压缩参数：{', '.join(unknown)}；可用参数：{', '.join(sorted(ALLOWED_KEYS))}")
            payload = loaded
        elif text:
            payload = {"mode": text}

        settings = {
            "mode": _mode(payload.get("mode")),
            "width": _int(payload["width"], "width", minimum=64, maximum=7680) if payload.get("width") is not None else None,
            "fps": _number(payload["fps"], "fps", positive=True) if payload.get("fps") is not None else None,
            "crf": _int(payload["crf"], "crf", minimum=0, maximum=51) if payload.get("crf") is not None else None,
            "codec": _codec(payload["codec"]) if payload.get("codec") is not None else None,
            "audio_bitrate": _audio(payload["audio_bitrate"]) if payload.get("audio_bitrate") is not None else None,
            "start_seconds": _number(payload["start_seconds"], "start_seconds") if payload.get("start_seconds") is not None else None,
            "duration_seconds": _number(payload["duration_seconds"], "duration_seconds", positive=True) if payload.get("duration_seconds") is not None else None,
        }
        overrides = {key: value for key, value in settings.items() if key != "mode" and value is not None}
        detail = "、".join(f"{key}={value}" for key, value in overrides.items())
        summary = f"{settings['mode']} 模式" + (f" · 覆盖：{detail}" if detail else "（默认）")
        logger.info("resolved settings: %s", json.dumps(settings, ensure_ascii=False))
        card = {"kind": "prompt", "prompt": summary, "summary": summary, "settings": settings}
        return StepRunOutput(card=card, derived={"settings": settings, "mode": settings["mode"]})
