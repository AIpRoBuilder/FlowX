# 需求分析：Agentic RAG 问答数据合成与评估

## Background

- Agentic RAG 训练需要大量「可验证」的问答样本：每个样本要有问题、候选答案、基于文档的标准答案，以及可用于筛选/加权的评估信号。人工标注成本高，直接用大模型自由生成又难以离线复现和校验。
- 备选方案：(a) 纯 LLM 生成 QA 再人工抽查——依赖 API、不可复现、成本高；(b) 只做文本分句不做问答对齐——无法形成训练信号。因此选择「确定性规则从原文合成 QA + 文档对齐出 Golden 答案 + 词级 F1 打分」的离线可复现流程。
- 假设：输入是一段（或若干段）自然语言文档原文，不依赖任何外部 LLM 或网络；评分口径采用 SQuAD 风格的归一化词级 F1。未知项：训练侧如何使用这些分数（阈值/采样权重）由下游决定，状态 `TBD`。

## Goals

- 输入一段原始上下文后，自动产出批量原子问答（question、answer、refined_answer、optional_answer），每个答案都能回溯到原文中的支撑句。
- 为每个问答生成基于文档的 Golden 答案与证据片段，并用 Golden 答案对模型答案做评估判定（correct / partial / incorrect + 理由），再计算词级 P/R/F1 与整体聚合分数。
- 成功标准：一次输入即可端到端离线跑通；输出数据集（JSONL）中每条记录同时包含 QA、Golden 答案、评估判定和 F1 分数；同一输入重复运行结果完全一致；空输入或缺依赖时报明确错误而不是静默产出空数据。

## Scope

| module | requirement | description | priority |
| --- | --- | --- | --- |
| 输入读取 | 读取原文 | 接收原始上下文文本，规范化为段落与句子列表，过滤空行；同时兼容用户直接给出的 `Q: ... A: ...` 问答对 | High |
| 原子问答生成 | 生成 QA 与答案变体 | 从句子/显式问答中确定性问题类型，生成 question；answer 取支撑句；refined_answer 为压缩后的核心答案；optional_answer 为另一种可接受表述 | High |
| Golden 答案 | 文档标准答案 | 基于原文为每条 QA 定位支撑句（证据 span），合成 golden_document_answer，并记录证据句与覆盖率 | High |
| 答案评估 | 对比模型答案与 Golden | 优先用 refined_answer（缺失回退 answer）与 golden_document_answer 对比，给出 correct/partial/incorrect 判定、命中的关键点与未命中原因 | High |
| 打分 | 计算匹配分数 | SQuAD 风格归一化词级 precision / recall / F1，逐条给出并计算整体 macro 平均值 | High |
| 数据写出 | 保存数据集 | 写出 JSONL 数据集（含全部字段与评估信号）与汇总统计，返回输出文件路径 | High |
| 可复现性 | 离线确定性 | 不调用外部模型或网络，不使用随机数；同一输入结果稳定 | Medium |

## Functional Details

产品流程（5 步）：
1. 用户输入原始上下文文本。
2. 系统切分段落/句子，识别显式问答对，生成原子问答（question、answer、refined_answer、optional_answer）。
3. 系统基于原文为每条问答生成 Golden 文档答案与证据片段。
4. 系统将候选答案与 Golden 答案对比，输出评估判定并计算词级 F1。
5. 系统写出 RAG 评估数据集文件并展示汇总（样本数、平均 F1、正确率）。

交互流程：
- 主路径：输入一段包含若干事实句的文本 → 生成 N 条原子 QA → 生成 Golden 答案 → 逐条判定与打分 → 写出 `rag_eval_dataset.jsonl` 并返回路径与汇总。
- 错误路径：输入为空或只有空白/标点（无法切出有效句子）时，ReadContents 抛出明确错误并终止，不产生空数据集；下游节点若拿不到上游 derived 数据，抛出「缺少上游输出」错误。

节点设计：

| node id | meta_node_kind | ext_data.type | purpose | depends |
| --- | --- | --- | --- | --- |
| ReadContents | WorkflowStepNode | user_input | 接收 contents 原始文本并规范化为段落/句子（输入字段 `contents`: string） | — |
| AtomicQAGenerator | WorkflowStepNode | none | 从句子与显式问答对生成 question、answer、refined_answer、optional_answer | ReadContents |
| GoldenDocumentAnswerGenerator | WorkflowStepNode | none | 基于原文生成每条问答的 golden_document_answer 与证据片段 | AtomicQAGenerator |
| AnswerEvaluator | WorkflowStepNode | none | 对比候选答案与 Golden 答案，输出判定、命中/未命中关键点与理由 | GoldenDocumentAnswerGenerator |
| F1Scorer | WorkflowStepNode | none | 计算归一化词级 P/R/F1 与整体 macro F1 | AnswerEvaluator |
| WriteRAGEvalDataset | WorkflowStepNode | none | 写出包含 QA、Golden 答案与评估信号的 JSONL 数据集及汇总 | F1Scorer |
