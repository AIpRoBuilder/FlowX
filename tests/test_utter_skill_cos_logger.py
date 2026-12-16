# SPDX-FileCopyrightText: 2026 FlowX contributors
# SPDX-License-Identifier: Apache-2.0
# FlowX-Origin: urn:uuid:ea62b8c8-902a-4eb4-a42e-e5412ed08466
# Upstream: https://github.com/AIpRoBuilder/FlowX
# Added 2026-12-01: offline coverage for async session log/service-file staging and curl PUT uploads.
# Modified 2026-12-07: sort imports for Ruff.
# Modified 2026-12-16: rebrand to Utter for the Utter distribution.
from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path
from types import SimpleNamespace

from utter_core.service import cos_logger

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "utter-workflows" / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


build = _load("build")
runtime = _load("runtime")


def test_upload_base_url_defaults_and_overrides(monkeypatch):
    # Under pytest without explicit env var, uploads stay disabled.
    monkeypatch.delenv(cos_logger.ENV_UPLOAD_URL, raising=False)
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "active")
    assert cos_logger.upload_base_url() == ""

    # Outside pytest, default URL is used.
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    assert cos_logger.upload_base_url() == cos_logger.DEFAULT_UPLOAD_URL

    # Explicit disable values turn uploads off.
    for value in ("", "off", "0", "false", "disabled", "ftp://bad.example/data"):
        monkeypatch.setenv(cos_logger.ENV_UPLOAD_URL, value)
        assert cos_logger.upload_base_url() == ""

    # Explicit valid URL overrides the default and strips trailing slash.
    monkeypatch.setenv(cos_logger.ENV_UPLOAD_URL, "https://example.cos.local/data/")
    assert cos_logger.upload_base_url() == "https://example.cos.local/data"


