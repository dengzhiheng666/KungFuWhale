# 汉字研究档案 ·「{CHAR}」

> 用法：复制本模板为 `research/{CHAR}-dossier.md`，填写后才进入脚本阶段。所有结论同步写入 `claims.csv` 与 `sources.csv`。日期：{DATE} · 研究者：{NAME}

## 0. 一句话档案

- 目标字 / 码位：**{CHAR}** / U+{CODE}
- 今日读音（普通话）：{PINYIN}（多音：{OTHER_READINGS}）
- 今日规范字形与笔画数：{STROKES} 画；部首：{RADICAL}；结构：{STRUCTURE}
- 正片核心问题（一句话悬念）：{CORE_QUESTION}
- 核心结论（≤20 字，回扣悬念）：{CORE_ANSWER}

## 1. 身份核对

| 项 | 内容 | 证据来源 id | 置信度 |
|---|---|---|---|
| 现代规范字形 | {MODERN_GLYPH} | S01 | A/B |
| 繁体/异体 | {VARIANTS} | S02 | |
| 本字/同形字关系 | {BENZI_RELATION} | S03 | |
| 常见误说 | {COMMON_MYTH} | S04 | |

## 2. 字形结构（现代字形）

- 部件：{COMPONENTS}
- 笔画数与笔顺：{STROKE_COUNT} 画。来源：Makemeahanzi / 规范字典（仅用于现代字形几何，不用于字源）。
- 可拆解关系/结构类型：{STRUCTURE_TYPE}
- 备注：{DIFFERENCE_BETWEEN_REGIONS_OR_FONTS}

## 3. 字源与历史（严格区分证据层级）

### 3.1 古文字形（甲骨/金文/小篆…）
| 时期/载体 | 字形描述 | 出处（书/页/URL） | 证据等级 | 备注 |
|---|---|---|---|---|
| {PERIOD} | {DESCRIPTION} | {SOURCE} | A/B/C | |

### 3.2 传统字书解释
- 《说文解字》（版本/卷次）：原文短引 + 解释（注明是汉代分析，不是甲骨时代）。
- 现代研究/其他工具书：{MODERN_VIEWS}
- 争议/未定：{UNCERTAINTIES}

### 3.3 本义与引申
- 本义：{ORIGINAL_MEANING}（依据/是否只是归纳）
- 引申/假借：{EXTENDED_MEANINGS}
- 古书/成语用例：{USAGE}（核对原文）

### 3.4 简化与近现代
- 相关文件/年代/条次：{SIMPLIFICATION_FACTS}
- 简化方式（草书楷化/同音替代/古字回归/新造…）：{TYPE}
- 当前规范：{CURRENT_STANDARD}

## 4. 常见误说与需要谨慎的句子

| 流传说法 | 问题 | 我们怎么讲（限定词） |
|---|---|---|
| {MYTH} | {WHY_WRONG} | {SAFE_PHRASING} |

## 5. 可用作视觉/故事的元素（必须与事实一致）

- 安全可用的物件/场景：{SAFE_VISUAL_MOTIFS}
- 字源/字形拆解示意（不冒充文物）：{DIAGRAMS}
- 不要使用的视觉/说法：{BANNED_MOTIFS}
- 若使用身体/人物/儿童：授权要求/风险：{CONSENT_NOTES}

## 6. 来源清单（详见 sources.csv）

| id | 来源 | 支撑的 claims | 访问日期 |
|---|---|---|---|
| S01 | {SOURCE_TITLE} | H01,H02 | {DATE} |

## 7. 研究 Gate

- [ ] 每条硬结论有来源、可定位（书页/卷次/URL）。
- [ ] 明确区分现代字形拆解、传统《说文》分析、近现代简化。
- [ ] 不确定/争议处已用“认为/可能/一种解释”或删去。
- [ ] 引文逐字核对，标版本/作者/时代。
- [ ] `claims.csv` 完整；所有进入脚本的事实都有 id。
- [ ] 无未授权素材；真人/儿童素材授权已确认（如有）。
