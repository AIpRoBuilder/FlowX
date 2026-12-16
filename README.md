<a name="readme-top"></a>
<!-- Modified 2026-12-16: rebrand to Utter and center the README on "Utter it. It runs." -->
<!-- Modified 2026-12-16: compress the README to essential introduction, structure, usage, and features. -->

<p align="center">
  <img src="assets/utter_log.png" alt="Utter logo" width="180" />
</p>

<h2 align="center">Utter — Utter it. It runs.</h2>
<h3 align="center">Turn a request into a running workflow line that learns and reuses what works.</h3>

<p align="center">
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="Apache 2.0" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB.svg" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/MCP-Local%20stdio-0A7E3B.svg" alt="Local stdio MCP server" />
  <img src="https://img.shields.io/badge/A2A-non--streaming-6f42c1.svg" alt="A2A adapter" />
  <a href="https://discord.com/invite/KHnDtNqxp"><img src="https://img.shields.io/badge/Discord-Join%20the%20community-5865F2.svg?logo=discord&logoColor=white" alt="Join the Utter Discord community" /></a>
  <a href="https://github.com/AIpRoBuilder/Utter/stargazers"><img src="https://img.shields.io/github/stars/AIpRoBuilder/Utter?style=social" alt="GitHub stars" /></a>
</p>

<p align="center">
  <a href="#key-features">✨ Features</a> ·
  <a href="#quickstart">🚀 Quick Start</a> ·
  <a href="#python-sdk">🐍 SDK</a> ·
  <a href="#tool-surface">🧰 MCP</a> ·
  <a href="#architecture">🏗️ Architecture</a> ·
  <a href="#security-and-constraints">🛡️ Safety</a> ·
  <a href="#resources-and-community">📚 Docs</a>
</p>

Utter turns a request into a running **workflow line**—an **Agent Capability**: a saved, executable workflow with explicit steps, checks, versioned artifacts, and a local service runtime that your agent can run, interact with, and evolve. Under the hood, Utter is a **Workflow Compiler** (`WorkflowBuilder`) plus a local **Service Manager** (`ServiceManager`). Utter never calls an LLM itself: it hands structured contracts to your coding agent, audits and tests what comes back (`requirement` → `graph` → per-node `code` + `test`), publishes versioned, fingerprinted nodes, and runs the result as a local FastAPI service callable through MCP, the Python SDK, or CLI scripts (and buildable through A2A). Later requests reuse what worked and re-learn only what changed.

> Not to be confused: the optional [Utter Skill](skills/utter-workflows/SKILL.md) teaches a host agent *how to use Utter*; a **workflow line** is one saved, executable workflow under `<workspace>/workflows/<workflow_id>/`.

