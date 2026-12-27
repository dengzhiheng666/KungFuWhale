# 15 · 古字环绕版封面（v1.15.0，替换旧封面）

> 本文件是封面步骤的规范与操作手册。**成片 QA 通过后、标记 `delivered` 之前必做**，替代旧版“从成片抽一帧当 `<片名>_封面.jpg`”的做法。
> 模板：`templates/cover/glyph-orbit/`；脚本：`scripts/make_cover.py`；示例：`templates/cover/glyph-orbit/nodes.example.json`（汉字「晨」实战，2026-12-23）。

## 1. 一句话规格

**1920×1080 封面：中心是醒目的现代汉字；周围环绕该字的古字前身（甲骨/金文/简帛/小篆/正篆/异体/繁体形态）；背景是与用户附件同风格的「黑底暖光甲骨」——由 MiniMax 图像 edits 以本片真实甲骨照片为参考重制；左上官方分层 logo，右上标题，底部一行字形演变链。**

- 交付名：`P/deliverables/汉字【X】（总结）_封面.jpg`（v1.23.0；JPEG q≈93，≤600 KB，1920×1080）。换封面/重修时旧封面文件直接替换（只留最终版）。
- 工作目录：`P/cover/`（`cover.html`、`cover_raw.png`、`nodes.json`）；背景：`P/assets/cover/cover_bg_*.jpg`；记录：`P/logs/cover_report.json`、`P/logs/minimax/image_*_state.json`；`制作说明.md` 追加“封面”一节。

## 2. 硬规则

1. **中心必须是现代规范汉字**（大字，金色渐变 + 暗色 drop-shadow，420 px 左右），是整张封面第一视觉焦点。
2. **环绕节点 6–8 个，全部与该字字形史直接相关**：甲骨/金文/简帛/小篆/正篆/异体/繁体形态；每节点 = 米色圆章底（168 px）+ 金环 + 主标签（如「小篆 · 曟」）+ 可选副标签（如「《说文》正篆 · 从晶辰声」）。
3. **证据边界（v1.21.0 起：禁止借字/借形/拼合摹写）**：
   - 目标字在某阶段**未见确证** → **直接省略该阶段节点**（封面仍可有 6–8 个节点，用其它已确证的前身/繁体/正篆/异体/楷书/简化字补齐）；**不得**用该时期别的字的字形顶替（无「借字」「借形」「borrow」），**不得**放占位问号以外的假字形，**不得**把别的字写成目标字已见。
   - 目标字**已见但本片无开放授权摹写** → 同样**不放该阶段节点**；可在底部演变链/副标题用文字注明「某阶段已见，无开放摹写」。
   - 节点古文字形只用 `research/visual-sources/glyph-sources.json` 里已登记的**开放授权真摹写**（ACC / 小學堂，且确为该期本字字形）；**不得用现代字体冒充甲骨/金文/小篆**；**不得用构件拼合摹写**（如「土+不」「晶+辰」并置）冒充古字字形——拼合示意只允许留在考据资料页并标「示意·非原拓·非本字字形」。
   - 正篆/异体/繁体形态（如 曟、䢅）可直接用文字字形（`"kind": "text"`，Songti/SimSun 渲染）；若目标字是传承字没有独立繁体对子，**不要编造繁体**——用它的正篆/异体/前身字（如 晨→曟、䢅）并如实命名。
   - `make_cover.py` 遇到 `borrow` 字段会直接报错退出（v1.21.0 硬校验）；`nodes.example.json` 已删除 `borrow`。
