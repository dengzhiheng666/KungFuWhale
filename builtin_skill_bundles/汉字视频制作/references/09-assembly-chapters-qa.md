# 09 · 编码、拼接、章节、字幕与 QA

> 从 5400 帧静帧到一条能交付的 MP4：这里的目标是“可预期、可复现、可实测”。

> **路径（v1.5.0）**：下文所有相对路径均相对本字项目 `P = W/<汉字>/`。KFW 的 `run_command` cwd 是 `W`，所以实际命令必须写成 `<汉字>/video/frames/...` 等带前缀的路径，或在同一条命令临时 `cd` 到 `P`；不要写到 `W` 根目录。`qa_video.py` 等脚本从只读技能目录 `S` 调用。并行时各字在自己的 `P` 内独立编码/QA，渲染器自动端口；详细规则见 `references/00-single-input-and-parallel.md`。

## 1. 规格目标

| 项 | 值 |
|---|---|
| 画幅/帧率 | 1920×1080，30/1 fps（恒定帧率） |
| 视频编码 | H.264 High@L4.2，yuv420p，CRF 15，`preset medium`，GOP 60，`-movflags +faststart` |
| 音频 | AAC-LC，48 kHz，stereo，256 kbps；母带 24-bit/48k WAV |
| 时长 | 180.000 s 正片；可选 10–15 s 片头；完整 = 二者精确相加（如 195.000 s） |
| 帧数 | 时长×30，需 `ffprobe -count_frames` 一致 |
| 响度 | 完整版约 −14.6 LUFS；独立片头 −14.5 LUFS；TP ≤ −1 dBFS（可放宽到 −0.7 测量浮动并记录） |
| 章节 | 片头 1 章 + 正片 7 章（或按项目），`;FFMETADATA1` |
| 字幕 | SRT UTF-8，无重叠无越界；正片全部 + 片头时长 |
| 元数据 | title、artist、comment（AIGC/授权/来源说明） |

## 2. 静帧 → 视频（每个部分单独做）

```powershell
ffmpeg -y -framerate 30 -start_number 0 -i frames/f_%04d.jpg -frames:v 5400 `
  -an -c:v libx264 -preset medium -crf 15 -profile:v high -level 4.2 -pix_fmt yuv420p `
  -g 60 -keyint_min 60 -sc_threshold 0 -movflags +faststart silent.mp4
```
- JPEG 输入一律显式 `-framerate 30`；用 `-frames:v` 防止目录中多/少一帧引起时长漂移；`-sc_threshold 0` 稳定关键帧间距，便于后续复制拼接。 
- 任何带 alpha 的素材在合成前扁平化到正确底色；交付视频为 yuv420p，不支持 alpha。 
- 素材若为 24fps（H3 原始），用 `fps=30,scale=1920:1080:flags=lanczos` 转成 30fps，显式 `-frames:v`（如只用 168 帧）；在说明里写清原片/用到的段。

## 3. 视频流拼接（不重编码正片）

`concat_list.txt` 中每行 `file 'D:/abs/path/intro_silent.mp4'`（正斜杠，文件路径含单引号需转义）；或列表放同目录使用相对路径。执行：
```powershell
ffmpeg -y -f concat -safe 0 -i concat_list.txt -c copy -an full_silent.mp4
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=nb_read_frames,avg_frame_rate,width,height,duration -of default=nw=1 full_silent.mp4
```
- **前提**：各段编码参数一致（h264 High@4.2、yuv420p、30fps、1920×1080、时间基/关键帧条件）。若参数不同，先统一重编码片头/正片，再 concat copy。 
- 验证总帧数 = 两段帧数之和（如 168+201+...=5850 帧 → 195.000 s）。 
- 优先“先分别做静音视频、再拼、再加音轨”；不要在拼接时同时重编码。

## 4. 音轨拼接与封装

```powershell
# 母带：片头+正片 PCM WAV
ffmpeg -y -i intro_mix.wav -i body_mix.wav -filter_complex `
 "[0:a]atrim=0:15,asetpts=PTS-STARTPTS[a];[1:a]atrim=0:180,asetpts=PTS-STARTPTS[b];[a][b]concat=n=2:v=0:a=1[out]" `
 -map "[out]" -ar 48000 -ac 2 -c:a pcm_s24le full_mix.wav
# 一次封装：视频/音频 + 章节/metadata
ffmpeg -y -i full_silent.mp4 -i full_mix.wav -i chapters.ffmeta `
 -map 0:v:0 -map 1:a:0 -map_metadata 2 -map_chapters 2 `
 -c:v copy -c:a aac -b:a 256k -ar 48000 -ac 2 -t 195.0 -movflags +faststart final.mp4
```
- 用 `-t` 设为精确总时长（多帧/长音轨截断）；不要依赖容器自动时长。
- 章节文件（ffmetadata）示例：
```
;FFMETADATA1
title=…
artist=…
[CHAPTER]
TIMEBASE=1/1000
START=0
END=15000
title=国风皮影开场｜藏箭袋化字
```
正片章节 start/end 用毫秒整数（如 `15000` 到 `30598`）。`map_metadata 2` 会把章节文件的 title/artist/comment 带入；确认最终 `ffprobe -show_format -show_chapters` 正常。 
- **独立开场**与**完整版**分别封装；独立开场不写正片章节。 
- 旧版不覆盖；新文件名体现版本（如 `_H3国风皮影开场版`）。

