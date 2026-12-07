from __future__ import annotations

import json
import logging
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_LOG_DIR = Path(__file__).resolve().parent / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("CompressionPlan")
if not logger.handlers:
    _handler = logging.FileHandler(_LOG_DIR / "CompressionPlan.log", encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)

PRESETS = {
    "maximum": {"long_edge": 1440, "fps": 10, "crf": 32, "codec": "hevc", "audio_bitrate": "64k"},
    "balanced": {"long_edge": 1920, "fps": 24, "crf": 30, "codec": "hevc", "audio_bitrate": "96k"},
    "quality": {"long_edge": 2560, "fps": 30, "crf": 26, "codec": "hevc", "audio_bitrate": "128k"},
}


def _even(value: float) -> int:
    return max(2, int(round(value / 2.0)) * 2)


def _fps(text: Any) -> float:
    raw = str(text or "0/1")
    try:
        num, den = raw.split("/", 1)
        value = float(num) / float(den)
    except (ValueError, ZeroDivisionError):
        value = 0.0
    return value if math.isfinite(value) and value > 0 else 0.0


def _probe(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("找不到 ffprobe，请先安装 FFmpeg 并确保 ffprobe 在 PATH 中")
    cmd = [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe 无法读取视频：{(proc.stderr or '').strip()[-400:] or '未知错误'}")
    try:
        probe = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("ffprobe 返回了无法解析的视频信息") from exc
    if not isinstance(probe, dict):
        raise RuntimeError("ffprobe 返回了无效的视频信息")
    return probe


def _rotation(stream: dict[str, Any]) -> int:
    for item in stream.get("side_data_list") or []:
        if isinstance(item, dict) and item.get("rotation") is not None:
            try:
                return int(round(float(item["rotation"]))) % 360
            except (TypeError, ValueError):
                pass
    tags = stream.get("tags") or {}
    try:
        return int(round(float(tags.get("rotate", 0)))) % 360
    except (TypeError, ValueError):
        return 0


def _build_plan(probe: dict[str, Any], settings: dict[str, Any], source_path: str, source_bytes: int) -> dict[str, Any]:
    streams = [item for item in (probe.get("streams") or []) if isinstance(item, dict)]
    video = next((item for item in streams if item.get("codec_type") == "video" and not item.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise ValueError("上传文件中没有视频流，无法压缩；请上传包含画面的视频")
    audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
    fmt = probe.get("format") or {}
    duration = 0.0
    for raw in (fmt.get("duration"), video.get("duration")):
        try:
            duration = float(raw)
        except (TypeError, ValueError):
            duration = 0.0
        if duration > 0:
            break
    if duration <= 0:
        raise ValueError("无法确定视频时长，文件可能已损坏；请换一个视频重试")
    width = int(video.get("width") or 0)
    height = int(video.get("height") or 0)
    if width <= 0 or height <= 0:
        raise ValueError("无法读取视频分辨率，文件可能已损坏")
    rotation = _rotation(video)
    display_width, display_height = (height, width) if rotation in {90, 270} else (width, height)
    source_fps = _fps(video.get("avg_frame_rate")) or _fps(video.get("r_frame_rate"))
    if source_fps <= 0:
        raise ValueError("无法读取视频帧率，文件可能已损坏")
    mode = str(settings.get("mode") or "balanced")
    preset = PRESETS.get(mode)
    if preset is None:
        raise ValueError(f"未知压缩档位 {mode!r}")
    long_edge = int(settings.get("width") or preset["long_edge"])
    target_fps_cap = float(settings.get("fps") or preset["fps"])
    crf = int(settings["crf"] if settings.get("crf") is not None else preset["crf"])
    codec = str(settings.get("codec") or preset["codec"])
    audio_bitrate = str(settings.get("audio_bitrate") or preset["audio_bitrate"])
    if long_edge < 64:
        raise ValueError("width 必须至少为 64")
    if target_fps_cap <= 0:
        raise ValueError("fps 必须大于 0")

    display_long = max(display_width, display_height)
    if display_long <= long_edge:
        target_long = _even(display_long)
        if display_width >= display_height:
            target_width, target_height = target_long, _even(display_height)
        else:
            target_width, target_height = _even(display_width), target_long
        scaled = False
    else:
        scale = long_edge / display_long
        if display_width >= display_height:
            target_long, target_short = _even(long_edge), _even(display_height * scale)
            target_width, target_height = target_long, target_short
        else:
            target_short, target_long = _even(display_width * scale), _even(long_edge)
            target_width, target_height = target_short, target_long
        scaled = True

    target_fps = source_fps if source_fps <= target_fps_cap + 0.01 else target_fps_cap
    start = float(settings.get("start_seconds") or 0.0)
    if start < 0 or start >= duration:
        raise ValueError(f"start_seconds 必须在 0 到视频时长（{duration:.2f}s）之间")
    requested_duration = settings.get("duration_seconds")
    trim_duration = None
    trim_clamped = False
    if requested_duration is not None:
        requested = float(requested_duration)
        available = duration - start
        if requested <= 0:
            raise ValueError("duration_seconds 必须大于 0")
        trim_duration = min(requested, available)
        trim_clamped = trim_duration < requested - 0.001

    source_bitrate = 0
    for raw in (fmt.get("bit_rate"), video.get("bit_rate")):
        try:
            source_bitrate = int(raw)
        except (TypeError, ValueError):
            source_bitrate = 0
        if source_bitrate > 0:
            break
    if source_bitrate <= 0:
        source_bitrate = int(source_bytes * 8 / duration)

    plan = {
        "mode": mode,
        "source_path": source_path,
        "source_bytes": int(source_bytes),
        "source_width": width,
        "source_height": height,
        "display_width": display_width,
        "display_height": display_height,
        "rotation": rotation,
        "source_fps": round(source_fps, 3),
        "source_duration": round(duration, 3),
        "source_video_codec": str(video.get("codec_name") or ""),
        "source_audio_codec": str(audio.get("codec_name") or "") if audio else "",
        "has_audio": audio is not None,
        "source_bitrate": source_bitrate,
        "target_width": target_width,
        "target_height": target_height,
        "target_fps": round(target_fps, 3),
        "crf": crf,
        "codec": codec,
        "audio_bitrate": audio_bitrate if audio else None,
        "scale_required": scaled,
        "fps_required": target_fps < source_fps - 0.01,
        "start_seconds": round(start, 3),
        "trim_duration": round(trim_duration, 3) if trim_duration is not None else None,
        "trim_clamped": trim_clamped,
        "long_edge": long_edge,
    }
    before = {
        "bytes": int(source_bytes),
        "width": display_width,
        "height": display_height,
        "fps": round(source_fps, 3),
        "duration": round(duration, 3),
        "video_codec": plan["source_video_codec"],
        "audio_codec": plan["source_audio_codec"],
        "has_audio": plan["has_audio"],
        "bitrate": source_bitrate,
    }
    return {"plan": plan, "before": before}


class CompressionPlan(WorkflowStepNode):
    STEP_ID = "CompressionPlan"
    TITLE = "生成压缩计划"
    PROMPT = ""
    DEPENDENCIES = ["VideoInput", "CompressionSettings"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        try:
            video_path = str(dependency_results["VideoInput"].derived["video_path"])
            source_bytes = int(dependency_results["VideoInput"].derived["source_bytes"])
            settings = dependency_results["CompressionSettings"].derived["settings"]
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("缺少视频或压缩设置，无法生成压缩计划") from exc
        if not isinstance(settings, dict):
            raise ValueError("压缩设置格式无效，请重新提交档位")
        path = Path(video_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"源视频不存在：{video_path}")
        probe = _probe(path)
        built = _build_plan(probe, settings, str(path), source_bytes)
        plan = built["plan"]
        before = built["before"]
        logger.info("planned %s -> %sx%s @ %.3ffps, crf=%s, codec=%s, audio=%s",
                    plan["mode"], plan["target_width"], plan["target_height"], plan["target_fps"],
                    plan["crf"], plan["codec"], plan["audio_bitrate"])
        size = f"{plan['target_width']}×{plan['target_height']}"
        summary = (
            f"{plan['mode']} 模式 · {before['width']}×{before['height']} → {size} · "
            f"{before['fps']:.2f}→{plan['target_fps']:.2f} fps · CRF {plan['crf']} · "
            f"{plan['codec'].upper()}" + (" · 已裁剪" if plan["start_seconds"] or plan["trim_duration"] else "")
        )
        card = {"kind": "prompt", "prompt": summary, "summary": summary, "plan": plan}
        return StepRunOutput(card=card, derived=built)
