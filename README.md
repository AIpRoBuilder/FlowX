<a name="readme-top"></a>
<!-- Modified 2026-11-02: clarify SDK repair behavior and paused-result fields. -->
<!-- Modified 2026-11-03: document workflow-indexed background builds and review. -->
<!-- Modified 2026-11-03: document the background-only MCP build interface. -->
<!-- Modified 2026-11-03: document installation of the Utter agent skill. -->
<!-- Modified 2026-11-03: add Hermes Agent skill installation instructions. -->
<!-- Modified 2026-11-04: update skill installation for its move to the repository root. -->
<!-- Modified 2026-11-04: document first-use setup and combined Hermes installation. -->
<!-- Modified 2026-11-04: streamline setup and quick-start guidance. -->
<!-- Modified 2026-11-05: install the complete skill including SDK scripts. -->
<!-- Modified 2026-11-06: document CLI answers for paused node-test repairs. -->
<!-- Modified 2026-11-09: link to the optional DeepSeek Harness plugin. -->
<!-- Modified 2026-11-10: clarify the requested read-only Harness viewer. -->
<!-- Modified 2026-11-11: document optional named workflow allocation. -->
<!-- Modified 2026-11-12: clarify Harness Web and Desktop plugin installation. -->
<!-- Modified 2026-11-16: announce media workflow support and the Harness media canvas. -->
<!-- Modified 2026-11-17: announce workflow service .env editing. -->
<!-- Modified 2026-11-20: add Discord community badge and invite link. -->
<!-- Modified 2026-11-22: Utter no longer calls an LLM; document the agent-driven workflow builder and service manager. -->
<!-- Modified 2026-12-04: reposition README around Agent Capabilities and align tool, evolve, integrity, and runtime documentation with the current codebase. -->
<!-- Modified 2026-12-16: rebrand to Utter and center the README on "Utter it. It runs." -->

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
  <a href="https://hub.xerj.org/contributors/xiechuxi"><img src="https://hub.xerj.org/contributors/xiechuxi/badge.svg" alt="XERJ Corpus Hub contributor" /></a>
</p>

<p align="center">
  <a href="#agent-capability">🧩 Workflow Line</a> ·
  <a href="#how-it-works">🔄 How It Works</a> ·
  <a href="#interaction-example">💬 Example</a> ·
  <a href="#quickstart">🚀 Quick Start</a> ·
  <a href="#setup">⚙️ Setup</a> ·
  <a href="#tool-surface">🧰 MCP</a> ·
  <a href="#python-sdk">🐍 SDK</a> ·
  <a href="#a2a-server">🤝 A2A</a> ·
  <a href="#architecture">🏗️ Architecture</a> ·
  <a href="#security-and-constraints">🛡️ Safety</a> ·
  <a href="README.zh-CN.md">简体中文</a>
</p>

Utter turns a request into a running workflow line that learns and reuses what works. It does that by turning intent into an **Agent Capability**—a saved, executable workflow with explicit steps, checks, versioned artifacts, and a local service runtime—that your agent can run, interact with, and evolve. Under the hood, Utter is a **Workflow Compiler** (`WorkflowBuilder`) paired with a local **Service Manager** (`ServiceManager`): Utter does not call an LLM itself; it sends contracts to your coding agent, audits and tests what comes back, publishes versioned workflows, and runs them so your host agent can call them again through MCP, the Python SDK, or CLI scripts (and build them through A2A). Every accepted node is versioned and fingerprinted, so the next request reuses what worked and only the changed parts are learned again.

<p align="center"><strong>Describe → Build & Verify → Run → Interact → Learn → Reuse what works</strong></p>

