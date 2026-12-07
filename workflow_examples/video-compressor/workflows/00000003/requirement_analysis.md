## 需求背景

- 现有工作区没有视频压缩工作流。用户需要在本机把大体积视频快速压小，并在压缩后直接确认体积、画质参数和可播放性，不依赖任何云端转码或付费 API。
- 这类流程通常需要同时做输入校验、参数探测、压缩策略决策、FFmpeg 执行和结果验收；如果全部塞进一个节点，出错时很难定位，也不利于复用。
- 未知项：源视频的编码格式、是否有音轨、是否为 HDR/手机旋转视频均未知，运行时通过 ffprobe 探测并在计划中标明。TBD：HDR 源暂按 SDR（BT.709）输出，不承诺保留 HDR。

## 需求目标

- 一次运行输入：一个视频文件 + 一个可选的压缩档位/覆盖项文本。默认 balanced；提交后自动完成压缩，不需要人工确认。
- 成功判定：输出一个可被 ffprobe 正常解码的 MP4；视频卡可播放/下载；报告准确列出压缩前后字节数、压缩率、分辨率、帧率、时长、编码、CRF、音频参数；源无音轨时输出无音轨。
- 压缩档位必须真实生效，且不能放大源视频或提高源帧率。若压缩结果未变小，应按规则重试并在报告中明确说明。
- 本地 pytest（不依赖网络和付费 provider）通过；真实运行只要求 `ffmpeg` 和 `ffprobe` 在 PATH 中，缺失时报清晰错误。

## 需求范围

| module | requirement | description | priority |
| --- | --- | --- | --- |
| 输入 | 单视频上传 | 支持 mp4/mov/m4v/mkv/webm/avi/mts/m2ts/3gp，单文件 ≤2GB；校验扩展名、容器魔数、非空；拒绝多文件 | High |
| 输入 | 压缩档位 | 文本可为空（默认 balanced），支持 maximum/balanced/quality，也支持 JSON 覆盖 width/fps/crf/codec/audio_bitrate/start_seconds/duration_seconds | High |
| 计划 | ffprobe 探测 | 读取显示宽高、旋转、帧率、时长、视频/音频编码、码率、音轨；计算目标长边、目标帧率、CRF、音频码率 | High |
| 压缩 | FFmpeg 转码 | 按计划执行 HEVC/H.264 + AAC，yuv420p、BT.709、faststart；支持 trim；正确处理 rotation | High |
| 验收 | 输出校验与重试 | ffprobe 校验输出；输出未变小时提高 CRF 重试一次；仍不减小则如实报告 | High |
| 报告 | 压缩结果卡片 | 返回 video card、绝对路径、前后统计、参数摘要与中文报告 | High |

## 功能详细说明

**最小产品流程**：上传单个视频 → 提交档位（可留空）→ 自动探测并生成压缩计划 → FFmpeg 压缩并验收 → 输出压缩视频与前后对比报告。

**最小交互流程**：主路径：先提交 `VideoInput` 文件与 `CompressionSettings` 文本；`CompressionPlan` 自动运行；`CompressVideo` 自动压缩并校验；`CompressionResult` 返回视频卡。错误路径：非视频/空文件/超大文件、非法档位或覆盖项、ffmpeg 缺失、输出无法解码时，节点抛出带原因和修复建议的 `ValueError`/`RuntimeError`，会话等待用户修正后重试。

**压缩规则**：maximum = HEVC CRF 32、长边 ≤1440、fps ≤10、音频 ≤64k；balanced = HEVC CRF 30、长边 ≤1920、fps ≤24、音频 ≤96k；quality = HEVC CRF 26、长边 ≤2560、fps ≤30、音频 ≤128k。覆盖项优先于档位；width 表示长边像素；codec 仅接受 hevc/h264；start_seconds ≥0 且小于时长，duration_seconds >0。目标尺寸按显示方向的长边计算，宽高取偶数，不放大、不升帧。输出容器固定 MP4。

### 节点设计表

| node id | meta_node_kind | ext_data.type | purpose | depends |
| --- | --- | --- | --- | --- |
| VideoInput | WorkflowFileNode | user_file_input | 接收单个视频，校验格式/大小/魔数并保存到 MediaSpace；输出 video_path、文件名、字节数、容器格式 | - |
| CompressionSettings | WorkflowStepNode | user_input | 接收可空文本：档位关键字或 JSON 覆盖项；规范化并校验为 settings 字典（mode、width、fps、crf、codec、audio_bitrate、start_seconds、duration_seconds） | - |
| CompressionPlan | WorkflowStepNode | none | 用 ffprobe 探测视频/音频/旋转/时长；合并 settings，计算目标宽高、fps、CRF、音频码率与 trim，输出 plan 和 before 元数据 | VideoInput, CompressionSettings |
| CompressVideo | WorkflowStepNode | none | 按 plan 执行 FFmpeg，必要时提高 CRF 重试一次；用 ffprobe 验证输出并返回视频资产、实际参数、after 元数据、retried | VideoInput, CompressionPlan |
| CompressionResult | WorkflowStepNode | none | 汇总 before/after 和实际参数，输出最终 video card、绝对路径与中文压缩报告 | CompressVideo, CompressionPlan |

**输入字段说明**：`CompressionSettings` 为单字符串（可为空）；示例：`maximum`，或 `{"mode":"balanced","width":1600,"fps":12,"crf":31,"codec":"hevc","audio_bitrate":"96k"}`。`VideoInput` 为单文件。其余节点为自动节点，无直接输入。
