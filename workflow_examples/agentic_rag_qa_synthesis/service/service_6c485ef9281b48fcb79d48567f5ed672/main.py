# Moved 2026-11-22 from worker/templates; rendered by flowx_core.builder.entrypoint.EntrypointWriter.
# Modified 2026-10-13: explicit JSON class maps and bytes-only file-node transport.
# Modified 2026-10-14: separate the NODES tuple from the reusable NODE_CLASSES map.
# Modified 2026-10-23: type STEP_CHAIN with ag_ui_workflow.StepMeta.
# Modified 2026-11-16: seed workflow root/request id on pool lease and tee SSE run journal.
# Modified 2026-11-25: decode single or multiple HTTP file uploads into dict[str, bytes] for WorkflowFileNode.
# Modified 2026-11-26: expose GET /api/steps and validate declared inputs_format on run-step.
# Modified 2026-11-27: use DAG-aware flowx_core.service.run_journal.RunJournal to rotate run IDs per workflow pass.
from __future__ import annotations

import base64
import binascii
import json
import os
import sys
from collections.abc import Iterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Any, AsyncIterator
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ag_ui_workflow import StepMeta, WorkflowEngine, WorkflowPipelinePool
from flowx_core.service.run_journal import RunJournal

from service_6c485ef9281b48fcb79d48567f5ed672 import (
    ReadContents,
    AtomicQAGenerator,
    GoldenDocumentAnswerGenerator,
    AnswerEvaluator,
    F1Scorer,
    WriteRAGEvalDataset,
)

import uvicorn


_HERE = Path(__file__).resolve().parent
_PROJECT_ROOT = _HERE
_WORKFLOW_ROOT = _HERE.parent.parent if _HERE.parent.name == "service" else _PROJECT_ROOT
os.environ.setdefault("FLOWX_WORKFLOW_ROOT", str(_WORKFLOW_ROOT))
for _env_candidate in (_HERE / ".env", _PROJECT_ROOT / ".env", _WORKFLOW_ROOT / ".env"):
    if _env_candidate.is_file():
        load_dotenv(dotenv_path=_env_candidate, override=False)


PIPELINE_JSON_PATH = _HERE / 'workflow.json'
GRAPH_CONFIG_ID = "service_6c485ef9281b48fcb79d48567f5ed672"
PIPELINE_POOL: WorkflowPipelinePool | None = None
ENGINE: WorkflowEngine | None = None
GRAPH_NODES: dict[str, dict[str, Any]] = {}
SESSION_REQUESTS: dict[str, str] = {}
_REQUEST_LOCK = Lock()

NODES = (
    ReadContents,
    AtomicQAGenerator,
    GoldenDocumentAnswerGenerator,
    AnswerEvaluator,
    F1Scorer,
    WriteRAGEvalDataset,
)
NODE_CLASSES = {node.STEP_ID: node for node in NODES}

STEP_CHAIN: list[StepMeta] = [
    ReadContents.step_meta(),
    AtomicQAGenerator.step_meta(),
    GoldenDocumentAnswerGenerator.step_meta(),
    AnswerEvaluator.step_meta(),
    F1Scorer.step_meta(),
    WriteRAGEvalDataset.step_meta(),
]
RUN_JOURNAL = RunJournal(_WORKFLOW_ROOT, steps=STEP_CHAIN)


def _ordered_node_classes() -> list[type]:
    """Validate the class-defined DAG before passing it to the native constructor."""
    pending: dict[str, type] = {}
    for node in NODES:
        step_id = node.STEP_ID
        if not isinstance(step_id, str) or not step_id.strip() or step_id in pending:
            raise ValueError("Workflow nodes must have unique, non-empty STEP_ID values")
        dependencies = node.DEPENDENCIES
        if not isinstance(dependencies, (list, tuple)) or any(
            not isinstance(dep, str) or not dep.strip() for dep in dependencies
        ):
            raise ValueError("Workflow node DEPENDENCIES must contain STEP_ID strings")
        pending[step_id] = node
    for node in pending.values():
        if set(node.DEPENDENCIES) - pending.keys():
            raise ValueError("Workflow node dependencies contain an unknown STEP_ID")
    ordered: list[type] = []
    resolved: set[str] = set()
    while pending:
        ready = [node for node in pending.values() if set(node.DEPENDENCIES) <= resolved]
        if not ready:
            raise ValueError("Workflow node dependencies contain a cycle or an unknown STEP_ID")
        for node in ready:
            ordered.append(node)
            resolved.add(node.STEP_ID)
            del pending[node.STEP_ID]
    return ordered


