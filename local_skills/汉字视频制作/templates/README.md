# Templates 总览

> **v1.5.0 使用约定**：模板都在本地技能目录 `S` 中（生产过程中只读）；使用时把需要的文件复制/填写到本字项目 `P = W/<汉字>/`（KFW 工作目录下的 `<汉字>/`）。`research/` 先用内置 `考据型资料页制作` 自动完成，标准交接落盘见 `references/00-single-input-and-parallel.md`；本项目所有产物（含缓存、字体、日志）不要写到 `W` 根部或其他字目录。单字默认跳过可选 H3 片头。

| 目录 | 何时用 | 入口 |
|---|---|---|
| `research/` | 任何汉字、任何视频开始前 | `character-dossier.template.md`、`claims.template.csv`、`sources.template.csv`、`factcheck-report.template.md` |
| `full-180s/` | 制作 180 秒正片（加不加片头都先读） | `README.md`、`script.template.json`、`timeline.template.json`、`storyboard.template.md`、`stage/`、`QA-checklist.md`、`chapters.template.ffmeta`、`intro_cues.template.json` |
| `voice/` | 配音、配乐、混音 | `README.md`、`voice-casting.template.json`、`lines.template.json`、`mix_config.template.json`、`mix_template.py`、`music_starter.py` |
| `openings/guofeng-shadow/` | 想做 10–15 s 国风皮影 H3 片头（已验证的 V6 路线） | `README.md`、`prompts/`、`timeline.example.json`、`storyboard.md`、`checklist.md`、`quiver_to_yi/`（worked VFX 源码） |
| `openings/midnight-archive/` | 预算低/想速度快的纯 HTML 档案/侦探冷开场 | `README.md` |

## 先做哪一步

- 第一次：先读根 `SKILL.md`，再读 `references/01-workflow.md`。 
- 只写文案：`research/` → `full-180s/script.template.json`。 
- 只做声音：`voice/` + `references/06`。 
- 只做国风片头：`openings/guofeng-shadow/README.md` + `references/04` + `08`。 
- 只想先验证技术链路：`full-180s/stage/` 六秒渲染 → 看 `scripts/README.md` 的 D 段。 

## 注意

- **整体风格默认：神秘、有趣、严谨**——悬疑档案气质（深青/墨黑/纸白/琥珀金/朱砂）＋可视化谜题/反差/轻趣味＋证据可追溯且表述有分寸；三者需同时成立，不能为悬疑或搞笑牺牲事实。
- 所有 `{{占位符}}` 必须替换；`full-180s/stage/` 是**起跑台/占位**，不能直接交付。 
- 模板示例中的「医」数字/文案/提示词是可参考的已交付案例，不代表每个字都适用；事实、风格与数据要按新字重建。 
- 模板中的时间轴使用**秒**，章节 ffmeta 用毫秒；字幕 SRT 用 `HH:MM:SS,mmm`。全片必须以同一 `timeline.json` 为准。 
- 不要将你填好的 `.env`、参考图、儿童照片、API 日志放进 `templates/`；项目产物放在独立目录。 
- 开始付费生成前先看预算与授权（`references/10`）。
