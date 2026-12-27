# 「医」实战案例资料

- `case-study.md`：v1→v6 全部制作过程复盘、最终 V6 工作流、费用、QA 数字、可复用经验。
- `production-report-v6.md`：V6 最终交付的完整制作说明（逐条回应用户四点、时间轴、模型用量、VFX 逐笔对应表、字幕章节、QA、授权与费用），33 KB；从该案例直接脱敏复制（无密钥/个人照片）。
- `script_v2.json`：正片 180 s 的 45 条台词脚本（JSON）：meta（声线/导演说明/发音词典）、cues（id/scene/speaker/subtitle/tts_text/emotion/speed/time/...）。可用来学习脚本字段与节奏；不要原样用于新的汉字。
- `timeline_v2.json`：正片七场时间、cue 时间/归属、场景标签。
- `timeline_v6.json`：15 s 国风皮影开场的完整时间轴（H3/VFX 切换、VFX 本地时间、旁白起点、标题/字幕时间）。`templates/openings/guofeng-shadow/timeline.example.json` 是其模板副本。

> 这些文件来自真实已交付项目，含「医」特定事实/内容；保留用于学习结构与复现示例，不可当作通用事实模板。没有附带原始视频/照片/API key。

> **历史声线说明：** 本目录的 `script_v2.json`、`case-study.md` 与 `production-report-v6.md` 记录的是当时的制作事实：V6 主旁白/开场使用 MiniMax `Chinese (Mandarin)_Radio_Host` 成年男声。它们是历史案例，**不是当前默认**；当前 Skill 的主要旁白默认是 **DeepSeek TTS `stella` 女声**（KFW `text_to_speech`，`voice_id: "stella"`）。复现新项目时请重新合成并重排时间，不要沿用历史男声配置。
