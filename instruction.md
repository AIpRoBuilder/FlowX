<!-- Modified 2026-12-16: rebrand to Utter for the Utter distribution. -->
# Utter × Toonflow 插件集成改造指南

> **用途：** 本文是给 Coding Agent 阅读和执行的代码库级工程指南，用于在尽量不修改 Toonflow 核心代码的前提下，通过 Toonflow 原生插件机制，让 Utter 构建和执行创作工作流，并把重要中间产物同步到 Toonflow Canvas。
>
> **目标仓库：**
> - Toonflow：<https://github.com/HBAI-Ltd/Toonflow-app>
> - Utter：<https://github.com/AIpRoBuilder/Utter>
> - 建议的集成插件仓库：`AIpRoBuilder/utter-toonflow`（名称暂定）
>
> **文档基线：** 用户提供的《Toonflow 插件开发指南》（25 页，2026-12-08 上传）、Utter 当前 README 与 `docs/DYNAMIC_WORKFLOW.md`。执行前仍必须检查目标分支的真实类型和实现，不得把本文示例中的建议接口误认为已经存在的 API。

---

## 0. 给 Coding Agent 的最高优先级指令

在编写代码之前，先完成仓库审计并输出一份简短的 `IMPLEMENTATION_AUDIT.md`，回答：

1. Toonflow 当前目标版本中，Tools、Nodes、Skill 的实际脚手架 API、构建命令、插件元数据和运行时签名是什么？
2. `context.media`、`context.ffmpeg`、`context.canvas`、`context.resolvePath`、`context.writeFile` 的真实类型和参数是什么？
3. Utter 当前 MCP / Python SDK 中，`create_workflow`、`begin_build`、`submit_task`、`get_build_state`、`describe_workflow`、`run_service`、`run_step`、`get_run`、`get_evidence`、`begin_evolve` 的实际 schema 是什么？
4. Utter 当前 Node Output / run journal / evidence 对 `prompt`、`image`、`video` 等卡片的序列化方式是什么？
5. Toonflow Canvas 当前有哪些真实节点类型、端口类型和可以通过 Canvas Tool Context 调用的操作？
6. Toonflow 插件包是否能在独立仓库中直接引用已发布的 scaffold 包？如果不行，如何使用固定版本的 Toonflow checkout 构建插件产物？

### 不允许的做法

- 不得因为本文出现某个 API 名称，就假设目标分支已经实现它。
- 不得绕过 Toonflow 的 Canvas 工具和保存机制，直接写 Canvas 内部 JSON 或 Vue Flow 状态。
- 不得把 Toonflow Node 运行时的 `useNode().ai` 当成 Python SDK；它是浏览器 / WebView 侧 API。
- 不得让 Utter Python Runtime 假定自己与 Toonflow Server 共用文件系统路径。
- 不得把 Provider API Key、访问 Token 或用户凭证写入 Utter 生成的 Python 源码、Workflow JSON、Canvas JSON 或模型可见内容。
- 不得把视频任务“请求已提交”当成“视频已生成”。
- 不得因为媒体任务超时就盲目重试，避免重复计费和重复生成。
- 不得默认把每个 Utter Python Node 都创建成 Toonflow Canvas Node。画布只展示有价值的中间产物、最终产物和可观察的工作流状态。
- 不得一开始就修改 Toonflow 核心 Server、Agent Runtime 或 Canvas 保存机制。优先通过插件实现；只有审计证明插件上下文缺少必要能力时，才提出最小核心扩展。

### 执行方式

- 先按阶段实现；每个阶段完成后运行类型检查、构建和真实宿主验证。
- 尽可能复用当前 Utter Compiler、ServiceManager、MCP、SDK、run journal 和 Evidence。
- 尽可能复用 Toonflow 现有 `context.media`、`context.ffmpeg`、`context.canvas` 和 Workspace 文件能力。
- 遇到接口缺失时，先写出差异和最小替代方案，不得静默造 API。
- 对于本文标记为 **建议新增** 的接口，必须同时添加 schema、输入校验、错误处理、测试和文档。

---

# 1. 项目目标与最终用户体验

## 1.1 用户体验目标

用户只需要在 Toonflow 中对 Host Agent 描述创作目标，例如：

> 根据这段小说制作一个 30 秒的 AI 漫剧。先设计角色、场景和分镜让我审核；审核通过后生成图片和视频；保持人物外观一致；某个镜头不满意时只重新生成对应镜头。

预期系统行为：

1. Toonflow Host Agent 理解需求和已有素材。
2. Host Agent 调用 Utter MCP，创建或复用 `comic_production` Capability。
3. Utter Builder 生成 Requirement、Workflow Graph、Python Nodes、Tests，并执行 Audit / Test Gates。
4. Utter Runtime 执行确定性步骤。
5. 需要 Toonflow 图片 / 视频能力时，Utter 暂停并将结构化操作请求返回 Host Agent。
6. Host Agent 调用 Toonflow `utterBridge` Tools Plugin 完成媒体任务。
7. Toonflow 返回真实 Artifact Reference；Host Agent 将结果传回同一个 Utter Run / Session。
8. Utter 继续执行、验证和记录 Evidence。
9. Utter 生成 Canvas Projection Manifest；Host Agent 调用 `utterSyncCanvas`。
10. Toonflow Canvas 创建或更新对应的原生媒体/文本产物节点，而不是展示一堆内部 Python 节点。
11. 用户在 Toonflow Canvas 查看中间产物、审核并提出修改。
12. Host Agent 将修改意图交给 Utter `begin_evolve`，Utter 定向演化受影响的节点，再次同步画布。

## 1.2 核心架构原则

**Utter 管理工作如何完成；Toonflow 提供专业创作能力，并呈现真实工作成果。**

| 职责 | 权威系统 |
|---|---|
| Capability ID、Workflow Graph、Python Node、Contract、Test | Utter |
| Workflow / Node 版本与构建状态 | Utter |
| Workflow Run、步骤事件、Evidence | Utter |
| 图片 / 视频 / 音频 Provider 配置与生成任务 | Toonflow |
| Toonflow Workspace 中的媒体文件和 Asset ID | Toonflow |
| Canvas 节点、端口、布局和保存 | Toonflow |
| 用户创作审核和最终采用决定 | Toonflow Host Agent / 用户 |
| 将 Utter 产物映射成 Canvas 节点的同步规则 | 集成协议；状态由 Utter 提供，落画布由 Toonflow 执行 |

**Source of Truth 规则：**

- Utter Workflow Artifact 是执行逻辑的唯一权威来源。
- Toonflow Canvas 是视觉投影和创作操作空间，不是 Utter Workflow 的第二份权威副本。
- Toonflow 生成的媒体文件由 Toonflow Workspace / Asset Registry 管理。
- Utter 只保存 Toonflow Artifact 的稳定引用、必要元数据和执行证据，不把 Toonflow 绝对路径当作跨进程通用路径。

---

# 2. 目标集成形态与插件交付物

第一版建议以独立插件包开发，尽量不提交 Toonflow 核心改动。

