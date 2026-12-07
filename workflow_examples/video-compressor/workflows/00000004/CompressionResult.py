from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput

_LOG_DIR = Path(__file__).resolve().parent / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("CompressionResult")
if not logger.handlers:
    _handler = logging.FileHandler(_LOG_DIR / "CompressionResult.log", encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


def _mb(value: Any) -> str:
    try:
        return f"{float(value) / 1024 / 1024:.2f} MB"
    except (TypeError, ValueError):
        return "未知"


def _duration(value: Any) -> str:
    try:
        total = int(round(float(value)))
    except (TypeError, ValueError):
        return "未知"
    return f"{total // 60:02d}:{total % 60:02d}"


def _codec(value: Any) -> str:
    name = str(value or "").lower()
    if name in {"hevc", "h265"}:
        return "HEVC (H.265)"
    if name in {"h264", "avc"}:
        return "H.264"
    return name.upper() or "未知"


class CompressionResult(WorkflowStepNode):
    STEP_ID = "CompressionResult"
    TITLE = "压缩结果"
    PROMPT = ""
    DEPENDENCIES = ["CompressVideo", "CompressionPlan", "KeyframeGif"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input, session_state
        try:
            video = dependency_results["CompressVideo"].derived
            before = video["before"]
            after = video["after"]
            video_path = str(video["video_path"])
            media = str(video["media"])
            poster = video.get("poster")
            mime = str(video.get("mime") or "video/mp4")
            retried = bool(video.get("retried"))
            retry_reason = str(video.get("retry_reason") or "")
            smaller = bool(video.get("smaller_than_source"))
            gif = dependency_results["KeyframeGif"].derived
            gif_path = str(gif["gif_path"])
            gif_bytes = int(gif["gif_bytes"])
            gif_frames = int(gif["frame_count"])
            gif_duration = float(gif["duration"])
            gif_width = int(gif["width"])
            gif_height = int(gif["height"])
            gif_under_limit = bool(gif.get("under_limit"))
            gif_media = str(gif.get("gif_media") or "")
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("缺少压缩或 GIF 结果数据，无法生成报告") from exc
        if not Path(video_path).is_file():
            raise FileNotFoundError(f"压缩结果文件不存在：{video_path}")
        if not Path(gif_path).is_file():
            raise FileNotFoundError(f"关键帧 GIF 不存在：{gif_path}")
        before_bytes = int(before.get("bytes") or 0)
        after_bytes = int(after.get("bytes") or 0)
        saved = before_bytes - after_bytes
        kept = (after_bytes / before_bytes * 100.0) if before_bytes else 0.0
        plan = video.get("plan") if isinstance(video.get("plan"), dict) else {}
        audio_note = ""
        if after.get("has_audio"):
            audio_note = f" · AAC {plan.get('audio_bitrate') or '默认码率'}"
        size_line = (
            f"体积：{_mb(before_bytes)} → {_mb(after_bytes)}（保留 {kept:.1f}%，减少 {saved / 1024 / 1024:.2f} MB）"
            if smaller
            else f"体积：{_mb(before_bytes)} → {_mb(after_bytes)}（注意：未减小，增加 {-saved / 1024 / 1024:.2f} MB；源视频可能已高度压缩）"
        )
        gif_line = (
            f"GIF：{gif_frames} 帧 · {_mb(gif_bytes)} · {gif_duration:.1f}s · {gif_width}×{gif_height}"
            + ("（<15MB）" if gif_under_limit else "（⚠ 未小于 15MB）")
        )
        retry_line = f"重试：是（{retry_reason}）" if retried else "重试：否"
        report = "\n".join([
            "视频压缩完成",
            size_line,
            gif_line,
            f"分辨率：{before.get('width')}×{before.get('height')} → {after.get('width')}×{after.get('height')}",
            f"帧率：{float(before.get('fps') or 0):.2f} → {float(after.get('fps') or 0):.2f} fps",
            f"时长：{_duration(after.get('duration'))}",
            f"编码：{_codec(after.get('video_codec'))} · CRF {video.get('crf_used')}{audio_note}",
            retry_line,
            f"视频：{video_path}",
            f"GIF：{gif_path}",
        ])
        summary = (
            f"{_mb(before_bytes)} → {_mb(after_bytes)} · 保留 {kept:.1f}%"
            + f" · GIF {_mb(gif_bytes)}"
            + (" · 已重试" if retried else "")
        )
        logger.info("report ready: %s", report.replace("\n", " | "))
        card = {
            "kind": "video",
            "media": media,
            "poster": poster,
            "mime": mime,
            "width": int(after.get("width") or 0),
            "height": int(after.get("height") or 0),
            "duration": after.get("duration"),
            "label": "压缩完成",
            "summary": summary,
            "report": report,
            "gif_media": gif_media,
            "gif_path": gif_path,
            "gif_bytes": gif_bytes,
        }
        derived = {
            "video_path": video_path,
            "media": media,
            "poster": poster,
            "bytes": after_bytes,
            "before": before,
            "after": after,
            "saved_bytes": saved,
            "kept_percent": round(kept, 2),
            "retried": retried,
            "smaller_than_source": smaller,
            "report": report,
            "gif_path": gif_path,
            "gif_media": gif_media,
            "gif_bytes": gif_bytes,
            "gif_under_limit": gif_under_limit,
            "gif_frame_count": gif_frames,
            "gif_duration": gif_duration,
            "gif_width": gif_width,
            "gif_height": gif_height,
        }
        return StepRunOutput(card=card, derived=derived)
