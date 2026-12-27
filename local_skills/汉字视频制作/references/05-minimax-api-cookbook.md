# 05 · MiniMax API 实测手册：H3 视频 / H3-Image / TTS

> 实测日期：2026-12-21；区域：US。价格与规格随时可能变化，**调用前以官方文档/账单为准**。本 Skill 的 `scripts/minimax_*.py` 已封装下列逻辑，默认 **不打印 key、不把请求体/Base64 写入日志**。官方文档：<https://platform.minimax.io/docs/>。

> **默认不调用本手册的付费接口（v1.5.0）：** 单字入口不询问 key，也不启用 MiniMax/H3；没有**用户明确要求**及有效区域凭据时，跳过整个 H3/H3-Image/额外 TTS 分支，只做 180 s 正片。仅当用户明确要求后，才在本机 `.env`/环境变量确认 **国际版（US）** 或 **中国版（CN）** 的有效 key；不要让用户把明文 key 发到聊天、提示词或日志，只记录“已配置 + 版本”。区域不明就不启用，不默认按 US 调用。
>
> | 版本 | API base | 环境变量 | 脚本参数 |
> |---|---|---|---|
> | 国际版（US） | `https://api.minimax.io` | `MINIMAX_API_KEY_US` | `--region us` |
> | 中国版（CN） | `https://api.minimaxi.com` | `MINIMAX_API_KEY_CN` | `--region cn` |
>
> Key 与版本必须匹配，**不可混用**；混用会返回 `2049 invalid api key`（实测）。下文端点和实测默认按国际版/US 记录；中国版当前仅 TTS 经本包实测，H3/H3-Image 的模型、参数和可用性以中国版官方文档/控制台为准。

## 0. 端点/区域速查

| 能力 | US base | 认证 | 实测 |
|---|---|---|---|
| 视频 v2 生成/查询 | `https://api.minimax.io/v2/video_generation`；`GET /v2/query/video_generation/{task_id}` | `Authorization: Bearer $MINIMAX_API_KEY_US` | 可用（H3） |
| 图片 H3-Image | `POST https://api.minimax.io/v1/images/generations`（文生图）；`POST /v1/images/edits`（参考图编辑） | US key | 可用 |
| 语音 T2A v2 | `POST https://api.minimax.io/v1/t2a_v2` | US key | 可用（`speech-2.8-hd`） |
| 声线目录 | `POST https://api.minimax.io/v1/get_voice`，`{"voice_type":"all"}` | US key | 可用，332 个系统声线 |
| CN base | `https://api.minimaxi.com`（CN key） | `MINIMAX_API_KEY_CN` | TTS 已验证；H3 建议按官方 CN 文档 |

- **区域与 key 必须匹配，并先向用户确认版本**。US key 用 `api.minimax.io` / `MINIMAX_API_KEY_US` / `--region us`；CN key 用 `api.minimaxi.com` / `MINIMAX_API_KEY_CN` / `--region cn`。交叉使用会返回 `2049 invalid api key`（实测）；不要默认把用户 key 当 US。`api-uw.minimax.io` 曾返回 404，不要用。
- 所有 key 由用户填入本机 `.env` 或环境变量，只从那里读取；`env.py` 不打印值。不要让 agent 在命令/日志/聊天里索要或回显 key 明文。没有 MiniMax key 时按开头说明跳过国风开场，不调用本节接口。
- 请求超时：TTS ~120 s；图片 ~600–900 s；H3 创建 ~60–120 s、轮询 ~40 s、下载 ~600 s。
- 不要自动重试收费请求；先看 HTTP code + `base_resp` / error 信息。

## 1. MiniMax-H3 视频生成 V2（异步）

**创建**：`POST {base}/v2/video_generation`，Headers：`Authorization: Bearer KEY`，`Content-Type: application/json`。

```json
{
  "model": "MiniMax-H3",
  "content": [
    {"type": "text", "text": "…prompt…"},
    {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}, "role": "reference_image"}
  ],
  "duration": 9,
  "resolution": "2K",
  "ratio": "16:9",
  "generate_audio": true
}
```

