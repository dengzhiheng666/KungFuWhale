# 国风皮影开场模板（15 s，H3 + 自制 VFX）

> 这是实测被用户赞为“非常好”的 **V6 国风皮影版**开场模板：3D 软萌国风卡通（H3 生成）＋自研皮影字变 VFX＋电影旁白＋原创配乐。方法论全文见 `references/04-openings-guofeng-shadow.md` 与 `08-vfx-stroke-morph.md`。

> **默认关闭的可选模板（v1.5.0）：** 单字入口默认跳过本模板，直接做 180.0 s 正片，不询问 key。仅当用户**明确要求**国风片头且已有有效区域凭据（国际版 `https://api.minimax.io` / `MINIMAX_API_KEY_US` / `--region us`；中国版 `https://api.minimaxi.com` / `MINIMAX_API_KEY_CN` / `--region cn`）时才使用。请用户自行填本机 `.env`，不要发到聊天；两种 key 不可混用。启用后把模板复制到 `<汉字>/opening/` 再改，所有输出在该字目录内。

## 目录

```
guofeng-shadow/
├─ README.md
├─ prompts/
│  ├─ pair_characters.template.txt      # H3-Image 把授权插图/角色改成 3D 国风设定图（占位符）
│  ├─ shadow_stage_bg.template.txt      # H3-Image 空戏台背景（已实测）
│  ├─ h3_video_prompt.template.txt      # H3 reference-to-video 9s 分镜骨架（占位符）
│  └─ worked_example_v6_medical.txt     # V6「医」实际使用的完整 prompts（仅研究记录）
├─ timeline.example.json                # 15s 时间轴（H3/VFX/旁白/标题全部对齐值）
├─ storyboard.md                        # 分镜与节拍
├─ checklist.md                         # 本片头专用验收清单
└─ quiver_to_yi/                       # 可运行 worked example：箭袋→匚、五箭→矢→医
   ├─ vfx.html / shadow_vfx.js / render_vfx.mjs / assets/stage_closeup.jpg
   └─ README.md（先读：需先生成 strokes_data.js）
```

## 15 秒结构（可直接套用；换字时改造）

| 时间 | 画面 | 旁白/声音（示例「医」） |
|---|---|---|
| 0–2.75 s | H3 国风 3D 卡通：月夜古戏台；姐姐/宝宝入场（兔灯、红灯笼、花瓣） | s1 0.30：“月夜，古戏台的灯忽然亮了。” |
| 2.75–4.95 s | H3 近景：姐姐抬手指幕布、宝宝拍手 | s2 2.85：“看！皮影里的藏箭袋活了！” |
| 4.95–5.60 s | H3 背后视角：孩子们站在大纱幕前，幕布亮起 | s2 尾音；5.60 s H3→VFX（4 帧叠化） |
| 5.60–7.15 s | VFX：皮影箭袋立起；墨色漫过纱幕；`T_OPEN1` 7.15 s 皮囊展开成「匚」，皮革溶为金墨 | s3 5.767：“皮囊一展，张成「匚」；” “匚”音 7.150 s |
| 7.15–9.72 s | VFX：五支箭依次离袋，沿真实笔画中线写出「矢」五笔；9.72 s 全部完成 | s4 8.061：“五支箭一笔一画，站成「矢」；” “矢”音 9.720 s |
| 9.72–11.20 s | 平面精确「医」发亮、金尘汇聚（1.48 s 蓄势） | s5 10.395：“合成——「医」字！” “医”音 11.200 s |
| 11.20–11.86 s | 爆点：3D 金「医」按同轮廓挤出，扫光、冲击波；英雄停留 | big boom + gavel；Fmaj9 暖铺底上行 |
| 11.86–12.30 s | 淡入深青；片名卡 12.04 s 入场；12.30 s 起纯深青标题场 | s6 12.08：“一个字，两份档案。” |
| 12.04–14.88 s | 片名卡：角标→主标题→副题→底注；金尘；14.65 起淡出 | 原创国风配乐收束；13.45 warm ding |
| 14.72–15.00 s | 全画面淡黑；15.000 s 接 180 s 正片 | 音频 14.42–14.95 淡出 |

> 若只做独立开场（15 s），末帧后停止；完整版把 15.000 s 开场与 180.000 s 正片拼接为 195.000 s，见 `references/09-assembly-chapters-qa.md`。

## 制作步骤（最短路径）

1. **确认授权与角色**：只用有权限的参考素材。真人儿童必须监护人书面同意上传/发布；没有授权就用原创角色。不要上传父母/额外人物。
2. **H3-Image 角色设定**：`scripts/minimax_image.py --endpoint edits --refs your_ref.png --prompt-file prompts/pair_characters.template.txt --size 2720x1536 --name pair` → 目视检查人数/脸/服饰/手，裁出每个角色单张参考图。
3. **H3-Image 空背景**：`--endpoint generations --prompt-file prompts/shadow_stage_bg.template.txt --size 2720x1536 --name stage_bg` → 裁成 1920×1080 无人物暖金纱幕（worked example 已经带了同类背景，可直接替用）。
4. **H3 视频（一次）**：用 `prompts/h3_video_prompt.template.txt` 改成你的两角色+镜位；`scripts/minimax_h3_video.py --prompt-file prompt.txt --refs charA.png,charB.png --duration 9 --resolution 2K --ratio 16:9 --out opening/h3/take1.mp4`。等待 6–10 分钟；成功抽帧审。只取需要的部分（本片头用前 5.6 s→168 帧@30）。
   - H3 原始 24 fps→30 fps：`ffmpeg -i take1.mp4 -vf "fps=30,scale=1920:1080:flags=lanczos" -frames:v 168 -q:v 1 h3/frames/h_%04d.jpg`。