def _build_pipeline_json() -> str:
    """FlowX planning types are not native factory names; use imported classes."""
    ordered = _ordered_node_classes()
    nodes = []
    for node in ordered:
        nodes.append({
            "name": node.STEP_ID,
            "type": node.__name__,
            "depends": list(node.DEPENDENCIES),
            "meta_type": "GNode",
            "loop": 1,
        })
    return json.dumps({"nodes": nodes})


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global ENGINE, PIPELINE_POOL
    # Native pipelines must not be repeatedly created/destroyed in one process.
    if PIPELINE_POOL is not None:
        raise RuntimeError("Workflow lifespan can only be started once per process")
    workflow_config = json.loads(PIPELINE_JSON_PATH.read_text(encoding="utf-8"))
    if not isinstance(workflow_config, dict):
        raise ValueError("Workflow config must be a JSON object")
    GRAPH_NODES.clear()
    GRAPH_NODES.update({
        n["name"]: n for n in workflow_config.get("nodes", []) if isinstance(n, Mapping) and n.get("name")
    })
    workflow_config.setdefault("pool_size", 4)
    pool_size = workflow_config["pool_size"]
    if isinstance(pool_size, bool) or not isinstance(pool_size, int) or pool_size < 1:
        raise ValueError("Workflow pool_size must be a positive integer")
    PIPELINE_POOL = WorkflowPipelinePool(
        pipeline_json=_build_pipeline_json(),
        node_classes=NODE_CLASSES,
        size=workflow_config["pool_size"],
    )
    try:
        ENGINE = WorkflowEngine(
            graph_config_id=GRAPH_CONFIG_ID,
            steps_meta=STEP_CHAIN,
            pool=PIPELINE_POOL,
        )
        yield
    finally:
        try:
            if ENGINE is not None:
                await run_in_threadpool(ENGINE.close)
        finally:
            await run_in_threadpool(PIPELINE_POOL.close)
            ENGINE = None
            SESSION_REQUESTS.clear()
            RUN_JOURNAL.clear_sessions()


app = FastAPI(title="AG-UI Lifecycle Backend - service-6c485ef9281b48fcb79d48567f5ed672", lifespan=lifespan)


class RunStepInput(BaseModel):
    sessionId: str
    stepId: str
    input: str | dict[str, Any] | list[Any] | None = None
    file_path: str | None = None


class ResetSessionInput(BaseModel):
    sessionId: str


class ResetSessionOutput(BaseModel):
    ok: bool
    sessionId: str
    threadId: str
    runId: str


def _meta_field(meta: Any, key: str, default: Any = None) -> Any:
    if isinstance(meta, Mapping):
        return meta.get(key, default)
    return getattr(meta, key, default)


_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer(),
    "boolean": lambda v: isinstance(v, bool),
    "object": lambda v: isinstance(v, Mapping),
    "array": lambda v: isinstance(v, list),
    "null": lambda v: v is None,
}


def _validate_step_input(step_meta: Any, payload: RunStepInput) -> None:
    if _meta_field(step_meta, "metaNodeKind") == "WorkflowFileNode" or not isinstance(payload.input, Mapping):
        return
    spec = GRAPH_NODES.get(str(_meta_field(step_meta, "id"))) or {}
    fields = spec.get("inputs_format")
    if not isinstance(fields, Mapping) or not fields:
        return
    if len(fields) > 1 and any(k in payload.input for k in ("input", "value", "text")):
        raise HTTPException(status_code=422, detail={
            "message": "A multi-field inputs_format cannot use reserved input/value/text keys; send the declared fields directly.",
            "inputs_format": dict(fields),
        })
    for key, declared in fields.items():
        check = _TYPE_CHECKS.get(str(declared).strip().lower())
        if key in payload.input and check and not check(payload.input[key]):
            raise HTTPException(status_code=422, detail={
                "message": f"Input field {key!r} must be {declared}.",
                "inputs_format": dict(fields),
            })


