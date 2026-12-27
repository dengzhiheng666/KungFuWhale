# 11 · 故障排查与返工手册

> 所有条目来自 6 轮重做中的真实踩坑；遇到问题先定位“哪个 Gate 失败”，不要重做全部。

## 1. 用户说“重做/很无聊/没联系/不严谨”

**默认整体风格验收：神秘、有趣、严谨。** 用户说“无聊/不够吸引人”→先补悬疑问题、可视化谜题、反差或小问节拍，而不是加无关特效；说“不够神秘”→强化档案/线索/留白/深青金色灯光与克制配乐，但不制造假谜团或恐怖；说“不严谨”→回到原始来源、claims 与措辞/标签，不用剧情压过证据。三者冲突时严谨优先，有趣与神秘都要建立在真实证据边界内。

按顺序做：
1. **复述并拆解用户不满意的具体点**；用 `ask_user_question` 最多给出 2–3 个可选方向，不要一口气问十个问题；用户说“ask me if unclear”。如果用户已经明确（如“去掉鹿角/换国风/更严谨”），先照做，不要多问。
2. **只留最终版（v1.23.0）**：重做/返修时在 `build/`、`logs/` 留对照证据，完成后删除 `deliverables/` 里被替换的旧成片/旧封面/旧 SRT/旧文档（不再保留旧版文件）。
3. **逐点给证据**：新成片回应用户每一条（在报告/最终回复开头列“逐条回应”）。 
4. **只改核心变量**：若用户说“不喜欢故事”就换故事；若只说“配音无聊”，只升级声音，不要连带换角色。 
5. **不要拿“模型随机性”当借口**：能控的（字、字幕、节奏、角色绑定、镜位、负向约束）必须自己控。

本项目的返工顺序（教训）：
- “声音像 TTS” → 重新试音/换 `speech-2.8-hd` 声线/角色 + 真实逐字对齐（不是只调音量）。
- “不真实/不像真实照片”+“儿童要有童趣” → 从真人感转向 3D 卡通（H3-Image + H3）；用户不喜欢“小鹿角亮起”与主题无关 → 删除整段，而不是修片段。
- “换国风（按上传插图）、更严谨的匣+箭→医” → H3-Image 改角色 + H3 戏台镜头 + 严格笔画 VFX；再检查 H3 原生音轨/字幕是否错位。 

## 2. 常见技术问题