```text
utter-toonflow/
├── packages/
│   ├── tools/
│   │   └── utterBridge/
│   │       ├── package.json
│   │       ├── tsconfig.json
│   │       ├── build.ts
│   │       └── src/
│   │           ├── index.ts
│   │           ├── schemas.ts
│   │           ├── media.ts
│   │           ├── mediaJobs.ts
│   │           ├── artifacts.ts
│   │           ├── canvasSync.ts
│   │           ├── projectionRegistry.ts
│   │           └── errors.ts
│   │
│   ├── nodes/
│   │   ├── utterWorkflow/
│   │   │   ├── package.json
│   │   │   ├── tsconfig.json
│   │   │   ├── vite.config.ts
│   │   │   └── src/index.vue
│   │   └── utterArtifact/
│   │       ├── package.json
│   │       ├── tsconfig.json
│   │       ├── vite.config.ts
│   │       └── src/index.vue
│   │
│   └── skills/
│       └── utterIntegration/
│           ├── SKILL.md
│           └── references/
│               ├── capability-lifecycle.md
│               ├── media-handoff.md
│               └── canvas-projection.md
│
├── schemas/
│   ├── media-action.schema.json
│   ├── artifact-ref.schema.json
│   └── canvas-projection.schema.json
├── examples/
│   └── comic_production/
├── tests/
│   ├── contract/
│   ├── media-mock/
│   └── projection/
├── docs/
│   └── ARCHITECTURE.md
└── README.md
```

> 目录是集成代码的建议组织形式。Toonflow 插件开发指南中的示例位于 Toonflow Bun Workspace：`packages/tools/<toolName>`、`packages/nodes/<nodeName>`、`packages/skills/<skillName>`，使用 `workspace:*` scaffold 依赖。Coding Agent 必须先确认 scaffold 是否对外发布。如果没有独立可安装的 scaffold 包，开发时应在固定版本的 Toonflow checkout 中构建，最终仍然只分发 `.tool.js`、`.umd.js` 和 Skill 包；不要为了独立仓库而复制或伪造 Toonflow 运行时。

## 2.1 第一版最小交付组合

| 交付物 | 插件类型 | 第一版是否必须 | 主要职责 |
|---|---|---:|---|
| `utterBridge.tool.js` | Tools | 是 | 媒体生成、任务状态、Artifact、Canvas Projection 同步 |
| `utterIntegration` Skill | Skill | 是 | 指导 Host Agent 使用 Utter + Toonflow Bridge |
| `utterArtifact.umd.js` | Nodes | 是（媒体展示需要） | 显示真实图片、视频、文本等中间产物 |
| `utterWorkflow.umd.js` | Nodes | 建议第二步 | 工作流总览、步骤状态、版本和运行摘要 |

第一阶段可先交付 Tools + Skill，验证媒体生成和 Utter Run 恢复。随后交付 `utterArtifact` 和 Canvas Sync。`utterWorkflow` 总览节点可以在 P1 实现。

---

# 3. Toonflow 插件侧改造指南

## 3.1 Tools Plugin：`utterBridge`

### 3.1.1 插件的职责

`utterBridge` 在 Toonflow Bun Server 插件环境运行。它是 Utter Host Agent 与 Toonflow 原生服务之间的桥梁，使用 Toonflow 插件上下文，而不是直接访问 Vue 组件。

优先使用插件上下文：

- `context.media.listModels / generateImage / generateVideo / generateAudio`
- `context.ffmpeg(signal?)`
- `context.canvas.currentCanvasId / tools / call(request, signal?) / getNodeLabel`
- `context.resolvePath(path, readOnly?)`
- `context.writeFile(path, content)`
- `context.cwd`
- `context.question.ask(...)`（仅在工具本身确实需要向用户提问时使用；主要交互应由 Host Agent 处理）

以上是 Toonflow 插件开发指南列出的能力。所有可选字段必须先检测是否存在；如果本轮没有 Canvas 上下文，不应让纯媒体工具也失效。可根据上下文是否存在，动态决定是否注册 Canvas 工具。

### 3.1.2 建议注册的 Tools

第一版建议只注册以下工具，避免把 Toonflow 所有 API 暴露给模型：

| Tool 名 | 必需 | 用途 |
|---|---:|---|
| `utterListMediaModels` | 是 | 获取当前 Toonflow 已配置的媒体模型和能力 |
| `utterGenerateImage` | 是 | 根据 Utter 的结构化请求生成图片 |
| `utterGenerateVideo` | 是 | 根据 Utter 的结构化请求生成视频 |
| `utterGetMediaAction` | P0/P1 | 查询已提交动作的状态与产物 |
| `utterCancelMediaAction` | P1 | 取消仍在执行的媒体任务 |
| `utterSyncCanvas` | 是（Canvas 阶段） | 将 Projection Manifest 幂等同步到当前画布 |
| `utterGetArtifacts` | 可选 | 根据 Asset ID / Action ID 查询已生成素材 |
| `utterProcessMedia` | P1 | 调用 Toonflow FFmpeg 进行合成、剪切、转码等操作 |

工具命名必须满足 Toonflow 插件规范：小驼峰、同一轮所有插件之间唯一。插件 ID 与实际 Tool 调用名是两个概念。

### 3.1.3 插件入口

按当前 Toonflow `toolScaffold` 的真实签名编写。概念结构如下，不能直接复制后假设可编译：

```ts
export default {
  validateConfig(config) {
    return bridgeConfigSchema.parse(config);
  },

  createTools(context) {
    const tools = [
      createListMediaModelsTool(context),
      createGenerateImageTool(context),
      createGenerateVideoTool(context),
      createGetMediaActionTool(context),
    ];

    if (context.canvas?.currentCanvasId && context.canvas.call) {
      tools.push(createSyncCanvasTool(context));
    }

    return tools;
  },
};
```

要求：

- 所有参数使用 Zod Schema；执行时仍调用 `parseAsync` 或对应 parse，不依赖模型侧 JSON Schema 作为安全校验。
- 执行函数响应 `AbortSignal`。
- 长任务通过 `onUpdate` 提供阶段进度；不能把进度消息当作最终产物。
- 返回值必须可 JSON 序列化，避免返回 Node Buffer、File、Stream、Error 实例等不可序列化对象。
- 错误应有稳定 `code`、可读 `message`、是否可重试和必要的上下文。
- 不把 API Key 或敏感插件配置回显到模型或 Tool Result。
- 工具可以附带 Vue Message Component 展示生成状态和产物，但组件只是结果 UI，不承担服务端任务状态的唯一存储。

### 3.1.4 Tool 配置

插件可使用 Toonflow `configRules` 配置桥接策略，例如：

- 默认图片 / 视频模型（可为空，由 Tool 参数指定）。
- 输出目录前缀（必须限制在当前 workspace 内）。
- 最大媒体任务并发数。
- 是否允许视频生成、音频生成和 FFmpeg。
- 最大单次请求数量 / 时长预算。

不要将 Provider API Key 复制到 `utterBridge` 插件源码或作为模型可见参数。优先复用 Toonflow 已配置的 Provider。若当前 Toonflow 版本要求独立凭证，必须使用官方安全配置流程，确认工具上下文不会将凭证注入 prompt 或 Tool 返回值。

### 3.1.5 媒体生成调用