def _get_engine() -> WorkflowEngine:
    if ENGINE is None:
        raise HTTPException(status_code=503, detail="Workflow backend is not running")
    return ENGINE


def _get_request_id(session_id: str, step_id: str, engine: WorkflowEngine) -> str:
    with _REQUEST_LOCK:
        request_id, _ = RUN_JOURNAL.resolve_run_id(
            session_id,
            step_id,
            current_run_id=SESSION_REQUESTS.get(session_id),
            on_abandon=engine.close,
        )
        SESSION_REQUESTS[session_id] = request_id
        return request_id


def _decode_base64_bytes(encoded: Any) -> bytes:
    if not isinstance(encoded, str):
        raise HTTPException(status_code=422, detail="File input requires a file_path or base64 payload")
    if encoded.startswith("data:"):
        prefix, separator, encoded = encoded.partition(",")
        if not separator or not prefix.endswith(";base64"):
            raise HTTPException(status_code=422, detail="Invalid base64 data URL")
    try:
        return base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Invalid base64 file input") from exc


def _extract_file_name(value: Mapping[str, Any]) -> str | None:
    for key in ("file_name", "fileName", "filename", "name"):
        if key in value and value[key] is not None:
            name = value[key]
            if not isinstance(name, str) or not name.strip():
                raise HTTPException(status_code=422, detail="File name must be a non-empty string")
            return name.strip()
    return None


def _file_entry(
    value: Any,
    *,
    key_name: str | None = None,
    fallback_name: str = "upload",
) -> tuple[str, bytes]:
    if isinstance(value, (bytes, bytearray)):
        name = key_name or fallback_name
        return name, bytes(value)
    if isinstance(value, str):
        if value.startswith("data:"):
            name = key_name or fallback_name
            return name, _decode_base64_bytes(value)
        value = {"file_path": value}
    if not isinstance(value, Mapping):
        raise HTTPException(status_code=422, detail="File input requires a file_path or base64 payload")
    explicit_name = _extract_file_name(value)
    for key in ("file_path", "filePath", "path"):
        if key in value:
            path = value[key]
            if not isinstance(path, str) or not path.strip():
                raise HTTPException(status_code=422, detail="file_path must be a non-empty string")
            resolved = Path(path).expanduser()
            try:
                data = resolved.read_bytes()
            except OSError as exc:
                raise HTTPException(status_code=422, detail="Unable to read the input file") from exc
            name = key_name or explicit_name or resolved.name
            if not isinstance(name, str) or not name.strip():
                raise HTTPException(status_code=422, detail="File name must be a non-empty string")
            return name.strip(), data
    for key in ("base64", "content_base64", "contentBase64", "fileContentBase64", "data"):
        if key in value:
            data = _decode_base64_bytes(value[key])
            name = key_name or explicit_name or fallback_name
            return name.strip(), data
    raise HTTPException(status_code=422, detail="File input requires a file_path or base64 payload")


