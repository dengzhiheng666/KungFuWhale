# 任意 coding agent 导入（通用）

本 Skill 只依赖 Markdown 说明、文件读取和 shell 脚本，不依赖任何厂商专有工具。支持“Agent Skills”的客户端可直接发现 `SKILL.md`；不支持的客户端通过项目规则文件或首条消息指路即可。

| Agent | 推荐方式 |
|---|---|
| OpenAI Codex CLI / IDE | 把包放在 `skills/汉字视频制作/`；在 `AGENTS.md` 追加 `AGENTS.snippet.md` 的句子；新会话提出任务。 |
| Cursor | 把包放在 `skills/汉字视频制作/`；在 `.cursor/rules/hanzi-video.mdc`（或 `AGENTS.md`）加入同一指路句；在 Agent 模式提出任务。 |
| Cline / Roo Code | 把包放在 `skills/汉字视频制作/`；在 `.clinerules/`（或项目规则文件）加入指路句；需要时允许读取文件/运行命令。 |
| Windsurf | 放进项目；在 `.windsurfrules` / Cascade 规则加入指路句。 |
| 其他 | 把 `SKILL.md` 内容作为系统/开发者提示词，并给它该文件夹的读取权限；或把整个 `SKILL.md` 直接粘进对话。 |

## 指路句（复制到 AGENTS.md / rules 文件）

见 `AGENTS.snippet.md`。

## 手动使用

在首条消息写：
> 请读取 `skills/汉字视频制作/SKILL.md` 并严格遵循。汉字：信

只需给出一个汉字。读取后它会自动调用 `考据型资料页制作`（请同时确保该技能可用；KFW 已内置），在 `信/` 目录先做考据资料页，再自动完成 180 秒教育视频；不用再补风格、MiniMax key 或人工确认分镜。

Agent 需要能：读本地文件、执行 Python/Node/ffmpeg（制作阶段）、联网调用 API（可选；需要用户自己的 key）。不支持执行脚本的 agent 仍可用 references/templates 指导写作与策划，但无法完成渲染/QA，需要转给有执行能力的 agent。

## 注意

- 如果客户端没有自动 Skill 发现机制，“指路句 + 首条消息”最可靠；不要把整个包塞进系统提示词上限；让 agent 用“读取地图”按需加载。 
- 不同 agent 的上下文长度不同：优先读 `SKILL.md`→`references/00` 与 `01`，只有需要时才加载其他参考文件。 
- 不要给不可信第三方上传 `.env`/参考照片；生成前由用户确认素材授权。