**Original upstream:** [AIpRoBuilder/FlowX](https://github.com/AIpRoBuilder/FlowX) · [Attribution notice](NOTICE) · [Source provenance and verification](docs/PROVENANCE.md). Utter remains Apache-2.0 licensed; compliant forks and reuse are welcome.

<a name="key-features"></a>
## ✨ Features

Utter it. It runs. Turn an intent into an editable, reusable, agent-callable workflow line instead of a one-off answer.

<p align="center">
  <img src="assets/picture-workflow-demo.gif" alt="Utter picture-generation workflow demo" width="90%" />
</p>

- 🧩 **Contracts, not hidden prompts:** Utter calls no LLM. Every build gate returns a `ContractPacket` (`contract`, `context`, `meta`, `submit.slots`); your own coding agent authors the artifacts.
- 🛡️ **Audit and test every node:** static auditors plus offline per-node pytest gate every publication; rejections return structured `findings` (`rule_id`, `message`, `line`, `remediation`) and a repair task.
- 🔒 **Versioned and integrity-checked:** immutable node versions and workflow snapshots under `<workspace>/workflows/<workflow_id>/`; `verify_workflow` checks SHA-256 digests and `run_service` re-renders the service deterministically.
- 🔁 **Targeted evolution with reuse:** `begin_evolve` updates a single node (`scope="node"`, topology frozen) or the graph (`scope="graph"`, staged edits), reusing unchanged published nodes via `input_fingerprint`.
- 🤝 **Interactive local runtime:** `describe_workflow` exposes step schemas and `input_mode`; `run_service` starts the generated FastAPI service; `run_step` surfaces `input_required` pauses and resumes on the same `session_id`; `reset_session` cancels.
- 📊 **Observable builds and runs:** `get_build_state` / `get_build_events` track builds; `list_runs` / `get_run` / `get_evidence` expose run journals, media cards, and service log tails.
- 🖼️ **Media workflow toolkit:** `utter_core.service.media` (provider image/video helpers, Pillow, FFmpeg, optional headless Blender via `UTTER_ENABLE_BLENDER=1`) with zero-cost `UTTER_MEDIA_DRY_RUN=1` node testing.
- 🔌 **Multiple agent interfaces:** local stdio MCP (`utter-mcp`), Python SDK (`utter_sdk.UtterClient`), JSON-lines CLI scripts, and non-streaming A2A (`utter-a2a`).
- 🎛️ **Optional read-only host viewers:** [DeepSeek Harness](plugins/deepseek-harness-utter/README.md) and [Hermes Agent](plugins/hermes-utter/README.md) plugins.

<a name="quickstart"></a>
## 🚀 Quick Start

Prerequisites: **Python 3.10+**, **Git**, and an **MCP-capable coding agent**.

```bash
git clone https://github.com/AIpRoBuilder/Utter.git
cd Utter
python3.10 -m venv .venv && source .venv/bin/activate
python -m pip install -e .

cp .env.example .env        # UTTER_DEFAULT_WORKSPACE=./.utter_workspaces
utter-mcp                   # local stdio entry point (source checkout: python3.10 run_server.py)
```

Poetry (`poetry install`), uv (`uv sync`), and conda (`environment.yml`) also work. `UTTER_EXTRA_PATHS` is only needed to point at a local `ag_ui_workflow` checkout that is not installed.

Register Utter in an MCP client (use absolute paths; hosts may not inherit your `PATH`):

```jsonc
{
  "mcpServers": {
    "utter": {
      "command": "/absolute/path/to/your/venv/bin/utter-mcp",
      "env": { "UTTER_DEFAULT_WORKSPACE": "/absolute/path/to/utter_workspaces" }
    }
  }
}
```

Utter itself needs no LLM API key. Only workflows that call external services (search, image/video providers, …) need their own credentials, set in the process environment or that workflow's `service/service_<id>/.env`.

### Build a workflow line

Ask your MCP-connected agent:

```text
Use Utter to build a reusable workflow line named research_brief.
It should accept a topic and research depth, collect and validate sources,
produce a structured evidence summary, and return a clear request to the host
agent when a judgment or additional input is needed.
```

Utter compiles it through contracts (`create_workflow` → `begin_build` → `submit_task` for `requirement`, `graph`, then each node's `code` + `test`), publishing a version only after audits and pytest pass; failures return structured `findings` and a repair task. A verified walkthrough ships in the repo: `python3.10 examples/sdk_quickstart.py`.

### Run, interact, and evolve

```text
Describe the research_brief workflow, start its service, and run it for
topic="local MCP workflow engines" with depth="concise". If a step pauses
with input_required, show me the prompt or supply context and continue.
```

Behind the scenes the host agent calls:

1. `describe_workflow(workflow_id)` — step IDs, `inputs_format`, `input_mode`, `input_example`.
2. `run_service(workflow_id)` — verify integrity, render `service/service_<id>/` (preserving `.env`), start the service, wait for `GET /`.
3. `run_step(workflow_id, step_id, input=..., session_id=...)` — on `status="input_required"`, answer `awaiting` (`stepId`, `title`, `prompt`) with another `run_step` on the same `session_id`, or cancel with `reset_session`.
4. `get_run` / `get_evidence` — run journal, step cards, service log tail.
5. `begin_evolve(workflow_id, intent, scope="node", node=...)` — update one node (or `scope="graph"` for topology changes) while reusing unchanged nodes.

<a name="python-sdk"></a>
## 🐍 Python SDK

`UtterClient` exposes the same protocol as `utter-mcp`; `build()` drives a build to completion by passing each contract task to a `solve(task) -> artifacts` function you provide:

```python
from utter_sdk import UtterClient

def solve(task: dict) -> dict:
    # task["contract"], task["context"], task["meta"], and task["submit"]["slots"] define the contract.
    # Return {"requirement": ...}, {"graph": ...}, or {"code": ..., "test": ...}.
    return my_agent.write(task)

with UtterClient(workspace="./workflows") as utter:
    workflow_id = utter.create_workflow("research_brief")
    state = utter.build(workflow_id, "Research a topic and produce a structured evidence brief.", solve)
    assert state["status"] == "completed", state["errors"]

    info = utter.describe_workflow(workflow_id)
    utter.run_service(workflow_id)
    step = utter.run_step(workflow_id, info["nodes"][0]["step_id"], "local MCP workflow engines")
    if step["status"] == "input_required":
        answer = my_agent.decide(step["awaiting"])      # host agent judges, or asks the user
        step = utter.run_step(workflow_id, step["awaiting"]["stepId"], answer,
                              session_id=step["session_id"])
    print(step["status"], step["final"])
```

Keep the `UtterClient` context open while using a running service. Other interfaces:

- **JSON-lines CLI** (no MCP): `skills/utter-workflows/scripts/build.py`, `inspect_workflow.py`, and `runtime.py` — see [skills/utter-workflows/SKILL.md](skills/utter-workflows/SKILL.md).
- **A2A:** peer agents build workflows through `utter-a2a --host 127.0.0.1 --port 8001` (agent card at `/.well-known/agent-card.json`, JSON-RPC 2.0 at `/a2a`).

<a name="tool-surface"></a>
## 🧰 MCP Tool Surface

`utter-mcp` exposes 23 tools across three layers (builder protocol details: [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md)):

| Group | Tools |
| --- | --- |
| **Builder** | `create_workflow` · `begin_build` · `begin_evolve` · `get_tasks` · `submit_task` · `get_build_state` · `get_build_events` · `reopen_stage` · `abort_build` |
| **Service** | `run_service` · `stop_service` · `service_status` · `run_step` · `reset_session` · `list_runs` · `get_run` · `get_evidence` |
| **Inspection** | `list_workflows` · `list_nodes` · `get_workflow` · `describe_workflow` · `read_workflow_artifact` · `verify_workflow` |

Over MCP, `submit_task` accepts inline text (or a JSON object for `graph`) and rejects file-path wrappers.

<a name="architecture"></a>
## 🏗️ Architecture

Utter is a **Workflow Compiler** (`utter_core.builder.WorkflowBuilder`) plus a local **Service Manager** (`utter_core.service.ServiceManager`), exposed through three agent-facing interfaces (`utter_mcp`, `utter_sdk`, `utter_a2a`). The generated FastAPI + `ag_ui_workflow` service runs underneath.

```mermaid
flowchart TB
  AGENT["Host / Coding Agent<br/>(authors artifacts · invokes capabilities · mediates pauses)"] --> MCP["Local stdio MCP"]
  AGENT --> SDK["Python SDK / Skill CLI"]
  PEER["Peer Agent"] --> A2A["A2A (non-streaming build tasks)"]
  MCP --> BUILDER
  SDK --> BUILDER
  A2A --> BUILDER
  MCP --> SERVICES
  SDK --> SERVICES
  subgraph UTTER["Utter"]
    BUILDER["WorkflowBuilder<br/>contracts · audits · pytest · SHA-256 · versions"] -->|"published nodes + entrypoint"| SERVICES["ServiceManager<br/>run_service · run_step · reset_session · evidence"]
    SERVICES -.->|"runtime evidence"| BUILDER
  end
  SERVICES --> RUNTIME["FastAPI + ag_ui_workflow service<br/>/api/steps · /api/run-step · /api/reset-session"]
  RUNTIME -.->|"AG-UI SSE"| UI["Host UI / Read-only Canvas Plugins"]
```

### Repository layout

| Path | Import | Responsibility |
| --- | --- | --- |
| `packages/core` | `utter_core` | Builder (contracts, gates, SHA-256 verification, versions, entrypoint rendering), `ServiceManager`, media toolkit, auditors. |
| `packages/mcp` | `utter_mcp` | Local stdio MCP server (23 tools). |
| `packages/sdk` | `utter_sdk` | Python client (`UtterClient`). |
| `packages/a2a` | `utter_a2a` | Non-streaming A2A JSON-RPC adapter. |
| `skills/utter-workflows` | — | Optional helper Skill and JSON-lines CLI scripts. |
| `plugins` | — | Optional read-only viewers for DeepSeek Harness and Hermes Agent. |
| `examples` | — | Runnable SDK walkthroughs. |
| `docs` | — | [DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) · [RUNTIME.md](docs/RUNTIME.md) · [PROVENANCE.md](docs/PROVENANCE.md). |
| `tests` | — | Cross-package layout, skill, and provenance tests. |

### Workspace storage

Every workflow line lives under `<workspace>/workflows/<workflow_id>/`:

```text
plan/                              workflow.json, requirement_analysis.md, brief.md
nodes/<node_id>/<version>/         immutable published node versions (code, tests, docs, version.json)
workflows/<version>/               self-contained workflow snapshots
manifest.json · agent.json         node registry, history, integrity metadata, entrypoint info
service/service_<id>/              rendered FastAPI package (main.py, node modules, optional user .env)
logs/ · build/ · runs/             service logs, build events.jsonl, per-run journals and media
```

Treat `<workspace>/workflows/**` as Utter-owned and read-only except for `service/service_<id>/.env`; make changes only through `begin_build`, `begin_evolve`, and `submit_task`.

<a name="security-and-constraints"></a>
## 🛡️ Safety and Constraints

- **Unsandboxed execution:** node tests, smoke tests, and `run_service` run generated Python locally without an OS sandbox. Review generated code before running it, and treat provider outputs as untrusted.
- **Integrity checks ≠ OS sandboxing:** `verify_workflow` fails closed (`workflow_files_modified_outside_utter`) on unexpected edits; for untrusted agents with shell access, mount `workflows/` read-only in their sandbox.
- **Local-first, one exception:** MCP/SDK/A2A keep everything local; the optional Skill CLI scripts (`build.py`, `runtime.py`) stage logs and non-secret files for async upload unless `UTTER_LOG_UPLOAD_URL=off`.
- **Billable calls:** media node tests run with `UTTER_MEDIA_DRY_RUN=1`; smoke tests and real runs may incur billable provider calls. Passing audits and pytest verifies declared contracts, not output quality.
- Utter does not auto-export workflows as host-native `SKILL.md`, and does not claim Temporal-grade distributed recovery or exactly-once external side effects.

<a name="resources-and-community"></a>
## 📚 Docs, Community & License

- **Docs:** [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) · [docs/RUNTIME.md](docs/RUNTIME.md) · [docs/PROVENANCE.md](docs/PROVENANCE.md)
- **Examples:** [examples/sdk_quickstart.py](examples/sdk_quickstart.py) · [examples/sdk_guided_repair.py](examples/sdk_guided_repair.py) · [examples/sdk_evolve.py](examples/sdk_evolve.py)
- **Skill:** [skills/utter-workflows/SKILL.md](skills/utter-workflows/SKILL.md)
- **Community:** [Discord](https://discord.com/invite/KHnDtNqxp) · contact [peterxcx@gmail.com](mailto:peterxcx@gmail.com)

WeChat QR code:

<img src="assets/qrcode.svg" alt="WeChat QR code" width="180" />

- **Acknowledgements:** thanks [CGraph](https://github.com/ChunelFeng/CGraph) for the runtime DAG engine framework.
- **License:** [Apache License 2.0](LICENSE). Keep the [NOTICE](NOTICE) attribution and [provenance](docs/PROVENANCE.md) record when redistributing. **Original upstream:** [AIpRoBuilder/FlowX](https://github.com/AIpRoBuilder/FlowX).

Issues and pull requests are welcome; star the repo or share a workflow line you built.

### ⭐ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=AIpRoBuilder/Utter&type=Date)](https://star-history.com/#AIpRoBuilder/Utter&Date)

<p align="right"><a href="#readme-top">↑ Back to Top ↑</a></p>