5. **准备 VFX**：按你对目标字的结构，写“物体→笔画”对应表（先读 `references/08`）。如果恰好是「医」的箭袋/五箭，可直接跑 `quiver_to_yi/` 的 worked example；否则重写映射与道具。
6. **配音**：根据时间轴与 `templates/voice/lines.template.json` 写台词；**默认主旁白用 DeepSeek TTS `stella` 女声**（KFW `text_to_speech`，`voice_id: "stella"`），逐句合成并用实际时长重排。DeepSeek 没有逐字时间戳：关键词时间须用 ASR/forced alignment 实测后写回时间轴，否则只做句级触发；“匚/矢/医”7.150/9.720/11.200 s 是历史 V6（MiniMax `Radio_Host` 男声）的对齐基线，换 Stella 后要重新计算。只有用户提供 MiniMax key 才可选用 `minimax_tts.py` 的额外声线/逐字时间戳路径。先核对生僻字读音。
7. **配乐/音效/混音**：用 `synth_instruments.py` 或 `templates/voice/music_starter.py` 改成你的曲子；混音目标：最终约 −14.5 LUFS / TP −1.0；旁白处音乐压低。记录 VO 起止/关键词音。
8. **叠层与渲染**：
   - VFX 帧（201 张，1920×1080）；
   - H3 帧（前 168 张，1920×1080@30）；
   - 深青标题场（例如 81 帧，12.3–15.0）；
   - 字幕/片名 overlay：黑底高亮层（`setTime(t)`）→ 与底图在 Python 中用 `ImageChops.screen` 混合；
   - 合成/拼接/封装见 `references/09`。最简做法：按 450 帧逐帧保存混合结果→ffmpeg `-framerate 30 -i comp/f_%04d.jpg -frames:v 450 -c:v libx264 ...`→与母带混音封装。
9. **QA**：`python scripts/qa_video.py out.mp4 --expected-duration 15 --frames 450 --srt out.srt --json logs/qa.json`；抽帧审开头、切点、每个关键词帧、片名与淡出；检查无鹿角/多余人物/可读乱码文字等限制项。
10. **制作说明**：记录任务号、模型参数/用量/耗时、原片规格、用到的段、提示词全文、旁白逐字时间、VFX 对应表、费用、AIGC/授权、QA 数字。

## 「医」箭袋 VFX 的对应（worked example）

- 皮囊＝真实 `strokes[0]`（上横）＋`strokes[6]`（竖折）两条宽皮革带；折叠为 −86°、y 压缩 .56 的袋；在 0.55–1.55 s 摊平 → 「匚」。
- 五支箭→「矢」五笔：箭 1→撇（stroke 2），箭 2→横（3），箭 3→横（4），箭 4→长撇（5），箭 5→捺（6）；用真实中线做轨迹、用真实笔画轮廓做裁剪显现。
- 最后 7 笔同轮廓生成 3D 金「医」。
- **换字必须重做对应表与 VFX 代码**；仅改文本/标题无效。无法自然对应时换开场类型（见 `references/04` §1）。

## 实测参数（可复现的数值）

- H3：`model=MiniMax-H3`，`duration=9`，`resolution=2K`，`ratio=16:9`，`generate_audio=true`；任务 476385181630685；381.8 s 成功；usage `total_seconds=9, prompt_tokens=26040, completion_tokens=468702, total_tokens=494742`；原片 2560×1440@24fps 226 帧 9.417 s；用到 0–5.6 s（168 帧@30fps）；费用 $1.17。
- H3-Image：2 次（角色设定 13.7 s / 10,121 tokens ≈$0.0275；背景 28.6 s / 6,816 tokens ≈$0.0218）。
- TTS：默认主旁白改用 **DeepSeek TTS `stella` 女声**（KFW `text_to_speech`，`voice_id: "stella"`），按新合成音频的实测时长重排；下列历史数值来自 V6 的 MiniMax `Radio_Host` 男声（`speech-2.8-hd`，6 句终稿 120 字，加试音约 450 计费字符≈$0.05），不是当前默认声线，也不能直接沿用。
- 总新增 ≈$1.27；VFX 201 帧约 23 s；最终独立开场 15.000 s/450 帧，−14.5 LUFS / TP −0.9 dBFS / LRA 2.9 LU。
- 对齐：VFX `T_OPEN1 1.55`（+5.6=7.15 s）↔“匚” word at 1.383 s（s3 start 5.767）；箭写完 `4.12`（+5.6=9.72 s）↔“矢” 1.659 s（s4 start 8.061）；`T_SNAP 5.60`（11.20 s）↔“医” 0.805 s（s5 start 10.395）；12.523 s“两”≈ 片名二行入场 12.53 s。

## 合规提醒

- worked example 的 `stage_closeup.jpg` 是无人物 AI 舞台背景；不含真人照片/用户插图。参考角色图请你用自己的授权素材重新走 H3-Image。 
- H3-Image/H3 的成片必须披露 AIGC；不要声称真人出演/官方出品。 
- 不要复制 worked example 的「医」VFX 去硬套其他字；也不要为了“像字源”改写事实。参见 `10-cost-privacy-compliance.md` 与 `references/02`。
