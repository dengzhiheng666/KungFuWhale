# 古字环绕版封面模板（v1.15.0，替换旧封面）

> 规范说明见 `references/15-cover-glyph-orbit.md`；生成脚本 `scripts/make_cover.py`；示例配置 `nodes.example.json`（汉字「晨」实战）。

## 这套模板做什么

视频 QA 通过后，生成**1920×1080 封面**：中心是醒目的现代汉字，周围环绕该字的古字前身（甲骨/金文/简帛/小篆/正篆/异体/繁体形态），背景是与用户附件同风格的「黑底暖光甲骨」——由 MiniMax 图像 edits 以本片真实甲骨照片为参考重制；左上官方分层 logo，右上标题，底部一行字形演变链。

## 文件

| 文件 | 用途 |
|---|---|
| `cover.template.html` | 1920×1080 封面 HTML 模板（占位符 `{{...}}`，由脚本普通字符串替换；**不要用 `%` 格式化**） |
| `prompt_bg.txt` | MiniMax 图像 edits 的默认提示词（把真实甲骨照片改成黑底暖光博物馆暗场） |
| `nodes.example.json` | 节点配置示例（汉字「晨」）：8 个节点、轨道参数、标题/副标题/脚注、背景元数据 |

## 三步用法

```bat
:: 1) 背景：MiniMax 图像 edits（有 key 时；无 key 跳过，用 --bg 指向已有的开放授权甲骨照片）
python -B "<S>/scripts/make_cover.py" --project "<P>" --nodes "<P>/cover/nodes.json" --minimax-ref "<P>/assets/visual/oracle_scapula.jpg" --region us

:: 2) 只需重排/改字（复用已有背景）
python -B "<S>/scripts/make_cover.py" --project "<P>" --nodes "<P>/cover/nodes.json" --bg "<P>/assets/cover/cover_bg_0.jpg"

:: 3) 输出：<P>/cover/cover.html、cover/cover_raw.png、deliverables/汉字【X】（总结）_封面.jpg、logs/cover_report.json
```

`--project` 缺省为当前目录；`--out` 缺省 `<P>/deliverables/汉字【X】（总结）_封面.jpg`（读 `script/script.json` 的 `summary`；缺 summary 时回退 `汉字<char>_封面_古字环绕版.jpg`）；`--work-dir` 缺省 `<P>/cover`；`--name` 缺省取 `char`。

## 替换占位符

`{{BG_URL}}` `{{BRAND_BASE_URL}}` `{{BRAND_LENS_URL}}` `{{CENTER_CHAR}}` `{{CENTER_STYLE}}` `{{HALO_STYLE}}` `{{ORBIT_SVG}}` `{{NODES_HTML}}` `{{TITLE}}` `{{SUBTITLE}}` `{{BRAND_SUB}}` `{{CASE}}` `{{FOOT}}` `{{PAGE_TITLE}}`。
所有 URL 由脚本按 `cover.html` 所在目录计算相对路径（`os.path.relpath`），换目录/换盘符都不用改模板。
