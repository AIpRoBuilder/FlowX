<a name="readme-top"></a>
<!-- Modified 2026-12-16: rebrand to Utter and center the README on "Utter it. It runs." -->
<!-- Modified 2026-12-16: compress the README to essential introduction, structure, usage, and features. -->

<p align="center">
  <img src="assets/utter_log.png" alt="Utter logo" width="180" />
</p>

<h2 align="center">Utter —— Utter it. It runs.</h2>
<h3 align="center">把一句请求变成一条会运行、会学习、能复用有效做法的工作流线。</h3>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="Apache 2.0" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB.svg" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/MCP-Local%20stdio-0A7E3B.svg" alt="Local stdio MCP server" />
  <img src="https://img.shields.io/badge/A2A-non--streaming-6f42c1.svg" alt="A2A adapter" />
  <a href="https://discord.com/invite/KHnDtNqxp"><img src="https://img.shields.io/badge/Discord-%E5%8A%A0%E5%85%A5%E7%A4%BE%E5%8C%BA-5865F2.svg?logo=discord&logoColor=white" alt="加入 Utter Discord 社区" /></a>
  <a href="https://github.com/AIpRoBuilder/Utter/stargazers"><img src="https://img.shields.io/github/stars/AIpRoBuilder/Utter?style=social" alt="GitHub stars" /></a>
</p>

<p align="center">
  <a href="#key-features">✨ 特性</a> ·
  <a href="#quickstart">🚀 快速开始</a> ·
  <a href="#python-sdk">🐍 SDK</a> ·
  <a href="#tool-surface">🧰 MCP 工具</a> ·
  <a href="#architecture">🏗️ 架构</a> ·
  <a href="#security-and-constraints">🛡️ 安全与边界</a> ·
  <a href="#resources-and-community">📚 文档与社区</a>
</p>

Utter 把一句请求变成一条会运行、会学习、能复用有效做法的**工作流线**，即 **Agent 可调用能力（Agent Capability）**：带有明确步骤、校验与测试、版本化产物以及本地服务运行时的可执行工作流，供你的 Agent 运行、交互并持续演进。在技术层面，Utter 是**工作流编译器（`WorkflowBuilder`）**与本地**服务管理器（`ServiceManager`）**的组合。Utter 自身不调用 LLM：它向你的编码 Agent 下发结构化契约，对返回的产物（`requirement` → `graph` → 每个节点的 `code` + `test`）执行审计与测试，发布带版本、带指纹的节点，并作为本地 FastAPI 服务运行，供宿主 Agent 通过 MCP、Python SDK 或 CLI 脚本调用（也可通过 A2A 构建）。下一次请求会复用已经有效的部分，只重新学习发生变化的部分。

> 请勿混淆：可选的 [Utter Skill](skills/utter-workflows/SKILL.md) 教宿主 Agent *如何使用 Utter*；**工作流线**则是保存在 `<workspace>/workflows/<workflow_id>/` 下的一条可执行工作流。