`utterGenerateImage` 与 `utterGenerateVideo` 应调用 `context.media`，不要从 Tool Plugin 直接调用 Provider URL。

概念流程：

```text
Utter host-action request
        ↓
utterBridge validates schema and permission
        ↓
resolve workspace-relative paths
        ↓
context.media.generateImage / generateVideo
        ↓
Toonflow configured provider
        ↓
Toonflow workspace artifact
        ↓
normalize ArtifactRef
        ↓
return result to Host Agent
```

不要复制 Toonflow Node Plugin 的 `useNode().ai`。那是 Nodes 运行时 API；Tools 插件应使用 Tools Context 的 `context.media`。

### 3.1.6 统一媒体动作协议

建议使用下面的输入字段。真实的 `context.media` 参数应由适配函数转换；不要要求 Utter Workflow 知道 Toonflow Provider 的所有内部细节。

```ts
type UtterMediaAction = {
  actionId: string;              // Utter 生成的稳定幂等 ID
  workflowId: string;
  workflowVersion: string;
  runId: string;
  stepId: string;

  mediaType: "image" | "video" | "audio";
  providerId?: string;
  modelId?: string;
  prompt: string;

  duration?: number;
  ratio?: string;
  resolution?: string;
  generateAudio?: boolean;
  firstFrame?: ArtifactRef;
  lastFrame?: ArtifactRef;
  references?: ArtifactRef[];

  outputDirectory: string;       // workspace-relative only
  metadata?: Record<string, unknown>;
};
```

统一的结果对象：

```ts
type ArtifactRef = {
  provider: "toonflow";
  assetId?: string;
  workspaceId?: string;
  path: string;                  // Toonflow workspace-relative path
  mimeType: string;
  mediaType: "image" | "video" | "audio" | "text" | "json";
  sizeBytes?: number;
  sha256?: string;
  width?: number;
  height?: number;
  durationSeconds?: number;
};

type UtterMediaActionResult = {
  actionId: string;
  status: "queued" | "running" | "completed" | "failed" | "cancelled" | "unknown";
  artifacts: ArtifactRef[];
  error?: {
    code: string;
    message: string;
    retryable: boolean;
  };
};
```

`assetId`、`workspaceId` 是否能够直接获得，需要检查 Toonflow 当前媒体服务的真实返回。如果媒体 API 当前只返回 `{ path, mimeType, mediaType }`，第一版允许 `assetId` 缺省，但必须保留 `path` 的 workspace 边界，并在后续评估 Asset Registry 是否必要。

### 3.1.7 媒体任务的幂等与恢复

视频生成可能耗时较长，不能假设一次 Tool 调用和一次 Utter Session 生命周期完全一致。

最低要求：

- 每个媒体动作使用 Utter 生成的 `actionId`，在相同 `actionId` 上重试时先检查动作记录。
- 相同动作已成功时返回原结果，不再次调用 Provider。
- 已知仍在运行时返回当前状态，不重复提交。
- 已明确失败且允许重试时，创建新的 attempt 标识，但保留原 action 关联。
- 状态未知时先提供查询或人工核对路径，不得自动重提一个新的计费任务。

建议在 Toonflow workspace 中保存一个轻量动作账本，例如：

```text
.utter/
  media-actions/
    <actionId>.json
  projection-registry/
    <canvasId>.json
```

写入时必须使用 `resolvePath` 校验路径，并用原子写入能力（如 `context.writeFile`）或经验证的安全文件工具。账本只保存必要元数据和 Asset Reference，不保存 API Key。

**重要限制：** Toonflow Tool Context 当前已明确提供 `media.generateImage`、`media.generateVideo` 等能力，但是否向 Tools 插件公开长期任务的 start/get/cancel 原语，必须通过目标分支源码确认。如果 `generateVideo` 只提供等待结果的 Promise，MVP 可以先等待结果并用 `onUpdate` 报告进度；不要声称具备跨 Server 重启的媒体任务恢复。只有在确认需要时，才新增最小的 `mediaJobs` 公共上下文或 Toonflow 核心 API。

### 3.1.8 Artifact 路径规则

- 所有 Toonflow 路径必须是当前 workspace 相对路径。
- 任何来自 Utter 的相对路径，在 Toonflow 端重新通过 `resolvePath` 验证。
- 禁止 `..` 越界、绝对路径任意读取、符号链接逃逸。
- 媒体输出写入新路径，避免覆盖用户已有素材。
- Tool Result 传 AssetRef / 受控路径，不将大视频 Base64 塞进 Agent 对话。
- Blob URL 只用于前端预览，不能存进 Canvas JSON 或 Projection Registry。

---

## 3.2 Tools Plugin 的 Canvas 同步：`utterSyncCanvas`

### 3.2.1 目标

Utter 不直接修改 Toonflow Canvas。Utter 只产生 Projection Manifest；Toonflow Tool Plugin 接收 Manifest，然后使用当前画布上下文中的真实操作完成 Canvas Materialization。

### 3.2.2 工具输入

```ts
type CanvasProjectionManifest = {
  schemaVersion: "1.0";
  integrationId: "utter-toonflow";
  workflowId: string;
  workflowVersion: string;
  runId: string;
  canvasId?: string; // 若未指定，绑定当前 canvas.currentCanvasId
  items: ProjectionItem[];
  relations?: ProjectionRelation[];
};

type ProjectionItem = {
  projectionId: string;       // 对同一逻辑产物稳定不变
  sourceNodeId: string;       // Utter 内部节点 ID
  label: string;
  kind: "image" | "video" | "audio" | "text" | "json" | "workflow";
  status: "pending" | "running" | "completed" | "failed" | "approved" | "stale";
  artifacts: ArtifactRef[];
  summary?: string;
  group?: string;
  order?: number;
  metadata?: Record<string, unknown>;
};

type ProjectionRelation = {
  sourceProjectionId: string;
  targetProjectionId: string;
  relation: "derived_from" | "reference_asset" | "sequence";
};
```

### 3.2.3 Canvas Node 映射策略

不要将每个 Utter Python Node 一对一创建为 Canvas Node。默认映射策略：

| Utter 内容 | Toonflow 展示方式 |
|---|---|
| 内部脚本分析 / 纯 Python 计算 | 默认不映射；可在 Workflow Viewer 中查看状态 |
| 角色 / 场景图片 | Utter Artifact Node（IMAGE 输出）或经验证的 Toonflow 原生 Image Node |
| 分镜表 / 剧本 / 报告 | Utter Artifact Node（STRING 输出）或经验证的原生 Text Node |
| 生成视频 | Utter Artifact Node（VIDEO 输出）或经验证的原生 Video Node |
| 音频 | Utter Artifact Node（AUDIO 输出） |
| 最终合成视频 | 原生 Video Node 或 Utter Artifact Node |
| Workflow 总体状态 | 单独一个 Utter Workflow Node（P1） |

首版优先创建自有 `utterArtifact` Node，确保写入接口和持久化行为可控。只有在目标 Toonflow 版本中确认原生媒体 Node 的真实写入 Tool、端口 Schema 和保存语义后，才将对应 kind 映射成原生 Node。

### 3.2.4 Canvas 同步必须幂等