4. **背景**：
   - 有 MiniMax key（`MINIMAX_API_KEY_US` 或 `MINIMAX_API_KEY_CN`）→ `make_cover.py --minimax-ref <本片真实甲骨照片>`，走 `minimax_image.py --endpoint edits`，把真实甲骨照片改成黑底暖光博物馆暗场（`templates/cover/glyph-orbit/prompt_bg.txt`）。记录 provider/model/region/size/usage/耗时/重试/估算费用，并**披露为 AI 图像编辑生成**，不冒充文物照片。
   - 无 key / 调用失败 → 不阻塞：用本片已有的开放授权甲骨照片（或附件原图，若用户已放入 `P/assets/cover/`）直接当背景（`--bg`），必要时在 `cover.html` 里加深色渐晕；记录来源与授权。
   - 用户直接给了附件原图（要求“以附件为背景”）→ 优先用附件原图（存到 `P/assets/cover/attachment.jpg` 后 `--bg` 指向它），不要再生成。
5. **品牌**：左上官方分层 logo（`logo_zhizhen_base.png` + `logo_zhizhen_lens.png`，350×76 @ 58,28，`make_cover.py` 自动找 `P/video/stage/assets/brand/`，回退 `S/assets/brand/`）；不得用文字/CSS 印章替代。
6. **文字**：右上主标题（如「一个字，两份户口」60 px 金）+ 副标题（如「汉字「晨」· 古字前身环绕版」27 px）；底部一行演变链（如「甲骨文 → 金文 → 简帛 → 小篆 → 楷书 ｜ 从「辰」「曟」「䢅」到 晨」）；右下小字「字侦探事务所 · 汉字科普」。
7. **可读性**：任何标签不叠字、不裁切、不出画；中心字与上下节点留呼吸空间；副标签 ≥19 px 且提亮（#ffeccb）。用 `vision_read` 复检 1–3 轮直到通过。

## 3. 操作步骤（每字照做）

```bat
:: 0) 准备节点配置：复制示例后改成自己的字
copy "<S>\templates\cover\glyph-orbit\nodes.example.json" "<P>\cover\nodes.json"

:: 1) 背景 + 合成 + 截图（有 MiniMax key 时；参考图用本片真实甲骨照片）
python -B "<S>\scripts\make_cover.py" --project "<P>" --nodes "<P>\cover\nodes.json" ^
    --minimax-ref "<P>\assets\visual\<本片甲骨照片>.jpg" --region us

::    无 key / 已有背景：
python -B "<S>\scripts\make_cover.py" --project "<P>" --nodes "<P>\cover\nodes.json" --bg "<P>\assets\cover\attachment.jpg"

:: 2) 只改文案/换节点（复用已有背景）
python -B "<S>\scripts\make_cover.py" --project "<P>" --nodes "<P>\cover\nodes.json" --bg "<P>\assets\cover\cover_bg_0.jpg"
```

产出：`P/cover/cover.html`、`P/cover/cover_raw.png`、`P/deliverables/汉字【X】（总结）_封面.jpg`（v1.23.0 默认名，`--out` 可覆盖）、`P/logs/cover_report.json`（含背景 mode/model/usage、节点清单、品牌文件、AIGC 披露）。

`nodes.json` 字段（见示例）：

| 字段 | 说明 |
|---|---|
| `char` | 中心现代汉字（必填） |
| `center` | `{size, top, left}`，默认 420 / 514 / 960 |
| `title` / `subtitle` / `brand_sub` / `case` / `foot` | 右上标题、副标题、logo 下小字、右下小字、底部演变链（`foot` 可含 `<b>`） |
| `orbit` | `{cx, cy, rx, ry, inner_rx, inner_ry}`，默认 960/520/650/360/470/258 |
| `nodes[]` | `angle`（270=正上、0=正右、90=正下、180=正左）、`kind`（`img`/`text`）、`src`（相对 `P`）或 `char`、`label`、`sub`。**不要写 `borrow`**（v1.21.0 起禁用，脚本遇 `borrow` 直接报错）；未见确证的阶段直接省略该节点 |

## 4. 验收（逐项打勾）