- 模型：`MiniMax-H3`（旗舰）；还有 H3-Highspeed / H3-Lite / H3-Max / H3-Max-Turbo / H3-MG / H3-NC 等。H3-Highspeed 不支持 2K（以文档为准）。
- 输出：4–15 秒整数；`resolution` 一般 `768P` / `2K`（本文实测；部分扩展模型另支持 480P/1080P）；`ratio` 如 `16:9`、`9:16`、`1:1` 或 adaptive；`generate_audio` 默认 true；H3 原生带音频。
- 三种模式（**互斥**）：
  - 文生视频：只有 `text`；
  - 首/尾帧：`text` + `image_url`，`role` 为 `first_frame` / `last_frame`（1 张可省略 role? 文档：首帧可省略，建议写明）；
  - **参考图生视频**：`text` + `image_url` 的 `role: "reference_image"`（≤9 张；也可以参考视频/音频，共≤12 个文件；不能与首/尾帧混用）。prompt 中用 `reference image 1 (…)` / `reference image 2 (…)` 明确绑定。
- 媒体限制：单图≤30 MB，宽高 256–5760 px，宽高比 0.4–2.5；总请求体≤64 MB；支持 `data:image/...;base64,...` 或公网 URL（Base64 内联会约增加 4/3 体积）。建议把图片裁切/压缩到 1–3 MB。**请求体含图，不落盘**。
- Prompt 长度：H3-Max ≤50,000 字符；其他 H3 ≤7,000。我们实测提示词 1,600–2,900 字符效果良好。写清：时长/画幅/风格、角色绑定、设定、分秒镜头、动作、镜头、光色、声音、负向约束（无字、无水印、无鹿角等）。
- 响应：`{"task_id": "..."}`（默认 `response_format: "task"`；`flat` 为另一格式）。
- **轮询**：`GET {base}/v2/query/video_generation/{task_id}` → `{"task": {"status": "running|succeeded|failed|cancelled", ...}}`；成功时 `task.content.url` 有时效（尽快下载）；也可返回 `task.usage`。只能查最近 7 天任务。轮询间隔 10 s，可等 6–10 分钟（实测 9 s 2K 约 360–382 s；15 s 约 598 s；12 s 约 454 s）。建议超时 20–25 分钟。
- 实测原始样本：
  - 12 s/2K text-to-video：2560×1440、24 fps、294 帧、12.25 s、H.264 + AAC 32 kHz stereo、~12.2 MB；
  - 9 s/2K reference-to-video：2560×1440、24 fps、226 帧、9.417 s、~6.6–8.6 MB。
  帧率是 24 fps；最终统一缩放/转 30 fps（`fps=30` 丢/补帧）、H3 的原生元数据（含 AIGC 标签）保留在原始文件，成片需在 metadata/说明披露 AIGC。
- `usage` 示例：`{"total_seconds": 9, "input_seconds": 0, "output_seconds": 9, "input_image_count": 2, "total_tokens": 494742, "prompt_tokens": 26040, "completion_tokens": 468702}`。
- **计费**（2026-12 查询的官方价目）：H3 2K 输出 $0.13/秒；768P $0.08/秒；输入参考视频按同规格另计；参考图前 5 张/任务免费，超出按每张计（以官方为准）。9 s 2K＝$1.17；12 s＝$1.56；15 s＝$1.95。9 s 任务实测 $1.17。
- 原生音频：H3 音频 32 kHz stereo AAC，可能包含器乐/节奏/特效/意外人声；用前要 Whisper/听测；很多情况下自研配乐更可控（我们最终版未使用 H3 原生音频）。如果 `generate_audio:false`，输出静音，便于后期配乐。
- 常见错误/坑：
  - `2049 invalid api key` → key 区域不匹配。
  - 内容安全拦截/生成失败 → 改 prompt（儿童安全、无暴力恐怖、不要真人名人），不要盲目重试。
  - 上传参考图过大/格式不支持 → 用 PNG/JPG、裁切压缩到 30 MB 内；宽高比 0.4–2.5。
  - H3 难写对汉字/英文招牌 → prompt 指令“无可读文字”，后期叠加。 
  - 只要用到前几秒，就 `duration: 9` 而不是 15；视频任务按 output 秒计费。

