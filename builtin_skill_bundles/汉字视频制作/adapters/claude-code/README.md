# Claude Code 导入

Claude Code 使用 Agent Skills：一个目录含 `SKILL.md`（YAML frontmatter 的 `name`/`description` 必填）＋按需加载的 `references/`、`templates/`、`scripts/`。本包已符合此结构。

## 安装

在项目根目录（例如 `D:\project`）：

```powershell
New-Item -ItemType Directory -Force .claude\skills\汉字视频制作 | Out-Null
Copy-Item -Recurse -Force <解压路径>\汉字视频制作\* .claude\skills\汉字视频制作\
```

- 项目级：`.claude/skills/汉字视频制作/`（随仓库提交、团队共享）。
- 个人级：`~/.claude/skills/汉字视频制作/`（仅自己所有项目可用）。
- 安装后在 Claude Code 中可用 `/skills` 或让它自动发现；开始用自然语言提出任务即可。

## 触发示例

> 信

（支持自动路由时只发一个字即可；也可说“用 汉字视频制作 skill：信”。）它会自动调用同环境里的 `考据型资料页制作`（若当前客户端没有该技能，请同时安装，或由用户明确提供同等考据说明），在 `信/` 文件夹内先完成证据分级资料页，再自动继续 180 秒正片；默认不问 Brief/MiniMax key，跳过可选片头。并行时开不同会话分别只发不同汉字。

> 用 汉字视频制作 skill 检查我现有的开场脚本和 timeline，找出事实/对齐/字幕问题；先不改文件。

Claude 会按 Skill 的指示先读 `SKILL.md`，再按“读取地图”加载相关参考文件与模板。若 Skill 没有自动出现，可显式说“请先读 `.claude/skills/汉字视频制作/SKILL.md`”。

## 注意

- 不要把 `.env`、API key、家庭照片放进 `.claude/`；Skill 文件夹内也不应放任何密钥。API 配置留在项目根 `.env` 或环境。
- Skill 的 scripts 位于 `.claude/skills/汉字视频制作/scripts/`；用 `python -B` 调实际路径，并把输出写进本字 `信/` 目录，例如 `python -B .claude/skills/汉字视频制作/scripts/hanzi_project.py init --char 信`；不要写到技能目录或项目根。
- 官方说明：<https://code.claude.com/docs/en/skills>（不同版本的发现位置可能更新，以官方为准）。