| 问题 | 诊断 | 解决 |
|---|---|---|
| 单字入口没有 MiniMax Key / 不想做可选片头 | v1.5.0 默认就关闭 MiniMax/H3；H3 动漫片头只是需用户明确 opt-in 的可选增强 | **不要询问，也不调用 `minimax_*.py`**；跳过可选片头，直接做 180.0 s 正片（HTML/CSS/Canvas 冷开场；5400 帧、7 章节），主旁白仍用 DeepSeek Stella 女声。仅用户明确要求且已有有效区域凭据时才启用可选分支 |
| 用户只发来一个字，Agent 却停在问 Brief/风格/Key | 沿用旧版“先问 6 件事”或把 Gate 当人工审批 | 按 `SKILL.md §0`、`references/00`：单字就是完整输入；用默认值立即 `init` → `load_skill("考据型资料页制作")` → 同一 `P` 自动做到成片，不再提问 |
| 两个汉字并行时渲染报端口占用 / 帧写进别的项目 / 文件变更串台 | 旧版固定 9390 端口/共享 profile；文件变更列表是进程全局；两个会话共用根目录 | v1.5.0 已改：渲染器自动空闲端口 + 本字 `.runtime` 随机 profile；文件变更 `ContextVar` 隔离；每字 `P=W/<汉字>/` 且 `visual_test` 传本字 `output_dir`。不要手动指定共享 `--port`/`--profile-dir`，不要并行写同一个字，不要用全工作目录恢复点 |
| v1.18.0 5400+ 帧渲染变慢/报错/帧有细微变化 | 默认多 worker 并行优先 NVIDIA 5080，失败会自动补帧并回退 Intel；全局16 worker满则排队；强制5080有极小抗锯齿差异（肉眼看不出） | 看 `--report`：`status:"ok"`、`finalGpuMode`、`fallbackUsed`、`queueWaitMs`、`attempts[].failedWorkers`；等待全局槽即可，不要设 `--workers >16`，也不要手动共享 `--port/--profile-dir`（手动项仅 `--workers 1`）；如必须逐字节一致，显式 `--gpu intel`，别把 hash 不等当故障。详见 `references/07` §4 |
| `hanzi_project.py init` 报“需要且只需要一个汉字”/状态损坏/目录是文件 | 输入了词组、英文或标点；`char` 与 `.hanzi/project.json` 不符；同名文件占了目录 | 不合法输入才请用户重发**一个**汉字；已有状态下不要删除覆盖，先读 `.hanzi/project.json` 检查；同名普通文件/符号链接要报告用户，不要写外部路径 |
| 模型生成的中文/招牌错字 | 视频/图片模型不做精确汉字 | prompt 加 `no readable text/logos/watermarks`；文字全部后期；不让模型写题目卡 |
| H3 人物一致性飘移/多手多指/多人物 | 参考图太小/太多角色、prompt 未绑定、9 s 镜头过多动作 | 裁清角色单图（每张一个角色）；prompt 写 `Use reference image 1 (...) reference image 2 (...)`；减少角色动作/镜头；一次只改一个变量；抽帧检查，必要时重生成 |
| 出现不要的道具（鹿角等） | 负向约束不够明确 | prompt 写 `NO antler hats/antlers/antler glow`、并描述宝宝“bald head, no headwear”；抽帧核对；仍出现就重生成 |
| H3 进度很慢 | 2K 9 s 实测约 6–8 分钟；排队可能更久 | 10 s 轮询、上限 20–25 min；轮询期间不要重复提交；成功立即下载（URL 会过期） |
| `2049 invalid api key` | 区域/key 不匹配（国际版与中国版混用） | 先确认用户 key 属于哪版：US key→api.minimax.io / `MINIMAX_API_KEY_US` / `--region us`；CN key→api.minimaxi.com / `MINIMAX_API_KEY_CN` / `--region cn`；检查 `.env` 是否被引号/空格污染（不要输出 key） |
| 主旁白或某句配音被误设为男声 | 可能沿用了历史 MiniMax `Radio_Host` 或 DeepSeek `tide` | 默认主旁白必须是 **DeepSeek TTS `stella` 女声**（KFW `text_to_speech`，`voice_id: "stella"`）；重新合成该句并核对返回的 `voice_id`，不要用 `tide`（男声）代替主旁白 |
| DeepSeek TTS 错读/节奏不合适 | DeepSeek TTS 不支持 speed/pitch/emotion，也没有 `pronounce_text` 或逐字时间戳；`<#…#>` 是 MiniMax 语法 | 用普通中文标点、短句或拆句控制停顿（不要传 `<#…#>`）；逐句审听多音字（ASR 仅辅助）；读错立即自动改写 TTS 文本/换无歧义同义词/拆句并重录，最多 3 次，复核通过才算完成；字幕保持原字；用实测音频时长排时间轴 |
| 多音字读错（如「中」zhōng/zhòng 混读） | 只看 ASR 文本或漏审；同一汉字的不同读音可能被转写成同一个字，不能据此判定读对 | 按 `templates/voice/pronunciation-audit.template.csv` 逐句登记预期读音并审听；发现错误立即自动只重录该句：先改写 TTS 文本的上下文/同义明确词或拆句，必要时用同音字提示（字幕不改），每次重录后再听审；最多 3 次，最终表无 `pending/wrong/failed` 才能交付 |
| 可选 MiniMax TTS 把生僻字读错 | 模型不认识字/多音 | 查看 `pronounce_text`；改写同义词或加注音/用同音字试读；「匚」正确读“芳”可以放心用；最终字幕保持原字 |
| 可选 MiniMax TTS 节奏太长/停顿多 | 标点/破折号/`<#…>` 停顿 | 删多余停顿或分句重录；速度保持 1.04–1.10 自然；每句单独文件 
| 背景音乐刺耳、尖、刮耳或抢旁白 | 高音区过密、`guzheng(bright)` 过高、箫/笛音量/数量超过古筝，或音乐增益过高；仍沿用旧版鼓点/钟琴/沙锤更会抢戏 | 默认改为古筝主奏、清雅有韵味：`guzheng()` 承担主旋律/滚奏/刮奏/滑音/泛音，`xiao()/dizi()` 只少量点缀；不用鼓点、钟琴、沙锤、噪声 riser、重 pad。降低高音密度、`bright` 与总增益，增加中低音滚奏与句尾留白，降低音符密度/拨片 Attack（`bright` 0.38–0.46）；**配乐预混 RMS 0.018–0.022（默认 0.020），旁白 duck −8~−10 dB（默认 −9），有效 RMS 约 0.008–0.014**；宁轻勿抢。若仍硬/大，继续降 premix 至 0.016 或 duck 至 −10；详见 `references/06` §4 |
| 配乐仍太响、盖过主配音（v1.6.1 后再次反馈） | premix 0.034/duck −7 仍太响；改完补丁还得实测，不用主观猜 | v1.8.0：premix `.020`、duck `−9 dB`，有效配乐 RMS **0.0113**（较 v3 的 0.0211 再降约 5.4 dB、较 v2 0.0445 降约 12 dB）；仍大则 `.016/−10 dB`；配乐只做很轻底色 |
| 音效太小、提示音/翻纸/盖章听不见 | 旧 SFX 总线 ×0.95 在压低音乐后反而更被旁白盖住 | v1.8.0：`sfx_gain=2.8`（比旧 ×0.95 提高约 +9.4 dB），有效 SFX RMS 约 0.0074；逐项试听 pop/ding/paper/stamp/gavel/whoosh/thump，在旁白下要清楚但不刺耳、不盖人声；配置见 `mix_config.template.json` |
| 引文卡跑位、卡片里的拼音/解释和正文重叠 | 常见根因：`class="abs quote"` 中 `.quote{position:relative}` 后写覆盖 `.abs{position:absolute}`，卡片进入普通流被前面隐藏块推下；下方 absolute 提示仍停在原位置 → 叠字 | v1.7.0 跑 `check_stage_layout.mjs`：应报 `abs-position-overridden` + `text-overlap`；CSS 改为 `.quote:not(.abs){position:relative}`（abs 卡保持绝对定位），用 `stage_checks.json` 的 `box` 锁住引文卡与提示区坐标；门禁绿后才全量重渲染 |
| 结案/数据卡的金色高亮框在左侧或向下堆叠，不套当前卡 | 高亮框只写了 inline `left/top/width/height`，但元素 computed `position:static`，left/top 被忽略，static 框按文档流叠在下方或留在左侧 | 给框加 `abs`/`position:absolute`，与目标卡共享父级、left/top/宽高与变换；每张卡/框加 `data-card-index`/`data-glow-index` 并在 `stage_checks.json` 写 `align`。`check_stage_layout.mjs` 会报 `inline-offset-ignored`/`rule-align-mismatch` 并阻断 |
| HTML 里看起来没错，为什么成片仍有重叠/错位 | 只读源码/属性，不看 computed style；只抽查截图缩略图；只修一帧或没重渲染；重新编码了旧帧；门禁结果没入交付 | 只信 computed layout：先跑自动门禁（每个 cue 中位稳定时间+所有高亮状态），失败自动修 CSS/DOM 到 `errors:[]`；再全量渲染、编码、封装、重跑 `qa_video.py`；归档旧版、报告与修复前后截图留 `logs/stage_layout_*` |
| 笔顺卡里的字上下颠倒 / 笔画是空心描边（v1.17.0 宸复盘） | Makemeahanzi 数据 y 向上未翻转（漏 `<g transform="scale(1,-1) translate(0,-900)">`）；或 CSS `#stroke-svg path{fill:none;stroke:#0c2725;stroke-width:54}` 用粗描边画轮廓 | 用 `templates/stroke-writer/` 组件（强制翻转 + 实心轮廓 + median 遮罩逐笔书写）；跑 `scripts/check_stroke_glyph.mjs`（`glyph-flipped` / `hollow-fill-none` 即失败）；修后重渲染整段笔顺可见帧→encode→prepend_intro→qa_video；详见 `references/17-stroke-glyph-gate.md` |
| 配乐听起来像合成器/不够有韵味 | 只堆等间隔拨弦、没有旋律和古筝演奏法；或由旧 `pluck/glock/synth` 编曲 | 使用 v1.6.0 `guzheng()` 的滑音/吟揉/泛音/短刮奏，先写可哼唱的五声旋律与呼吸留白，再用滚奏和弦托底；每个汉字重新作曲，不照搬模板。输出 `audio/music/body_music.wav` 后按 `mix_audio` 重混 |
| 旁白比画面快/慢 2–3 秒 | 先画面后配音，或把估算/历史时间当成实测 | 用每句实测时长重排画面与字幕；若用可选 MiniMax 逐字时间戳，比较 `word.time_begin/1000 + start` 与画面事件；DeepSeek 路径用 ASR/forced alignment 复测，拿不到可靠数据就退回句级同步并写明，不靠肉眼凑
| 字幕与语音错位 | 忘了整句偏移/剪辑时遗漏字幕 | 从最终 cue 表重新生成；`build_srt.py --shift`；检查首末条时间 
| 字幕压到人物/字形 | 底部安全区没留 | 底部 74 px 安全线；主体避让字幕带；缩字号/换双行；加 scrim；抽帧检查 
| 文本渲染成豆腐块/回退丑字 | 字体未加载/缺字形 | `document.fonts.load/ready`；自托管 Noto；确认页面实际字体；不要用只有英文的数字字体排中文 |
| 透明 PNG / filter 卡死 | Chrome 截图透明背景+复杂滤镜挂起 | 用不透明黑/底色 JPEG + Pillow screen 合成；离屏预渲染；去掉实时 blur 
| FFMpeg screen 偏色 | RGB/YUV 矩阵错 | 不用 ffmpeg screen；用 ImageChops.screen 混合帧，再编码 
| 拼接后时长少/多帧 | 帧率不一（H3 24 fps → 30） | 输入显式 `fps=30`，`-frames:v N`；concat 前用 ffprobe 校验每段；最后 count_frames 总帧数 
| 视频/音频总长不等 | 片头/正片/静音轨长度不匹配 | 每段精确到帧；音频 apad/atrim 到 exact；封装 `-t` 
| 开始几帧黑屏/字幕闪 | 页面初始状态不对、字体未 ready | 设 t=0 初始画面；等待 promise 与两帧 RAF；不要把片头黑底卡当首帧 
| 开头/结尾声画不同步/双音乐 | H3 原生音轨被混入 | 不用 H3 音频；若用先 ASR 检查；用自研总分轨 
| 响度不达标/动态被压坏 | 没做两遍 loudnorm/TP 超限 | 两遍 loudnorm（见 06）；ebur128 复测；片头/正片目标差≤0.3 LUFS 
| 部署到其他电脑后路径报错 | 硬编码 `D:\test2`/字体/Chrome | 用脚本参数/相对路径/环境变量；CHROME_PATH/FFMPEG_PATH；不要复制个人目录结构 

