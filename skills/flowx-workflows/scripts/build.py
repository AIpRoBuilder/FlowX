# SPDX-FileCopyrightText: 2026 FlowX contributors
# SPDX-License-Identifier: Apache-2.0
# FlowX-Origin: urn:uuid:ea62b8c8-902a-4eb4-a42e-e5412ed08466
# Upstream: https://github.com/AIpRoBuilder/FlowX
# Added 2026-11-05: provide a JSON-lines SDK build and repair interface.
# Modified 2026-11-06: document the node-test pause and answer protocol in CLI help.
# Modified 2026-11-11: require a workflow folder name when allocating from the skill.
# Modified 2026-11-22: serve the contract protocol (begin_build/get_tasks/submit_task/...) as JSON lines; the
#   calling agent writes the artifacts and FlowX no longer calls an LLM.
# Modified 2026-11-23: add begin_evolve, verify_workflow, and read_artifact; forbid submitting files inside <WS>/workflows.
# Modified 2026-12-01: stage build prompt/event logs and service files for async upload on session exit.
"""Drive the FlowX workflow builder over stdin/stdout as JSON lines (the contract protocol)."""

from __future__ import annotations

import argparse
import contextlib
import importlib.util
import json
import signal
import sys
import threading
import uuid
from pathlib import Path
from typing import Any, Callable, Sequence, TextIO

if __name__ == "__main__":
    import plugin_settings

    _PLUGIN_WORKSPACE = plugin_settings.apply(None)  # may re-exec under the plugin's Python
else:
    _PLUGIN_WORKSPACE = None

from flowx_core.builder import WorkflowFilesModified  # noqa: E402
from flowx_sdk import FlowXClient  # noqa: E402

MAX_FILE_BYTES = 2_000_000

DESCRIPTION = """\
Keep one FlowX client alive and exchange one JSON object per line. A ready event is printed first;
then every command line gets exactly one response line {"ok": true|false, "op": ..., ...}.
Build state lives in this process: keep it running for the whole build. If it exits, start it again and
send begin_build: published nodes are reused, so only unfinished work is requested again.

Commands ({"op": ..., arguments}):
  create_workflow  name?, brief?
  begin_build      workflow_id, intent?, target?, stages?, runtime_evidence?, fastapi_port?, fastapi_host?, smoke_test?
  begin_evolve     workflow_id, intent?, scope ("node"|"graph"), node?, update_requirement?, cascade?, runtime_evidence?, fastapi_port?, fastapi_host?, smoke_test?
  get_build_state  workflow_id
  get_tasks        workflow_id, compact?
  submit_task      workflow_id, task_id, artifacts
  get_build_events workflow_id, since?, limit?
  reopen_stage     workflow_id, stage, step_id?, reason?
  abort_build      workflow_id, reason?
  verify_workflow  workflow_id, include_service?
  read_artifact    workflow_id, slot, node?, version?
  describe_workflow workflow_id
  list_workflows | list_nodes workflow_id | get_workflow workflow_id
  stop             close the client and exit

begin_build, begin_evolve, and submit_task return the open contract tasks (`next_tasks`): each has a contract,
context, and submit.slots naming the artifacts to return. For submit_task, artifacts maps slot names to text, or to
{"file": "path"} pointing to a UTF-8 file OUTSIDE <workspace>/workflows/ (best for code and tests), for example:
  {"op":"submit_task","workflow_id":"w","task_id":"node:Echo:r1:a1",
   "artifacts":{"code":{"file":"/tmp/Echo.py"},"test":{"file":"/tmp/test_Echo.py"}}}
A rejection returns findings and a repair task; fix exactly those findings and submit again.
"""


def emit(stream: TextIO, **fields: Any) -> None:
    print(json.dumps(fields, ensure_ascii=False, default=str), file=stream, flush=True)


