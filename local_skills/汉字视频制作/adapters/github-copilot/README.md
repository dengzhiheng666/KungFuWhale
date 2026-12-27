# GitHub Copilot 导入

支持 Agent Skills 的 Copilot 版本（VS Code / Visual Studio / Copilot coding agent）可以从仓库目录自动发现含 `SKILL.md` 的技能：

- `.github/skills/汉字视频制作/`
- `.claude/skills/汉字视频制作/` 与 `.agents/skills/汉字视频制作/` 也被 VS Code/Visual Studio 识别（截至 2026-12 的文档；以你的版本为准）。

## 方法 A（推荐）：安装为 Agent Skill

```powershell
New-Item -ItemType Directory -Force .github\skills\汉字视频制作 | Out-Null
Copy-Item -Recurse -Force <解压路径>\汉字视频制作\* .github\skills\汉字视频制作\
```

之后在 Copilot Chat（Agent 模式）里直接发一个字，例如 `信`（或“用 汉字视频制作 skill：信”）。它会在需要时加载 `SKILL.md` 与资源；若当前环境同时安装/提供 `考据型资料页制作`，会自动先完成 `信/` 下的资料页，再继续成片（KFW 默认提供两者：考据型资料页制作为内置技能，汉字视频制作为本地技能）。参考：[VS Code · Use Agent Skills](https://code.visualstudio.com/docs/copilot/customization/agent-skills)、[Microsoft Learn · Copilot agent skills](https://learn.microsoft.com/visualstudio/ide/copilot-agent-skills)。

## 方法 B：旧版本/不支持 Skills 的入口——用仓库指令指路

1. 把整个文件夹复制到 `skills/汉字视频制作/`（或你喜欢的路径）。
2. 把 `copilot-instructions.md` 的内容追加到仓库的 `.github/copilot-instructions.md`。
3. 在 Copilot Chat 中 @workspace 提需求；指令会告诉它先读 `skills/汉字视频制作/SKILL.md`。

如果你使用 Copilot 的自定义 prompt 文件，可将 `prompt.example.md` 复制为 `.github/prompts/hanzi-video.prompt.md`，在 Chat 里输入 `/hanzi-video`（如果当前 Copilot 版本支持）。

## 注意

- `SKILL.md` 的描述为自动路由使用；不要改 `name`（小写连字符名）除非同时改所有说明。 
- Copilot coding agent 跑 shell 时，同样需要 Python/Node/ffmpeg/Chrome 可用；若它在云端沙箱执行，请确认浏览器/字体/依赖；纯研究/写稿阶段不受影响。 
- 不要把 API key 放在 `.github` 的说明文件；用环境变量/Secrets。 
- 本 Skill 的内容只做工作流指引，不包含任何 Copilot 专有配置；未来路径变化时，用方法 B 仍可工作。