使用 `projectionId` 作为逻辑身份，使用 Registry 保存它和 Toonflow Canvas Node ID 的映射：

```json
{
  "schemaVersion": "1.0",
  "canvasId": "canvas_001",
  "workflowId": "comic_production",
  "items": {
    "character_design": {
      "nodeId": "toonflow-node-001",
      "kind": "image",
      "lastRunId": "run_001"
    }
  }
}
```

同步规则：

1. `projectionId` 已存在：更新对应 Node，不重复创建。
2. `projectionId` 不存在：创建新 Node，写入产物和 Registry。
3. 同一 Manifest 重放：结果应与第一次同步相同（幂等）。
4. Manifest 不再包含旧项目：默认标记为 stale，不自动删除用户可能已引用或手动修改的 Canvas Node。
5. 同步部分失败：返回每个 item 的成功 / 失败结果；重试时只修复失败项。
6. 同一 `projectionId` 由两个不同 `workflowId` 争用时拒绝覆盖，除非明确执行 replace / namespace 规则。

### 3.2.5 通过 `context.canvas` 操作，而不是写 Canvas JSON

`utterSyncCanvas` 内部应：

1. 检查 `context.canvas` 和 `currentCanvasId` 是否存在。
2. 读取当前可用 Canvas 工具与节点信息。
3. 动态发现 Node Type，不硬编码不存在的类型。
4. 使用 Toonflow 已注册的 Canvas Call / Node Tools 添加和更新节点。
5. 对 Node Tool 的参数使用实际 JSON Schema。
6. 连接前检查输入输出端口 ID、方向和 dataType。
7. 等待保存完成，再更新 Projection Registry。
8. 返回 `created`、`updated`、`unchanged`、`failed` 四类结果及 Node ID。

Tool Context 的 `canvas.call(request, signal?)` 是通过宿主画布操作的入口，但其 request 结构必须以当前 `toolScaffold` / Canvas Skill 的真实类型为准。禁止为方便而直接修改 Vue Flow 内部 state 或 Canvas 文件 JSON。

如果当前没有打开画布：

- 媒体生成 Tool 仍然可用；
- `utterSyncCanvas` 返回 `CANVAS_NOT_AVAILABLE`；
- Manifest 保留在 Utter Run Artifact 中，用户打开画布后再同步；
- 不得因 Canvas 不可用而丢弃工作流产物。

---

## 3.3 Nodes Plugin：`utterArtifact`

### 3.3.1 职责

提供可复用的 Canvas 产物节点，展示 Utter 生成或 Toonflow 媒体 Tool 生成的真实成果。

建议使用稳定输入 / 输出端口：

- 输入：可选 `title`（STRING）、`artifact`（JSON / 由实际输出协议支持的类型）。
- 输出：`image`（IMAGE）、`video`（VIDEO）、`audio`（AUDIO）、`text`（STRING）。

注意：Toonflow 插件指南明确指出，当前输出校验支持的类型是 STRING、INT、FLOAT、BOOLEAN、IMAGE、MASK、VIDEO、AUDIO；自定义类型名本身并不会自动实现新的数据传输协议。不要自造 `ARTIFACT` 端口类型，除非同时修改并验证宿主协议。

### 3.3.2 Node 组件要求

- 遵循 `createNodeConfig`、`defineOptions`、`useNode`、`nodeSkeleton` 的当前脚手架模式。
- 在 `setup` 中同步注册 `nodeEvent` 和 `nodeTools`。
- 媒体输出写入 `{ dataType, value: { url: <workspace-relative-path>, mimeType } }`。
- 使用 `files.useFileUrl()` 生成预览 URL；不要将 Blob URL 持久化。
- 长文本 / 大型 JSON 保存为 workspace 文件，在 `node.data` 中保存引用，不将大文本全部塞进 Canvas JSON。
- 保存回调必须等待文件写入完成；写入失败要显式反馈，不得吞错。
- 允许 Agent 通过 `nodeTools.register()` 更新 Artifact Node；函数参数用 Zod 严格校验。
- 删除或替换产物时不能直接删除仍可能被副本或其他节点引用的文件。
- 组件样式必须 scoped，复用宿主 Vue / Vue Flow / Element Plus 实例，不创建第二个 Vue App。

### 3.3.3 建议 Node Tools

- `setArtifact`：设置一种已支持的 Artifact 输出。
- `setArtifactStatus`：更新生成状态和摘要。
- `setArtifactTitle`：修改显示标题。

这些是集成插件自有的 Tool 名称，需要在 Node Plugin 实际实现和类型检查后才能发布。

---

## 3.4 Nodes Plugin：`utterWorkflow`（P1）

该 Node 用于在 Canvas 上呈现一个 Utter Capability / Workflow 的总体状态，不替代 Utter 内部执行。

展示字段：

- `workflowId`
- `workflowVersion`
- `runId`
- 当前阶段 / 当前 step
- 已完成 / 运行中 / 等待输入 / 失败 / 阻塞数量
- 最近一次运行摘要
- 最新 Evidence / 日志入口

内部执行节点的完整 DAG 可以在节点展开面板或侧边栏显示，但第一版不要求把完整 Utter Graph 嵌套成一个新的 Vue Flow 实例。

数据来源优先使用 Utter MCP / Python SDK：`describe_workflow`、`get_run`、`get_evidence`。不要把运行状态单独写死在 Canvas Node；Canvas Node 保存的是展示快照 / Utter 引用，权威执行状态仍由 Utter 返回。

---

## 3.5 Skill Plugin：`utterIntegration`

Skill 只描述协调规则，不增加工具权限。它要求 Toonflow Host Agent 同时使用：

- Utter MCP：构建、检查、运行、恢复、读取 Evidence、演化 Workflow。
- `utterBridge` Tools：调用 Toonflow 媒体生成与 Canvas 同步。
- `utterArtifact` / `utterWorkflow` Nodes：显示结果。

Skill 的主要规则：

1. 用户提出多步骤、可重复、需要明确质量检查的创作任务时，优先通过 Utter 创建或复用 Capability。
2. 不再手工逐个调用 `addNode`、`connectNodes` 来搭建整套业务 DAG；由 Utter 负责执行图。
3. Utter 确定性节点处理数据转换、约束检查和产物组织。
4. 需要 Toonflow 媒体 Provider 时，按 Utter 的结构化 awaiting action 调用 `utterBridge`。
5. 媒体结果必须以 ArtifactRef 返回 Utter，不把“请求已提交”当作生成完成。
6. 对每个重要阶段生成 Projection Manifest，通过 `utterSyncCanvas` 同步。
7. 用户审核意见返回 Utter；需要改代码 / 改流程时使用 `begin_evolve`，而不是只在 Canvas 中改一个不受版本管理的隐藏副本。
8. 同一 Utter Run 恢复时必须沿用相同 `session_id`。
9. 不得覆盖用户已审核通过的产物；修改应生成新版本或新 Artifact。
10. Canvas 不可用时保留 Utter Run 结果，之后补同步。

Skill 应简洁、明确，并引用 `references/` 中的协议文档。按 Toonflow 规范使用 `SKILL.md`、有效 YAML frontmatter、版本 metadata；不要依赖 Skill 自动执行其目录中的脚本。

