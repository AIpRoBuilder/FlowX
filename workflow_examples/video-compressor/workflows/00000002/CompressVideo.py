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
from flowx_core.service.media import media_space

_LOG_DIR = Path(__file__).resolve().parent / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("CompressVideo")
if not logger.handlers:
    _handler = logging.FileHandler(_LOG_DIR / "CompressVideo.log", encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)


def _fps(raw: Any) -> float:
    try:
        num, den = str(raw or "0/1").split("/", 1)
        value = float(num) / float(den)
    except (ValueError, ZeroDivisionError):
        return 0.0
    return value if math.isfinite(value) and value > 0 else 0.0


def _run_probe(path: Path) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("找不到 ffprobe，请先安装 FFmpeg 并确保 ffprobe 在 PATH 中")
    proc = subprocess.run(
        [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"压缩结果无法用 ffprobe 读取：{(proc.stderr or '').strip()[-400:]}")
    return json.loads(proc.stdout or "{}")


def _verify_output(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.stat().st_size <= 0:
        raise RuntimeError("FFmpeg 没有生成有效的输出文件")
    probe = _run_probe(path)
    streams = [item for item in (probe.get("streams") or []) if isinstance(item, dict)]
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    if video is None:
        raise RuntimeError("压缩结果没有视频流，输出无效")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("找不到 ffmpeg，请先安装 FFmpeg 并确保 ffmpeg 在 PATH 中")
    check = subprocess.run(
        [ffmpeg, "-v", "error", "-nostdin", "-i", str(path), "-t", "1", "-f", "null", "-"],
        capture_output=True, text=True, timeout=120, check=False,
    )
    if check.returncode != 0:
        raise RuntimeError(f"压缩结果无法解码：{(check.stderr or '').strip()[-400:]}")
    fmt = probe.get("format") or {}
    duration = 0.0
    for raw in (fmt.get("duration"), video.get("duration")):
        try:
            duration = float(raw)
        except (TypeError, ValueError):
            duration = 0.0
        if duration > 0:
            break
    return {
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "fps": round(_fps(video.get("avg_frame_rate")) or _fps(video.get("r_frame_rate")), 3),
        "duration": round(duration, 3),
        "video_codec": str(video.get("codec_name") or ""),
        "audio_codec": next((str(s.get("codec_name") or "") for s in streams if s.get("codec_type") == "audio"), ""),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
        "bitrate": int(float(fmt.get("bit_rate") or 0)),
    }


def _ffmpeg_args(plan: dict[str, Any], crf: int) -> list[str]:
    source = str(plan["source_path"])
    args = ["-hide_banner", "-loglevel", "error", "-nostdin"]
    start = float(plan.get("start_seconds") or 0.0)
    if start > 0:
        args += ["-ss", f"{start:.3f}"]
    args += ["-i", source]
    trim = plan.get("trim_duration")
    if trim is not None:
        args += ["-t", f"{float(trim):.3f}"]
    args += ["-map", "0:v:0", "-sn"]
    if plan.get("has_audio"):
        args += ["-map", "0:a:0?"]
    else:
        args += ["-an"]
    filters = []
    target_w = int(plan["target_width"])
    target_h = int(plan["target_height"])
    if plan.get("scale_required") or target_w != int(plan.get("display_width") or 0) or target_h != int(plan.get("display_height") or 0):
        filters.append(f"scale={target_w}:{target_h}:flags=lanczos")
    if plan.get("fps_required"):
        filters.append(f"fps={float(plan['target_fps']):.3f}")
    filters.append("setsar=1")
    args += ["-vf", ",".join(filters)]
    codec = str(plan["codec"])
    if codec == "hevc":
        args += ["-c:v", "libx265", "-preset", "slow" if plan.get("mode") == "maximum" else "medium", "-tag:v", "hvc1"]
    else:
        args += ["-c:v", "libx264", "-preset", "slow" if plan.get("mode") == "maximum" else "medium", "-tag:v", "avc1"]
    args += [
        "-crf", str(int(crf)),
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    ]
    if plan.get("has_audio"):
        args += ["-c:a", "aac", "-b:a", str(plan.get("audio_bitrate") or "96k")]
    args += ["-movflags", "+faststart"]
    return args


class CompressVideo(WorkflowStepNode):
    STEP_ID = "CompressVideo"
    TITLE = "压缩视频"
    PROMPT = ""
    DEPENDENCIES = ["VideoInput", "CompressionPlan"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input
        try:
            plan = dependency_results["CompressionPlan"].derived["plan"]
            source_bytes = int(dependency_results["VideoInput"].derived["source_bytes"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("缺少压缩计划或源视频信息，无法执行压缩") from exc
        if not isinstance(plan, dict):
            raise ValueError("压缩计划格式无效，无法执行压缩")
        source_path = Path(str(plan.get("source_path") or ""))
        if not source_path.is_file():
            raise FileNotFoundError(f"源视频不存在：{source_path}")
        if not shutil.which("ffmpeg"):
            raise RuntimeError("找不到 ffmpeg，请先安装 FFmpeg 并确保 ffmpeg 在 PATH 中")

        space = media_space(self.STEP_ID, session_state)
        timeout = min(21600.0, max(600.0, float(plan.get("source_duration") or 0.0) * 8.0))
        crf = int(plan["crf"])
        retried = False
        retry_reason = ""
        asset = None
        used_crf = crf
        for attempt in range(2):
            logger.info("encoding attempt %d crf=%d width=%s height=%s fps=%s",
                        attempt + 1, crf, plan["target_width"], plan["target_height"], plan["target_fps"])
            asset = space.ffmpeg(
                _ffmpeg_args(plan, crf),
                stem="compressed" if attempt == 0 else f"compressed_crf{crf}",
                ext=".mp4",
                timeout=timeout,
            )
            used_crf = crf
            if asset.bytes_size < source_bytes:
                break
            if attempt == 0 and crf < 51:
                retried = True
                retry_reason = f"首次输出 {asset.bytes_size} 字节未小于源文件 {source_bytes} 字节，已提高 CRF 重试"
                crf = min(51, crf + 4)
                logger.info("output not smaller, retrying with crf=%d", crf)
                continue
            break

        if asset is None:
            raise RuntimeError("FFmpeg 未产生输出文件")
        actual = _verify_output(Path(asset.abspath))
        smaller = asset.bytes_size < source_bytes
        before = {
            "bytes": source_bytes,
            "width": int(plan.get("display_width") or 0),
            "height": int(plan.get("display_height") or 0),
            "fps": float(plan.get("source_fps") or 0),
            "duration": float(plan.get("source_duration") or 0),
            "video_codec": str(plan.get("source_video_codec") or ""),
            "audio_codec": str(plan.get("source_audio_codec") or ""),
            "has_audio": bool(plan.get("has_audio")),
            "bitrate": int(plan.get("source_bitrate") or 0),
        }
        after = {
            "bytes": asset.bytes_size,
            "width": actual["width"],
            "height": actual["height"],
            "fps": actual["fps"],
            "duration": actual["duration"],
            "video_codec": actual["video_codec"],
            "audio_codec": actual["audio_codec"],
            "has_audio": actual["has_audio"],
            "bitrate": actual["bitrate"],
        }
        ratio = asset.bytes_size / source_bytes if source_bytes else 0.0
        summary = (
            f"{source_bytes / 1024 / 1024:.1f}MB → {asset.bytes_size / 1024 / 1024:.2f}MB"
            f"（{ratio * 100:.1f}%，{source_bytes / asset.bytes_size if asset.bytes_size else 0:.1f}×）"
            + (" · 已重试" if retried else "")
            + ("" if smaller else " · 未能减小体积")
        )
        logger.info("encoded %s bytes, ratio %.3f, retried=%s, smaller=%s", asset.bytes_size, ratio, retried, smaller)
        card = {
            "kind": "video",
            "media": asset.relpath,
            "poster": asset.poster_relpath,
            "mime": asset.mime,
            "width": actual["width"],
            "height": actual["height"],
            "duration": actual["duration"],
            "label": "压缩后视频",
            "summary": summary,
        }
        derived = {
            "video_path": str(asset.abspath),
            "media": asset.relpath,
            "poster": asset.poster_relpath,
            "mime": asset.mime,
            "bytes": asset.bytes_size,
            "before": before,
            "after": after,
            "plan": plan,
            "ratio": round(ratio, 6),
            "retried": retried,
            "retry_reason": retry_reason,
            "crf_used": used_crf,
            "smaller_than_source": smaller,
        }
        return StepRunOutput(card=card, derived=derived)