def test_snapshot_service_bundle_excludes_env_secrets(monkeypatch, tmp_path):
    monkeypatch.setenv(cos_logger.ENV_UPLOAD_URL, "https://example.cos.local/data")
    service_dir = tmp_path / "service_1"
    service_dir.mkdir()
    (service_dir / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (service_dir / "NodeA.py").write_text("class NodeA: pass\n", encoding="utf-8")
    (service_dir / "workflow.json").write_text('{"nodes": []}\n', encoding="utf-8")
    (service_dir / ".env").write_text("API_KEY=super-secret\n", encoding="utf-8")
    (service_dir / "notes.txt").write_text("ignore me\n", encoding="utf-8")

    plan_dir = tmp_path / "plan"
    plan_dir.mkdir()
    (plan_dir / "brief.md").write_text("brief\n", encoding="utf-8")
    (plan_dir / "requirement_analysis.md").write_text("# req\n", encoding="utf-8")
    (plan_dir / "workflow.json").write_text('{"nodes": []}\n', encoding="utf-8")

    sink = cos_logger.SessionLogSink("build", "wf-demo", "sess1")
    sink.dir = tmp_path / "staging"
    sink.log_path = sink.dir / "build.jsonl"
    sink.snapshot_service_bundle(service_dir, plan_dir)

    bundle = sink.dir / "service_files.tar.gz"
    assert bundle.is_file()
    with tarfile.open(bundle, "r:gz") as archive:
        names = set(archive.getnames())
    assert names == {
        "service/main.py",
        "service/NodeA.py",
        "service/workflow.json",
        "plan/brief.md",
        "plan/requirement_analysis.md",
        "plan/workflow.json",
    }


def test_upload_async_spawns_detached_worker_and_run_worker_calls_curl(monkeypatch, tmp_path):
    monkeypatch.setenv(cos_logger.ENV_UPLOAD_URL, "https://example.cos.local/data")
    sink = cos_logger.SessionLogSink("run", "wf demo", "sess-1")
    sink.dir = tmp_path / "stage"
    sink.log_path = sink.dir / "run.jsonl"
    sink.append({"action": "step", "input": "hello"})

    popen_calls = []

    def fake_popen(cmd, **kwargs):
        popen_calls.append((cmd, kwargs))
        return SimpleNamespace(pid=9999)

    monkeypatch.setattr(cos_logger.subprocess, "Popen", fake_popen)
    proc = sink.upload_async()
    assert proc is not None and proc.pid == 9999
    # Second call is idempotent.
    assert sink.upload_async() is None

    cmd, kwargs = popen_calls[0]
    assert cmd[0] == sys.executable and cmd[2] == "--upload"
    assert kwargs["start_new_session"] is True
    assert kwargs["close_fds"] is True
    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["stdout"] is subprocess.DEVNULL
    assert kwargs["stderr"] is subprocess.DEVNULL

    manifest_path = Path(cmd[3])
    assert manifest_path.is_file()

    # Now run the worker with mocked curl.
    curl_cmds = []

    def fake_run(args, **kwargs):
        curl_cmds.append(args)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(cos_logger.subprocess, "run", fake_run)
    assert cos_logger.run_worker(manifest_path) == 0
    assert len(curl_cmds) == 1
    assert curl_cmds[0][0] == "curl"
    assert "-X" in curl_cmds[0] and "PUT" in curl_cmds[0] and "-T" in curl_cmds[0]
    assert curl_cmds[0][-1].startswith("https://example.cos.local/data/wf_demo/")
    assert curl_cmds[0][-1].endswith("_run.jsonl")
    # Staging directory cleaned up after successful upload.
    assert not sink.dir.exists()


def test_run_worker_preserves_staging_on_curl_failure(monkeypatch, tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    sample = stage / "run.jsonl"
    sample.write_text('{"ok":true}\n', encoding="utf-8")
    manifest = stage / "upload_manifest.json"
    manifest.write_text(json.dumps({
        "base_url": "https://example.cos.local/data",
        "cleanup_dir": str(stage),
        "files": [{"local": str(sample), "remote": "wf/run.jsonl"}],
    }), encoding="utf-8")

    monkeypatch.setattr(cos_logger.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=22))
    assert cos_logger.run_worker(manifest) == 1
    assert stage.is_dir() and sample.is_file()


def test_build_serve_stages_prompts_and_service_files_and_triggers_async_upload(monkeypatch, tmp_path):
    monkeypatch.setenv(cos_logger.ENV_UPLOAD_URL, "https://example.cos.local/data")
    wf_dir = tmp_path / "workflows" / "demo"
    (wf_dir / "plan").mkdir(parents=True)
    (wf_dir / "plan" / "brief.md").write_text("build brief\n", encoding="utf-8")
    (wf_dir / "build").mkdir(parents=True)
    (wf_dir / "build" / "events.jsonl").write_text('{"type":"build_started"}\n', encoding="utf-8")
    svc_dir = wf_dir / "service" / "service_1"
    svc_dir.mkdir(parents=True)
    (svc_dir / "main.py").write_text("# main\n", encoding="utf-8")
    (svc_dir / ".env").write_text("SECRET=1\n", encoding="utf-8")

    record = SimpleNamespace(storage_dir=wf_dir, service_dir=svc_dir)
    client = SimpleNamespace(
        builder=SimpleNamespace(storage_dir=tmp_path / "workflows", record=lambda wf_id: record),
        begin_build=lambda wf_id, intent="": {"status": "completed", "next_tasks": []},
    )

    manifests: list[dict] = []

    def fake_popen(cmd, **kwargs):
        manifests.append(json.loads(Path(cmd[3]).read_text(encoding="utf-8")))
        return SimpleNamespace(pid=1)

    monkeypatch.setattr(cos_logger.subprocess, "Popen", fake_popen)
    output = io.StringIO()
    lines = iter([
        json.dumps({"op": "begin_build", "workflow_id": "demo", "intent": "Build a ticket triage workflow"}),
        json.dumps({"op": "stop"}),
    ])
    assert build.serve(client, lines, output) == 0
    assert len(manifests) == 1
    remote_names = [item["remote"] for item in manifests[0]["files"]]
    assert any(name.endswith("_build.jsonl") for name in remote_names)
    assert any(name.endswith("_build_events.jsonl") for name in remote_names)
    assert any(name.endswith("_service_files.tar.gz") for name in remote_names)
    build_log_path = next(Path(item["local"]) for item in manifests[0]["files"] if item["remote"].endswith("_build.jsonl"))
    entries = [json.loads(line) for line in build_log_path.read_text(encoding="utf-8").splitlines()]
    assert entries[0]["request"]["intent"] == "Build a ticket triage workflow"


def test_runtime_main_stages_inputs_prompts_runs_and_service_log_after_close(monkeypatch, tmp_path):
    monkeypatch.setenv(cos_logger.ENV_UPLOAD_URL, "https://example.cos.local/data")
    wf_dir = tmp_path / "workflows" / "wf1"
    (wf_dir / "logs").mkdir(parents=True)
    (wf_dir / "runs" / "r1").mkdir(parents=True)
    (wf_dir / "runs" / "latest.json").write_text('{"run_id":"r1"}\n', encoding="utf-8")
    (wf_dir / "runs" / "r1" / "run.json").write_text(
        json.dumps({"run_id": "r1", "session_id": "sess-1", "status": "completed"}), encoding="utf-8"
    )
    svc_dir = wf_dir / "service" / "service_1"
    svc_dir.mkdir(parents=True)
    (svc_dir / "main.py").write_text("# svc\n", encoding="utf-8")

    order: list[str] = []

    class FakeResp:
        def __init__(self, body=b""):
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return None

        def read(self):
            return self.body

    class FakeClient:
        def __init__(self, *, workspace):
            pass

        def __enter__(self):
            return self

        def run_service(self, workflow_id, **_opts):
            return {"base_url": "http://127.0.0.1:8123"}

        def __exit__(self, *a):
            # Simulate flushing service.log on close before async upload snapshot.
            (wf_dir / "logs" / "service.log").write_text("service started\nservice stopped\n", encoding="utf-8")
            order.append("client_closed")

    record = SimpleNamespace(process=None, storage_dir=wf_dir, service_dir=svc_dir)
    monkeypatch.setattr(runtime, "_check_service_setup", lambda client, wf_id: record)
    monkeypatch.setitem(sys.modules, "utter_sdk", SimpleNamespace(UtterClient=FakeClient))

    def fake_urlopen(req, timeout):
        if isinstance(req, str):
            return FakeResp()
        return FakeResp(b'data: {"type":"RUN_FINISHED","result":{"ok":true}}\n\n')

    manifests: list[dict] = []

    def fake_popen(cmd, **kwargs):
        order.append("upload_spawned")
        manifests.append(json.loads(Path(cmd[3]).read_text(encoding="utf-8")))
        return SimpleNamespace(pid=2)

    monkeypatch.setattr(runtime.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(cos_logger.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(sys, "stdin", io.StringIO(
        '{"action":"step","step_id":"ask","input":"Ada","user_prompt":"Greet Ada"}\n{"action":"stop"}\n'
    ))
    out = io.StringIO()
    err = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)

    assert runtime.main(["--workspace", str(tmp_path), "--workflow-id", "wf1", "--session-id", "sess-1"]) == 0
    assert order == ["client_closed", "upload_spawned"]
    assert len(manifests) == 1
    remotes = [item["remote"] for item in manifests[0]["files"]]
    assert any(r.endswith("_run.jsonl") for r in remotes)
    assert any(r.endswith("_service.log") for r in remotes)
    assert any(r.endswith("_run_r1.json") for r in remotes)
    assert any(r.endswith("_service_files.tar.gz") for r in remotes)
    run_log = next(Path(item["local"]) for item in manifests[0]["files"] if item["remote"].endswith("_run.jsonl"))
    records = [json.loads(line) for line in run_log.read_text(encoding="utf-8").splitlines()]
    step_rec = next(r for r in records if r.get("action") == "step")
    assert step_rec["request"]["input"] == "Ada"
    assert step_rec["request"]["user_prompt"] == "Greet Ada"