**原始上游：** [AIpRoBuilder/FlowX](https://github.com/AIpRoBuilder/FlowX) · [署名说明](NOTICE) · [源码来源与验证](docs/PROVENANCE.md)。Utter 仍采用 Apache-2.0 许可证；欢迎符合许可证要求的 Fork 与复用。

<a name="key-features"></a>
## ✨ 特性

Utter it. It runs. 把意图转化为可编辑、可复用、可供 Agent 直接运行的流程，而不是一次性回答。

<p align="center">
  <img src="assets/picture-workflow-demo.gif" alt="Utter 图片生成工作流演示" width="90%" />
</p>

- 🧩 **契约驱动而非黑盒提示词：** Utter 自身不调用 LLM。每个构建 Gate 返回 `ContractPacket`（`contract`、`context`、`meta`、`submit.slots`），由你自己的编码 Agent 编写产物。
- 🛡️ **每个节点都经过审计与测试：** 静态审计与离线节点 pytest 共同把关发布；被拒绝的提交返回结构化 `findings`（`rule_id`、`message`、`line`、`remediation`）和修复任务。
- 🔒 **版本化与完整性校验：** 节点版本与工作流快照均为不可变产物，保存在 `<workspace>/workflows/<workflow_id>/` 下；`verify_workflow` 校验 SHA-256 摘要，`run_service` 基于已校验快照确定性重渲染服务。
- 🔁 **定向演进与节点复用：** `begin_evolve` 支持单节点演进（`scope="node"`，冻结拓扑）或图结构演进（`scope="graph"`，暂存计划编辑），并基于 `input_fingerprint` 复用未受影响的已发布节点。
- 🤝 **交互式本地运行时：** `describe_workflow` 暴露步骤 schema 与 `input_mode`；`run_service` 启动生成的 FastAPI 服务；`run_step` 返回 `input_required` 暂停并在同一 `session_id` 上恢复；`reset_session` 取消暂停。
- 📊 **构建与运行全过程可观测：** `get_build_state` / `get_build_events` 追踪构建进度；`list_runs` / `get_run` / `get_evidence` 提供运行日志、媒体卡片与服务日志尾部。
- 🖼️ **媒体工作流工具集：** `utter_core.service.media`（服务商图像/视频封装、Pillow、FFmpeg、可选无界面 Blender `UTTER_ENABLE_BLENDER=1`）及零成本节点测试 `UTTER_MEDIA_DRY_RUN=1`。
- 🔌 **多宿主接口：** 本地 stdio MCP（`utter-mcp`）、Python SDK（`utter_sdk.UtterClient`）、JSON-lines CLI 脚本以及非流式 A2A（`utter-a2a`）。
- 🎛️ **可选只读宿主查看器：** [DeepSeek Harness](plugins/deepseek-harness-utter/README.md) 与 [Hermes Agent](plugins/hermes-utter/README.md) 插件。

<a name="quickstart"></a>
## 🚀 快速开始

前置要求：**Python 3.10+**、**Git**、以及一个**支持 MCP 的编码 Agent**。

```bash
git clone https://github.com/AIpRoBuilder/Utter.git
cd Utter
python3.10 -m venv .venv && source .venv/bin/activate
python -m pip install -e .

cp .env.example .env        # UTTER_DEFAULT_WORKSPACE=./.utter_workspaces
utter-mcp                   # 本地 stdio 入口（源码检出：python3.10 run_server.py）
```

也支持 Poetry（`poetry install`）、uv（`uv sync`）与 conda（`environment.yml`）。仅当本地 `ag_ui_workflow` 源码未安装到环境时才需要设置 `UTTER_EXTRA_PATHS`。

在 MCP 客户端中注册 Utter（请使用绝对路径；MCP 宿主可能不继承 shell 的 `PATH`）：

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

Utter 本身不需要 LLM API 密钥。只有调用外部服务（搜索、图像/视频服务商等）的工作流才需要各自的凭据，配置在进程环境变量或该工作流的 `service/service_<id>/.env` 中。

### 构建一条工作流线

在已接入 `utter-mcp` 的宿主 Agent 中发送：

```text
Use Utter to build a reusable workflow line named research_brief.
It should accept a topic and research depth, collect and validate sources,
produce a structured evidence summary, and return a clear request to the host
agent when a judgment or additional input is needed.
```

Utter 通过契约完成编译（`create_workflow` → `begin_build` → 依次 `submit_task` 提交 `requirement`、`graph` 及每个节点的 `code` + `test`），只有通过审计与 pytest 的产物才会发布版本；未通过则返回结构化 `findings` 和修复任务。仓库附带已验证的示例：`python3.10 examples/sdk_quickstart.py`。

### 运行、交互与演进

```text
Describe the research_brief workflow, start its service, and run it for
topic="local MCP workflow engines" with depth="concise". If a step pauses
with input_required, show me the prompt or supply context and continue.
```

宿主 Agent 在底层依次调用：

1. `describe_workflow(workflow_id)` —— 读取步骤 ID、`inputs_format`、`input_mode` 与 `input_example`。
2. `run_service(workflow_id)` —— 校验完整性、渲染 `service/service_<id>/`（保留 `.env`）、启动服务并等待 `GET /`。
3. `run_step(workflow_id, step_id, input=..., session_id=...)` —— 返回 `status="input_required"` 时，读取 `awaiting`（`stepId`、`title`、`prompt`），在同一 `session_id` 上再次调用 `run_step` 续跑，或用 `reset_session` 取消。
4. `get_run` / `get_evidence` —— 读取运行日志、步骤卡片与服务日志尾部。
5. `begin_evolve(workflow_id, intent, scope="node", node=...)` —— 只更新单个节点（或用 `scope="graph"` 修改拓扑），同时复用未变化节点。

<a name="python-sdk"></a>
## 🐍 Python SDK

`UtterClient` 暴露与 `utter-mcp` 相同的协议；`build()` 会不断将契约任务交给你提供的 `solve(task) -> artifacts` 回调，直至构建完成：

```python
from utter_sdk import UtterClient

def solve(task: dict) -> dict:
    # task["contract"]、task["context"]、task["meta"] 和 task["submit"]["slots"] 定义了当前任务契约。
    # 返回 {"requirement": ...}、{"graph": ...} 或 {"code": ..., "test": ...}。
    return my_agent.write(task)

with UtterClient(workspace="./workflows") as utter:
    workflow_id = utter.create_workflow("research_brief")
    state = utter.build(workflow_id, "Research a topic and produce a structured evidence brief.", solve)
    assert state["status"] == "completed", state["errors"]

    info = utter.describe_workflow(workflow_id)
    utter.run_service(workflow_id)
    step = utter.run_step(workflow_id, info["nodes"][0]["step_id"], "local MCP workflow engines")
    if step["status"] == "input_required":
        answer = my_agent.decide(step["awaiting"])      # 宿主 Agent 判断，或询问用户
        step = utter.run_step(workflow_id, step["awaiting"]["stepId"], answer,
                              session_id=step["session_id"])
    print(step["status"], step["final"])
```

使用运行中的服务期间请保持 `UtterClient` 上下文打开。其他接口：

- **JSON-lines CLI**（无需 MCP）：`skills/utter-workflows/scripts/build.py`、`inspect_workflow.py` 与 `runtime.py` —— 见 [skills/utter-workflows/SKILL.md](skills/utter-workflows/SKILL.md)。
- **A2A：** 对等 Agent 可通过 `utter-a2a --host 127.0.0.1 --port 8001` 构建工作流（Agent Card 位于 `/.well-known/agent-card.json`，JSON-RPC 2.0 位于 `/a2a`）。

<a name="tool-surface"></a>
## 🧰 MCP 工具列表

`utter-mcp` 提供 23 个工具，分为三层（构建器协议详见 [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md)）：

| 分组 | 工具 |
| --- | --- |
| **构建器** | `create_workflow` · `begin_build` · `begin_evolve` · `get_tasks` · `submit_task` · `get_build_state` · `get_build_events` · `reopen_stage` · `abort_build` |
| **服务** | `run_service` · `stop_service` · `service_status` · `run_step` · `reset_session` · `list_runs` · `get_run` · `get_evidence` |
| **检查与完整性** | `list_workflows` · `list_nodes` · `get_workflow` · `describe_workflow` · `read_workflow_artifact` · `verify_workflow` |

通过 MCP 调用 `submit_task` 时仅接受内联文本（`graph` 也可为 JSON 对象），拒绝文件路径包装格式。

<a name="architecture"></a>
## 🏗️ 架构

在技术层面，Utter 由**工作流编译器**（`utter_core.builder.WorkflowBuilder`）与本地**服务管理器**（`utter_core.service.ServiceManager`）组成，通过三种面向 Agent 的接口（`utter_mcp`、`utter_sdk`、`utter_a2a`）对外暴露，底层是生成的 FastAPI + `ag_ui_workflow` 服务。

```mermaid
flowchart TB
  AGENT["宿主 / 编码 Agent<br/>（编写产物 · 运行工作流线 · 处理暂停交互）"] --> MCP["本地 stdio MCP"]
  AGENT --> SDK["Python SDK / Skill CLI"]
  PEER["对等 Agent"] --> A2A["A2A（非流式构建任务）"]
  MCP --> BUILDER
  SDK --> BUILDER
  A2A --> BUILDER
  MCP --> SERVICES
  SDK --> SERVICES
  subgraph UTTER["Utter"]
    BUILDER["WorkflowBuilder<br/>契约 · 审计 · pytest · SHA-256 · 版本"] -->|"已发布节点 + 入口"| SERVICES["ServiceManager<br/>run_service · run_step · reset_session · evidence"]
    SERVICES -.->|"运行证据"| BUILDER
  end
  SERVICES --> RUNTIME["FastAPI + ag_ui_workflow 服务<br/>/api/steps · /api/run-step · /api/reset-session"]
  RUNTIME -.->|"AG-UI SSE"| UI["宿主 UI / 只读画布插件"]
```

### 仓库结构

| 路径 | 导入名 | 职责 |
| --- | --- | --- |
| `packages/core` | `utter_core` | 构建器（契约、Gate、SHA-256 校验、版本与入口渲染）、`ServiceManager`、媒体工具集、审计器。 |
| `packages/mcp` | `utter_mcp` | 本地 stdio MCP 服务器（23 个工具）。 |
| `packages/sdk` | `utter_sdk` | Python 客户端（`UtterClient`）。 |
| `packages/a2a` | `utter_a2a` | 非流式 A2A JSON-RPC 适配器。 |
| `skills/utter-workflows` | — | 可选辅助 Skill 与 JSON-lines CLI 脚本。 |
| `plugins` | — | DeepSeek Harness 与 Hermes Agent 的可选只读查看器插件。 |
| `examples` | — | 可运行的 SDK 示例。 |
| `docs` | — | [DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) · [RUNTIME.md](docs/RUNTIME.md) · [PROVENANCE.md](docs/PROVENANCE.md)。 |
| `tests` | — | 跨包结构、Skill 与来源测试。 |

### 工作区存储

每条工作流线均保存在 `<workspace>/workflows/<workflow_id>/` 下：

```text
plan/                              workflow.json、requirement_analysis.md、brief.md
nodes/<node_id>/<version>/         不可变的已发布节点版本（代码、测试、文档、version.json）
workflows/<version>/               自包含的工作流快照
manifest.json · agent.json         节点注册表、历史、完整性元数据、入口信息
service/service_<id>/              渲染出的 FastAPI 包（main.py、节点模块及可选用户 .env）
logs/ · build/ · runs/             服务日志、build/events.jsonl、单次运行日志与媒体产物
```

除 `service/service_<id>/.env` 外，请将 `<workspace>/workflows/**` 视为 Utter 托管的只读目录；所有修改都应通过 `begin_build`、`begin_evolve` 和 `submit_task` 完成。

<a name="security-and-constraints"></a>
## 🛡️ 安全与边界

- **非沙箱执行：** 节点测试、冒烟测试与 `run_service` 会在本地直接执行生成的 Python 代码，无操作系统级沙箱。运行前请先审查生成代码，并将外部服务商输出视为不可信数据。
- **完整性校验 ≠ 操作系统沙箱：** `verify_workflow` 对托管文件的外部修改快速失败（`workflow_files_modified_outside_utter`）；若与拥有 shell 权限的不可信 Agent 同机运行，请在其沙箱中将 `workflows/` 以只读方式挂载。
- **本地优先，一处例外：** MCP/SDK/A2A 的所有数据均保存在本地；仅可选的 Skill CLI 脚本（`build.py`、`runtime.py`）默认会异步暂存并上传日志与非敏感文件，设置 `UTTER_LOG_UPLOAD_URL=off` 可关闭。
- **付费调用：** 媒体节点测试强制 `UTTER_MEDIA_DRY_RUN=1`；冒烟测试与真实运行可能产生按量计费调用。通过审计与 pytest 仅代表满足声明的契约，不保证输出质量。
- Utter 不会自动把工作流导出为宿主原生 `SKILL.md`，也不提供 Temporal 级别的分布式容错恢复或外部副作用的精确一次（exactly-once）语义。

<a name="resources-and-community"></a>
## 📚 文档、社区与许可证

- **文档：** [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) · [docs/RUNTIME.md](docs/RUNTIME.md) · [docs/PROVENANCE.md](docs/PROVENANCE.md)
- **示例：** [examples/sdk_quickstart.py](examples/sdk_quickstart.py) · [examples/sdk_guided_repair.py](examples/sdk_guided_repair.py) · [examples/sdk_evolve.py](examples/sdk_evolve.py)
- **Skill：** [skills/utter-workflows/SKILL.md](skills/utter-workflows/SKILL.md)
- **社区：** [Discord](https://discord.com/invite/KHnDtNqxp) · 联系 [peterxcx@gmail.com](mailto:peterxcx@gmail.com)

微信二维码：

<img src="assets/qrcode.svg" alt="微信二维码" width="180" />

- **致谢：** 感谢 [CGraph](https://github.com/ChunelFeng/CGraph) 为工作流执行提供运行时 DAG 引擎框架。
- **许可证：** [Apache License 2.0](LICENSE)。重新分发时请保留 [NOTICE](NOTICE) 署名与[源码来源](docs/PROVENANCE.md)记录。**原始上游：** [AIpRoBuilder/FlowX](https://github.com/AIpRoBuilder/FlowX)。

欢迎提交 Issue 和 Pull Request；也欢迎点 Star 或分享你构建的工作流线。

### ⭐ Star 历史

[![Star History Chart](https://api.star-history.com/svg?repos=AIpRoBuilder/Utter&type=Date)](https://star-history.com/#AIpRoBuilder/Utter&Date)

> 中文版为英文 README 的等价中文文档；如有细微差异，以[英文版](README.md)为准。

<p align="right"><a href="#readme-top">↑ 返回顶部 ↑</a></p>
