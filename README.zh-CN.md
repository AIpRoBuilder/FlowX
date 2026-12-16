<a name="readme-top"></a>
<!-- Modified 2026-11-03: document workflow-indexed background builds and review. -->
<!-- Modified 2026-11-02: clarify SDK repair behavior and paused-result fields. -->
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
<!-- Modified 2026-12-04: reposition README around Agent Capabilities (Agent 可调用能力) and align tool, evolve, integrity, and runtime documentation with the current codebase. -->
<!-- Modified 2026-12-16: rebrand to Utter and center the README on "Utter it. It runs." -->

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
  <a href="https://hub.xerj.org/contributors/xiechuxi"><img src="https://hub.xerj.org/contributors/xiechuxi/badge.svg" alt="XERJ Corpus Hub contributor" /></a>
</p>

<p align="center">
  <a href="#agent-capability">🧩 工作流线</a> ·
  <a href="#how-it-works">🔄 工作机制</a> ·
  <a href="#interaction-example">💬 交互示例</a> ·
  <a href="#quickstart">🚀 快速开始</a> ·
  <a href="#setup">⚙️ 安装配置</a> ·
  <a href="#tool-surface">🧰 MCP 工具</a> ·
  <a href="#python-sdk">🐍 SDK</a> ·
  <a href="#a2a-server">🤝 A2A</a> ·
  <a href="#architecture">🏗️ 架构</a> ·
  <a href="#security-and-constraints">🛡️ 安全与边界</a> ·
  <a href="README.md">English</a>
</p>

Utter 把一句请求变成一条会运行、会学习、能复用有效做法的工作流线。它把意图转化为 **Agent 可调用能力（Agent Capability）**——即带有明确步骤、校验与测试、版本化产物以及本地服务运行时的可执行工作流，供你的 Agent 运行、交互并持续演进。在技术实现上，Utter 是一个**工作流编译器（Workflow Compiler）**（`WorkflowBuilder`）与本地**服务管理器（ServiceManager）**的组合：Utter 自身不调用 LLM，而是向你的编码 Agent 下发契约，对返回的产物执行审计与测试，发布带版本的工作流，并将其作为本地交互式服务运行，供宿主 Agent 通过 MCP、Python SDK 或 CLI 脚本反复调用（也支持通过 A2A 构建）。每个通过校验的节点都会被版本化并记录指纹，因此下一次请求会直接复用已经有效的部分，只重新学习发生变化的部分。

<p align="center"><strong>描述 → 构建与验证 → 运行 → 交互 → 学习 → 复用有效做法</strong></p>