---

# 4. Utter 侧改造指南

Utter 当前是 Workflow Compiler + Service Manager：Builder 不调用 LLM，而是向 Host Coding Agent 发布 Contract Tasks；Host Agent 提交 Requirement / Graph / Node Code / Tests；Utter 执行 Audit / Pytest、发布不可变 Node Version 并生成可运行 Service。运行时通过 `describe_workflow`、`run_service`、`run_step`、`get_run`、`get_evidence` 管理步骤与交互。

**集成不得改变上述核心职责。** Toonflow SDK / Bridge 是可选外部 Provider 集成，不应成为 Utter 必需依赖。

## 4.1 Utter 需要做的最小改动

### A. 增加 Toonflow Integration Skill / Builder Reference

在 Utter Skill 或 Builder Contract Reference 中增加一份 Toonflow 集成说明：

- 什么时候选择 Toonflow 媒体能力；
- Host Agent 如何调用 `utterBridge`；
- Agent Gate 如何请求媒体任务；
- 如何将 ArtifactRef 放回当前 Utter Session；
- 如何生成 Canvas Projection Manifest；
- 如何避免把 Toonflow workspace path 当作本地共享路径；
- 如何区分 Provider job 状态、Utter step 状态和 Canvas projection 状态。

不要把 Toonflow 特定逻辑硬编码进所有 Utter Workflow。最好通过 capability / build brief 中的外部能力说明，按需注入。

### B. 支持结构化 Host Action（向后兼容）

Utter 现有 `run_step` 在节点需要输入时返回：

```json
{
  "status": "input_required",
  "awaiting": {
    "stepId": "...",
    "title": "...",
    "prompt": "..."
  }
}
```

建议增量扩展为可选 `awaiting.action`，旧 Host Agent 仍能只读取 `stepId/title/prompt`。

```json
{
  "status": "input_required",
  "session_id": "session_001",
  "awaiting": {
    "stepId": "generate_shot_video",
    "title": "Generate approved shot video",
    "prompt": "Use Toonflow to generate this approved shot.",
    "action": {
      "kind": "host_tool_call",
      "tool": "utterGenerateVideo",
      "action_id": "comic_run001_shot003_attempt1",
      "arguments": {
        "mediaType": "video",
        "prompt": "...",
        "references": [],
        "outputDirectory": "comic/shots"
      },
      "response_schema": {
        "type": "object",
        "required": ["actionId", "status", "artifacts"]
      }
    }
  }
}
```

建议 `action.kind` 首期只支持：

- `host_tool_call`：要求 Host Agent 调用已安装插件中允许的工具；
- `agent_judgment`：要求 Host Agent 根据对话上下文给出判断；
- `user_approval`：要求 Host Agent 向用户询问并记录确认。

安全约束：

- Utter Workflow 不应通过字符串指定任意工具名。工具名必须来自允许列表 / 已声明的 Provider capability。
- `arguments` 不能包含 API Key、Cookie、长期 Token 或未经允许的本机路径。
- Host Agent 在执行前校验 `tool` 是否在本次集成的 allowlist 中。
- 返回结果必须通过 schema 校验。
- 恢复必须使用同一个 `workflow_id`、`step_id`、`session_id`，以及同一个 `action_id`。
- 对 `input_required` 的原有语义保持兼容；不支持结构化 action 的 Host Agent 仍可读取 prompt 并人工处理。

### C. 为 Node Output 增加可选 Canvas Projection Metadata

优先沿用 Utter 已有的 `prompt`、`image`、`video` Step Cards、Run Journal 和 Evidence。只增加 Canvas 投影元数据，不改变 Workflow Graph 核心格式。

建议节点输出或 run journal 中增加可选字段：

```json
{
  "canvas_projection": {
    "enabled": true,
    "projection_id": "comic.character_design",
    "kind": "image",
    "label": "Character Design",
    "group": "characters",
    "order": 10,
    "artifacts": [
      {
        "provider": "toonflow",
        "assetId": "asset_character_001",
        "path": "comic/characters/character_001.png",
        "mimeType": "image/png",
        "mediaType": "image"
      }
    ]
  }
}
```

要求：

- `canvas_projection` 是可选字段；既有 Workflow 不受影响。
- `projection_id` 在同一 Capability 内稳定，不要使用每次运行随机生成的 ID。
- `source_node_id` 必须保留，便于从 Canvas 产物追溯 Utter Node。
- Artifact 必须是结构化引用；不要在 Run Journal 中存储大文件二进制。
- Workflow 本身和 Node Code 不因 Canvas 排版变化而改变。

### D. 生成 Projection Manifest

建议在每个 Run 的产物目录中保存：

```text
<workspace>/workflows/<workflow_id>/runs/<run_id>/
  run journal / evidence（沿用现有格式）
  canvas_projection.json   # 新增，可选
```

Projection Manifest 由 Host Agent 根据 Utter `get_run` / `get_evidence` 汇总，或由生成 Workflow 输出稳定结构。首版优先让 Host Agent 使用现有 Run 数据生成 Manifest，避免修改 Utter Core；当格式稳定后再考虑由 ServiceManager 提供统一导出函数。

建议 Manifest：

```json
{
  "schema_version": "1.0",
  "integration_id": "utter-toonflow",
  "workflow_id": "comic_production",
  "workflow_version": "v1",
  "run_id": "run_001",
  "items": [],
  "relations": []
}
```

### E. 外部 Artifact 与 Utter Runtime 的文件边界

Utter Python Runtime 和 Toonflow Server 不能默认共享绝对路径。

优先策略：

1. Toonflow 生成的媒体：Utter 保存 ArtifactRef，不复制视频文件。
2. 需要在 Toonflow Canvas 展示的：Host Agent 将 ArtifactRef 放进 Projection Manifest，由 Toonflow Bridge 使用自己的 Workspace 文件能力读取和展示。
3. Utter 生成的媒体需要进入 Toonflow：通过明确的上传 / transfer 工具传输二进制流，返回新的 Toonflow AssetRef；不要仅把 Utter 本地绝对路径交给 Toonflow。
4. 需要由 Utter Python Node 处理 Toonflow 视频时：要么通过 Toonflow Bridge 的 FFmpeg / media processing 工具完成处理；要么实现明确的双向 Artifact Transfer。第一版不要假设 `open(path)` 能访问另一进程工作区。

---

# 5. Toonflow Host Agent 与 Utter 的交互流程

## 5.1 Host Agent 是唯一对话协调者

```text
User
  │
  ▼
Toonflow Host Agent
  ├── Utter MCP
  │     ├── create_workflow
  │     ├── begin_build / submit_task
  │     ├── get_build_state
  │     ├── describe_workflow
  │     ├── run_service / run_step
  │     ├── get_run / get_evidence
  │     └── begin_evolve
  │
  └── Toonflow utterBridge Tools
        ├── utterListMediaModels
        ├── utterGenerateImage
        ├── utterGenerateVideo
        ├── utterGetMediaAction
        └── utterSyncCanvas
```

不要再启动第二个“Utter LLM Agent”。Utter 本身不调用 LLM；Host Agent 负责理解和判断，Utter 负责编译和执行程序。