## 2. MiniMax-H3-Image（同步）

**文生图**：`POST https://api.minimax.io/v1/images/generations`
```json
{"model":"MiniMax-H3-Image","prompt":"…","size":"2048x2048","n":1,"response_format":"url"}
```
**图片编辑/参考图**：`POST https://api.minimax.io/v1/images/edits`
```json
{"model":"MiniMax-H3-Image","prompt":"Use image 1 as the reference…","images":[{"image_url":"data:image/png;base64,..."}],"size":"2720x1536","n":1,"response_format":"url"}
```
- 规格：prompt ≤32,000 字符；输出 1–10 张；格式 jpeg/png/webp；`response_format`: `url` 或 `b64_json`；参考图 1–16 张（JPG/JPEG/PNG/WEBP/HEIC/HEIF，单图≤64 MiB，宽高 128–8192，长宽比≤4:1，总 body≤64 MiB）。不支持透明底、蒙版编辑、预览图。
- 输出尺寸：`size: "WIDTHxHEIGHT"` 或 `aspect_ratio`+`area`（`1K`/`2K`/`4K`），如 16:9 2K→2720×1536。文生图默认 prompt enhancement；需要精确控制可 `disable_prompt_enhanced: true`。 
- 实测：
  - edits（一张 610×714 国风插图 → 两个孩子 3D 卡通设定，2720×1536，jpeg）：约 13.7 s；usage 10,121 tokens（text 3,671；image 2,370；output 4,080）。
  - generations（戏台背景，2720×1536，jpeg）：约 28.6 s；usage 6,816 tokens（text 2,736；output 4,080）。
- 价格（2026-12 官方 standard）：文本输入 $2.30/M tokens；图片输入 $1.50/M；图片输出 $3.80/M；具体每张以账单为准（示例约 $0.02–$0.03/张）。
- 重要经验： 
  - 让模型“只取参考图中的 N 个角色、不含其他人/父母”时，prompt 要重复说明 **ONLY … do NOT include …**；生成后必须目视检查人数/服装/手脚。
  - 生成多角色合影后，可按角色裁切成独立参考图（H3 reference-to-video 每张一个角色最稳）。
  - 背景图要求“empty, no puppets, no figures, no writing”，便于自研 VFX 叠加。
  - 生成图片 URL 24 h 过期，立刻下载；原始 prompt/usage 记录在有 log 的 JSON（不要包含图片 base64）。

## 3. MiniMax TTS（可选，同步 `t2a_v2`）