- [ ] `P/deliverables/汉字【X】（总结）_封面.jpg` 存在，1920×1080，JPEG，≤600 KB；旧封面文件已删除（只留最终版）。
- [ ] 中心现代汉字醒目（金色渐变 + 暗色投影），上下与节点留呼吸空间。
- [ ] 6–8 个环绕节点：字形正确、来源为已登记的**本字**开放授权真摹写或文字字形；**没有任何借字/借形节点、没有拼合摹写、没有 `borrow` 字段**；标签、副标签清晰可读；未见确证的阶段已省略而不是用别的字顶替。
- [ ] 无重叠、无裁切、无豆腐块/缺字（vision_read 复检 ≥1 轮并记录结论；建议 2–3 轮：初版 → 放大标签/删压字说明 → 缩小中心字/提亮副标签）。
- [ ] 左上官方分层 logo、右上标题、底部演变链完整清晰。
- [ ] `logs/cover_report.json` 已写；若用了 MiniMax：`logs/minimax/image_*_state.json` 存在，记录 model/region/size/usage/耗时/重试/估算费用，并在 `制作说明.md` 披露 AIGC 与费用；未用则写“未使用，0 费用”。
- [ ] `制作说明.md` 追加“封面”一节（文件、背景来源、节点来源与授权、验收结论）；交付清单与最终回复列入新封面。

## 5. 实战样例（汉字「晨」，2026-12-23；**v1.21.0 前的历史样例，其中「借字」「拼合摹写」做法已作废，不得照抄**）

- 背景：MiniMax `MiniMax-H3-Image` `/v1/images/edits`，region us，size 2720×1536，n=1，参考 `assets/visual/oracle_scapula.jpg`（BabelStone / CC BY-SA 3.0）→ `assets/cover/cover_bg_0.jpg`；usage：generated_images 1、total_tokens 14330（text 4198 / image in 6052 / image out 4080），15.2 s，重试 0，估算约 **US$0.034**。
- 中心：「晨」420 px 金色渐变 `#fffaf0→#ffe6ad→#e8b86a→#b5762a` + 暗色 drop-shadow，top 514。
- 8 节点：甲骨文「辰」借字（`chen_oracle.svg`）／甲骨文「辰」异体（`chen_oracle2.png`，甲2380 合20464）／金文「辰」借字（`chen_bronze.svg`）／小篆「辰」（`chen_seal.svg`）／小篆「曟」正篆（`chen_zhun_seal.svg`，晶+辰 拼合摹写）／战国简帛「晨」（`chen_silk.png`）／「䢅」（文字，早昧爽）／「曟」（文字，房星）。
- 文案：右上「一个字，两份户口」+「汉字「晨」· 古字前身环绕版」；左上 logo +「字侦探档案 · CASE 05」；底部「甲骨文 → 金文 → 简帛 → 小篆 → 楷书 ｜ 从「辰」「曟」「䢅」到 晨」。
- 结论：`vision_read` 三轮复检通过——中心“晨”醒目，8 节点字形/主副标签清晰，无重叠、裁切、缺字。（**v1.21.0 提示**：该样例中的「借字」节点与「拼合摹写」节点已作废；按新规应省略未见确证/无开放摹写的阶段，只用本字真摹写与文字字形。）

## 6. 常见坑

- 直接用成片抽帧当封面（旧做法）→ 信息量低、没有古字环绕；**v1.15.0 起不再用**，只在用户明确要求“只要一张剧照封面”时才保留旧图。
- 把「辰」当「晨」写 → **禁止借字/借形**（v1.21.0）：未见确证的阶段直接省略该节点，不得用别的字顶替，也不得用拼合摹写补位。
- 给传承字硬造繁体 → 不编造；用正篆/异体/前身字（晨→曟、䢅）。
- 副标签 16 px、暗色 #e2c896 → 缩略图糊成线；≥19 px、#ffeccb。
- 中心字 470 px 顶到上下节点标签 → 420 px、top 514；节点标签下方留白 ≥60 px。
- 背景没披露 AIGC / 写成“文物照片” → 在 `cover_report.json` 与 `制作说明.md` 写明“AI 图像编辑生成，以真实甲骨照片为参考”。
- 在 CSS 里用 `%` 格式化模板 → 只用普通字符串替换（脚本已如此）。