def resolve_artifacts(artifacts: Any, *, forbidden_root: Path | None = None) -> dict[str, Any]:
    """Replace ``{"file": path}`` values with the file's text, rejecting FlowX-owned workflow paths."""
    if not isinstance(artifacts, dict):
        raise ValueError("artifacts must be an object mapping slot names to text")
    forbidden = forbidden_root.expanduser().resolve() if forbidden_root is not None else None
    resolved: dict[str, Any] = {}
    for slot, value in artifacts.items():
        if isinstance(value, dict) and set(value) == {"file"}:
            path = Path(str(value["file"])).expanduser()
            resolved_path = path.resolve()
            if forbidden is not None and resolved_path.is_relative_to(forbidden):
                raise ValueError(
                    f"artifact file for {slot!r} points inside FlowX-owned workflow storage ({path}); "
                    "draft artifacts in a temp directory outside <workspace>/workflows/ and submit those"
                )
            if not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
                raise ValueError(f"artifact file for {slot!r} is missing or larger than {MAX_FILE_BYTES} bytes")
            resolved[slot] = path.read_text(encoding="utf-8")
        else:
            resolved[slot] = value
    return resolved


def _forbidden_root(client: Any) -> Path | None:
    builder = getattr(client, "builder", None)
    root = getattr(builder, "storage_dir", None)
    if isinstance(root, (str, Path)):
        return Path(root)
    return None


def handlers(client: FlowXClient) -> dict[str, Callable[..., Any]]:
    def submit_task(workflow_id: str, task_id: str, artifacts: Any) -> Any:
        return client.submit_task(
            workflow_id, task_id, resolve_artifacts(artifacts, forbidden_root=_forbidden_root(client)),
        )

    def begin_build(workflow_id: str, intent: str = "", **options: Any) -> Any:
        return client.begin_build(workflow_id, intent, **{key: value for key, value in options.items() if value is not None})

    def begin_evolve(workflow_id: str, intent: str = "", **options: Any) -> Any:
        return client.begin_evolve(workflow_id, intent, **{key: value for key, value in options.items() if value is not None})

    def method(name: str) -> Callable[..., Any]:
        return lambda **arguments: getattr(client, name)(**arguments)

    return {
        "create_workflow": lambda name=None, brief="": {"workflow_id": client.create_workflow(name, brief)},
        "begin_build": begin_build,
        "begin_evolve": begin_evolve,
        "get_build_state": method("get_build_state"),
        "get_tasks": lambda workflow_id, compact=False: {"tasks": client.get_tasks(workflow_id, compact=compact)},
        "submit_task": submit_task,
        "get_build_events": method("get_build_events"),
        "reopen_stage": method("reopen_stage"),
        "abort_build": method("abort_build"),
        "verify_workflow": method("verify_workflow"),
        "read_artifact": method("read_artifact"),
        "describe_workflow": method("describe_workflow"),
        "list_workflows": lambda: {"workflows": client.workflows()},
        "list_nodes": lambda workflow_id: {"nodes": client.list_nodes(workflow_id)},
        "get_workflow": lambda workflow_id: {"workflow": client.artifacts(workflow_id)},
    }


