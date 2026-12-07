from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from ag_ui_workflow.nodes import WorkflowFileNode
from ag_ui_workflow.params import ACTIVE_WORKFLOW_PARAM
from ag_ui_workflow.workflow_types import StepRunOutput
from flowx_core.service.media import media_space
from pydaograph import CStatus

_LOG_DIR = Path(__file__).resolve().parent / "logs"
_LOG_DIR.mkdir(parents=True, exist_ok=True)
logger = logging.getLogger("VideoInput")
if not logger.handlers:
    _handler = logging.FileHandler(_LOG_DIR / "VideoInput.log", encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)

MAX_BYTES = 2 * 1024 * 1024 * 1024
ALLOWED_EXTENSIONS = {
    ".mp4": ("MP4", "video/mp4"),
    ".mov": ("QuickTime", "video/quicktime"),
    ".m4v": ("MP4", "video/mp4"),
    ".mkv": ("Matroska", "video/x-matroska"),
    ".webm": ("WebM", "video/webm"),
    ".avi": ("AVI", "video/x-msvideo"),
    ".mts": ("MPEG-TS", "video/mp2t"),
    ".m2ts": ("MPEG-TS", "video/mp2t"),
    ".3gp": ("3GPP", "video/3gpp"),
}


def _normalize_files(raw: Any) -> dict[str, bytes] | None:
    """Accept the HTTP filename mapping, or a plain bytes payload as one upload."""
    if isinstance(raw, (bytes, bytearray)):
        return {"upload.mp4": bytes(raw)}
    if not isinstance(raw, dict) or not raw:
        return None
    files: dict[str, bytes] = {}
    for name, data in raw.items():
        if not isinstance(name, str) or not name.strip() or not isinstance(data, (bytes, bytearray)):
            return None
        files[name] = bytes(data)
    return files


def _container(file_name: str, data: bytes) -> tuple[str, str]:
    suffix = Path(file_name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        supported = "、".join(sorted(ALLOWED_EXTENSIONS))
        raise ValueError(f"不支持的视频扩展名 {suffix or '（无扩展名）'}；支持：{supported}")
    if suffix in {".mp4", ".mov", ".m4v", ".3gp"}:
        if b"ftyp" not in data[:32]:
            raise ValueError(f"{file_name} 不是有效的 MP4/QuickTime 视频（缺少 ftyp 容器标记）")
    elif suffix in {".mkv", ".webm"}:
        if data[:4] != b"\x1aE\xdf\xa3":
            raise ValueError(f"{file_name} 不是有效的 Matroska/WebM 视频（容器魔数不匹配）")
    elif suffix == ".avi":
        if data[:4] != b"RIFF" or data[8:12] != b"AVI ":
            raise ValueError(f"{file_name} 不是有效的 AVI 视频（容器魔数不匹配）")
    elif suffix in {".mts", ".m2ts"}:
        if not (data[:1] == b"\x47" or data[4:5] == b"\x47"):
            raise ValueError(f"{file_name} 不是有效的 MPEG-TS 视频（缺少 TS 同步字节）")
    label, mime = ALLOWED_EXTENSIONS[suffix]
    return label, mime


class VideoInput(WorkflowFileNode):
    STEP_ID = "VideoInput"
    TITLE = "上传源视频"
    PROMPT = (
        "上传一个待压缩的视频（mp4/mov/m4v/mkv/webm/avi/mts/m2ts/3gp，单文件 ≤2GB）。"
        "工作流会保留原文件并输出新的压缩版 MP4。"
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
            ready = isinstance(raw, (bytes, bytearray)) or (isinstance(raw, dict) and bool(raw))
            param.set_state(self.STEP_ID, "running" if ready else "awaiting_input")
            return ready

    def run(self) -> CStatus:
        """Release on the HTTP {filename: bytes} mapping, which the installed base rejects."""
        param = self.get_workflow_param()
        if not param.can_run(self.STEP_ID, self.DEPENDENCIES, repeat=self.REPEATABLE):
            return CStatus()
        param.set_state(self.STEP_ID, "running")
        files = _normalize_files(param.inputs.get(self.STEP_ID))
        if files is None:
            return param.fail(self.STEP_ID, f"step {self.STEP_ID} failed: file input must be bytes or a filename mapping")
        token = ACTIVE_WORKFLOW_PARAM.set(param)
        try:
            output = self.process_input(
                files,
                {dep: param.outputs[dep] for dep in self.DEPENDENCIES},
                param.state,
            )
            if not isinstance(output, StepRunOutput):
                return param.fail(self.STEP_ID, f"step {self.STEP_ID} failed: process_input must return StepRunOutput")
        except Exception as exc:
            return param.fail(self.STEP_ID, f"step {self.STEP_ID} failed: {exc}")
        finally:
            ACTIVE_WORKFLOW_PARAM.reset(token)
        param.complete(self.STEP_ID, output, self.card_payload(output))
        return CStatus()

    def process_input(
        self,
        files: dict[str, bytes],
        dependency_results: dict[str, StepRunOutput],
        session_state: dict[str, Any],
    ) -> StepRunOutput:
        del dependency_results
        if not isinstance(files, dict) or not files:
            raise ValueError("没有收到视频文件，请上传一个视频后重试")
        if len(files) != 1:
            raise ValueError(f"一次只能压缩一个视频，当前收到 {len(files)} 个文件；请只上传一个")
        file_name, raw = next(iter(files.items()))
        if not isinstance(file_name, str) or not file_name.strip():
            raise ValueError("上传文件缺少有效文件名，请重新上传")
        if isinstance(raw, bytearray):
            raw = bytes(raw)
        if not isinstance(raw, bytes):
            raise ValueError("上传内容不是二进制文件，请重新选择视频上传")
        if not raw:
            raise ValueError("视频文件为空，请重新上传有效文件")
        if len(raw) > MAX_BYTES:
            raise ValueError(
                f"视频文件 {len(raw) / 1024 / 1024:.1f}MB 超过 2GB 上限，请先裁剪或降低分辨率后重试"
            )
        label, mime = _container(file_name, raw)
        suffix = Path(file_name).suffix.lower()

        space = media_space(self.STEP_ID, session_state)
        asset = space.save_bytes(raw, stem="source", ext=suffix, kind="video", mime=mime)
        source_mb = len(raw) / 1024 / 1024
        logger.info("accepted %s (%.1fMB, %s) -> %s", file_name, source_mb, label, asset.relpath)
        card = {
            "kind": "video",
            "media": asset.relpath,
            "poster": asset.poster_relpath,
            "mime": asset.mime,
            "duration": asset.duration,
            "width": asset.width,
            "height": asset.height,
            "label": "源视频",
            "summary": f"{file_name} · {source_mb:.1f}MB · {label}",
        }
        derived = {
            "video_path": str(asset.abspath),
            "file_name": file_name,
            "source_bytes": len(raw),
            "container": label,
            "format": suffix.lstrip("."),
            "mime": asset.mime,
            "sha256": asset.sha256,
            "width": asset.width,
            "height": asset.height,
            "duration": asset.duration,
        }
        return StepRunOutput(card=card, derived=derived)