## 5. SRT：规则与位移

- 开场新旁白用 cue 表生成前 5–6 条；正片 SRT 全部时间 + `intro_duration`（如 +15.000 s），文本不动。 
- 例：`00:00:16,050 → 00:00:18,097` = 原正片 `00:00:01,050 → 00:00:03,097` +15 s。 
- 用 `scripts/build_srt.py --from-srt body.srt --shift 15 --prepend intro.json --out final.srt`；它还会校验重叠/越界/条数。 
- 一条字幕两块时间不得倒置/为负；index 连续；UTF-8（不要 BOM 也行；Microsoft 播放器一般兼容 UTF-8 BOM/无 BOM）。 
- SRT 的字幕通常对应旁白整句（不是画内所有小标）；如果画内另有大字金句，不重复塞进字幕。 
- 屏幕内字幕（burned-in）与 SRT 内容要一致；关键词高亮只在画面里有，SRT 纯文本。 
- 字幕分成两行≤22 全角字/行；中文标点可留在行末，避免一小行只有 1–2 个字（widow）；不要切在词组/数字/引文中间。 
- 需要上字幕的英文/数字保持半角并确认字体不缺字；`yī/yì` 声调字符用支持 IPA/拼音的字体（Noto Sans/Serif 均支持）。 

## 6. QA 自动脚本应输出

`python scripts/qa_video.py final.mp4 --expected-duration 195 --frames 5850 --srt final.srt --json logs/qa.json`
- ffprobe：duration、size、video codec/profile/width/height/r_frame_rate/pix_fmt/nb_frames（count_frames）、audio codec/sample_rate/channels/bit_rate、chapters 数/时间/名称、tags。 
- 解码：`ffmpeg -v error -i final.mp4 -f null -` → stderr 应为空（0 错误）。 
- 响度：`ebur128=peak=true`（或 `loudnorm print_format=json`）→ integrated LUFS、true peak dBFS、LRA、threshold。 
- faststart：MP4 头部在 `moov` 在 `mdat` 之前（检查前 ~3 MB 中偏移）。 
- SRT：条数、首末时间、重叠、时长>0、最大结束 ≤视频时长。 
- 期望值比对：duration±0.05、frames 精确、width/height/fps/pix_fmt、chapters 数、LUFS 范围、TP≤−0.5。 

## 7. 人工验收抽帧（每次都要）

- 开头 0.5/1.4/2.6 s（角色/字幕/品牌）；每个场景转场前后各 1 帧；每场首尾 cue；每个关键词出现帧；片名入场/停留/淡出；片尾接正片。 
- 抽帧方法：`ffmpeg -ss t -i final.mp4 -frames:v 1 -q:v 2 f.jpg`（`-ss` 在 `-i` 前可近似/精确；要精确到帧用 `select='eq(n,N)'`）。 
- 联系表：用 PIL 拼 3 列网格，标注 t；`read_image` 看。检查：无错字、无遮挡、无黑帧/绿帧/花屏、无未淡完就切、字幕没有压到人物/字形。 
- 对照最终 SRT 抽 1–2 条实际听/转写；检查多音字与字幕是否一致。 
- 检查文件元数据/说明：没有 key/base64/个人信息；AIGC 披露、任务号、使用段、角色授权。 
- 检查输出目录哈希清单、文件存在与大小；`present` 只展示最终交付。

## 8. 常见编码坑

| 现象 | 原因 | 修复 |
|---|---|---|
| 片头屏幕混合发紫/偏色 | FFmpeg blend=screen 在 RGB/YUV 之间矩阵错 | 在 Python 用 Pillow `ImageChops.screen` 混合 JPEG 再编码；不要用 ffmpeg 直接 screen |
| 总时长 194.967/195.033 s | 帧率换算/帧数不对 | `-framerate 30 -frames:v N` 精确；count frames；时长=帧数/30 |
| 拼接后音画不同步 | 分别重采样/各段编码参数不同；音频比视频长/短 | 视频 copy，音频统一 48k、用 `-t`；母带精确到帧 |
| 音轨响度 −19 LUFS 或削波 | 未做 loudnorm / 单遍/峰值超限 | 两遍 loudnorm，24-bit 输出，ebur128 复测 |
| 字幕提前/延后 | 忘记给正片时间码加片头时长 | 所有正片字幕整体 +片头；不要把开场字幕和正片误混编号 |
| 章节总时长少 15 s | 正片章节没加片头偏移 | 章节 start/end 整体 +15000 ms |
| 播放器黑屏/无法拖动 | 未 faststart / profile 过高 | `-movflags +faststart`，High@4.2，yuv420p |
| 快速闪烁/第一帧黑场 | 片头/转场用了未就绪的字幕/字体 | 等 fonts.ready、逐帧确定性、不要首帧空场超 0.25 s |
| 出现“字幕by索兰娅” | 音乐被 Whisper 幻觉转写 | 不要以空白/纯音乐的 ASR 作验证；用能量/频谱与耳听确认 |