## 5.2 创建 Capability

Host Agent 应执行以下现有 Utter 构建流程（具体参数以当前 MCP Schema 为准）：

1. `create_workflow(name="comic_production", brief=...)`
2. `begin_build(workflow_id, intent)`
3. 获取 Contract Packets / Tasks。
4. 按 Requirement → Graph → Node 的顺序生成 artifacts。
5. `submit_task(...)` 提交 artifacts。
6. 读取 Audit / Test Findings 并按要求修复。
7. `get_build_state(...)` 确认 Build Completed。
8. `describe_workflow(...)` 检查步骤 schema、`input_mode` 和示例。
9. `run_service(...)` 启动已发布的 Capability。

不要绕过 Utter Build Gates 直接写发布目录或伪造 published version。

## 5.3 运行并处理媒体任务

示例时序：

```text
Host Agent                 Utter Runtime             Toonflow Bridge
    |                           |                           |
    | run_step(step_id)         |                           |
    |-------------------------->|                           |
    |                           | execute deterministic     |
    |                           | nodes                      |
    |                           |                           |
    | input_required            |                           |
    |<--------------------------|                           |
    |                           |                           |
    | validate allowed tool     |                           |
    | utterGenerateVideo(args)  |-------------------------->|
    |                           |                           | validate + dedupe
    |                           |                           | context.media.generateVideo
    |                           |                           | save in Toonflow workspace
    | action result + ArtifactRef|<--------------------------|
    |                           |                           |
    | run_step(same session,     |                           |
    | same step, result)         |                           |
    |-------------------------->|                           |
    |                           | validate ArtifactRef      |
    |                           | continue workflow         |
    |                           | write run evidence        |
    |                           |                           |
    | get_run/get_evidence      |                           |
    |<--------------------------|                           |
    |                           |                           |
    | utterSyncCanvas(manifest) |-------------------------->|
    |                           |                           | create/update Canvas nodes
    | sync result               |<--------------------------|
    |                           |                           |
```

Host Agent 不能因为一次媒体 Tool 执行被取消或网络断开，就认定 Provider 任务一定没有发生。先用 `actionId` 查询动作账本 / Provider 状态；状态未知时不要自动重新生成。

## 5.4 人工审核

- Utter 在需要用户决定时返回 `user_approval` 或普通 `input_required`。
- Host Agent 将分镜、角色或视频预览给用户。
- 用户决定应结构化记录，例如 `approved=true`、`revision_notes`、`approved_artifact_ids`。
- Host Agent 将审批结果交回相同 Utter Session。
- 已审核产物应保留为 immutable Artifact；修改后创建新 revision，不覆写已审核文件。

---

# 6. `comic_production` 参考工作流

第一条端到端集成案例应选 `comic_production`，但保持范围足够小。推荐节点如下：

| Utter Step | 实际执行位置 | 输出 | Canvas 投影 |
|---|---|---|---|
| `analyze_script` | Utter Python Node / Host Agent 参与 | 结构化故事数据 | 可不展示或展示摘要 |
| `extract_assets` | Utter Python Node | 角色、场景、道具清单 | 角色 / 场景列表（可选） |
| `generate_character_refs` | Host Action → Toonflow Bridge | 角色图片 ArtifactRef | Image Artifact Node |
| `create_storyboard` | Utter Node | 分镜 JSON / Markdown | Storyboard Artifact Node |
| `validate_storyboard` | Utter Python Node | 检查结果 | 可不展示，结果放 Workflow Viewer |
| `approve_storyboard` | Host Agent / User | 审核决定 | Workflow 状态更新 |
| `generate_shot_images` | Host Action → Toonflow Bridge | 每个 shot 的图片 ArtifactRef | Image Artifact Nodes |
| `generate_shot_videos` | Host Action → Toonflow Bridge | 每个 shot 的视频 ArtifactRef | Video Artifact Nodes |
| `evaluate_outputs` | Utter Node + Host Agent / User | 质量评估 | 质量报告 / 状态 |
| `compose_final_video` | Toonflow FFmpeg Bridge 或明确的处理 Provider | 最终视频 ArtifactRef | Final Video Node |

第一版将“视频合成”也交给 Toonflow FFmpeg Bridge 最简单，因为它能直接访问 Toonflow Workspace 中的媒体文件。若选择 Utter FFmpeg，则必须先建立明确的 Artifact Transfer，不能假设工作区共享。

### 6.1 工作流局部演化

用户说“只重做第 3 个镜头”时：

1. Host Agent 读取 `describe_workflow`、`get_run` 和相关 Evidence。
2. 将用户修改范围映射到 `shot_003` 对应的步骤 / Node。
3. 如果只是生成参数或提示词变化，优先使用当前 Capability 已允许的输入重跑或定向 Node Evolution。
4. 如果要改执行代码 / Graph，使用 `begin_evolve(scope="node" 或 "graph")`。
5. 让 Utter 重新审计 / 测试受影响部分。
6. 产生新的 Artifact 和 Projection Item。
7. `utterSyncCanvas` 根据相同 `projectionId` 更新当前呈现或创建 revision；不能覆盖用户保留的旧版本。
8. 其他未变化的节点按 Utter 的版本和 fingerprint 复用规则处理。

---

# 7. 推荐的接口 Schema 文件

在集成仓库 `schemas/` 中维护 JSON Schema / Zod 定义，确保 Tools、Skill、Utter 侧协议一致。

## 7.1 `artifact-ref.schema.json`

最小字段：

- `provider`: `toonflow` / `utter` / 其他 provider。
- `assetId`: 可选，稳定 Asset ID。
- `workspaceId`: 可选，用于明确归属。
- `path`: 必须是相应 Provider 的 workspace-relative 路径，不允许任意绝对路径。
- `mimeType`。
- `mediaType`。
- 可选 `sha256`、`sizeBytes`、`width`、`height`、`durationSeconds`。

## 7.2 `media-action.schema.json`

字段至少包括：

- `actionId`：稳定幂等 ID。
- `workflowId`、`workflowVersion`、`runId`、`stepId`。
- `mediaType`、`providerId`、`modelId`、`prompt`。
- references / firstFrame / lastFrame。
- outputDirectory。
- 受允许的 generation options。

不要使用自由形式的 `extra` 覆盖安全字段；未知字段应拒绝或显式白名单化。

## 7.3 `canvas-projection.schema.json`

字段至少包括：

- `schemaVersion`。
- `integrationId`。
- `workflowId`、`workflowVersion`、`runId`。
- `canvasId`（可选，缺省使用当前 Canvas）。
- `items[]`：`projectionId`、`sourceNodeId`、`label`、`kind`、`status`、`artifacts[]`。
- `relations[]`：source / target projection ID 和关系类型。

Schema 必须有版本号。未来增加字段时向后兼容；破坏性变化升主版本。

---

# 8. 状态模型与错误处理

不要混淆以下三类状态：

1. **Utter Step State**：Utter 内部节点处于 ready / running / input_required / completed / failed 等状态。
2. **Toonflow Media Action State**：媒体动作处于 queued / running / completed / failed / cancelled / unknown。
3. **Canvas Projection State**：某个产物处于 pending / synced / stale / sync_failed。

