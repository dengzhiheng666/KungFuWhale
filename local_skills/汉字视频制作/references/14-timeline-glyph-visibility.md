# 14 · 朝代时间轴字形可见性硬规则（v1.21.0：未见确证就写「未见确证」，禁止借字/借形）

> 适用：任何「汉字前世 / 朝代时间轴 / 字体演变」段落，包括新建和修改旧片。  
> 目标：**每站主视觉只能是该时期本字字形，或如实写「未见确证 / 已见·无开放摹写」的占位卡；不得用其它字的字形顶替，不得用构件拼合摹写冒充本字，不得用照片占主位，不得用现代字体冒充古文字。**
> **v1.21.0 变更（取代 v1.14.0 的「借字」条款）**：原规则允许「本字未见确证时放该时期借字字形并标借字·X」。现**全部作废**：不再使用「借字」「借形」「借字·X」任何说法；未见确证就写「未见确证」，不放任何替代字形。原因：①「借字」在古文字学里指假借/通假，术语歧义；② 借来的字形再标注也容易被看成「目标字在该期已出现」；③ 借形、拼合摹写都不是该期本字的真实字形，经不起「严谨」追问。

## 1. 八条硬规则

1. **主视觉只能是四种之一**  
   ① 该时期**本字真摹写/开放授权字形**（`.era-glyph` / `.era-glyph-text`）；  
   ② 本字**未见确证** → 「**未见确证**」占位卡（`.era-placeholder`）；  
   ③ 本字**已见但本片无开放摹写** → 「**已见·无开放摹写**」占位卡（`.era-placeholder.seen`，写出处）；  
   ④ 楷书/简化字可用文字字形（`.era-glyph-text`，标明楷书/简化字）。  
   照片（甲骨/青铜器/书页）只能放前后文场景，**不得占时间轴主位**。

2. **尺寸**  
   1920×1080 成片中：单字字形高度 **140–160px**；双字对照每字 **100–120px**、主字 **135–150px**；占位卡高度 **140–160px**（与字形区等高）；统一 `object-fit:contain`，禁止 `cover` 裁切；字形/占位卡不得被 `.glyph-badge` 遮挡、不得被卡片裁切。

3. **来源可查**  
   甲骨/金文/小篆/简帛只用公有领域或开放授权**该期本字**字形（优先 Wikimedia Commons ACC），逐项登记 `research/visual-sources/glyph-sources.json`（file/title/glyph/author/source_page/license/used_in/modifications/sha256/bytes）。**不得用现代字体冒充甲骨/金文/小篆**。

4. **未见确证 → 直接标注「未见确证」，禁止借字/借形**  
   - 占位卡文案：大字「**未见确证**」，小字「**本片检索所及，未见确证**」；`.era-limit` 写清检索边界（如「甲骨文未见「坏」「壞」」）。  
   - **不得**放任何其它字的字形（不得「借字·土」「借形·土」「借字·登」等），**不得**放构件字形充数；构件证据只能写文字（如「构件「土」已见于甲骨」——仅文字，不展示字形）。  
   - 不得把占位卡写成「本字已见」；不得把后世字形倒推为早期。

5. **已见但无开放摹写 → 「已见·无开放摹写」占位卡**  
   - 大字「**已见 · 无开放摹写**」，小字写出处（如「郭店楚简《唐虞之道》」「睡虎地秦简《秦律杂抄》」）；`.era-limit` 写「本片未获开放授权摹写，不放替代字形」。  
   - 有真摹写时就用真摹写（如 ACC 的 `壞-seal.svg`），不要用占位卡。

6. **拼合摹写不得进入成片时间轴/封面**  
   用「土＋不」等构件并置的拼合摹写不是任何一件出土器物上的本字字形，**只允许出现在考据资料页**作「构件示意」，并显著标注「示意·非原拓·非本字字形」；成片时间轴与封面一律不用。

7. **字体分期必须与证据边界同屏**  
   每站至少包含：朝代/约数年代 + 字体名 + 本字证据或限制（「未见确证」「已见·无开放摹写」「秦公簋已见」「《说文》土部两字并收」等）。隶书可用合法隶书字体并标「隶书·示意」。

8. **术语纪律**  
   成片、脚本、封面、制作说明、考据页中**不得出现**「借字」「借形」「借字·X」「借形·X」；要表达「别的字」时直接写该字本名（如「构件「土」」），并说明它只是构件证据，不是本字字形。

## 2. 推荐 DOM / CSS 模板

```html
<!-- ① 本字真摹写 / 文字字形 -->
<div class="era-pic">
  <span class="glyph-badge ok">小篆</span>
  <img class="era-glyph" src="assets/visual/huai-seal.svg" alt="小篆 壞">
</div>

<!-- ② 本字未见确证：占位卡，不放任何字形 -->
<div class="era-pic">
  <span class="glyph-badge">未见确证</span>
  <div class="era-placeholder"><div class="ph-main">未见确证</div><div class="ph-sub">本片检索所及，未见确证</div></div>
</div>

<!-- ③ 已见但本片无开放摹写 -->
<div class="era-pic">
  <span class="glyph-badge">已见</span>
  <div class="era-placeholder seen"><div class="ph-main">已见 · 无开放摹写</div><div class="ph-sub">郭店楚简《唐虞之道》</div></div>
</div>
```