- **主旁白默认不用 MiniMax TTS**：全片主要声音用 **DeepSeek TTS `stella` 女声**（KFW `text_to_speech`，`voice_id: "stella"`；独立环境 `POST https://api.deepseek.com/v1/tools/tts` + `DEEPSEEK_API_KEY`）。DeepSeek TTS 不支持 speed/pitch/emotion，也不返回逐字时间戳；按句合成，用标点拆句并用实测时长对齐，精确关键词时间用 ASR/forced alignment 实测。本节仅在用户提供有效 MiniMax key 且需要**额外 MiniMax 声线**时使用；没有 key 不影响 DeepSeek 主旁白。
- 端点：`POST https://api.minimax.io/v1/t2a_v2`；模型 `speech-2.8-hd`。
- 典型 body：
```json
{
  "model":"speech-2.8-hd",
  "text":"月夜，古戏台的灯忽然亮了。",
  "stream":false,
  "language_boost":"Chinese",
  "output_format":"hex",
  "voice_setting":{"voice_id":"Chinese (Mandarin)_Warm_Bestie","speed":1.06,"vol":1.0,"pitch":0,"emotion":"fluent"},
  "audio_setting":{"sample_rate":44100,"bitrate":256000,"format":"mp3","channel":1},
  "subtitle_enable":true,"subtitle_type":"word","text_normalization_mode":"quality"
}
```
- 响应：`data.audio` 为 hex 字符串（也支持 url 输出，视文档），`data.subtitle_file` 返回逐字 JSON 的 URL（有时效，立即下载）；`extra_info.audio_length` 是**毫秒**；`base_resp.status_code == 0` 表示成功。
- 逐字时间戳单位 ms；`pronounce_text` 可以帮你发现多音字/读错（例：匚→“芳”，矢→“矢”）。 
- 可选声线（英文 voice_id 必须精确；MiniMax 未提供 key 时以下都不可用）：
  - `Chinese (Mandarin)_Warm_Bestie`：温暖亲切成年女声（可选的额外女声；不是主旁白默认）；
  - `Chinese (Mandarin)_ExplorativeGirl`：好奇女孩（小问/yī）；
  - `Chinese (Mandarin)_Mature_Woman`、`Wise_Women`、`News_Anchor`、`Lyrical_Voice` 等；可 `get_voice` 查看 332 个声线的英文描述。
  - `Chinese (Mandarin)_Radio_Host`：成年男声，历史 V6 用过；现在只作历史案例或用户明确指定男声时使用，**不是主旁白首选/默认**。
- 停顿/重音：`<#0.15#>`、`<#0.12#>` 插在 `text` 里（不要放字幕里）。逗号/破折号常带来 0.4–0.8 s 停顿；要收紧节奏时删标点/调 speed（1.04–1.10 比较自然）。 
- 多角色/情绪：同一角色必须固定 voice_id/pitch/emotion；句子可以拆成短 clip 以便精确对齐（前句 clip 的静音尾巴常可和新 clip 重叠）。 
- 时间预算：`extra_info.audio_length` 含首尾静音；字幕/对齐用逐字 `time_begin/time_end`（相对 clip 起始）。 
- 初次用某声线/生僻字，先做一条 1–2 句试读并检查 pronounce_text 与听感（我们无法听时可检查时长、F0/能量和转写）；再批量。 
- 成本很小但仍有计费：按字符计费（以官方为准）；试音/重试也记录数量。 
- DeepSeek TTS（当前默认主路径）：`POST https://api.deepseek.com/v1/tools/tts`；KFW 直接调 `text_to_speech`。可选 `voice_id`：`stella`（女声，主旁白用）与 `tide`（男声，只在明确需要引文/男声角色时用）。KFW 工具每次最多 10,000 计费字符（汉字计 2），只返回总时长、无逐字时间戳；不传 MiniMax 的 `speed/pitch/emotion` 或 `<#…#>` 标签。
- 文字转写/质检：DeepSeek `/v1/tools/asr` 或本地 faster-whisper（需额外安装）可转写旁白/成片，检查错读、缺句、混入 H3 音频；Whisper 对纯音乐常幻觉“字幕by索兰娅”，不要当真。

## 4. 外部接口最小实践模板

见 `scripts/minimax_h3_video.py`、`scripts/minimax_image.py`、`scripts/minimax_tts.py`。建议：
- 每次生成把：任务 ID、请求模型/参数（不含 key/base64）、HTTP 状态、response 摘要、usage、耗时、输出文件路径 写入 `logs/<take>_state.json`；不要写完整响应中的临时 URL（有效期内可能泄密）或 Base64。
- 失败的调用不要自动循环重试；打印错误内容摘要（≤1–2 KB）足够定位。
- 用官方文档核对模型名/参数变化：`https://platform.minimax.io/docs/guides/video-generation.md`、`.../api-reference/video-generation-v2-create.md`、`.../api-reference/video-generation-v2-query.md`、`.../guides/image-generation.md`、`.../api-reference/image-generation-t2i.md`、`.../api-reference/image-generation-i2i.md`、`.../pricing/overview.md`。