它们应通过 ID 关联，但不能把一个状态覆盖到另一个状态。

建议错误码：

| 错误码 | 含义 | 是否可自动重试 |
|---|---|---:|
| `TOONFLOW_CONTEXT_UNAVAILABLE` | 当前缺少媒体 / Canvas 上下文 | 否，需切换上下文 |
| `CANVAS_NOT_AVAILABLE` | 当前未打开可操作的 Canvas | 可稍后重试同步 |
| `INVALID_ARTIFACT_REF` | Artifact 引用无效或越权 | 否 |
| `MEDIA_ACTION_ALREADY_RUNNING` | 相同 actionId 仍在执行 | 查询状态，不重新提交 |
| `MEDIA_ACTION_UNKNOWN` | 外部任务状态未知 | 否，先人工 / Provider readback |
| `MEDIA_PROVIDER_ERROR` | Provider 明确失败 | 视错误而定 |
| `WORKSPACE_PATH_DENIED` | 路径超出允许范围 | 否 |
| `PROJECTION_CONFLICT` | 同一 projectionId 归属冲突 | 否，需显式处理 |
| `PROJECTION_PARTIAL_FAILURE` | 部分 Canvas 项同步失败 | 只重试失败项 |
| `UTTER_SESSION_MISMATCH` | 恢复时 session / step 不匹配 | 否 |

---

# 9. 安全、权限与可靠性要求

## 9.1 Tools Plugin

- Tools 在 Bun Server 进程执行，拥有服务端权限；它不是沙箱。
- `resolvePath` 对所有文件输入进行工作区边界和符号链接检查。
- 对所有模型传入参数使用 Zod 严格校验。
- Provider 凭证保留在 Toonflow 配置或服务端；不回传给模型。
- 媒体输出使用新文件名，避免覆盖用户资产。
- 对外部计费操作使用 actionId 幂等账本。
- 对取消信号进行显式处理；不要声称忽略 signal 的代码会自动终止。
- Tool 错误应保留可诊断信息，但不得泄露密钥、内部绝对路径或敏感头信息。

## 9.2 Nodes Plugin

- Nodes 在浏览器 / WebView 执行，不存放服务端秘密。
- Canvas Node 配置会提供给浏览器，不得作为私密 API Key 存储。
- 媒体输出只保存 workspace-relative URL / path 和 MIME type。
- Blob URL 只能用于临时预览。
- `nodeTools.register` 的函数名和 Schema 稳定，执行时重新校验参数。
- Canvas Node 保存应等待文件写入完成。

## 9.3 Utter

- Utter 生成代码和测试不能被当作安全沙箱；执行前需要明确的本地信任边界。
- 不将 Toonflow 凭证硬编码进 Workflow Node Code。
- Run 必须固定 Workflow Version；新版本不能悄悄改变正在运行的 Run。
- Artifact 引用只说明文件归属，不自动授予读取权限。
- Host Action 只能使用明确 allowlist 中的 Toonflow Tools。

---

# 10. 测试与验收标准

所有测试既要在插件开发环境运行，也要从最终分发产物安装到真实 Toonflow Host 中验证。构建成功不等于媒体 Provider 或 Canvas 操作已验证。

## 10.1 P0：Media Bridge + Utter Session

**验收场景：** Utter Workflow 生成一张角色图片和一个视频。

- [ ] `utterBridge.tool.js` 成功构建，元数据 / 默认导出符合 Toonflow 规范。
- [ ] 插件只在 `context.media` 存在时暴露媒体工具。
- [ ] 能列出 Toonflow 实际配置的媒体模型。
- [ ] 能用真实 Provider 生成一张图片。
- [ ] 能用真实 Provider 生成一个短视频。
- [ ] 返回的 ArtifactRef 包含有效 workspace-relative path 和 MIME type。
- [ ] Utter `run_step` 返回 `input_required` 时，Host Agent 能调用允许的媒体 Tool。
- [ ] Tool 返回结果能恢复同一个 Utter `session_id` 和等待步骤。
- [ ] 同一个 `actionId` 重试不会重复提交已经成功的媒体任务（如果底层 API 暂不支持安全判断，必须返回 unknown 并停止自动重试）。
- [ ] Provider 失败时返回明确错误，不伪造 completed。

## 10.2 P1：Canvas Projection

- [ ] `canvas-projection.schema.json` 能验证合法和非法 Manifest。
- [ ] Canvas 未打开时，媒体生成仍可工作，Sync 返回 `CANVAS_NOT_AVAILABLE`。
- [ ] 能创建 Image / Video / Text Artifact Node，使用实际 Toonflow 输出类型。
- [ ] 同一个 Manifest 同步两次不会重复创建节点。
- [ ] Node 更新不会覆盖用户手工节点。
- [ ] 部分失败能够只重试失败 Item。
- [ ] 画布保存并重新打开后，媒体预览仍然有效。
- [ ] 没有 Blob URL 被持久化。
- [ ] 所有关系连线使用实际存在且类型兼容的端口。

## 10.3 P2：Workflow Viewer

- [ ] 展示 Workflow ID、Version、Run ID。
- [ ] 展示内部 step 状态和 `input_required`。
- [ ] 状态来自 Utter `get_run` / `get_evidence`，而不是本地假状态。
- [ ] 可区分 Workflow Step Failed 与 Canvas Sync Failed。
- [ ] 点击某个 step 能显示 sourceNodeId 和关联产物。

## 10.4 P3：演化

- [ ] 用户要求重做 `shot_003`，Host Agent 能定位对应 Utter Node。
- [ ] `begin_evolve` 只修改预期 Node / Graph。
- [ ] Utter 审计和测试受影响节点。
- [ ] 未受影响节点可按已有 fingerprint / version 机制复用。
- [ ] 新 Artifact 有新 revision 或新的 Asset ID。
- [ ] Canvas 更新正确 projection，不删除用户保留的旧成果。

---

# 11. 分阶段开发计划与每阶段交付

## Phase 0 — 仓库审计（不写功能代码）

交付：`IMPLEMENTATION_AUDIT.md`

- Toonflow 插件 API 的真实类型 / 版本 / 构建路径。
- Utter MCP 和 Run / Evidence schema。
- Canvas 可用操作和原生节点映射表。
- SDK 依赖构建策略。
- 风险 / 需要核心改动的缺口。

## Phase 1 — Tools + Skill（先打通媒体交互）

交付：

- `utterBridge.tool.js`
- `utterIntegration` Skill
- Tool 单元 / schema 测试
- 一次图片生成端到端记录
- 一次视频生成端到端记录

验收：Utter 的 Python Workflow 可以通过 `input_required` 请求 Toonflow 生成媒体，并在同一个 Utter Session 中恢复。

## Phase 2 — Artifact Projection

交付：

- `utterArtifact.umd.js`
- `canvas-projection.schema.json`
- `utterSyncCanvas`
- Projection Registry

验收：Utter 输出的角色图片、分镜、视频可以批量同步为 Toonflow 原生 Canvas 节点；重复同步幂等。

## Phase 3 — Workflow Viewer

交付：

- `utterWorkflow.umd.js`
- Workflow Overview / Run Status / Step Details