```css
.era-pic{position:relative;height:186px;flex:0 0 186px;display:flex;align-items:center;justify-content:center;background:linear-gradient(160deg,#f8f1e3,#e9dcc4);border-radius:12px;border:1px solid rgba(120,80,30,.22);overflow:hidden;}
.era-glyph{display:block;height:150px;width:auto;max-width:94%;object-fit:contain;margin-top:22px;}
.era-glyph.two{height:118px;max-width:44%;}
.era-glyph-text{font-family:"KaiTi","STKaiti","SimSun",serif;font-weight:700;font-size:150px;line-height:1;color:#1a2424;display:block;margin-top:22px;}
.era-placeholder{height:150px;width:100%;margin-top:22px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;
  border:2px dashed rgba(120,80,30,.45);border-radius:10px;background:rgba(255,250,240,.55);color:#5a3a1a;}
.era-placeholder .ph-main{font:700 40px/1.1 "KaiTi","STKaiti",serif;letter-spacing:.08em;text-align:center;}
.era-placeholder .ph-sub{font-size:14px;line-height:1.25;text-align:center;padding:0 8px;color:#4a3a25;}
.era-placeholder.seen{border-style:solid;border-color:rgba(29,107,79,.55);}
.era-placeholder.seen .ph-main{color:#1d5b45;}
.glyph-badge{position:absolute;left:6px;top:5px;font-size:13px;line-height:1.1;padding:3px 7px;border-radius:6px;background:rgba(122,44,28,.92);color:#ffe1d6;font-weight:700;}
.glyph-badge.ok{background:rgba(29,107,79,.92);color:#d9ffe9;}
```

- 占位卡**不要**放 `<img>`、不要放任何 `.era-glyph`；`.era-pic` 里除占位卡外只有角标。  
- 角标放角落（左上），不压占位卡文字；占位卡文字必须在卡内完整、不裁切。

## 3. 提示词（直接复制给制作 Agent）

```text
制作/修改「汉字前世·朝代时间轴」时，先执行以下硬约束，不要等用户提醒：

1. 每站主视觉只能是：该时期本字真摹写/开放授权字形；或占位卡（未见确证 / 已见·无开放摹写）；楷书/简化字用文字字形。不得用甲骨/青铜器/书页照片占主位。
2. 单字字形高度 140–160px；双字每字 100–120px、主字 135–150px；占位卡高度 140–160px；object-fit:contain，禁止裁切。
3. 甲骨/金文/小篆必须用公有领域/开放授权且确为该期本字的字形，登记到 research/visual-sources/glyph-sources.json；不得用现代字体冒充古文字。
4. 本字在某阶段未见确证：直接放 .era-placeholder 占位卡，大字「未见确证」+ 小字「本片检索所及，未见确证」。禁止借字、禁止借形、禁止放任何其它字或构件的字形；构件证据只写文字。
5. 本字已见但本片没有开放授权摹写：放 .era-placeholder.seen 占位卡「已见·无开放摹写」+ 出处；不得用拼合摹写或其它字顶替。
6. 拼合摹写（土+不 等构件并置）不得进入成片时间轴/封面，只可出现在考据资料页并标「示意·非原拓·非本字字形」。
7. 全片/全文档不得出现「借字」「借形」「借字·X」等说法。
8. 改完先跑 node scripts/check_timeline_glyphs.mjs --html <stage/index.html> --time <时间轴中段秒> --out <logs/timeline_glyphs.json> 与 check_stage_layout.mjs；两者 PASS 再抽六站帧 1:1 复核。未 PASS 不渲染、不交付。
9. 只重渲染受影响帧时必须覆盖整个时间轴场景帧段；重封装后覆盖交付成片（v1.23.0：只留最终版，旧版删除）。
```

## 4. 门禁（`scripts/check_timeline_glyphs.mjs`，v1.21.0）

```powershell
node "<S>/scripts/check_timeline_glyphs.mjs" --html "<汉字>/video/stage/index.html" --time <时间轴中段秒> --out "<汉字>/logs/timeline_glyphs.json"
```

- 每站（`.era`）必须满足：有 `.era-glyph`/`.era-glyph-text` **或** `.era-placeholder`（二者只能居其一）；字形高度 ≥140px（双字 ≥95px、主字 ≥128.8px）；占位卡高度 ≥126px、文字含「未见确证 / 无开放摹写 / 已见」、无 `<img>`、未被角标遮挡或裁切。
- 新增错误码：`borrowed-glyph-forbidden`（卡片文字出现「借字」/「借形」）、`placeholder-and-glyph-conflict`（同站既有占位卡又有字形）、`placeholder-missing-text`、`placeholder-with-image`（占位卡里放了字形图片＝借形）、`no .era-glyph/.era-glyph-text/.era-placeholder found`、`placeholder height … < …`。

## 5. 验收清单

- [ ] 六站主视觉全部是：本字真摹写/文字字形，或「未见确证 / 已见·无开放摹写」占位卡；没有任何照片占主位。
- [ ] 全片时间轴文字无「借字」「借形」；占位卡内没有任何字形图片。
- [ ] 单字字形高度 ≥140px，双字每字 ≥95px；占位卡高度 ≥126px；字形/占位卡完整、不裁切、不重叠、不被角标遮挡。
- [ ] 未见确证的站写明「未见确证」＋「本片检索所及，未见确证」；已见无摹写的站写明「已见·无开放摹写」＋出处。
- [ ] 甲骨/金文/小篆字形有公有领域/开放授权来源；`glyph-sources.json` 有 sha256/bytes/used_in。
- [ ] `check_timeline_glyphs.mjs` 输出 `ok:true`；`check_stage_layout.mjs` 输出 `ok:true, errors:[]`。
- [ ] 抽六站帧 1:1 复核通过；若重渲染：覆盖时间轴完整帧段；重新编码/前贴片头/QA；交付目录只留最终版（旧版删除）。
- [ ] 制作说明记录「时间轴字形修正」、来源、占位原因、尺寸、QA 与旧版已删除（只留最终版）。
