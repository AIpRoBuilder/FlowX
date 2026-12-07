from __future__ import annotations

import io
import logging
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from ag_ui_workflow.nodes import WorkflowStepNode
from ag_ui_workflow.workflow_types import StepRunOutput
from flowx_core.service.media import media_space

_LOG_DIR = Path(__file__).resolve().parent / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("KeyframeGif")
if not logger.handlers:
    _handler = logging.FileHandler(_LOG_DIR / "KeyframeGif.log", encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)

MAX_BYTES = 15 * 1024 * 1024
FRAME_SECONDS = 1.5
DEFAULT_FRAMES = 12
FONT_CANDIDATES = (
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)
ATTEMPTS = (
    (960, 256, 12),
    (800, 256, 12),
    (640, 256, 12),
    (480, 256, 12),
    (480, 128, 12),
    (480, 64, 12),
    (360, 128, 10),
    (320, 64, 8),
    (240, 32, 8),
)


def _font(size: int):
    for candidate in FONT_CANDIDATES:
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def _clock(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


def _keyframe_times(ffprobe: str, source: Path, duration: float, count: int) -> list[float]:
    cmd = [
        ffprobe, "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey",
        "-show_entries", "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(source),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe 无法读取关键帧：{(proc.stderr or '').strip()[-400:]}")
    times: list[float] = []
    for line in (proc.stdout or "").splitlines():
        try:
            value = float(line.split(",", 1)[0])
        except ValueError:
            continue
        if math.isfinite(value) and 0 <= value < duration:
            times.append(round(value, 3))
    unique = sorted(set(times))
    if len(unique) >= count:
        indices = sorted({round(index * (len(unique) - 1) / (count - 1)) for index in range(count)})
        selected = [unique[index] for index in indices]
        if len(selected) >= count:
            return selected[:count]
    if duration <= 0:
        raise ValueError("源视频时长无效，无法生成关键帧 GIF")
    step = duration / (count + 1)
    return [round(step * (index + 1), 3) for index in range(count)]


def _decode_frame(ffmpeg: str, source: Path, timestamp: float, width: int, target: Path) -> None:
    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-ss", f"{timestamp:.3f}", "-i", str(source), "-frames:v", "1",
        "-vf", f"scale={width}:-2:flags=lanczos", "-q:v", "2", str(target),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
    if proc.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError(f"无法提取 {timestamp:.2f}s 的画面：{(proc.stderr or '').strip()[-300:]}")


def _timed_frame(image: Image.Image, timestamp: float) -> Image.Image:
    frame = image.convert("RGB")
    draw = ImageDraw.Draw(frame)
    label = _clock(timestamp)
    font = _font(max(18, frame.width // 42))
    left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
    width, height = right - left, bottom - top
    draw.rectangle([6, 6, 18 + width, 16 + height], fill=(0, 0, 0))
    draw.text((12 - left, 10 - top), label, fill=(255, 255, 255), font=font)
    return frame


def _subset(frames: list[Image.Image], count: int) -> list[Image.Image]:
    if count >= len(frames):
        return frames
    indices = sorted({round(index * (len(frames) - 1) / (count - 1)) for index in range(count)})
    return [frames[index] for index in indices]


def _gif_bytes(frames: list[Image.Image], width: int, colors: int) -> bytes:
    prepared = []
    for frame in frames:
        current_width = frame.width
        target_width = min(width, current_width)
        if target_width != current_width:
            height = max(1, round(frame.height * target_width / current_width))
            frame = frame.resize((target_width, height), Image.Resampling.LANCZOS)
        prepared.append(frame.convert("P", palette=Image.Palette.ADAPTIVE, colors=colors))
    buffer = io.BytesIO()
    prepared[0].save(
        buffer, format="GIF", save_all=True, append_images=prepared[1:],
        duration=int(FRAME_SECONDS * 1000), loop=0, optimize=True, disposal=2,
    )
    return buffer.getvalue()


class KeyframeGif(WorkflowStepNode):
    STEP_ID = "KeyframeGif"
    TITLE = "生成关键帧 GIF"
    PROMPT = ""
    DEPENDENCIES = ["CompressVideo"]
    INPUT_REQUIRED = False

    def process_input(
        self,
        user_input: str,
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del user_input
        try:
            video = dependency_results["CompressVideo"].derived
            plan = video["plan"]
            source = Path(str(plan["source_path"]))
            duration = float(plan["source_duration"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("缺少压缩计划或源视频信息，无法生成关键帧 GIF") from exc
        if not source.is_file():
            raise FileNotFoundError(f"源视频不存在：{source}")
        if not plan.get("display_width"):
            raise ValueError("压缩计划缺少视频宽度，无法生成 GIF")
        ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
        if not ffmpeg or not ffprobe:
            raise RuntimeError("生成 GIF 需要 ffmpeg 和 ffprobe，请确认二者在 PATH 中")

        times = _keyframe_times(ffprobe, source, duration, DEFAULT_FRAMES)
        source_width = int(plan["display_width"])
        extract_width = max(2, min(960, source_width))
        space = media_space(self.STEP_ID, session_state)
        with tempfile.TemporaryDirectory(prefix="gif_frames_", dir=space.directory) as temp:
            frames = []
            for index, timestamp in enumerate(times):
                target = Path(temp) / f"frame_{index:02d}.jpg"
                _decode_frame(ffmpeg, source, timestamp, extract_width, target)
                with Image.open(target) as opened:
                    frames.append(_timed_frame(opened, timestamp))
            if not frames:
                raise RuntimeError("没有提取到任何关键帧，无法生成 GIF")
            data = b""
            used_width = used_colors = used_frames = 0
            for width, colors, frame_count in ATTEMPTS:
                if frame_count > len(frames):
                    continue
                candidate = _subset(frames, frame_count)
                data = _gif_bytes(candidate, width, colors)
                used_width, used_colors, used_frames = width, colors, len(candidate)
                logger.info("gif attempt width=%d colors=%d frames=%d bytes=%d", width, colors, len(candidate), len(data))
                if len(data) < MAX_BYTES:
                    break
        if not data or len(data) >= MAX_BYTES:
            raise RuntimeError(f"无法在 15MB 内生成 GIF（最后尝试 {len(data) / 1024 / 1024:.2f}MB）；请缩短视频或减少帧数")
        asset = space.save_bytes(data, stem="keyframes", ext=".gif", kind="image", mime="image/gif")
        width, height = asset.width or 0, asset.height or 0
        duration_out = round(used_frames * FRAME_SECONDS, 1)
        summary = f"{used_frames} 帧 · {asset.bytes_size / 1024 / 1024:.2f}MB · {duration_out:.1f}s · {width}×{height}"
        logger.info("saved gif %s (%d bytes, %dx%d, %d frames)", asset.relpath, asset.bytes_size, width, height, used_frames)
        card = {
            "kind": "image",
            "media": asset.relpath,
            "mime": asset.mime,
            "width": width,
            "height": height,
            "label": "关键帧 GIF",
            "summary": summary,
        }
        derived = {
            "gif_path": str(asset.abspath),
            "gif_media": asset.relpath,
            "gif_bytes": asset.bytes_size,
            "width": width,
            "height": height,
            "frame_count": used_frames,
            "duration": duration_out,
            "under_limit": asset.bytes_size < MAX_BYTES,
            "colors": used_colors,
            "target_width": used_width,
            "frame_times": times[:used_frames],
        }
        return StepRunOutput(card=card, derived=derived)