验收：用户只在一个 Workflow Overview 中查看整体进度，同时在旁边查看真实中间产物。

## Phase 4 — Durable Media Jobs + Targeted Evolution

仅在 P0/P1 验证确实需要后实施：

- 长任务状态查询 / 取消 / 恢复。
- 稳定 actionId 与任务去重。
- 外部 Artifact Transfer（如果工作区不共享）。
- Node-level evolution 与 Canvas Revision 同步。

除非审计发现明确缺口，不要提前修改 Toonflow Core。

---

# 12. 代码实现的建议顺序

Coding Agent 按以下顺序执行，不要并行开发所有模块：

1. 读取 Toonflow 插件指南、当前 `toolScaffold`、`nodeScaffold` 和示例 Tool / Node。
2. 读取 Utter `README.md`、`docs/DYNAMIC_WORKFLOW.md`、MCP server schema、ServiceManager、Run Journal / Evidence 实现。
3. 建立 `schemas/`，先固定 ArtifactRef、MediaAction、Projection Manifest 的协议。
4. 实现 `utterBridge` 的 `utterListMediaModels` 和 `utterGenerateImage`。
5. 真实安装插件，验证一张图生成并返回 Utter。
6. 实现 `utterGenerateVideo`，先用短时长、单镜头测试。
7. 扩展 Utter `awaiting.action`（若确有必要），保留原字段兼容；完成 same-session resume。
8. 实现 actionId 幂等和失败分类；若底层任务能力不够，先明确 unknown 状态，不做危险重试。
9. 实现 `utterArtifact` Node，并先处理一种图片输出，再加视频和文本。
10. 实现 `utterSyncCanvas`，动态发现节点类型和 Node Tools，验证幂等。
11. 实现 Projection Registry 和部分失败重试。
12. 实现 `utterIntegration` Skill，将 Host Agent 流程固化。
13. 最后开发 Workflow Viewer 和 Targeted Evolution 展示。

每一步都应提交可独立审查的代码和测试，不要一次性大改两个仓库。

---

# 13. 需要特别核验的现有接口与文档依据

## Toonflow

用户提供的《Toonflow 插件开发指南》明确了：

- Tools 在 Bun Server 进程执行，构建为 `<toolName>.tool.js`。
- Nodes 为 Vue 3 + TypeScript 插件，在浏览器 / WebView 执行，构建为 `<nodeName>.umd.js`。
- Skill 使用 `SKILL.md`，不需要编译。
- Tool Context 可选提供 `media`、`ffmpeg`、`canvas`、`resolvePath`、`writeFile`、`question`、`skills`。
- Tool `execute(toolCallId, params, signal, onUpdate, ctx)` 支持更新与取消。
- Canvas Tool Context 依赖当前画布实例保持连接。
- Node 媒体输出要保存工作区相对路径和 MIME type；Blob URL 不能持久化。
- Node 使用 `nodeTools.register()` 暴露操作；函数参数用 Zod Schema；Node Tool 操作有等待时限，需设计长任务边界。
- Skill 不会自行增加 Tool / Node 能力，程序操作必须由已启用插件提供。
- 插件可上传 Toonflow 插件市场，无需向 Toonflow 主仓库提交 PR；分发格式按类型区分。

**交付前一定要阅读该指南第 1、4–10、11–18、19–24 页，并按目标 Toonflow 版本验证。**

相关源码位置（以当前 Toonflow checkout 为准）：

- `packages/toolScaffold/`
- `packages/nodeScaffold/`
- `packages/tools/`
- `packages/nodes/`
- `packages/skills/`
- `apps/server/src/agent/tools/`
- `apps/server/src/utils/plugins/`
- `packages/ffmpeg/`

## Utter

当前公开 README / `docs/DYNAMIC_WORKFLOW.md` 说明：

- `WorkflowBuilder` 发送 Contract Tasks，不调用 LLM。
- Host Agent 负责 Requirement、Graph、Node Code 和 Tests 的生成。
- Utter 对产物运行 Auditor / pytest，发布不可变 Node Version。
- `ServiceManager` 负责启动、执行、检查 Service。
- `describe_workflow` 暴露 step schema / `input_mode`。
- `run_step` 支持 `input_required`，Host Agent 通过同一 `session_id` 恢复。
- `get_run` / `get_evidence` 暴露运行日志与媒体卡片。
- `begin_evolve` 支持节点级与 Graph 级演化，并通过 fingerprint 复用未变化节点。
- Utter 已有媒体工具包，但 Toonflow 集成第一版应优先复用 Toonflow Provider，以免重复配置和管理凭证。

当前代码位置（以目标分支为准）：

- `packages/`
- `skills/utter-workflows/`
- `docs/DYNAMIC_WORKFLOW.md`
- `plugins/`
- `workflow_examples/`
- `tests/`

不要凭本文推断具体 Python 模块路径；以 `pyproject.toml`、包目录和真实符号搜索结果为准。

---

# 14. 最终验收：必须完成的端到端演示

最终必须录制或提供真实可复现的 Toonflow 演示，不接受只有静态流程图：

1. 在 Toonflow 中输入一段小说和 30 秒漫剧要求。
2. Host Agent 使用 Utter MCP 创建 `comic_production`。
3. Utter Builder 完成 Contract、Graph、Node Audit 和 Test。
4. Utter Runtime 执行剧本分析和分镜准备。
5. Utter 请求 Toonflow 生成角色图；Toonflow Bridge 使用当前配置的 Provider 生成图片。
6. 结果返回同一个 Utter Session，Utter 继续执行。
7. `utterSyncCanvas` 将角色图和分镜同步到 Canvas。
8. 用户审核并要求调整一个镜头。
9. Utter 定向演化对应步骤 / Node。
10. Utter 请求 Toonflow 生成该镜头视频，接收真实 ArtifactRef。
11. Canvas 更新对应视频产物；其他已审核素材保持不变。
12. 用户能查看 Workflow Version、Run、步骤状态、Evidence 和最终视频。

只有完成这条链路，才算集成成功。

---

# 15. 设计总结

最终产品应呈现为：

```text
Toonflow Host Agent
  ├── Utter MCP
  │     └── Build / Verify / Run / Evolve Capability
  │
  └── Toonflow utterBridge Tools
        ├── Generate Image / Video
        ├── Query / Cancel Media Action
        └── Sync Canvas Projection

Utter Runtime
  ├── Deterministic Python Nodes
  ├── Contracts / Tests / Audit
  ├── Interactive Host Handoffs
  ├── Run Journal / Evidence
  └── Canvas Projection Manifest

Toonflow Canvas
  ├── Utter Workflow Overview Node
  ├── Utter Artifact Nodes
  ├── Native Media / Text Nodes（可映射时）
  └── User Review / Creative Workspace
```

**一句话：Utter 编译并管理程序，Toonflow 插件提供媒体执行和画布同步，Toonflow Agent 负责把两者组织成用户能直接使用的创作体验。**

不要把集成做成两个系统互相复制工作流，也不要让 Host Agent 重新承担逐个创建业务节点的工作。真正需要跨系统传递的只是结构化操作请求、Artifact Reference、Execution Evidence 和 Canvas Projection Manifest。

