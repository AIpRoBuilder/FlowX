## 需求背景

- 现有 `video-compressor` 已能把大体积视频压缩为 MP4，但用户还需要一个轻量的关键帧预览 GIF：用少量关键画面快速了解视频内容，文件必须小于 15MB，便于在聊天/文档中分享。
- 这类 GIF 需要从源视频的关键帧中均匀取样、缩小尺寸、限制帧数与颜色，并在合成后验证真实字节数；如果只做一次固定参数导出，长视频很容易超过 15MB。
- 未知项：源视频编码、是否有音轨、关键帧密度均未知，运行时用 ffprobe 探测。TBD：HDR 源按 SDR（BT.709）输出，不承诺保留 HDR。

## 需求目标

- 一次运行同时产出：压缩后的 MP4 + 关键帧预览 GIF（严格小于 15MB）。
- GIF 从源视频的关键帧时间戳中均匀选取 12-16 帧；关键帧不足时回退为按时间均匀取样；每帧最宽 960px、保持宽高比，并叠加时间戳。
- GIF 循环播放，每帧约 1.5 秒，最高 256 色。若超过 15MB，自动降低宽度/颜色数/帧数重试，直到满足；最终报告中明确 GIF 大小与“是否小于 15MB”。
- 压缩结果仍可播放/下载；报告准确列出压缩前后统计、编码参数，以及 GIF 路径、字节数、宽高、帧数、时长。
- 本地 pytest 通过；运行时只要求 `ffmpeg`、`ffprobe` 和 Pillow，不调用付费 API。

## 需求范围

| module | requirement | description | priority |
| --- | --- | --- | --- |
| 输入 | 单视频上传 | 支持 mp4/mov/m4v/mkv/webm/avi/mts/m2ts/3gp，单文件 ≤2GB；校验扩展名、容器魔数、非空；拒绝多文件 | High |
| 输入 | 压缩档位 | 文本可为空（默认 balanced），支持 maximum/balanced/quality，也支持 JSON 覆盖 width/fps/crf/codec/audio_bitrate/start_seconds/duration_seconds | High |
| 计划 | ffprobe 探测 | 读取显示宽高、旋转、帧率、时长、视频/音频编码、码率、音轨；计算目标长边、目标帧率、CRF、音频码率 | High |
| 压缩 | FFmpeg 转码 | 按计划执行 HEVC/H.264 + AAC，yuv420p、BT.709、faststart；支持 trim；正确处理 rotation | High |
| 验收 | 输出校验与重试 | ffprobe 校验输出；输出未变小时提高 CRF 重试一次；仍不减小则如实报告 | High |
| GIF | 关键帧预览 | 提取关键帧并均匀取样 12-16 帧；缩放到 ≤960px、叠加时间戳、循环 GIF、每帧约 1.5s；严格 <15MB，超限自动降级重试 | High |
| 报告 | 压缩与 GIF 结果 | 返回 video card、GIF 路径/大小/宽高/帧数/时长，以及压缩前后统计和中文报告 | High |

## 功能详细说明

**最小产品流程**：上传单个视频 → 提交档位（可留空）→ 自动探测并生成压缩计划 → FFmpeg 压缩并验收 → 从源视频提取关键帧并合成 <15MB 的 GIF → 输出压缩视频、GIF 与完整报告。

**最小交互流程**：主路径：先提交 `VideoInput` 文件与 `CompressionSettings` 文本；`CompressionPlan` 自动运行；`CompressVideo` 自动压缩并校验；`KeyframeGif` 自动合成 GIF；`CompressionResult` 返回视频卡与 GIF 信息。错误路径：非视频/空文件/超大文件、非法档位或覆盖项、ffmpeg/ffprobe 缺失、输出无法解码、GIF 无法压到 15MB 以下时，节点抛出带原因和修复建议的 `ValueError`/`RuntimeError`，会话等待用户修正后重试。

**压缩规则**：maximum = HEVC CRF 32、长边 ≤1440、fps ≤10、音频 ≤64k；balanced = HEVC CRF 30、长边 ≤1920、fps ≤24、音频 ≤96k；quality = HEVC CRF 26、长边 ≤2560、fps ≤30、音频 ≤128k。覆盖项优先于档位；width 表示长边像素；codec 仅接受 hevc/h264；start_seconds ≥0 且小于时长，duration_seconds >0。目标尺寸按显示方向的长边计算，宽高取偶数，不放大、不升帧。输出容器固定 MP4。

**GIF 规则**：GIF 上限按 15 × 1024 × 1024 字节严格校验。默认 12 帧、宽 ≤960、256 色、每帧 1.5s；帧数优先 12-16 帧。合成时按“先降宽度、再降颜色、最后降帧数”的顺序迭代；每轮保存后读取真实文件大小，低于上限即停止。时间戳叠加在每帧左上角，使用可读的等宽/无衬线字体回退。GIF 从源视频取帧，避免压缩视频本身的关键帧稀疏问题。

### 节点设计表

| node id | meta_node_kind | ext_data.type | purpose | depends |
| --- | --- | --- | --- | --- |
| VideoInput | WorkflowFileNode | user_file_input | 接收单个视频，校验格式/大小/魔数并保存到 MediaSpace；输出 video_path、文件名、字节数、容器格式 | - |
| CompressionSettings | WorkflowStepNode | user_input | 接收可空文本：档位关键字或 JSON 覆盖项；规范化并校验为 settings 字典 | - |
| CompressionPlan | WorkflowStepNode | none | 用 ffprobe 探测视频/音频/旋转/时长；合并 settings，计算目标宽高、fps、CRF、音频码率与 trim，输出 plan 和 before 元数据 | VideoInput, CompressionSettings |
| CompressVideo | WorkflowStepNode | none | 按 plan 执行 FFmpeg，必要时提高 CRF 重试一次；用 ffprobe 验证输出并返回视频资产、实际参数、after 元数据、retried | VideoInput, CompressionPlan |
| KeyframeGif | WorkflowStepNode | none | 从源视频提取关键帧，均匀取样 12-16 帧并叠加时间戳，合成循环 GIF；严格 <15MB，超限自动降宽/降色/降帧重试；输出 gif_path、字节数、宽高、帧数、时长 | CompressVideo |
| CompressionResult | WorkflowStepNode | none | 汇总 before/after、实际参数和 GIF 信息，输出最终 video card、GIF 路径/大小、中文报告 | CompressVideo, CompressionPlan, KeyframeGif |

**输入字段说明**：`CompressionSettings` 为单字符串（可为空）；示例：`maximum`，或 `{"mode":"balanced","width":1600,"fps":12,"crf":31,"codec":"hevc","audio_bitrate":"96k"}`。`VideoInput` 为单文件。其余节点为自动节点，无直接输入。