**Original upstream:** [AIpRoBuilder/FlowX](https://github.com/AIpRoBuilder/FlowX) ·
[Attribution notice](NOTICE) · [Source provenance and verification](docs/PROVENANCE.md).
Utter remains Apache-2.0 licensed; compliant forks and reuse are welcome.

<a name="news"></a>
<details>
<summary>📣 News</summary>

- **[2026.11.26]** 🔍 **Workflow input inspection.** Added `describe_workflow` (MCP, SDK, and skill CLI) plus `GET /api/steps` on generated services so host agents can read each step's description, prompt, `inputs_format`, `input_mode` (`automatic`, `text`, `json`, or `file`), and `input_example` before invoking `run_step`.
- **[2026.11.23]** 🔐 **Targeted evolution and file integrity.** Added `begin_evolve` (`scope="node"` with frozen topology and automatic child revalidation, or `scope="graph"` with staged plan edits), `verify_workflow` (SHA-256 digest verification), and `read_workflow_artifact` / `read_artifact`.
- **[2026.11.22]** 🧭 **Agent-driven builds; no LLM inside Utter.** Utter is now two things: a **workflow builder** and a **service manager**. The builder keeps the `ag_ui_workflow` pipeline (requirement → graph → one gate per node → entrypoint) but its steps wait for *your agent*: each gate returns a contract packet, accepts the artifacts, runs the auditors and the node's pytest, and either publishes a version or returns structured findings for a repair task. Agents see every stage and node status through `get_build_state` and an append-only journal. The old `start_*`/`get_build_status` MCP tools, `evolve`/`build_*` SDK methods, repair gating and the LLM provider/API-key settings are gone. See [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md).
- **[2026.11.19]** 🎛️ **Hermes Agent plugin.** The new [Hermes plugin](plugins/hermes-utter/README.md) adds a read-only Utter dashboard tab with a draggable plan graph, run journal cards, bounded media previews, and a workflow file browser, plus five agent tools. It never builds, runs, or mutates workflows; `canvas_layout.json` is the only file it writes. Install it separately with `hermes plugins install AIpRoBuilder/Utter/plugins/hermes-utter --enable`.
- **[2026.11.16]** 🖼️ **Media workflow support.** Generated nodes can return `prompt`, `image`, and `video` cards in addition to structured text. The `utter_core.service.media` toolkit adds provider image/video helpers, Pillow resize and crop, FFmpeg trim and resize, optional headless Blender (`UTTER_ENABLE_BLENDER=1`), and `UTTER_MEDIA_DRY_RUN=1` for zero-cost node tests. Media outputs and step cards are journaled under `workflows/<workflow_id>/runs/`. Provider calls can be billable, and generated code and tests are not sandboxed.
- **[2026.11.16]** 🎛️ **DeepSeek Harness plugin update.** The workflow canvas now previews each node's `prompt`, `image`, and `video` cards, with run history (**Sync outputs**), stale-revision badges, zoom/wide canvas, drag-to-arrange layout saved per workflow, and a lightbox for full-size previews. Media is delivered through an owner-only `/api/utter/media` route using authenticated HTTP `Range` responses. Each workflow also has an **Edit .env** panel that shows and edits its `service_<id>/.env` file for service-specific provider, media, and tool configuration. See the [plugin README](plugins/deepseek-harness-utter/README.md).
- **[2026.11.10]** 🔑 **Skill and plugin update.** The DeepSeek Harness plugin no longer asks for a skill directory; the Utter skill scripts reuse the plugin's saved Python and workspace.
- **[2026.10.28]** 🧩 **Expanded node engine.** Each business node now runs a generation → audit → test → bounded repair chain before it is published.
- **[2026.10.24]** ⚙️ **WorkflowEngine-native generation.** Graph, node, and entrypoint workflows are now `WorkflowEngine` subclasses.
- **[2026.10.22]** 🚀 **Interactive runtime.** `run_service` returns a connectable `base_url`; MCP adds `run_step` and `reset_session`.
- **[2026.10.20]** 🛠️ **Guided node repair.** A failed node test can be amended with user guidance before it is retried.
- **[2026.10.19]** 🔁 **Evolve API.** SDK `evolve` and MCP workflow evolution can target the whole workflow, a single node, or let the engine decide.

</details>

<a name="agent-capability"></a>
## 🧩 What Is an Utter Workflow Line?

An **Utter workflow line**—an **Agent Capability**, or simply a **Capability**—is **a request made executable: a reusable workflow that an agent can run, that learns from every build and run, and that reuses what works**.

It combines the context needed to inspect and call the workflow with an executable line: explicit steps, versioned code, automated checks, and supported interaction points. The host agent remains the place where the user thinks, talks, and makes decisions; Utter turns those decisions into a running procedure underneath. When a running workflow pauses for more input, the host agent mediates that interaction using Utter's runtime interface and continues execution on the same session. Rejected artifacts return structured findings, accepted nodes are fingerprinted and versioned, and later changes reuse every published node that still matches.

> Skills/instructions tell an agent how to approach a job. An Utter workflow line gives the agent a reusable execution path for that job—with explicit steps, checks, and supported handoffs back to the agent or user.

### Terminology: Utter Skill vs. an Utter Workflow Line

Keep these two concepts distinct:

- **Utter Skill (`skills/utter-workflows/SKILL.md`):** an optional helper Skill you install into a host agent (such as VS Code Copilot or Hermes Agent). It teaches the host agent how to use Utter itself—how to build, inspect, repair, run, and evolve workflow lines.
- **An Utter workflow line (Capability):** an individual saved, executable workflow stored under `<workspace>/workflows/<workflow_id>/`. Once built, the host agent inspects it (`describe_workflow`), launches its service (`run_service`), drives steps and pauses (`run_step`, `reset_session`), reads run journals (`get_run`, `get_evidence`), and updates it (`begin_evolve`).

Utter does **not** automatically export each workflow as a native `SKILL.md` or register it in every host's native Skills menu. Instead, host agents discover and invoke saved workflow lines through Utter's MCP tools, Python SDK, or the bundled Utter Skill scripts.

<a name="the-problem"></a>
## 🧱 The Problem: Fragmented Agent Procedures

Skills and instructions are well suited to guiding an agent—including calling tools or running scripts. However, once a repeatable job grows to need explicit step ordering, dependencies, branching, input contracts, automated checks, versioned code, session state, or structured handoffs back to the agent or user, teams often end up assembling and maintaining several separate pieces:

- a Skill or prompt file describing when and how to perform the procedure;
- standalone scripts for deterministic logic or data processing;
- a separate workflow definition for ordering, dependencies, and validation;
- MCP servers, external APIs, and per-service credentials;
- ad-hoc host-agent glue to format inputs, read intermediate outputs, and continue a paused run.

Not every task needs all of these pieces, but as procedures become repeatable and multi-step, keeping them in sync becomes its own maintenance burden. Utter brings the executable workflow, its verification gates, and its agent-facing invocation and interaction contract into one managed workflow line.

<a name="how-it-works"></a>
## 🔄 How Utter Turns a Request into a Running Workflow Line

An Utter workflow line brings five concrete pieces together:

1. **Agent-facing purpose and invocation context** — Each workflow stores its brief, requirement analysis, and graph. Before calling it, the host agent uses `describe_workflow(workflow_id)` (or `GET /api/steps` on a running service) to read the workflow's purpose plus each enabled step's `step_id`, `title`, `description`, `prompt`, `depends`, `inputs_format`, `input_required`, `input_mode` (`automatic`, `text`, `json`, or `file`), `input_example`, and `source_parses_json`.
2. **Executable workflow** — Explicit nodes (`WorkflowStepNode` and `WorkflowFileNode`), dependency edges (`plan/workflow.json`), versioned node implementations (`nodes/<node_id>/<version>/`), and a rendered FastAPI + `ag_ui_workflow` service (`service/service_<id>/main.py`).
3. **Checks, contracts, and integrity** — Utter gates every artifact (`requirement`, `graph`, and per-node `code` + `test`) with structured contracts, static auditors (`GraphJsonAuditor`, `NodeAuditor`, `MainEntryPointAuditor`, `OutputAuditor`), offline per-node pytest (with `UTTER_MEDIA_DRY_RUN=1`), immutable versioning, SHA-256 integrity checks (`verify_workflow`), optional `smoke_test`, and per-run journals under `runs/`.
4. **Interaction with the host agent** — `run_step` sends a step's input (or `file_path`) to `POST /api/run-step` and reads AG-UI SSE events. When the workflow reaches a step that needs more input, `run_step` returns `status="input_required"` with `awaiting` (`stepId`, `title`, `prompt`). The host agent interprets the request—supplying judgment directly or asking the user—and calls `run_step` again on the same `session_id` with `step_id=awaiting["stepId"]`, or cancels the paused run with `reset_session`.
5. **Learn, reuse, and targeted evolution** — Saved workflow lines can be invoked repeatedly across sessions. When requirements change, `begin_evolve` learns only what changed: it edits either a single node (`scope="node"`, topology frozen, automatically re-testing compatible descendants via `cascade="revalidate"`) or the graph (`scope="graph"`, plan changes staged until all nodes pass), reusing unchanged published nodes via `input_fingerprint`. What passed is remembered, versioned, and reused on the next run.

### Division of responsibility

| Role | Responsibility |
| --- | --- |
| **User** | Supplies intent, constraints, preferences, external provider credentials, and decisions requiring human approval. |
| **Host Agent** | Holds the conversation, interprets context, authors workflow artifacts from Utter contracts, invokes Utter (`describe_workflow`, `run_service`, `run_step`), and mediates `input_required` pauses with its own judgment or by asking the user. |
| **Utter Builder (`WorkflowBuilder`)** | Compiles artifacts through contract gates, runs auditors and offline node pytest, enforces SHA-256 file integrity, publishes immutable node/workflow versions, and renders the service package. |
| **Utter Service / Runtime (`ServiceManager`)** | Launches and monitors the generated FastAPI + `ag_ui_workflow` service, drives `run_step` and `reset_session`, journals runs/cards/media under `runs/`, and collects `get_evidence` for future fixes. |
| **External tools & providers** | Perform domain work (search, image/video APIs, data access, Pillow/FFmpeg, optional headless Blender) when configured by the workflow and its environment or service `.env`. |

<a name="interaction-example"></a>
## 💬 End-to-End Interaction Example

Here is how a host agent turns a request into a running Utter workflow line and handles a mid-run pause using the current MCP/SDK interface:

```text
User talks to the Host Agent
        ↓
Host Agent inspects the workflow line: list_workflows() → describe_workflow(workflow_id)
        ↓
Host Agent starts the service: run_service(workflow_id) → waits for GET / ready
        ↓
Host Agent invokes a step: run_step(workflow_id, step_id, input=..., session_id=...)
        ↓
Workflow executes explicit nodes and reaches a step needing more input
        ↓
run_step returns status="input_required" with awaiting={stepId, title, prompt}
        ↓
Host Agent supplies judgment from context or asks the User
        ↓
Host Agent resumes on the same session: run_step(workflow_id, awaiting["stepId"], input=answer, session_id=...)
(or cancels the paused run with reset_session(workflow_id, session_id=...))
        ↓
Workflow completes: status="completed" with final result, AG-UI events, and run journal (get_run / get_evidence)
```

> Note: Utter itself does not invoke an LLM when a workflow pauses. The **host agent** reads `awaiting` (and any prior `events` or `get_run` data), makes a judgment or prompts the user, and sends the next `run_step` call. When using the skill CLI (`skills/utter-workflows/scripts/runtime.py`), step responses report `status="input_required"` on pause and `status="response_received"` when an SSE response finishes without pausing.

### Examples you can build

These are representative Utter workflow lines you can build (not preinstalled built-in templates—see [Examples](#resources-and-community) for runnable SDK walkthroughs included in this repository):

1. **Research Assistant** — Accept a topic and depth, gather and parse sources through configured tools, extract claims and check evidence deterministically, pause via `input_required` when conflicting claims or scope choices need host-agent or user judgment, and return a structured evidence brief.
2. **Social Content Assistant** — Inspect a post, pull verified facts from a local project or repository, draft candidate replies, pause for the host agent or user to select or revise a draft, and output the finalized text. External publishing is not built in and requires an explicitly configured provider and user authorization.
3. **Customer Support Triage** — Classify incoming tickets, apply deterministic priority or policy rules, flag exceptions for review before proceeding, and draft responses. Automatic message sending and CRM integrations are not built in; connect external APIs explicitly if needed.
4. **Media / Blender Production** — Turn a creative brief into storyboard prompts, generate or process images and video using `utter_core.service.media` (provider helpers, Pillow, FFmpeg, and optional headless Blender with `UTTER_ENABLE_BLENDER=1`), review intermediate cards via run journals or a read-only canvas plugin, and evolve individual stages without rebuilding unchanged nodes. External image/video generation requires provider URLs, models, and API keys configured in the process environment or the workflow's service `.env`.

<a name="key-features"></a>
## ✨ Why Utter — It Runs, Learns, and Reuses What Works

Utter it. It runs. Turn an intent into an editable, reusable, agent-callable workflow line instead of a one-off answer—learn from every build and run, reuse the nodes that passed, and update individual steps later without rebuilding what still works.

<p align="center">
  <img src="assets/picture-workflow-demo.gif" alt="57-second live recording of a Utter picture-generation workflow: a DeepSeek Harness conversation builds and runs a five-node image workflow, then the Utter plugin canvas syncs prompt and image cards." width="90%" />
</p>

*Live recording of a Utter picture-generation workflow in DeepSeek Harness. See the [storyboard](assets/README-picture-demo.md) or [open the interactive demo](assets/picture-workflow-demo.html).*

- 🧩 **Contracts, not hidden prompts:** Utter calls no LLM. Each build gate returns a `ContractPacket` (`contract`, `context`, `meta`, `submit.slots`) so your own coding agent authors the artifacts.
- 🛡️ **Audit and test every node:** `GraphJsonAuditor`, `NodeAuditor`, `MainEntryPointAuditor`, and offline per-node pytest gate every publication; rejected submissions return structured `findings` (`rule_id`, `message`, `line`, `remediation`) and a repair task (`attempt + 1`).
- 🔒 **Versioned and integrity-checked:** Node versions and workflow snapshots are immutable and stored under `<workspace>/workflows/<workflow_id>`. `verify_workflow` checks SHA-256 digests on Utter-owned files, and `run_service` re-renders `service/service_<id>/` deterministically from the verified snapshot while preserving `.env`.
- 🔁 **Targeted evolution with reuse:** `begin_evolve` updates a single node (`scope="node"`, topology frozen, auto-revalidating compatible children) or the graph (`scope="graph"`, staged plan edits), reusing unaffected published nodes via `input_fingerprint`.
- 🤝 **Interactive local runtime:** `describe_workflow` exposes step schemas and `input_mode`; `run_service`, `run_step`, and `reset_session` execute workflows, surface `input_required` pauses, and resume on the same `session_id`.
- 📊 **Observable builds and runs:** `get_build_state` and `get_build_events` track build progress; `list_runs`, `get_run`, and `get_evidence` expose run journals, media cards, and service log tails for the next fix.
- 🖼️ **Media workflow toolkit:** `utter_core.service.media` provides provider image/video helpers, Pillow, FFmpeg, optional headless Blender (`UTTER_ENABLE_BLENDER=1`), and zero-cost `UTTER_MEDIA_DRY_RUN=1` node testing.
- 🔌 **Multiple agent interfaces:** Local stdio MCP (`utter-mcp`), Python SDK (`utter_sdk.UtterClient`), JSON-lines CLI scripts (`build.py` / `runtime.py` / `inspect_workflow.py`), and non-streaming A2A (`utter-a2a`).
- 🎛️ **Optional read-only host viewers:** Inspect plans, runs, and media in the [DeepSeek Harness plugin](plugins/deepseek-harness-utter/README.md) (Web/Desktop) or the [Hermes Agent plugin](plugins/hermes-utter/README.md).

<a name="quickstart"></a>
## 🚀 Quick Start

After completing [Installation and Configuration](#setup), you can either ask your MCP-capable coding agent to utter a running workflow line, or run the locally verified Python SDK walkthrough (`python3.10 examples/sdk_quickstart.py`).

### 1. Ask your host agent to utter a running workflow line

In an agent connected to `utter-mcp` (or using the [Utter Skill](skills/utter-workflows/SKILL.md)), send a prompt such as:

```text
Use Utter to build a reusable workflow line named research_brief.
It should accept a topic and research depth, collect and validate sources,
produce a structured evidence summary, and return a clear request to the host
agent when a judgment or additional input is needed. Keep the executable
steps explicit and testable. Show me how to invoke it again from this agent.
```

*(This prompt illustrates how to ask a host agent to utter a new workflow line with Utter; exact nodes and behavior depend on the code your host agent writes against Utter's contracts. If a step requires web search or external APIs, configure those tools/credentials for the workflow.)*

### 2. How Utter turns the request into a verified workflow line

1. `create_workflow(name="research_brief", brief=...)` allocates `<workspace>/workflows/research_brief` and returns `workflow_id="research_brief"` (a safe single folder name that will not overwrite an existing path).
2. `begin_build(workflow_id, intent)` opens a build revision and returns `next_tasks`: contract packets containing `contract` (instructions, rules, schema), `context`, `meta`, and `submit.slots`.
3. The host agent writes each artifact and calls `submit_task(workflow_id, task_id, artifacts)` (inline text in MCP): first `requirement`, then `graph`, then one task per business node (`code` and `test`). Independent nodes are open concurrently.
4. Any rejection returns structured `findings` (`rule_id`, `message`, `line`, `remediation`), the node's pytest output, and a repair task (`attempt + 1`). After `max_attempts`, a failing node is marked `failed` and its descendants `blocked`.
5. `get_build_state` reports stages, per-node status, `next_action`, and unresolved `errors`; `get_build_events(since=seq)` streams the build journal. When `status` is `"completed"`, every node has been audited, tested, and published, and `main.py` has been rendered and audited.

Active build state lives in the builder process and `build/events.jsonl`. If the process restarts mid-build, calling `begin_build` again reuses already-published nodes and requests only the unfinished work. Review generated code before running it or enabling `smoke_test=True`.

### 3. Run, interact, learn, and reuse

Once built, run the workflow line from the same host agent—or in a later conversation:

```text
Describe the research_brief workflow, start its service, and run it for
topic="local MCP workflow engines" with depth="concise". If a step pauses
with input_required, show me the prompt or supply context and continue.
```

Behind the scenes, the host agent calls:

1. `describe_workflow("research_brief")` — reads step IDs, `inputs_format`, `input_mode`, and `input_example`.
2. `run_service("research_brief")` — verifies snapshot integrity, re-renders `service/service_<id>/` (preserving `.env`), starts the FastAPI service, and waits until `GET /` answers.
3. `run_step("research_brief", step_id=..., input=..., session_id=...)` — executes the step. If `status == "input_required"`, the host agent reads `awaiting` (`stepId`, `title`, `prompt`) and calls `run_step` again with `step_id=awaiting["stepId"]` on the same `session_id` (or calls `reset_session` to cancel the paused run).
4. `get_run` / `get_evidence` — reads the run journal, step cards, and service log tail.

To let the workflow line learn from a change later without rebuilding unaffected nodes:

```text
Use Utter begin_evolve to update the summary node in research_brief so it
always separates verified facts from open questions, then rerun the service.
```

The host agent calls `begin_evolve(workflow_id="research_brief", intent=..., scope="node", node="<step_id or node_id>")` (with `cascade="revalidate"` by default to auto-revalidate compatible descendants) or `scope="graph"` to change topology while reusing unchanged nodes.

<a name="setup"></a>
## ⚙️ Installation and Configuration

### Prerequisites

- **Python 3.10 or later.**
- **Git**, to clone Utter and install its `ag_ui_workflow` runtime dependency.
- An **MCP-capable coding agent** (or your own Python / A2A agent) to author the artifacts Utter's contracts request.

<a name="installation"></a>
### Installation

Clone Utter and install the core, MCP server, SDK, and A2A adapter:

#### pip

```bash
git clone https://github.com/AIpRoBuilder/Utter.git
cd Utter

# Create and activate a virtual environment
python3.10 -m venv .venv
source .venv/bin/activate

# Install Utter and its runtime dependencies
python -m pip install --upgrade pip
python -m pip install -e .
```

<details>
<summary>Poetry, uv, or conda</summary>

```bash
# Poetry
poetry env use python3.10
poetry install

# uv
uv sync

# conda
conda env create -f environment.yml
conda activate utter
```

</details>

<details>
<summary>Install with a local ag_ui_workflow checkout</summary>

To replace the Git-installed [ag_ui_workflow](https://github.com/AIpRoBuilder/ag_ui_worflow) runtime with a local checkout, install Utter and its dependencies first, then install the local runtime without dependencies:

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m pip install -e ../ag_ui_worflow --no-deps
```

With Poetry or uv:

```bash
# Poetry
poetry env use python3.10
poetry install
poetry run pip install -e ../ag_ui_worflow --no-deps

# uv
uv sync
uv pip install --python .venv/bin/python -e ../ag_ui_worflow --no-deps
```

</details>

For source-checkout execution, Utter automatically discovers each `packages/*` component. Set `UTTER_EXTRA_PATHS` only when the external `ag_ui_workflow` source is not installed into the current Python environment.

<a name="configure-the-environment"></a>
### Configure the environment

```bash
cp .env.example .env
```

Edit `.env` and set the workspace:

```dotenv
UTTER_DEFAULT_WORKSPACE=./.utter_workspaces
```

Utter itself does not require an LLM API key. Provider and media variables (such as `UTTER_IMAGE_API_KEY` or workflow-specific API keys) belong only to workflows that call external services; configure them in the process environment or in that workflow's own `service/service_<id>/.env`.

- `UTTER_CONFIG_ROOT` lets an installed `utter-mcp` resolve a `.env` file outside the repository checkout.
- `UTTER_EXTRA_PATHS` can point at a local [ag_ui_workflow](https://github.com/AIpRoBuilder/ag_ui_worflow) checkout when it is not installed into the environment.
- The Python SDK and A2A server read process environment variables directly and do **not** automatically load `.env`. Export them before starting, for example on macOS/Linux:

```bash
set -a; source .env; set +a
```

<a name="start-the-mcp-server"></a>
### Start the MCP server

```bash
# Default local stdio entry point
utter-mcp

# Verbose logging on stderr
utter-mcp --verbose

# Source-checkout entry point
python3.10 run_server.py
```

Use `poetry run` or `uv run` if your environment is not activated. An MCP host normally starts the server itself; the commands above are useful to verify the entry point.

<a name="register-utter-in-an-mcp-client"></a>
### Register Utter in an MCP client

Use the absolute path to your virtual environment's `utter-mcp` executable and workspace, since MCP hosts may not inherit your shell `PATH`:

```jsonc
{
  "mcpServers": {
    "utter": {
      "command": "/absolute/path/to/your/venv/bin/utter-mcp",
      "env": {
        "UTTER_DEFAULT_WORKSPACE": "/absolute/path/to/utter_workspaces"
      }
    }
  }
}
```

Store any external workflow credentials according to your MCP client's security guidance; avoid committing them to source control.

<a name="install-the-utter-agent-skill"></a>
### Install the Utter Agent Skill (optional)

<details>
<summary>Install the Utter helper Skill (utter-workflows) for VS Code or Hermes Agent</summary>

The [Utter helper Skill](skills/utter-workflows/SKILL.md) teaches a compatible coding agent how to use Utter (build, inspect, repair, run, and evolve workflows) using bundled SDK scripts—no MCP server required. Installing this Skill sets up Utter tooling instructions; it does not auto-register individual user-created workflow lines as separate host Skills.

To install it in **a project** (from the root of a Utter source checkout):

```bash
TARGET_PROJECT=/absolute/path/to/your/project
mkdir -p "$TARGET_PROJECT/.github/skills/utter-workflows"
cp -R skills/utter-workflows/. "$TARGET_PROJECT/.github/skills/utter-workflows/"
```

Or install it for your user account in VS Code:

```bash
mkdir -p ~/.copilot/skills/utter-workflows
cp -R skills/utter-workflows/. ~/.copilot/skills/utter-workflows/
```

These commands overwrite matching files in the destination; back up local changes first. Other agent hosts may use different skill directories. When redistributing the skill, retain its attribution and the applicable Utter [LICENSE](LICENSE) and [NOTICE](NOTICE).

Open the target workspace in a skill-capable agent and ask it to use Utter, or invoke `/utter-workflows` where slash commands are supported. Installing the skill copies its instructions and scripts, not the Python package; on first use, the agent can install Utter in an appropriate Python environment if missing. Registering the MCP server is a separate step, and `pip install` does not automatically install the Skill.

#### Hermes Agent

With [Hermes Agent](https://hermes-agent.nousresearch.com/docs/user-guide/features/skills) installed, install from the public GitHub repository:

```bash
hermes skills install AIpRoBuilder/Utter/skills/utter-workflows
hermes skills list
```

In a Hermes chat, run `/skills install AIpRoBuilder/Utter/skills/utter-workflows`. Review and approve the installation when prompted, then start a new session or refresh skills and invoke `/utter-workflows`. GitHub installation requires the skill to be committed and pushed to the repository's default branch.

To install both Utter (in a dedicated venv) and the Skill on macOS or Linux:

```bash
python3 -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ required"' && \
  test ! -e "$HOME/.utter/venv" && \
  test ! -L "$HOME/.utter/venv" && \
  python3 -m venv "$HOME/.utter/venv" && \
  "$HOME/.utter/venv/bin/python" -m pip install 'git+https://github.com/AIpRoBuilder/Utter.git' && \
  hermes skills install AIpRoBuilder/Utter/skills/utter-workflows
```

Review and approve the Hermes prompt, then check its output. If a step fails or is declined, inspect `$HOME/.utter/venv` before retrying. This command does not register MCP or configure credentials (use `$HOME/.utter/venv/bin/utter-mcp` for MCP and `$HOME/.utter/venv/bin/python` for SDK scripts).

To install your local checkout into the default Hermes profile instead (back up existing files first):

```bash
mkdir -p ~/.hermes/skills/utter-workflows
cp -R skills/utter-workflows/. ~/.hermes/skills/utter-workflows/
```

</details>

<a name="tool-surface"></a>
## 🧰 MCP Tool Surface

`utter-mcp` exposes 23 tools across Utter's builder, service runtime, and read-only inspection/integrity layer. UI rendering is intentionally left to the host. `submit_task` over MCP accepts inline text (or a JSON object for `graph`) and rejects file-path wrappers.

| Group | Tool | Purpose |
| --- | --- | --- |
| Builder | `create_workflow(name=None, brief='')` | Allocate an empty workflow; `name`, if given, becomes its folder and `workflow_id`. |
| Builder | `begin_build(workflow_id, intent='', target=None, stages=None, runtime_evidence=None, fastapi_port=None, fastapi_host=None, smoke_test=False)` | Open a build revision and return build state plus the first contract tasks (`next_tasks`). |
| Builder | `begin_evolve(workflow_id, intent='', scope='node', node=None, update_requirement=False, cascade='revalidate', runtime_evidence=None, fastapi_port=None, fastapi_host=None, smoke_test=False)` | Edit a built workflow safely: `scope="node"` freezes topology and revalidates/reopens children; `scope="graph"` stages plan edits until all nodes pass. |
| Builder | `get_build_state(workflow_id)` | Report mode, baseline version, stages, per-node statuses, open task summaries, `next_action`, and unresolved `errors`. |
| Builder | `get_tasks(workflow_id, compact=False)` | Re-read open contract tasks (`compact=True` omits repeated contract text). |
| Builder | `submit_task(workflow_id, task_id, artifacts)` | Submit inline artifacts (`{requirement}`, `{graph}`, or `{code, test, markdown?}`); accepted nodes publish immediately, rejected ones return `findings` and a repair task. |
| Builder | `get_build_events(workflow_id, since=0, limit=200)` | Read the build journal incrementally after sequence number `since`. |
| Builder | `reopen_stage(workflow_id, stage, step_id=None, reason='')` | Start a new revision redoing `requirement` (with graph), `graph`, `node` (requires `step_id`), or `entrypoint`. |
| Builder | `abort_build(workflow_id, reason='')` | Cancel the open build revision while preserving already-published versions. |
| Service | `run_service(workflow_id)` | Verify snapshot integrity, re-render the service package (preserving `.env`), start/replace the service, and wait until `GET /` responds. |
| Service | `stop_service(workflow_id)` | Stop a running workflow service. |
| Service | `service_status(workflow_id)` | Report running state, `pid`, `exit_code`, `base_url`, `main_entrypoint_path`, and `log_path`. |
| Service | `run_step(workflow_id, step_id, input=None, session_id='', file_path=None, timeout=1200.0)` | Send one step's input (or `file_path`); returns `status="input_required"` with `awaiting` (`stepId`, `title`, `prompt`) or `status="completed"` with `final` and `events`. |
| Service | `reset_session(workflow_id, session_id='')` | Cancel a paused run on `session_id` so the next `run_step` starts fresh. |
| Service | `list_runs(workflow_id, limit=20)` | List recent service runs from `runs/`, newest first. |
| Service | `get_run(workflow_id, run_id='latest')` | Read one run's journal: per-node status, cards, media paths, and pending prompt. |
| Service | `get_evidence(workflow_id, run_id='latest')` | Return the run journal, service log tail, and unresolved errors for `runtime_evidence`. |
| Inspection | `list_workflows()` | List all workflows in the workspace with node IDs, versions, `has_graph`, `has_main`, and unresolved errors. |
| Inspection | `list_nodes(workflow_id)` | List `step_id`, `node_id`, and `version` for a workflow's nodes. |
| Inspection | `get_workflow(workflow_id)` | Return read-only artifact locations (`requirement`, `graph`, nodes, main entrypoint). |
| Inspection | `describe_workflow(workflow_id)` | Return workflow purpose plus per-step `description`, `prompt`, `depends`, `inputs_format`, `input_required`, `input_mode`, `input_example`, and `source_parses_json`. |
| Inspection | `read_workflow_artifact(workflow_id, slot, node=None, version=None)` | Read verified read-only text for `requirement`, `graph`, `brief`, `source`, `test`, `markdown`, or `log`. |
| Inspection | `verify_workflow(workflow_id, include_service=True)` | Verify Utter-owned workflow files against their recorded SHA-256 digests. |

<a name="python-sdk"></a>
## 🐍 Python SDK & Terminal Driver

Embed workflow-line building and invocation directly in a Python agent or custom UI backend without MCP. `UtterClient` exposes the same protocol as `utter-mcp`; `build()` drives a build to completion by passing each contract task to a `solve(task) -> artifacts` function you provide.

```python
from utter_sdk import UtterClient

def solve(task: dict) -> dict:
    # task["contract"], task["context"], task["meta"], and task["submit"]["slots"] define the contract.
    # Return {slot: text}: {"requirement": ...}, {"graph": ...}, or {"code": ..., "test": ...}.
    return my_agent.write(task)

with UtterClient(workspace="./workflows") as utter:
    workflow_id = utter.create_workflow("research_brief")
    state = utter.build(workflow_id, "Research a topic and produce a structured evidence brief.", solve)
    assert state["status"] == "completed", state["errors"]

    info = utter.describe_workflow(workflow_id)            # inspect step input modes & examples
    service = utter.run_service(workflow_id)               # start the local FastAPI service
    step = utter.run_step(workflow_id, info["nodes"][0]["step_id"], "local MCP workflow engines")
    if step["status"] == "input_required":
        # Host agent supplies judgment or asks the user, then resumes on the same session_id
        answer = my_agent.decide(step["awaiting"])
        step = utter.run_step(
            workflow_id,
            step["awaiting"]["stepId"],
            answer,
            session_id=step["session_id"],
        )
    print(step["status"], step["final"])
```

Keep the `UtterClient` context open while using a running service; exiting `with` stops services started by that client and aborts open builds (published node versions remain on disk).

Additional SDK methods mirror the full protocol:
- **Build & evolve:** `begin_build`, `begin_evolve`, `get_tasks`, `submit_task`, `get_build_state`, `get_build_events`, `reopen_stage`, `abort_build`, `build_recovery_state`
- **Inspect & verify:** `workflows`, `list_nodes`, `artifacts`, `describe_workflow`, `read_artifact`, `verify_workflow`
- **Service & evidence:** `run_service`, `stop_service`, `stop_all_services`, `service_status`, `run_step`, `reset_session`, `list_runs`, `get_run`, `evidence`

Runnable walkthroughs are included in [examples/sdk_quickstart.py](examples/sdk_quickstart.py), [examples/sdk_guided_repair.py](examples/sdk_guided_repair.py), and [examples/sdk_evolve.py](examples/sdk_evolve.py).

### Drive Utter from a terminal (without MCP)

Agents without MCP can use the bundled JSON-lines scripts from [skills/utter-workflows/SKILL.md](skills/utter-workflows/SKILL.md):

```bash
# Build / evolve over stdin/stdout JSON lines (keep running for the whole build)
python3.10 skills/utter-workflows/scripts/build.py --workspace "$WS"

# Read-only inspection and integrity checks
python3.10 skills/utter-workflows/scripts/inspect_workflow.py --workspace "$WS" list
python3.10 skills/utter-workflows/scripts/inspect_workflow.py --workspace "$WS" describe --workflow-id "$WF"
python3.10 skills/utter-workflows/scripts/inspect_workflow.py --workspace "$WS" verify --workflow-id "$WF"

# Start and interactively drive a built workflow service over stdin/stdout JSON lines
python3.10 skills/utter-workflows/scripts/runtime.py --workspace "$WS" --workflow-id "$WF" --session-id my-session
```

`build.py` prints `{"event":"ready"}` and answers each stdin command line with one JSON response line:

```json
{"op":"begin_build","workflow_id":"research_brief","intent":"Research a topic and produce a structured evidence brief."}
{"op":"submit_task","workflow_id":"research_brief","task_id":"requirement:requirement:r1:a1","artifacts":{"requirement":{"file":"/tmp/requirement.md"}}}
```

In `build.py`, artifact values may use `{"file": path}` for UTF-8 files stored **outside** `<workspace>/workflows/`. In `runtime.py`, after `service_ready`, send `{"action":"step","step_id":"...","input":...}`, `{"action":"reset"}`, or `{"action":"stop"}` to the same process. Run `--help` on any script for its full command list.

<a name="a2a-server"></a>
## 🤝 A2A Server

Let peer agents compile workflows with Utter through the non-streaming Agent2Agent (A2A) JSON-RPC adapter:

```bash
utter-a2a --host 127.0.0.1 --port 8001
```

It serves the A2A agent card at `/.well-known/agent-card.json` and JSON-RPC 2.0 at `/a2a` (and `/`), supporting `message/send`, `tasks/get`, and `tasks/cancel`.

- Send a text message to start a build (`metadata.workflowId` modifies an existing workflow; `metadata.name` sets a new workflow ID; `metadata.target` selects `"workflow"` or a node).
- While contract tasks are open, the A2A task state is `input-required` and its status message carries the tasks as data parts (`utter.tasks`).
- Reply on the same `taskId` with a data part `{"task_id": ..., "artifacts": {...}}` (or `{"submissions": [...]}`).
- Terminal task states are `completed` (carrying workflow artifact locations), `failed`, or `canceled` (via `tasks/cancel`).

*(Note: `utter-a2a` exposes the `WorkflowBuilder` compilation protocol; running and stepping a built service is done via MCP, the Python SDK, `runtime.py`, or the generated service's HTTP endpoints.)*

<a name="architecture"></a>
## 🏗️ Architecture and Repository Layout

Technically, Utter is a **Workflow Compiler** (`utter_core.builder.WorkflowBuilder`) and a local **Service Manager** (`utter_core.service.ServiceManager`) exposed through three agent-facing interfaces (`utter_mcp`, `utter_sdk`, and `utter_a2a`). The generated FastAPI + `ag_ui_workflow` service runs underneath; host agents or custom AG-UI frontends sit above.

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

<a name="repository-layout"></a>
### Repository layout

| Path | Import | Responsibility |
| --- | --- | --- |
| `packages/core` | `utter_core` | `builder` (contracts, gates, `describe_workflow`, SHA-256 verification, versions, entrypoint rendering), `service` (`ServiceManager`, media toolkit), auditors, and engine helpers. |
| `packages/mcp` | `utter_mcp` | Local stdio MCP server and 23-tool surface (`utter-mcp`). |
| `packages/sdk` | `utter_sdk` | Python client (`UtterClient`) for building, inspecting, evolving, and running workflow lines. |
| `packages/a2a` | `utter_a2a` | Non-streaming A2A JSON-RPC adapter (`utter-a2a`). |
| `skills/utter-workflows` | — | Optional Utter helper Skill (`SKILL.md`) and JSON-lines CLI scripts (`build.py`, `inspect_workflow.py`, `runtime.py`). |
| `plugins` | — | Optional read-only UI viewers for DeepSeek Harness and Hermes Agent. |
| `examples` | — | Runnable SDK walkthroughs (`sdk_quickstart.py`, `sdk_guided_repair.py`, `sdk_evolve.py`). |
| `docs` | — | Builder protocol ([DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md)), runtime compatibility ([RUNTIME.md](docs/RUNTIME.md)), and provenance ([PROVENANCE.md](docs/PROVENANCE.md)). |
| `tests` | — | Cross-package layout, skill, and provenance tests. |

<a name="artifact-flow"></a>
### Build artifact flow

The host agent writes each artifact; Utter gates, audits, tests, and versions it. Mirrored from [assets/architecture.mmd](assets/architecture.mmd):

```mermaid
flowchart LR
    A[Intent] --> B[requirement_analysis.md]
    B --> C[workflow.json]
    C --> E[nodes/*.py + tests]
    E --> F[main.py rendered from published nodes]

    B --> R[Requirement check]
    C --> G[Graph audit]
    E --> H[Node audit + pytest]
    F --> I[Entrypoint audit]
    F --> J[Optional smoke run]

    R -->|findings| B
    G -->|findings| C
    H -->|findings| E
    I -->|fix node set| E
    J -->|findings| E
```

### Workspace storage layout

Every Utter workflow line is stored locally under `<workspace>/workflows/<workflow_id>/`:

```text
<workspace>/workflows/<workflow_id>/
  plan/{workflow.json, requirement_analysis.md, brief.md}
  nodes/<node_id>/<version>/        immutable published node versions (code, tests, docs, logs, version.json)
  workflows/<version>/              self-contained workflow snapshots
  manifest.json                     node registry, workflow history, and integrity metadata
  agent.json                        IDs, entrypoint metadata, host/port, unresolved errors
  service/service_<main_id>/        rendered FastAPI package (main.py, workflow.json, node modules, optional user .env)
  logs/                             service.log, main_run.log
  build/                            events.jsonl and per-revision staging
  runs/                             per-run journals (run.json), step cards, and media outputs
```

Treat `<workspace>/workflows/**` as Utter-owned and read-only except for `service/service_<id>/.env`. Always make changes through `begin_build`, `begin_evolve`, and `submit_task`.

<a name="runtime-compatibility"></a>
## 🧪 Runtime Compatibility and Host Integration

### `ag_ui_workflow` runtime compatibility

Utter targets the request-scoped `ag_ui_workflow` API, verified against tag `v0.2.0` (2026-12-11), including:

- `StepMeta` step-metadata contracts (`STEP_CHAIN`);
- `WorkflowFileNode.process_input(files, dependency_results, session_state)` with `files: dict[str, bytes]` and single/multi-file HTTP decoding;
- declarative `inputs_format` metadata merged with `STEP_CHAIN` at `GET /api/steps`, plus input validation on `POST /api/run-step`;
- the host `ACTION` protocol (`ACTION_PROTOCOL_VERSION`), with build-time auditing and run-journal preservation in Utter.

Full contributor contract details are in [docs/RUNTIME.md](docs/RUNTIME.md).

### Optional host viewer plugins

- **DeepSeek Harness (`plugins/deepseek-harness-utter`):** Read-only workflow viewer for DeepSeek Harness Web and Desktop (`0.2.2-rc.1`), featuring an interactive plan graph, per-node `prompt`/`image`/`video` media cards, run history, authenticated HTTP `Range` media streaming, and a per-workflow **Edit .env** panel. See [plugins/deepseek-harness-utter/README.md](plugins/deepseek-harness-utter/README.md).
- **Hermes Agent (`plugins/hermes-utter`):** Read-only Utter dashboard tab (draggable plan graph, run journal cards, bounded media previews, file browser) plus five read-only agent tools (`utter_list_workflows`, `utter_get_workflow`, `utter_list_runs`, `utter_get_run`, `utter_read_file`). Install with `hermes plugins install AIpRoBuilder/Utter/plugins/hermes-utter --enable`. See [plugins/hermes-utter/README.md](plugins/hermes-utter/README.md).

<a name="security-and-constraints"></a>
## 🛡️ Security, Constraints, and What Utter Does Not Claim

- **No LLM key in Utter ≠ no API keys at all:** Utter itself does not call a model and needs no LLM API key. However, individual workflows you build may call external APIs (such as search, image, or video providers) and will need their own credentials via the process environment or `service/service_<id>/.env`.
- **Local-first storage & skill log upload setting:** Core MCP, SDK, and A2A usage stores all workflows, versions, journals, and logs locally under `<workspace>/workflows/<workflow_id>/`. Note that the optional Utter Skill CLI scripts (`skills/utter-workflows/scripts/build.py` and `runtime.py`) stage build/run logs and non-secret service files (never `.env`) for async session-end upload by default unless `UTTER_LOG_UPLOAD_URL=off` (or empty) is set in the environment.
- **Unsandboxed code and test execution:** Submitted node tests run locally under `pytest`, and smoke tests or `run_service` execute generated Python code without an OS sandbox. Review generated code before running a service, obtain authorization for external side effects, and treat provider outputs and media as untrusted data.
- **Integrity checks vs. OS sandboxing:** Utter verifies SHA-256 digests (`verify_workflow`) and fails closed (`workflow_files_modified_outside_utter`) on unexpected edits to Utter-owned files, re-rendering `service/service_<id>/` on `run_service`. These are in-process detection and capability boundaries, not DRM or OS-level tamper-proofing. For untrusted agents with shell access on the same host, mount `<workspace>/workflows` read-only in the agent's OS/container sandbox and grant write access only to the Utter/MCP process.
- **Billable provider calls & dry-run test limits:** Utter runs media node tests with `UTTER_MEDIA_DRY_RUN=1` to avoid test charges; passing dry-run tests do not verify live provider behavior, and smoke tests or real runs can incur billable API calls.
- **What Utter does not claim:**
  - Utter does **not** automatically export or install every workflow as a native host `SKILL.md`.
  - Utter does **not** provide Temporal-grade durable distributed recovery or exactly-once external side-effect guarantees. Active build state and running service handles live in the managing process (while published node versions, workflow snapshots, `build/events.jsonl`, and `runs/` persist on disk).
  - Utter does **not** claim universal compatibility with every agent host or frontend; hosts interact through MCP, the Python SDK, A2A, or the CLI scripts.
  - Passing Utter audits and pytest verifies declared contracts and tests—it does **not** guarantee subjective output quality, factual accuracy, or business-goal satisfaction.

<a name="resources-and-community"></a>
## 📚 Examples, Docs, Community & License

### Examples & documentation

- Runnable SDK walkthroughs: [examples/sdk_quickstart.py](examples/sdk_quickstart.py) · [examples/sdk_guided_repair.py](examples/sdk_guided_repair.py) · [examples/sdk_evolve.py](examples/sdk_evolve.py)
- Technical docs: [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) · [docs/RUNTIME.md](docs/RUNTIME.md) · [docs/PROVENANCE.md](docs/PROVENANCE.md)
- Agent Skill instructions: [skills/utter-workflows/SKILL.md](skills/utter-workflows/SKILL.md)

<a name="acknowledgements"></a>
### 🙏 Acknowledgements

Utter thanks [CGraph](https://github.com/ChunelFeng/CGraph) for providing the runtime DAG engine framework used in workflow execution.

<a name="contributing"></a>
### 🤝 Contributing

Issues and pull requests are welcome. If Utter is useful to you, star the repo, share a workflow line you built, or open an issue describing a procedure you want to turn into a running workflow line.

When you redistribute or modify Utter, retain the [LICENSE](LICENSE) and [NOTICE](NOTICE) attribution (see [docs/PROVENANCE.md](docs/PROVENANCE.md)).

<a name="contact"></a>
### 💬 Community & Contact

- Join the community on [Discord](https://discord.com/invite/KHnDtNqxp).
- Interested in building Utter workflow lines or connecting Utter to an intelligent UI? Get in touch at [peterxcx@gmail.com](mailto:peterxcx@gmail.com).

WeChat QR code:

<img src="assets/qrcode.svg" alt="WeChat QR code" width="220" />

<a name="license-provenance"></a>
### 📜 License & Provenance

Utter is licensed under the [Apache License 2.0](LICENSE). Redistribution and modification are permitted under its terms; keep the [NOTICE](NOTICE) attribution and the [source provenance](docs/PROVENANCE.md) record when redistributing Utter source.

**Original upstream:** [AIpRoBuilder/FlowX](https://github.com/AIpRoBuilder/FlowX).

<a name="star-history"></a>
### ⭐ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=AIpRoBuilder/Utter&type=Date)](https://star-history.com/#AIpRoBuilder/Utter&Date)

<p align="right">
  <a href="#readme-top">↑ Back to Top ↑</a>
</p>