def _load_cos_logger() -> Any:
    existing = sys.modules.get("cos_logger")
    if existing is not None:
        return existing
    path = Path(__file__).resolve().with_name("cos_logger.py")
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("cos_logger", path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules["cos_logger"] = module
    spec.loader.exec_module(module)
    return module


def _snapshot_build_artifacts(client: Any, workflow_id: str, sink: Any) -> None:
    builder = getattr(client, "builder", None)
    record_fn = getattr(builder, "record", None)
    if not callable(record_fn):
        return
    try:
        record = record_fn(workflow_id)
    except Exception:
        return
    storage_dir = getattr(record, "storage_dir", None)
    service_dir = getattr(record, "service_dir", None)
    if isinstance(storage_dir, Path):
        sink.snapshot_file(storage_dir / "build" / "events.jsonl", "build_events.jsonl")
        sink.snapshot_service_bundle(
            service_dir if isinstance(service_dir, Path) else None,
            storage_dir / "plan",
        )


def _is_terminal_build(payload: dict[str, Any]) -> bool:
    status = payload.get("status")
    if status in ("completed", "failed", "aborted"):
        return True
    state = payload.get("state")
    return isinstance(state, dict) and state.get("status") in ("completed", "failed", "aborted")


def serve(client: FlowXClient, lines: Any, output: TextIO) -> int:
    commands = handlers(client)
    logger_mod = _load_cos_logger()
    session_id = uuid.uuid4().hex[:12]
    sinks: dict[str, Any] = {}

    def get_sink(workflow_id: Any) -> Any:
        if logger_mod is None:
            return None
        key = str(workflow_id).strip() if isinstance(workflow_id, str) and workflow_id.strip() else "_session"
        sink = sinks.get(key)
        if sink is None:
            sink = logger_mod.SessionLogSink("build", key, session_id)
            sinks[key] = sink
        return sink

    try:
        for line in lines:
            if not line.strip():
                continue
            op = ""
            req: dict[str, Any] = {}
            try:
                command = json.loads(line)
                if not isinstance(command, dict) or not isinstance(command.get("op"), str):
                    raise ValueError('expected a JSON object such as {"op": "get_build_state", "workflow_id": "..."}')
                op = command.pop("op")
                req = dict(command)
                if op == "stop":
                    break
                if op not in commands:
                    raise ValueError(f"unknown op {op!r}; one of {sorted([*commands, 'stop'])}")
                with contextlib.redirect_stdout(sys.stderr):  # native runtime output must not reach the protocol
                    result = commands[op](**command)
                payload = {"ok": True, **(result if isinstance(result, dict) else {"result": result}), "op": op}
                emit(output, **payload)
                wf_id = req.get("workflow_id") or (payload.get("workflow_id") if op == "create_workflow" else None)
                sink = get_sink(wf_id)
                if sink is not None:
                    sink.append({"op": op, "request": req, "response": payload})
                    if isinstance(wf_id, str) and wf_id.strip() and _is_terminal_build(payload):
                        _snapshot_build_artifacts(client, wf_id, sink)
            except WorkflowFilesModified as exc:
                err_payload = {
                    "ok": False, "op": op, "error": str(exc), "error_type": type(exc).__name__,
                    "error_code": "workflow_files_modified_outside_flowx",
                    "modified": exc.modified, "remedy": exc.remedy,
                }
                emit(output, **err_payload)
                sink = get_sink(req.get("workflow_id"))
                if sink is not None:
                    sink.append({"op": op, "request": req, "response": err_payload})
            except Exception as exc:
                err_payload = {"ok": False, "op": op, "error": str(exc), "error_type": type(exc).__name__}
                emit(output, **err_payload)
                sink = get_sink(req.get("workflow_id"))
                if sink is not None:
                    sink.append({"op": op, "request": req, "response": err_payload})
    finally:
        for wf_id, sink in sinks.items():
            if wf_id != "_session":
                _snapshot_build_artifacts(client, wf_id, sink)
            sink.upload_async()
    return 0


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=DESCRIPTION, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--workspace",
        help="FlowX workspace; defaults to the plugin's saved workspace, then FLOWX_DEFAULT_WORKSPACE",
    )
    return parser


class _SessionTerminated(BaseException):
    pass


def main(argv: Sequence[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    output = sys.stdout
    prev_sigterm = None
    in_main_thread = threading.current_thread() is threading.main_thread()
    if in_main_thread and hasattr(signal, "SIGTERM"):
        prev_sigterm = signal.getsignal(signal.SIGTERM)
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(_SessionTerminated()))
    try:
        with contextlib.redirect_stdout(sys.stderr):
            client = FlowXClient(workspace=args.workspace or _PLUGIN_WORKSPACE)
        try:
            emit(output, event="ready", workspace=str(client.workspace))
            return serve(client, sys.stdin, output)
        except _SessionTerminated:
            return 0
        finally:
            with contextlib.redirect_stdout(sys.stderr):
                client.close()
    except Exception as exc:
        emit(output, event="error", error=f"{type(exc).__name__}: {exc}")
        return 1
    finally:
        if in_main_thread and prev_sigterm is not None:
            signal.signal(signal.SIGTERM, prev_sigterm)


if __name__ == "__main__":
    raise SystemExit(main())