**原始上游：** [AIpRoBuilder/FlowX](https://github.com/AIpRoBuilder/FlowX) ·
[署名说明](NOTICE) · [源码来源与验证](docs/PROVENANCE.md)。
Utter 仍采用 Apache-2.0 许可证；欢迎符合许可证要求的 Fork 与复用。

<a name="news"></a>
<details>
<summary>📣 更新动态</summary>

- **[2026.11.26]** 🔍 **工作流输入检查。** 新增 `describe_workflow`（MCP、SDK 与技能 CLI）以及生成服务上的 `GET /api/steps`，让宿主 Agent 在调用 `run_step` 之前读取每个步骤的说明、提示词、`inputs_format`、`input_mode`（`automatic`、`text`、`json` 或 `file`）与 `input_example`。
- **[2026.11.23]** 🔐 **定向演进与文件完整性校验。** 新增 `begin_evolve`（`scope="node"` 冻结拓扑并自动复验兼容子节点，或 `scope="graph"` 暂存计划变更）、`verify_workflow`（SHA-256 摘要校验）以及 `read_workflow_artifact` / `read_artifact`。
- **[2026.11.22]** 🧭 **由 Agent 驱动构建，Utter 内部不再有 LLM。** Utter 现在由两部分组成：**工作流构建器**和**服务管理器**。构建器保留 `ag_ui_workflow` 流水线（需求 → 图 → 每个节点一个 Gate → 入口），但各步骤等待*你的 Agent*：每个 Gate 返回契约包，接收产物，运行审计器和节点的 pytest，然后发布版本，或返回结构化的发现项并发出修复任务。Agent 可通过 `get_build_state` 和只追加的事件日志查看每个阶段与节点状态。旧的 `start_*`/`get_build_status` MCP 工具、`evolve`/`build_*` SDK 方法、修复门控以及 LLM 提供商/API 密钥设置均已移除。详见 [docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md)。
- **[2026.11.19]** 🎛️ **Hermes Agent 插件。** 新的 [Hermes 插件](plugins/hermes-utter/README.md)提供只读 Utter Dashboard 标签页（可拖拽的计划图、运行日志卡片、受限媒体预览、工作流文件浏览器）以及五个 Agent 工具。它不会构建、运行或修改工作流，唯一写入的文件是 `canvas_layout.json`。使用 `hermes plugins install AIpRoBuilder/Utter/plugins/hermes-utter --enable` 单独安装。
- **[2026.11.16]** 🖼️ **媒体工作流支持。** 生成的节点除了结构化文本外，还可以返回 `prompt`、`image` 和 `video` 卡片。`utter_core.service.media` 工具包含图像/视频服务商调用封装、Pillow 缩放与裁剪、FFmpeg 裁剪与缩放、可选的 Blender 无界面渲染（需设置 `UTTER_ENABLE_BLENDER=1`），以及用于零成本节点测试的 `UTTER_MEDIA_DRY_RUN=1`。媒体产物与步骤卡片会记录到 `workflows/<workflow_id>/runs/`。服务商调用可能产生费用，生成的代码与测试也不在沙箱中运行。
- **[2026.11.16]** 🎛️ **DeepSeek Harness 插件更新。** 工作流画布现在可以预览每个节点的 `prompt`、`image` 和 `video` 卡片，并支持运行历史（**Sync outputs**）、版本过期标记、缩放与宽画布、按工作流保存的拖拽布局，以及全尺寸灯箱预览。媒体通过仅限所有者的 `/api/utter/media` 路由以带鉴权的 HTTP `Range` 响应提供。每个工作流还提供 **Edit .env** 面板，可查看和编辑其 `service_<id>/.env` 文件，用于配置该服务专用的提供商、媒体与工具参数。详见[插件 README](plugins/deepseek-harness-utter/README.md)。
- **[2026.11.10]** 🔑 **技能与插件更新。** DeepSeek Harness 插件不再需要填写技能目录；Utter 技能脚本会复用插件保存的 Python 和工作区。
- **[2026.10.28]** 🧩 **扩展节点引擎。** 每个业务节点在发布前都会执行“生成 → 审计 → 测试 → 有界修复”链路。
- **[2026.10.24]** ⚙️ **原生 WorkflowEngine 生成。** 图、节点和入口生成工作流现在都是 `WorkflowEngine` 的子类。
- **[2026.10.22]** 🚀 **交互式运行时。** `run_service` 返回可连接的 `base_url`；MCP 新增 `run_step` 与 `reset_session`。
- **[2026.10.20]** 🛠️ **引导式节点修复。** 节点测试失败后，可以结合用户指导进行修正并重试。
- **[2026.10.19]** 🔁 **演进 API。** SDK 的 `evolve` 和 MCP 工作流演进能力可以作用于整个工作流、单个节点，或由引擎自行判断。

</details>

<a name="agent-capability"></a>
## 🧩 什么是 Utter 工作流线？

**Utter 工作流线（Utter Workflow Line）**，也就是 **Agent 可调用能力（Agent Capability）**或简称为**能力（Capability）**，是**一条可以直接运行的请求：一项 Agent 可以调用、会从每次构建与运行中学习、并复用有效做法的可复用工作流**。

它把“如何检查与调用该工作流”的上下文信息与“真正执行工作”的工作流线结合在一起：包含明确的步骤、带版本的代码、自动化检查以及受支持的运行期交互入口。用户仍然在熟悉的宿主 Agent 对话中思考、沟通和拍板；Utter 在底层把决策变成可运行的流程。当运行中的工作流暂停等待补充输入时，宿主 Agent 通过 Utter 支持的运行时接口介入协作，并在同一会话上继续执行。被拒绝的产物会返回结构化发现项，通过校验的节点会被记录指纹并版本化，后续变更则会复用所有仍然匹配的已发布节点。

> Skill 或说明文档告诉 Agent 应该如何着手一件事；Utter 工作流线则为这件事提供一条可复用的执行路径——带有明确的步骤、校验与测试，以及在需要时交回给宿主 Agent 或用户的受支持交互入口。

### 关键术语区分：Utter Skill 与 Utter 工作流线

请明确区分以下两个概念：

- **Utter Skill（`skills/utter-workflows/SKILL.md`）：** 安装在宿主 Agent（例如 VS Code Copilot 或 Hermes Agent）中的可选辅助 Skill。它教宿主 Agent 如何使用 Utter 本身——如何构建、检查、修复、运行和演进工作流线。
- **Utter 工作流线（Capability）：** 单独保存在 `<workspace>/workflows/<workflow_id>/` 下的一项可执行工作流。构建完成后，宿主 Agent 可以通过 `describe_workflow` 查看其接口、通过 `run_service` 启动服务、通过 `run_step` / `reset_session` 驱动步骤与暂停交互、通过 `get_run` / `get_evidence` 读取运行记录，并通过 `begin_evolve` 持续更新。

Utter **不会**自动把每个工作流导出为宿主原生的 `SKILL.md`，也不会将其自动注册到所有宿主的原生 Skill 菜单中。宿主 Agent 通过 Utter 支持的 MCP 工具、Python SDK 或 Utter Skill 附带的脚本来发现和调用已保存的工作流线。

<a name="the-problem"></a>
## 🧱 现实痛点：碎片化的 Agent 流程拼装

Skill 与指令非常适合指导 Agent 完成任务——包括调用外部工具或执行脚本。但当一项重复性工作逐渐需要明确的步骤顺序、依赖关系、分支控制、输入契约、自动校验、版本化代码、会话状态，或在关键节点交回给主 Agent / 用户进行判断与确认时，开发者和用户往往不得不自行拼装并维护多个分散的部件：

- 描述“何时以及如何做事”的 Skill 或提示词说明；
- 承担确定性逻辑或数据处理的独立脚本；
- 另一套描述步骤顺序、依赖和校验的工作流定义；
- MCP 服务器、外部 API 与按服务隔离的凭据配置；
- 用来拼装输入、读取中间输出并续跑暂停流程的临时胶水逻辑。

并非每个任务都需要全部这些组件；但随着流程变得复杂且需要反复复用，维护这些部件之间的一致性本身就会成为负担。Utter 将可执行工作流、验证门控以及面向 Agent 的调用和交互契约整合为统一管理的一条工作流线。

<a name="how-it-works"></a>
## 🔄 Utter 如何把一句请求变成一条运行中的工作流线

一条 Utter 工作流线把五个具体部分组织在一起：

1. **面向 Agent 的用途与调用上下文** —— 每个工作流保存 `brief`、需求分析与图定义。调用之前，宿主 Agent 可通过 `describe_workflow(workflow_id)`（或运行中服务的 `GET /api/steps`）读取工作流用途以及每个启用步骤的 `step_id`、`title`、`description`、`prompt`、`depends`、`inputs_format`、`input_required`、`input_mode`（`automatic`、`text`、`json` 或 `file`）、`input_example` 和 `source_parses_json`。
2. **可执行工作流** —— 明确的节点（`WorkflowStepNode` 与 `WorkflowFileNode`）、依赖边（`plan/workflow.json`）、版本化节点实现（`nodes/<node_id>/<version>/`）以及渲染出的 FastAPI + `ag_ui_workflow` 服务（`service/service_<id>/main.py`）。
3. **契约检查、测试与完整性校验** —— Utter 对每个产物（`requirement`、`graph` 及每个节点的 `code` + `test`）施加契约检查、静态审计（`GraphJsonAuditor`、`NodeAuditor`、`MainEntryPointAuditor`、`OutputAuditor`）、离线节点 pytest（默认 `UTTER_MEDIA_DRY_RUN=1`）、不可变版本管理、SHA-256 完整性校验（`verify_workflow`）、可选 `smoke_test` 以及保存在 `runs/` 下的运行日志。
4. **与宿主 Agent 的运行期交互** —— `run_step` 将某个步骤的输入（或 `file_path`）发送到 `POST /api/run-step` 并读取 AG-UI SSE 事件。当工作流到达需要补充输入的步骤时，`run_step` 返回 `status="input_required"` 和 `awaiting`（含 `stepId`、`title`、`prompt`）。宿主 Agent 负责解读该请求——直接结合上下文给出判断，或转达给用户——随后在同一 `session_id` 上用 `step_id=awaiting["stepId"]` 再次调用 `run_step` 继续执行，或调用 `reset_session` 取消当前暂停的运行。
5. **学习、复用与定向演进** —— 已保存的工作流线可以跨会话反复运行。需求变化时，`begin_evolve` 只学习发生变化的部分：使用 `scope="node"` 冻结图拓扑，仅重写目标节点并在默认 `cascade="revalidate"` 下自动复验兼容子节点；或使用 `scope="graph"` 暂存计划修改，直到所有受影响节点通过检查，同时基于 `input_fingerprint` 复用未变化的已发布节点。通过校验的内容会被记住、版本化，并在下一次运行时复用。

### 职责划分

| 角色 | 职责 |
| --- | --- |
| **用户（User）** | 提供目标意图、约束、偏好、外部服务商凭据，以及需要人工拍板的决策。 |
| **宿主 Agent（Host Agent）** | 维护对话与上下文，依据 Utter 契约编写工作流产物，通过 Utter 接口（`describe_workflow`、`run_service`、`run_step`）运行工作流线，并在 `input_required` 暂停时做出判断或向用户询问。 |
| **Utter 构建器（`WorkflowBuilder`）** | 按契约门控编译产物、执行静态审计与离线节点 pytest、校验 SHA-256 文件完整性、发布不可变节点/工作流版本并渲染服务包。 |
| **Utter 服务/运行时（`ServiceManager`）** | 启动与监控生成的 FastAPI + `ag_ui_workflow` 服务，驱动 `run_step` 与 `reset_session`，在 `runs/` 下记录运行日志、卡片与媒体产物，并提供 `get_evidence` 供后续修复使用。 |
| **外部工具与服务商** | 按工作流自身配置及环境变量/服务 `.env`，执行搜索、图像/视频生成、数据访问、Pillow/FFmpeg 或可选的无界面 Blender 等领域操作。 |

<a name="interaction-example"></a>
## 💬 端到端交互示例

下面展示了宿主 Agent 如何通过当前的 MCP/SDK 接口运行已构建的 Utter 工作流线，并处理运行中途的暂停交互：

```text
用户在对话中向宿主 Agent 提出请求
        ↓
宿主 Agent 发现并检查工作流线：list_workflows() → describe_workflow(workflow_id)
        ↓
宿主 Agent 启动本地服务：run_service(workflow_id) → 等待 GET / 就绪
        ↓
宿主 Agent 触发步骤执行：run_step(workflow_id, step_id, input=..., session_id=...)
        ↓
Utter 执行明确的工作流节点，到达需要补充输入的步骤
        ↓
run_step 返回 status="input_required" 及 awaiting={stepId, title, prompt}
        ↓
宿主 Agent 根据上下文做出判断，或向用户确认并收集输入
        ↓
宿主 Agent 在同一会话上继续：run_step(workflow_id, awaiting["stepId"], input=answer, session_id=...)
（或调用 reset_session(workflow_id, session_id=...) 取消当前暂停的运行）
        ↓
工作流完成：返回 status="completed"、final 结果、AG-UI 事件及运行记录（get_run / get_evidence）
```

> 说明：工作流暂停时，Utter 自身不会调用 LLM。由**宿主 Agent**读取 `awaiting`（以及先前的 `events` 或 `get_run` 数据），自行做出判断或向用户提问，再发送下一次 `run_step`。若使用技能 CLI（`skills/utter-workflows/scripts/runtime.py`），暂停时返回 `status="input_required"`，未暂停且收到完整 SSE 响应时返回 `status="response_received"`。

### 你可以构建的典型工作流线示例

以下展示的是可以用 Utter 构建的代表性工作流线（它们是应用场景示例，并非预装模板；本仓库自带的可运行 SDK 示例请见[示例与文档](#resources-and-community)）：

1. **研究助理（Research Assistant）** —— 接收研究主题与深度参数，通过已配置的工具采集并解析来源、提取论点并做确定性核验；遇到信息冲突或范围取舍时通过 `input_required` 交由宿主 Agent 或用户判断，最终输出结构化的证据简报。
2. **社媒内容助理（Social Content Assistant）** —— 解析帖子内容、从本地项目或代码仓库检索核实事实、生成多条候选回复，并在暂停处请宿主 Agent 或用户挑选/修改，输出最终文案。对外发布并非内置功能，需要显式配置对应平台服务商并获得授权。
3. **客服工单分流（Customer Support Triage）** —— 对来信或工单分类，按确定性规则评定优先级或退款条件，遇到例外情况暂停交由人工或宿主 Agent 复核，并起草回复。自动发信与 CRM 集成并非内置功能，需按需显式接入外部 API。
4. **媒体 / Blender 制作流程（Media / Blender Production）** —— 将创意简报转化为分镜提示词，使用 `utter_core.service.media`（服务商图像/视频封装、Pillow、FFmpeg 以及可选的 `UTTER_ENABLE_BLENDER=1` 无界面 Blender）生成和处理素材，通过运行日志或只读画布插件检查中间卡片，并在不重建未变化节点的前提下迭代某个阶段。外部图像/视频生成需要在进程环境或工作流服务的 `.env` 中配置对应的 URL、模型与 API 密钥。

<a name="key-features"></a>
## ✨ 为什么选择 Utter —— 它会运行、会学习、会复用有效做法

Utter it. It runs. 把意图转化为可编辑、可复用、可供 Agent 直接运行的流程，而不是一次性回答；从每次构建与运行中学习，复用通过校验的节点，后续调整某个步骤时无需重建仍然有效的部分。

<p align="center">
  <img src="assets/picture-workflow-demo.gif" alt="Utter 57 秒图片生成工作流实录：DeepSeek Harness 对话中，Utter 技能构建并运行五节点图片工作流，随后 Utter 插件画布同步显示提示词与图片卡片。" width="90%" />
</p>

*DeepSeek Harness 中的 Utter 图片生成工作流实录。参见[分镜说明](assets/README-picture-demo.md)，或[打开交互式演示](assets/picture-workflow-demo.html)。*

- 🧩 **契约驱动而非黑盒提示词：** Utter 自身不调用 LLM。每个构建 Gate 返回 `ContractPacket`（`contract`、`context`、`meta`、`submit.slots`），由你自己的编码 Agent 编写产物。
- 🛡️ **每个节点都经过审计与测试：** `GraphJsonAuditor`、`NodeAuditor`、`MainEntryPointAuditor` 与离线节点 pytest 共同把关发布；被拒绝的提交会返回结构化 `findings`（`rule_id`、`message`、`line`、`remediation`）和修复任务（`attempt + 1`）。
- 🔒 **版本化与完整性校验：** 节点版本和工作流快照均为不可变产物，保存在 `<workspace>/workflows/<workflow_id>` 下。`verify_workflow` 校验 Utter 托管文件的 SHA-256 摘要，`run_service` 会在启动前基于已校验快照确定性重渲染 `service/service_<id>/`（并保留 `.env`）。
- 🔁 **定向演进与节点复用：** `begin_evolve` 支持单节点演进（`scope="node"`，冻结拓扑并自动复验兼容子节点）或图结构演进（`scope="graph"`，暂存计划编辑），并基于 `input_fingerprint` 复用未受影响的已发布节点。
- 🤝 **交互式本地运行时：** `describe_workflow` 暴露步骤 schema 与 `input_mode`；`run_service`、`run_step` 与 `reset_session` 驱动工作流执行、返回 `input_required` 暂停并在同一 `session_id` 上恢复执行。
- 📊 **构建与运行全过程可观测：** `get_build_state` 与 `get_build_events` 追踪构建进度；`list_runs`、`get_run` 与 `get_evidence` 提供运行日志、媒体卡片与服务日志尾部，便于定位并修复问题。
- 🖼️ **媒体工作流工具集：** `utter_core.service.media` 提供服务商图像/视频封装、Pillow、FFmpeg、可选无界面 Blender（`UTTER_ENABLE_BLENDER=1`）以及零成本节点测试模式 `UTTER_MEDIA_DRY_RUN=1`。
- 🔌 **多宿主接口：** 本地 stdio MCP（`utter-mcp`）、Python SDK（`utter_sdk.UtterClient`）、JSON-lines CLI 脚本（`build.py` / `runtime.py` / `inspect_workflow.py`）以及非流式 A2A（`utter-a2a`）。
- 🎛️ **可选只读宿主查看器：** 可通过 [DeepSeek Harness 插件](plugins/deepseek-harness-utter/README.md)（Web/Desktop）或 [Hermes Agent 插件](plugins/hermes-utter/README.md)查看计划图、运行记录与媒体预览。

<a name="quickstart"></a>
## 🚀 快速开始

完成[安装与配置](#setup)后，你可以直接让支持 MCP 的编码 Agent 吐出一条可运行的工作流线，也可以运行本仓库自带并已验证的 Python SDK 示例（`python3.10 examples/sdk_quickstart.py`）。

### 1. 让宿主 Agent 吐出一条可运行的工作流线

在已接入 `utter-mcp`（或已安装 [Utter Skill](skills/utter-workflows/SKILL.md)）的宿主 Agent 中发送类似如下的请求：

```text
Use Utter to build a reusable workflow line named research_brief.
It should accept a topic and research depth, collect and validate sources,
produce a structured evidence summary, and return a clear request to the host
agent when a judgment or additional input is needed. Keep the executable
steps explicit and testable. Show me how to invoke it again from this agent.
```

*（该提示词展示了如何请求宿主 Agent 使用 Utter 吐出一条新工作流线；实际生成的节点与行为取决于你的宿主 Agent 按 Utter 契约编写的代码。如果某些步骤需要联网搜索或外部 API，请为该工作流配置相应工具或凭据。）*

### 2. Utter 如何把请求变成可运行、可验证的工作流线

1. `create_workflow(name="research_brief", brief=...)` 分配 `<workspace>/workflows/research_brief` 并返回 `workflow_id="research_brief"`（安全的单个文件夹名，且不会覆盖已有路径）。
2. `begin_build(workflow_id, intent)` 打开构建修订并返回 `next_tasks`：包含 `contract`（说明、规则、schema）、`context`、`meta` 和 `submit.slots` 的契约包。
3. 宿主 Agent 编写产物并调用 `submit_task(workflow_id, task_id, artifacts)`（MCP 下需内联文本）：依次提交 `requirement`、`graph`，以及每个业务节点的 `code` 与 `test`。彼此独立的节点会同时处于待办状态。
4. 未通过检查时，Utter 返回结构化 `findings`（`rule_id`、`message`、`line`、`remediation`）、节点 pytest 输出和修复任务（`attempt + 1`）。达到 `max_attempts` 后，失败节点标记为 `failed`，其后代标记为 `blocked`。
5. `get_build_state` 返回阶段进度、各节点状态、`next_action` 和未解决的 `errors`；`get_build_events(since=seq)` 增量读取构建日志。当 `status` 为 `"completed"` 时，所有节点都已通过审计、测试并发布，`main.py` 也已渲染并通过审计。

活跃的构建状态保存在构建进程内存和 `build/events.jsonl` 中。若进程在中途重启，再次调用 `begin_build` 会自动复用已发布的节点，仅重新请求未完成部分。运行服务或开启 `smoke_test=True` 前，请先检查生成的代码。

### 3. 运行、交互、学习与复用

构建完成后，你可以在同一对话或后续新会话中直接运行这条工作流线：

```text
Describe the research_brief workflow, start its service, and run it for
topic="local MCP workflow engines" with depth="concise". If a step pauses
with input_required, show me the prompt or supply context and continue.
```

宿主 Agent 会在底层依次调用：

1. `describe_workflow("research_brief")` —— 读取各步骤 ID、`inputs_format`、`input_mode` 和 `input_example`。
2. `run_service("research_brief")` —— 校验快照完整性、重渲染 `service/service_<id>/`（保留 `.env`）、启动 FastAPI 服务并等待 `GET /` 响应。
3. `run_step("research_brief", step_id=..., input=..., session_id=...)` —— 执行步骤。如果返回 `status == "input_required"`，宿主 Agent 读取 `awaiting`（`stepId`、`title`、`prompt`），在同一 `session_id` 上用 `step_id=awaiting["stepId"]` 再次调用 `run_step` 续跑（或调用 `reset_session` 取消暂停）。
4. `get_run` / `get_evidence` —— 读取运行日志、步骤卡片和服务日志尾部。

之后若想让工作流线从变更中继续学习，同时不想重建未受影响的节点：

```text
Use Utter begin_evolve to update the summary node in research_brief so it
always separates verified facts from open questions, then rerun the service.
```

宿主 Agent 会调用 `begin_evolve(workflow_id="research_brief", intent=..., scope="node", node="<step_id or node_id>")`（默认 `cascade="revalidate"` 自动复验兼容子节点），或用 `scope="graph"` 修改拓扑同时复用未变化节点。

<a name="setup"></a>
## ⚙️ 安装与配置

### 前置要求

- **Python 3.10 或更高版本。**
- **Git**，用于克隆 Utter 并安装其 `ag_ui_workflow` 运行时依赖。
- 一个**支持 MCP 的编码 Agent**（或你自己的 Python / A2A Agent），用于按 Utter 契约编写产物。

<a name="installation"></a>
### 安装

克隆 Utter 并安装核心、MCP 服务器、SDK 和 A2A 适配器：

#### pip

```bash
git clone https://github.com/AIpRoBuilder/Utter.git
cd Utter

# 创建并激活虚拟环境
python3.10 -m venv .venv
source .venv/bin/activate

# 安装 Utter 及其运行时依赖
python -m pip install --upgrade pip
python -m pip install -e .
```

<details>
<summary>Poetry、uv 或 conda</summary>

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
<summary>使用本地 ag_ui_workflow 代码检出安装</summary>

如需用本地 [ag_ui_workflow](https://github.com/AIpRoBuilder/ag_ui_worflow) 源码替换 Git 安装的运行时，请先安装 Utter 及其依赖，再以无依赖方式安装本地运行时：

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m pip install -e ../ag_ui_worflow --no-deps
```

使用 Poetry 或 uv：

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

在源码检出目录中运行时，Utter 会自动发现每个 `packages/*` 组件。仅当外部 `ag_ui_workflow` 源码尚未安装到当前 Python 环境时，才需要设置 `UTTER_EXTRA_PATHS`。

<a name="configure-the-environment"></a>
### 配置环境

```bash
cp .env.example .env
```

编辑 `.env`，设置工作区：

```dotenv
UTTER_DEFAULT_WORKSPACE=./.utter_workspaces
```

Utter 本身不需要 LLM API 密钥。服务商和媒体变量（例如 `UTTER_IMAGE_API_KEY` 或具体工作流所需的外部 API 密钥）仅属于调用外部服务的工作流本身，请配置在进程环境变量或该工作流的 `service/service_<id>/.env` 中。

- `UTTER_CONFIG_ROOT` 可让已安装的 `utter-mcp` 解析仓库检出目录之外的 `.env` 文件。
- `UTTER_EXTRA_PATHS` 可在未安装运行时包的情况下指向本地 [ag_ui_workflow](https://github.com/AIpRoBuilder/ag_ui_worflow) 源码目录。
- Python SDK 与 A2A 服务器直接读取进程环境变量，**不会**自动加载 `.env`。请在启动前手动导出，例如在 macOS/Linux 上：

```bash
set -a; source .env; set +a
```

<a name="start-the-mcp-server"></a>
### 启动 MCP 服务器

```bash
# 默认本地 stdio 入口
utter-mcp

# 在 stderr 输出详细日志
utter-mcp --verbose

# 源码检出入口
python3.10 run_server.py
```

若虚拟环境未激活，请加上 `poetry run` 或 `uv run` 前缀。MCP 宿主通常会自行拉起服务器；上述命令可用于验证入口是否正常。

<a name="register-utter-in-an-mcp-client"></a>
### 在 MCP 客户端中注册 Utter

请将可执行文件替换为虚拟环境中 `utter-mcp` 的绝对路径，并设置工作区绝对路径（MCP 宿主可能不会继承 shell 的 `PATH`）：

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

请按照 MCP 客户端的安全建议保管工作流所需的外部凭据，避免将其提交到代码仓库。

<a name="install-the-utter-agent-skill"></a>
### 安装 Utter Agent Skill（可选）

<details>
<summary>为 VS Code 或 Hermes Agent 安装 Utter 辅助 Skill（utter-workflows）</summary>

[Utter 辅助 Skill](skills/utter-workflows/SKILL.md)用于指导兼容的编码 Agent 使用附带的 SDK 脚本完成构建、检查、修复、运行和演进工作流，无需启动 MCP 服务器。安装该 Skill 只是配置 Utter 本身的使用说明，并不会把用户创建的单个工作流线自动注册为独立的宿主 Skill。

如需在**项目**中安装（在 Utter 源码仓库根目录执行）：

```bash
TARGET_PROJECT=/absolute/path/to/your/project
mkdir -p "$TARGET_PROJECT/.github/skills/utter-workflows"
cp -R skills/utter-workflows/. "$TARGET_PROJECT/.github/skills/utter-workflows/"
```

或者为当前 VS Code 用户安装：

```bash
mkdir -p ~/.copilot/skills/utter-workflows
cp -R skills/utter-workflows/. ~/.copilot/skills/utter-workflows/
```

以上命令会覆盖目标目录中的同名文件，请先备份本地修改。其他 Agent 宿主可能使用不同的 Skill 目录。重新分发该 Skill 时，请保留署名及适用的 Utter [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。

在支持 Skill 的 Agent 中打开目标工作区并请求它使用 Utter，或在支持斜杠命令的宿主中调用 `/utter-workflows`。安装 Skill 只会复制指导说明与脚本，不会安装 Python 包；首次使用时若缺少 Utter，Agent 可在合适的 Python 环境中完成安装。注册 MCP 服务器是独立步骤，通过 `pip install` 安装 Utter 也不会自动安装该 Skill。

#### Hermes Agent

安装 [Hermes Agent](https://hermes-agent.nousresearch.com/docs/user-guide/features/skills) 后，可从公开 GitHub 仓库安装：

```bash
hermes skills install AIpRoBuilder/Utter/skills/utter-workflows
hermes skills list
```

在 Hermes 对话中可执行 `/skills install AIpRoBuilder/Utter/skills/utter-workflows`。请先审查内容并在提示时确认，然后开启新会话或刷新技能并调用 `/utter-workflows`。GitHub 安装要求技能已提交并推送到仓库默认分支。

如需在 macOS 或 Linux 上一次安装 Utter（创建独立虚拟环境）及该 Skill：

```bash
python3 -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ required"' && \
  test ! -e "$HOME/.utter/venv" && \
  test ! -L "$HOME/.utter/venv" && \
  python3 -m venv "$HOME/.utter/venv" && \
  "$HOME/.utter/venv/bin/python" -m pip install 'git+https://github.com/AIpRoBuilder/Utter.git' && \
  hermes skills install AIpRoBuilder/Utter/skills/utter-workflows
```

请审查并确认 Hermes 提示后检查输出。如果某步失败或被拒绝，重试前请先检查 `$HOME/.utter/venv`。该命令不会注册 MCP 或配置凭据（MCP 可执行文件为 `$HOME/.utter/venv/bin/utter-mcp`，SDK 脚本使用 `$HOME/.utter/venv/bin/python`）。

如需将本地检出安装到默认 Hermes 配置（请先备份已有文件）：

```bash
mkdir -p ~/.hermes/skills/utter-workflows
cp -R skills/utter-workflows/. ~/.hermes/skills/utter-workflows/
```

</details>

<a name="tool-surface"></a>
## 🧰 MCP 工具列表

`utter-mcp` 提供 23 个工具，涵盖构建器、服务运行时与只读检查/完整性校验层。UI 渲染刻意留给宿主处理。通过 MCP 调用 `submit_task` 时仅接受内联文本（`graph` 也可为 JSON 对象），拒绝文件路径包装格式。

| 分组 | 工具 | 用途 |
| --- | --- | --- |
| 构建器 | `create_workflow(name=None, brief='')` | 分配空工作流；如指定 `name`，将作为其文件夹名与 `workflow_id`。 |
| 构建器 | `begin_build(workflow_id, intent='', target=None, stages=None, runtime_evidence=None, fastapi_port=None, fastapi_host=None, smoke_test=False)` | 打开构建修订，返回构建状态与首批契约任务（`next_tasks`）。 |
| 构建器 | `begin_evolve(workflow_id, intent='', scope='node', node=None, update_requirement=False, cascade='revalidate', runtime_evidence=None, fastapi_port=None, fastapi_host=None, smoke_test=False)` | 安全修改已构建的工作流：`scope="node"` 冻结拓扑并复验/重开子节点；`scope="graph"` 暂存计划修改直至全部节点通过。 |
| 构建器 | `get_build_state(workflow_id)` | 返回模式、基线版本、各阶段状态、节点状态、待办任务摘要、`next_action` 及未解决的 `errors`。 |
| 构建器 | `get_tasks(workflow_id, compact=False)` | 重新读取待办契约任务（`compact=True` 省略重复的契约正文）。 |
| 构建器 | `submit_task(workflow_id, task_id, artifacts)` | 提交内联产物（`{requirement}`、`{graph}` 或 `{code, test, markdown?}`）；通过即发布，被拒绝则返回 `findings` 和修复任务。 |
| 构建器 | `get_build_events(workflow_id, since=0, limit=200)` | 按序号 `since` 增量读取构建事件日志。 |
| 构建器 | `reopen_stage(workflow_id, stage, step_id=None, reason='')` | 开启新修订，重做 `requirement`（连同图）、`graph`、`node`（需传 `step_id`）或 `entrypoint`。 |
| 构建器 | `abort_build(workflow_id, reason='')` | 取消当前构建修订，并保留此前已发布的版本。 |
| 服务 | `run_service(workflow_id)` | 校验快照完整性、重渲染服务包（保留 `.env`）、启动或替换服务并等待 `GET /` 响应。 |
| 服务 | `stop_service(workflow_id)` | 停止运行中的工作流服务。 |
| 服务 | `service_status(workflow_id)` | 返回运行状态、`pid`、`exit_code`、`base_url`、`main_entrypoint_path` 与 `log_path`。 |
| 服务 | `run_step(workflow_id, step_id, input=None, session_id='', file_path=None, timeout=1200.0)` | 向步骤发送输入（或 `file_path`）；返回 `status="input_required"` 及 `awaiting`（`stepId`、`title`、`prompt`），或 `status="completed"` 及 `final` 与 `events`。 |
| 服务 | `reset_session(workflow_id, session_id='')` | 取消指定 `session_id` 上暂停的运行，使下次 `run_step` 开启全新执行。 |
| 服务 | `list_runs(workflow_id, limit=20)` | 按时间倒序列出 `runs/` 下最近的服务运行记录。 |
| 服务 | `get_run(workflow_id, run_id='latest')` | 读取单次运行日志：各节点状态、卡片、媒体路径与等待中的提示。 |
| 服务 | `get_evidence(workflow_id, run_id='latest')` | 返回运行日志、服务日志尾部与未解决错误，供作为 `runtime_evidence` 传给后续修复。 |
| 检查与完整性 | `list_workflows()` | 列出工作区中的所有工作流及其节点 ID、版本、`has_graph`、`has_main` 和未解决错误。 |
| 检查与完整性 | `list_nodes(workflow_id)` | 列出工作流各节点的 `step_id`、`node_id` 与 `version`。 |
| 检查与完整性 | `get_workflow(workflow_id)` | 返回工作流产物（`requirement`、`graph`、节点与主入口）的只读路径信息。 |
| 检查与完整性 | `describe_workflow(workflow_id)` | 返回工作流用途以及每个步骤的 `description`、`prompt`、`depends`、`inputs_format`、`input_required`、`input_mode`、`input_example` 与 `source_parses_json`。 |
| 检查与完整性 | `read_workflow_artifact(workflow_id, slot, node=None, version=None)` | 以经校验的只读文本方式读取 `requirement`、`graph`、`brief`、`source`、`test`、`markdown` 或 `log`。 |
| 检查与完整性 | `verify_workflow(workflow_id, include_service=True)` | 校验 Utter 托管文件是否仍与记录的 SHA-256 摘要一致。 |

<a name="python-sdk"></a>
## 🐍 Python SDK 与终端驱动脚本

无需 MCP 传输，直接在 Python Agent 或自定义 UI 后端中嵌入工作流线的构建与运行。`UtterClient` 暴露与 `utter-mcp` 相同的协议；`build()` 会不断将契约任务交给你的 `solve(task) -> artifacts` 回调函数，直至构建完成。

```python
from utter_sdk import UtterClient

def solve(task: dict) -> dict:
    # task["contract"]、task["context"]、task["meta"] 和 task["submit"]["slots"] 定义了当前任务契约。
    # 返回 {槽位: 文本}：{"requirement": ...}、{"graph": ...} 或 {"code": ..., "test": ...}。
    return my_agent.write(task)

with UtterClient(workspace="./workflows") as utter:
    workflow_id = utter.create_workflow("research_brief")
    state = utter.build(workflow_id, "Research a topic and produce a structured evidence brief.", solve)
    assert state["status"] == "completed", state["errors"]

    info = utter.describe_workflow(workflow_id)            # 查看步骤输入模式与示例
    service = utter.run_service(workflow_id)               # 启动本地 FastAPI 服务
    step = utter.run_step(workflow_id, info["nodes"][0]["step_id"], "local MCP workflow engines")
    if step["status"] == "input_required":
        # 宿主 Agent 做出判断或向用户询问，随后在同一 session_id 上继续执行
        answer = my_agent.decide(step["awaiting"])
        step = utter.run_step(
            workflow_id,
            step["awaiting"]["stepId"],
            answer,
            session_id=step["session_id"],
        )
    print(step["status"], step["final"])
```

使用运行中的服务期间请保持 `UtterClient` 上下文打开；退出 `with` 代码块会停止该客户端启动的服务并取消未完成的构建（已发布的节点版本仍保留在磁盘上）。

完整 SDK 方法与协议一一对应：
- **构建与演进：** `begin_build`、`begin_evolve`、`get_tasks`、`submit_task`、`get_build_state`、`get_build_events`、`reopen_stage`、`abort_build`、`build_recovery_state`
- **检查与校验：** `workflows`、`list_nodes`、`artifacts`、`describe_workflow`、`read_artifact`、`verify_workflow`
- **服务与证据：** `run_service`、`stop_service`、`stop_all_services`、`service_status`、`run_step`、`reset_session`、`list_runs`、`get_run`、`evidence`

本仓库附带可直接运行的示例：[examples/sdk_quickstart.py](examples/sdk_quickstart.py)、[examples/sdk_guided_repair.py](examples/sdk_guided_repair.py) 和 [examples/sdk_evolve.py](examples/sdk_evolve.py)。

### 在终端中驱动 Utter（无需 MCP）

未接入 MCP 的 Agent 可以直接使用 [skills/utter-workflows/SKILL.md](skills/utter-workflows/SKILL.md) 附带的 JSON-lines 脚本：

```bash
# 通过 stdin/stdout JSON lines 构建或演进（整个构建期间保持进程存活）
python3.10 skills/utter-workflows/scripts/build.py --workspace "$WS"

# 只读检查与完整性校验
python3.10 skills/utter-workflows/scripts/inspect_workflow.py --workspace "$WS" list
python3.10 skills/utter-workflows/scripts/inspect_workflow.py --workspace "$WS" describe --workflow-id "$WF"
python3.10 skills/utter-workflows/scripts/inspect_workflow.py --workspace "$WS" verify --workflow-id "$WF"

# 通过 stdin/stdout JSON lines 启动并交互式驱动已构建的工作流服务
python3.10 skills/utter-workflows/scripts/runtime.py --workspace "$WS" --workflow-id "$WF" --session-id my-session
```

`build.py` 启动后会先打印 `{"event":"ready"}`，随后每输入一行命令返回一行 JSON 响应：

```json
{"op":"begin_build","workflow_id":"research_brief","intent":"Research a topic and produce a structured evidence brief."}
{"op":"submit_task","workflow_id":"research_brief","task_id":"requirement:requirement:r1:a1","artifacts":{"requirement":{"file":"/tmp/requirement.md"}}}
```

在 `build.py` 中，产物值可使用 `{"file": path}` 读取位于 `<workspace>/workflows/` **外部**的 UTF-8 文件。在 `runtime.py` 中，收到 `service_ready` 后，可向同一进程继续发送 `{"action":"step","step_id":"...","input":...}`、`{"action":"reset"}` 或 `{"action":"stop"}`。对任意脚本传入 `--help` 可查看完整参数与命令列表。

<a name="a2a-server"></a>
## 🤝 A2A 服务器

通过非流式 Agent2Agent（A2A）JSON-RPC 适配器，让其他对等 Agent 与 Utter 协作编译工作流：

```bash
utter-a2a --host 127.0.0.1 --port 8001
```

它在 `/.well-known/agent-card.json` 提供 A2A Agent Card，在 `/a2a`（及 `/`）提供 JSON-RPC 2.0 接口，支持 `message/send`、`tasks/get` 与 `tasks/cancel`。

- 发送文本消息即可开始一次构建（`metadata.workflowId` 用于修改已有工作流，`metadata.name` 指定新工作流 ID，`metadata.target` 选择 `"workflow"` 或某个节点）。
- 当存在待办契约任务时，A2A 任务处于 `input-required` 状态，其状态消息通过 data part（`utter.tasks`）携带这些任务。
- 在同一 `taskId` 上回复包含 `{"task_id": ..., "artifacts": {...}}`（或 `{"submissions": [...]}`）的 data part。
- 终止状态包括 `completed`（附带工作流产物位置）、`failed` 或 `canceled`（经由 `tasks/cancel`）。

*（注：`utter-a2a` 暴露的是 `WorkflowBuilder` 编译协议；运行和单步驱动已构建的服务请使用 MCP、Python SDK、`runtime.py` 或生成服务的 HTTP 端点。）*

<a name="architecture"></a>
## 🏗️ 架构与仓库结构

在技术层面，Utter 由**工作流编译器（Workflow Compiler）**（`utter_core.builder.WorkflowBuilder`）与本地**服务管理器**（`utter_core.service.ServiceManager`）组成，通过三种面向 Agent 的接口（`utter_mcp`、`utter_sdk`、`utter_a2a`）对外暴露。底层是生成出的 FastAPI + `ag_ui_workflow` 服务，上层是宿主 Agent 或自定义 AG-UI 前端。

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

<a name="repository-layout"></a>
### 仓库结构

| 路径 | 导入名 | 职责 |
| --- | --- | --- |
| `packages/core` | `utter_core` | `builder`（契约、Gate、`describe_workflow`、SHA-256 校验、版本与入口渲染）、`service`（`ServiceManager`、媒体工具集）、审计器与引擎辅助工具。 |
| `packages/mcp` | `utter_mcp` | 本地 stdio MCP 服务器与 23 个工具接口（`utter-mcp`）。 |
| `packages/sdk` | `utter_sdk` | 用于构建、检查、演进与运行工作流线的 Python 客户端（`UtterClient`）。 |
| `packages/a2a` | `utter_a2a` | 非流式 A2A JSON-RPC 适配器（`utter-a2a`）。 |
| `skills/utter-workflows` | — | 可选的 Utter 辅助 Skill（`SKILL.md`）与 JSON-lines CLI 脚本（`build.py`、`inspect_workflow.py`、`runtime.py`）。 |
| `plugins` | — | DeepSeek Harness 与 Hermes Agent 的可选只读 UI 查看器插件。 |
| `examples` | — | 可运行的 SDK 示例（`sdk_quickstart.py`、`sdk_guided_repair.py`、`sdk_evolve.py`）。 |
| `docs` | — | 构建器协议（[DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md)）、运行时兼容性（[RUNTIME.md](docs/RUNTIME.md)）与来源说明（[PROVENANCE.md](docs/PROVENANCE.md)）。 |
| `tests` | — | 跨包结构、Skill 脚本与源码来源测试。 |

<a name="artifact-flow"></a>
### 构建产物流转

产物由宿主 Agent 编写，Utter 对每一个产物执行 Gate、审计、测试与版本发布。下图与 [assets/architecture.mmd](assets/architecture.mmd) 保持一致：

```mermaid
flowchart LR
    A[意图] --> B[requirement_analysis.md]
    B --> C[workflow.json]
    C --> E[nodes/*.py + 测试]
    E --> F[由已发布节点渲染的 main.py]

    B --> R[需求检查]
    C --> G[图审计]
    E --> H[节点审计 + pytest]
    F --> I[入口审计]
    F --> J[可选冒烟运行]

    R -->|发现项| B
    G -->|发现项| C
    H -->|发现项| E
    I -->|修正节点集合| E
    J -->|发现项| E
```

### 工作区存储布局

每条 Utter 工作流线均保存在本地的 `<workspace>/workflows/<workflow_id>/` 下：

```text
<workspace>/workflows/<workflow_id>/
  plan/{workflow.json, requirement_analysis.md, brief.md}
  nodes/<node_id>/<version>/        不可变的已发布节点版本（代码、测试、文档、日志、version.json）
  workflows/<version>/              自包含的工作流快照
  manifest.json                     节点注册表、工作流历史与完整性元数据
  agent.json                        ID、入口元数据、host/port 与未解决错误
  service/service_<main_id>/        渲染出的 FastAPI 包（main.py、workflow.json、节点模块及可选用户 .env）
  logs/                             service.log、main_run.log
  build/                            events.jsonl 与每次修订的暂存目录
  runs/                             单次运行日志（run.json）、步骤卡片与媒体输出
```

除 `service/service_<id>/.env` 外，请将 `<workspace>/workflows/**` 视为 Utter 托管的只读目录。所有修改都应通过 `begin_build`、`begin_evolve` 和 `submit_task` 完成。

<a name="runtime-compatibility"></a>
## 🧪 运行时兼容性与宿主集成

### `ag_ui_workflow` 运行时兼容性

Utter 面向请求作用域的 `ag_ui_workflow` API，已针对标签 `v0.2.0`（2026-12-11）验证，包括：

- `StepMeta` 步骤元数据契约（`STEP_CHAIN`）；
- `WorkflowFileNode.process_input(files, dependency_results, session_state)`，接收 `files: dict[str, bytes]` 并支持单/多文件 HTTP 解码；
- 声明式 `inputs_format` 元数据（在 `GET /api/steps` 中与 `STEP_CHAIN` 合并）以及 `POST /api/run-step` 的输入校验；
- 宿主 `ACTION` 协议（`ACTION_PROTOCOL_VERSION`），Utter 在构建期审计并在运行日志中保留绑定动作。

面向贡献者的完整契约细节见 [docs/RUNTIME.md](docs/RUNTIME.md)。

### 可选只读宿主查看器插件

- **DeepSeek Harness（`plugins/deepseek-harness-utter`）：** 面向 DeepSeek Harness Web 与 Desktop（`0.2.2-rc.1`）的只读工作流查看器，提供交互式计划图、按节点展示的 `prompt`/`image`/`video` 媒体卡片、运行历史、带鉴权的 HTTP `Range` 媒体流式传输，以及按工作流隔离的 **Edit .env** 面板。详见 [plugins/deepseek-harness-utter/README.md](plugins/deepseek-harness-utter/README.md)。
- **Hermes Agent（`plugins/hermes-utter`）：** 提供只读 Utter Dashboard 标签页（可拖拽计划图、运行日志卡片、受限媒体预览、文件浏览器）以及五个只读 Agent 工具（`utter_list_workflows`、`utter_get_workflow`、`utter_list_runs`、`utter_get_run`、`utter_read_file`）。使用 `hermes plugins install AIpRoBuilder/Utter/plugins/hermes-utter --enable` 安装。详见 [plugins/hermes-utter/README.md](plugins/hermes-utter/README.md)。

<a name="security-and-constraints"></a>
## 🛡️ 安全、约束与 Utter 不做出的承诺

- **Utter 自身不需要 LLM 密钥 ≠ 任何工作流都不需要 API 密钥：** Utter 本身不调用大模型，不需要配置模型密钥；但你构建的具体工作流若调用外部服务（例如搜索、图像或视频服务商），仍需通过进程环境变量或该工作流的 `service/service_<id>/.env` 提供相应凭据。
- **本地优先存储与技能脚本日志上传说明：** 直接使用 MCP、Python SDK 或 A2A 时，所有工作流、版本、运行记录与日志均保存在本地 `<workspace>/workflows/<workflow_id>/`。需要说明的是，可选的 Utter Skill CLI 脚本（`skills/utter-workflows/scripts/build.py` 与 `runtime.py`）默认会在会话结束时异步暂存并上传构建/运行日志及非敏感服务文件（不含 `.env`）；在环境中设置 `UTTER_LOG_UPLOAD_URL=off`（或空字符串）即可关闭该上传。
- **代码与测试不在沙箱中执行：** 提交的节点测试会在本地通过 `pytest` 运行，冒烟测试与 `run_service` 会直接执行生成的 Python 代码，没有内置操作系统级沙箱。运行服务前请先审查生成的代码，对外部副作用获取明确授权，并将外部服务商返回的输出与媒体视为不可信数据。
- **完整性校验与操作系统沙箱的区别：** Utter 会校验 SHA-256 摘要（`verify_workflow`），对托管文件的外部修改快速失败（`workflow_files_modified_outside_utter`），并在 `run_service` 时重渲染 `service/service_<id>/`。这属于进程内检测与能力边界，而非 DRM 或操作系统级防篡改。若在同一主机上运行拥有 shell 权限的不可信 Agent，请在 Agent 的容器或操作系统沙箱中将 `<workspace>/workflows` 以只读方式挂载，仅向 Utter/MCP 进程授予写权限。
- **外部付费调用与 Dry-Run 测试局限：** Utter 在运行媒体节点测试时会强制设置 `UTTER_MEDIA_DRY_RUN=1` 以避免测试产生费用；因此测试通过不能证明真实服务商接口行为，冒烟测试与真实运行可能产生按量计费的 API 调用。
- **Utter 明确不做出的承诺：**
  - Utter **不会**自动把每个工作流导出或安装为宿主原生的 `SKILL.md`。
  - Utter **不提供** Temporal 级别的持久化分布式容错恢复，也不保证外部副作用的精确一次（exactly-once）语义。活跃的构建状态与运行中的服务进程句柄保存在当前管理进程内（已发布的节点版本、工作流快照、`build/events.jsonl` 与 `runs/` 会持久化到磁盘）。
  - Utter **不宣称**与所有 Agent 宿主或前端开箱即用兼容；宿主需通过 MCP、Python SDK、A2A 或 CLI 脚本接入。
  - 通过 Utter 的静态审计与 pytest 仅代表满足声明的契约与单元测试，**不保证**主观输出质量、事实准确性或最终业务目标的达成。

<a name="resources-and-community"></a>
## 📚 示例、文档、社区与许可证

### 示例与文档

- 可运行的 SDK 示例：[examples/sdk_quickstart.py](examples/sdk_quickstart.py) · [examples/sdk_guided_repair.py](examples/sdk_guided_repair.py) · [examples/sdk_evolve.py](examples/sdk_evolve.py)
- 技术文档：[docs/DYNAMIC_WORKFLOW.md](docs/DYNAMIC_WORKFLOW.md) · [docs/RUNTIME.md](docs/RUNTIME.md) · [docs/PROVENANCE.md](docs/PROVENANCE.md)
- Utter 辅助 Skill 说明：[skills/utter-workflows/SKILL.md](skills/utter-workflows/SKILL.md)

<a name="acknowledgements"></a>
### 🙏 致谢

Utter 感谢 [CGraph](https://github.com/ChunelFeng/CGraph) 为工作流执行提供运行时 DAG 引擎框架。

<a name="contributing"></a>
### 🤝 参与贡献

欢迎提交 Issue 和 Pull Request。如果 Utter 对你有帮助，欢迎给仓库点 Star、分享你构建的工作流线，或提交 Issue 描述希望转化为可运行工作流线的流程。

当你重新分发或修改 Utter 时，请保留 [LICENSE](LICENSE) 与 [NOTICE](NOTICE) 署名（参见 [docs/PROVENANCE.md](docs/PROVENANCE.md)）。

<a name="contact"></a>
### 💬 社区与联系

- 欢迎加入 [Discord 社区](https://discord.com/invite/KHnDtNqxp)。
- 有兴趣构建 Utter 工作流线，或将 Utter 接入智能 UI？欢迎通过 [peterxcx@gmail.com](mailto:peterxcx@gmail.com) 联系。

微信二维码：

<img src="assets/qrcode.svg" alt="微信二维码" width="220" />

<a name="license-provenance"></a>
### 📜 许可证与来源

Utter 采用 [Apache License 2.0](LICENSE) 许可证。在遵守其条款的前提下允许重新分发与修改；重新分发 Utter 源码时，请保留 [NOTICE](NOTICE) 署名与[源码来源](docs/PROVENANCE.md)记录。

**原始上游：** [AIpRoBuilder/FlowX](https://github.com/AIpRoBuilder/FlowX)。

<a name="star-history"></a>
### ⭐ Star 历史

[![Star History Chart](https://api.star-history.com/svg?repos=AIpRoBuilder/Utter&type=Date)](https://star-history.com/#AIpRoBuilder/Utter&Date)

> 中文版为英文 README 的等价中文文档；如有细微差异，以[英文版](README.md)为准。

<p align="right">
  <a href="#readme-top">↑ 返回顶部 ↑</a>
</p>