## 3. 事实/内容返工

- 用户或审稿人质疑史实：先停，查原始来源，更新 `claims.csv`，再改脚本/字幕/画面；不要只在旁白里加免责声明掩盖。
- 混淆“现代字形拆解=字源”：在说明与旁白中分开；用“字形上可拆作/传统解释/一种说法”。 
- 多音字/古音：只在必要处讲；不确定的读音不写死；角色名/书名按权威读法。 
- 引文核对：逐字对照权威版本，标版本/卷次；不要从二手科普复制。 

## 4. 检查工序（定位问题的最短路径）

1. **成片卡顿/闪**：抽 0.5s 联系表，定位到帧 → 查 stage 该 t 的 setTime；检查转场叠化帧。 
2. **音画不同步**：看实测 VO 起止（可选 MiniMax 逐字时间戳或 DeepSeek 的 ASR/forced alignment）→ 对比 VFX 时间常数/overlay JS；先别改画面，先算差值；没有逐字证据时只排查句级偏移。 
3. **角色/风格不像**：看 H3-Image 设定图 vs 裁切参考 vs H3 prompt 绑定；通常是参考图裁切或 prompt 里角色描述不够。 
4. **字幕错位/漏字**：看 SRT 最后生成时间 vs timeline cues；重建 SRT；不要在 MP4 里手动烧字修补外挂 SRT。 
5. **成片颜色变紫/灰**：查 screen 混合是否在 ffmpeg；改 Pillow。 
6. **文件过大/上传失败**：q96 JPEG 帧太大 → CRF 调 16–18 或中间 q92；图片参考裁切压缩；但保持 1080p 清晰度。 

## 5. 版本与沟通

- 交付时明确说最终版（如“v6 国风皮影版”）；v1.23.0 起 `deliverables/` 只留最终版，旧版文件不保留（历史对照放 `logs/`）。
- 最终回复先给用户最关心的 4 点结果，再给链接/规格/费用；不要只丢一份说明让用户自己找。 
- 不要过度道歉/自我否定；展示可验证的改动与数据。 
- 对“最后一个版本非常好”的反馈：记录最终采用版本、冻结其配置/参数/哈希，再把可复用部分提炼为模板/Skill（本文件即由此而来）。