def _file_input_mapping(value: Any) -> dict[str, bytes] | None:
    """Decode HTTP upload(s) into {file_name: bytes}; storage and processing belong to the node."""
    if value is None:
        return None  # A missing input lets the subclass's wait gate report a pause.
    if isinstance(value, (bytes, bytearray)):
        return {"upload": bytes(value)}
    if isinstance(value, str):
        name, data = _file_entry(value)
        return {name: data}
    if isinstance(value, list):
        if not value:
            raise HTTPException(status_code=422, detail="File input list must not be empty")
        files: dict[str, bytes] = {}
        for index, item in enumerate(value, start=1):
            if item is None:
                raise HTTPException(status_code=422, detail="File input entries must not be null")
            fallback = f"upload_{index}" if len(value) > 1 else "upload"
            name, data = _file_entry(item, fallback_name=fallback)
            if name in files:
                raise HTTPException(status_code=422, detail=f"Duplicate file name in upload: {name}")
            files[name] = data
        return files
    if not isinstance(value, Mapping) or not value:
        raise HTTPException(status_code=422, detail="File input requires one or more files")
    for key in ("files", "uploads"):
        if key in value:
            uploads = value[key]
            if isinstance(uploads, list):
                return _file_input_mapping(uploads)
            if isinstance(uploads, Mapping) and uploads:
                files = {}
                for raw_name, item in uploads.items():
                    if not isinstance(raw_name, str) or not raw_name.strip():
                        raise HTTPException(status_code=422, detail="File names must be non-empty strings")
                    if item is None:
                        raise HTTPException(status_code=422, detail="File input entries must not be null")
                    name, data = _file_entry(item, key_name=raw_name.strip())
                    if name in files:
                        raise HTTPException(status_code=422, detail=f"Duplicate file name in upload: {name}")
                    files[name] = data
                return files
            raise HTTPException(status_code=422, detail="File input requires a non-empty files list or mapping")
    if all(isinstance(v, (bytes, bytearray)) for v in value.values()):
        files = {}
        for raw_name, raw_bytes in value.items():
            if not isinstance(raw_name, str) or not raw_name.strip():
                raise HTTPException(status_code=422, detail="File names must be non-empty strings")
            name = raw_name.strip()
            if name in files:
                raise HTTPException(status_code=422, detail=f"Duplicate file name in upload: {name}")
            files[name] = bytes(raw_bytes)
        return files
    name, data = _file_entry(value)
    return {name: data}


@app.get("/")
def index() -> dict[str, str | bool]:
    return {"ok": True, "service": "ag-ui-lifecycle-backend"}


@app.get("/api/steps")
def list_steps() -> dict[str, Any]:
    steps = []
    for meta in STEP_CHAIN:
        step_id = str(_meta_field(meta, "id") or "")
        spec = GRAPH_NODES.get(step_id, {})
        steps.append({
            "step_id": step_id,
            "title": _meta_field(meta, "title", ""),
            "prompt": _meta_field(meta, "prompt", ""),
            "description": spec.get("desc", ""),
            "meta_node_kind": _meta_field(meta, "metaNodeKind", ""),
            "ext_data": spec.get("ext_data") or {},
            "dependencies": list(_meta_field(meta, "dependencies", []) or []),
            "input_required": bool(_meta_field(meta, "inputRequired", False)),
            "inputs_format": dict(spec.get("inputs_format") or {}),
        })
    return {"steps": steps}


@app.post("/api/run-step")
def run_step(payload: RunStepInput) -> StreamingResponse:
    step_meta = next(
        (s for s in STEP_CHAIN if _meta_field(s, "id") == payload.stepId), None
    )
    if step_meta is None:
        raise HTTPException(
            status_code=404, detail=f"Unknown stepId: {payload.stepId}"
        )
    _validate_step_input(step_meta, payload)

    step_id = _meta_field(step_meta, "id")
    if _meta_field(step_meta, "metaNodeKind") == "WorkflowFileNode":
        normalized_input: Any = _file_input_mapping(
            {"file_path": payload.file_path} if payload.file_path is not None else payload.input
        )
    else:
        normalized_input = payload.input

    engine = _get_engine()
    request_id = _get_request_id(payload.sessionId, step_id, engine)
    # Subclasses install their own setWaitFunc callbacks; the engine never does.
    return StreamingResponse(
        RUN_JOURNAL.tee(
            request_id,
            payload.sessionId,
            engine.events(request_id, {step_id: normalized_input}),
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@app.post("/api/reset-session", response_model=ResetSessionOutput)
def reset_session(payload: ResetSessionInput) -> ResetSessionOutput:
    engine = _get_engine()
    with _REQUEST_LOCK:
        request_id = SESSION_REQUESTS.get(payload.sessionId)
        if request_id is not None:
            engine.close(request_id)
            RUN_JOURNAL.mark_cancelled(request_id)
        new_request_id = str(uuid4())
        SESSION_REQUESTS[payload.sessionId] = new_request_id
        RUN_JOURNAL.bind_session_run(payload.sessionId, new_request_id)
    # Preserve HTTP field names, not removed engine attributes.
    return ResetSessionOutput(
        ok=True,
        sessionId=payload.sessionId,
        threadId=GRAPH_CONFIG_ID,
        runId=new_request_id,
    )


if __name__ == "__main__":
    uvicorn.run(app, host='127.0.0.1', port=8753, reload=False)