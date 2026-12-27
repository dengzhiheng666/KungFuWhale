# Third-Party Notices / 第三方说明

本 Skill 的说明文字、代码模板、合成乐器库与音效由本项目（汉字「医」视频制作过程）原创整理。以下为外部依赖/数据/服务，不随包分发或仅作为外部服务引用。

## Makemeahanzi（汉字笔画数据）
- 项目：https://github.com/skishore/makemeahanzi
- 用途：`scripts/hanzi_strokes.py` 首次运行时从上游下载 `graphics.txt`（约 30 MB），用于**现代字形**的轮廓/中线；`make_stroke_sheet.py` 用它生成研究页；`quiver_to_yi` VFX 需要 `strokes_data.js`（由用户运行脚本生成）。
- **不随本 Skill 分发** `graphics.txt` / 字典数据 / 衍生笔画数据文件。
- 许可：该仓库含 `COPYING`、`LGPL`、`APL`；`graphics.txt` 派生自 Arphic PL 字体（ASFA/Arphic 公共许可）。使用/再分发前请阅读上游的许可文件，遵守署名与再分发条件。该数据的用途是字形几何，不可当作字源/历史证据。 
- 版权归原作者 Shaunak Kishore 及贡献者/上游字体权利人所有。 

## MiniMax（H3 / H3-Image / TTS）
- 通过 `https://api.minimax.io` 调用的商业 API（需用户自己的 key），本包不包含模型或权重。
- 使用条款、价格、配额、内容政策以 MiniMax 官方为准：https://platform.minimax.io/docs/ 。生成的媒体/AIGC 披露与商用权利请按你的账户条款处理；本 Skill 的费用仅为 2026-12 的估算参考。
- 我们记录了 2026-12-21 的实际调用结果（见 `examples/yi-case-study`）；模型/价格可能变化，使用时重新核对。

## Noto Serif SC / Noto Sans SC（可选字体）
- Google Fonts 仓库：https://github.com/google/fonts/tree/main/ofl/notoserifsc 、.../ofl/notosanssc
- 许可：SIL Open Font License 1.1（OFL）。本包**不包含**字体文件；`scripts/get_fonts.py` 可选下载。若再分发字体需保留 OFL 文本/署名；用 OFL 字体渲染视频一般无额外限制（不是法律意见）。
- 使用的字重/字形以字体文件为准；模板 CSS 的字体名是 "Noto Serif SC" / "Noto Sans SC"，如自托管请配置 @font-face。

## OpenAI Codex / Claude / GitHub Copilot / Cursor 等
- 仅说明如何把它们加载本 Skill；不含这些厂商的代码或商标授权。Agent Skills 规范见 https://agentskills.io ；Claude Code 文档 https://code.claude.com/docs/en/skills ；GitHub Copilot 文档 https://code.visualstudio.com/docs/copilot/customization/agent-skills 。

## Assets / 音效
- `assets/sfx/*.wav`：本项目原创合成（由合成脚本生成），未使用外部采样。可用于本 Skill 产出的项目；如需再分发请保留本说明。
- `templates/openings/guofeng-shadow/quiver_to_yi/assets/stage_closeup.jpg`：本项目用 H3-Image 生成的无人物空戏台 AI 图（提示词公开），不含真实人物/用户上传图。 
- `templates/openings/guofeng-shadow/prompts/worked_example_v6_medical.txt`、`examples/yi-case-study/*`：本项目已交付案例的脚本、时间轴、提示词与制作说明；不包含用户原始家庭插图或儿童照片。 

## 其他
- 视频/音频编码：FFmpeg（LGPL/GPL 取决于构建；仅作为外部工具调用，不随包分发二进制）。 
- 浏览器：Chrome/Chromium/Edge（仅作为外部逐帧渲染工具，不随包分发）。 
- Python/Node 依赖：requests、numpy、scipy、pillow 等遵循各自许可；未随包分发其源码。 
- Chrome DevTools Protocol 辅助 `scripts/cdp.mjs` 基于本项目早期内部代码重写，无外部复制代码。 

如你认为本包中的引用/许可信息有误，请在使用/发布前自行核对并联系原作者；本文件不构成法律意见。
