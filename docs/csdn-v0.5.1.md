# 这只鲸写完代码会自己验收，现在还会跑月报｜武鲸 v0.5.1

开发有两句著名的安慰话：一句是「我本地能跑」，另一句是「月报照着上个月做就行」。

前一句，最好请浏览器作证；后一句，通常意味着再跑一遍 SQL、把漏刷的图找出来，然后得到一个叫 `月报_最终版_v7.html` 的文件。

**武鲸（Kung Fu Whale）**是一款本地自托管、由 DeepSeek 驱动的开源 AI 工作台。它的**编程 Agent**能改代码、跑测试、开真实浏览器检查结果，还能听你派活、把回答念出来、给演示视频配旁白。而 v0.5 系列新增的 **Data Studio**，把查数、做图、写报告和定时交付放进了同一个窗口。

![武鲸 v0.5.1：AI 编程助手与 Data Studio](https://i-blog.csdnimg.cn/img_convert/87e0d1b72e22f71351de34450d5b1abf.jpeg)

> 两段演示随你挑：[打砖块编程实录（GIF）](https://gitee.com/zhihengdeng/kungfu-whale/raw/v0.5.1/docs/assets/hero-zh.gif) · [90 秒逛完 Data Studio（MP4）](https://gitee.com/zhihengdeng/kungfu-whale/raw/v0.5.1/docs/assets/studio-tour-zh.mp4)。装好以后，点左侧 **数据库图标 → 演示**，不用准备数据，也不用填 API Key。

## 01｜让它做个打砖块游戏，别只交一张会发光的图

在[上一篇 CSDN 文章](https://blog.csdn.net/jaydeng666/article/details/171721731)里，武鲸接了一个看起来很适合摸鱼、做起来还挺考验细节的任务：

```text
做一个霓虹风格的打砖块小游戏，放在单个 index.html 里。
键盘和鼠标都能控制，做完后打开浏览器检查效果。
```

它不只给出代码：**Auto 模式先让 Pro 看工作区、拆阶段，再由 Pro 或 Flash 按阶段执行。** 写好页面后，Agent 启动本地服务，打开浏览器截图，把画面交给视觉模型检查；有问题可以改完再测。你能看到计划、代码差异、工具结果和截图，而不只是最后一句「已完成」。

![武鲸 Auto 模式：任务规划与分阶段执行](https://gitee.com/zhihengdeng/kungfu-whale/raw/v0.5.1/docs/assets/feature-auto.jpg)

*Auto 的分工可以展开查看。不是让两个模型开会，是让它们各干擅长的活。*

之前那次打砖块实录**约 4 分钟、约 ¥0.2**。这是一条历史记录，不是「两毛钱包验收」的报价单。到了 v0.5，`visual_test` 还可以滚动页面、打开菜单和弹窗、按给定步骤点击或输入，并报告控制台错误和失败请求。比如，除了看砖块亮不亮，还可以要求它**分别试一次键盘和鼠标**：截图里有个球，不代表那个球真的会动。

这也是它叫 **Agent（智能体）**、而不只是聊天框的原因：它会调用工具，看结果，再决定下一步。话又说回来，会动手不等于该把钥匙全交出去：

| 模式 | 什么时候用 |
| --- | --- |
| **Plan** | 先只读看现状、列方案，不写文件、不执行命令。适合「先看看，别改」。 |
| **Ask** | 默认模式；涉及写文件、删除或执行命令时先确认。适合第一次接手的项目。 |
| **Agent** | 自动批准工具操作，适合信任的工作目录。改前有检查点，改后可看 diff。 |

## 02｜麦克风不是发送键，旁白也不用自己录

**会听。** 点输入框里的麦克风，直接说「把登录页改成深色主题，顺便加个记住密码」。武鲸把口语转成可编辑的提示词，**你确认后才发送**。会议录音也可以作为附件转写，或者让 Agent 从工作区的音视频里转写指定片段，保留时间戳。终于不用为了那句「接口字段有改动」，把整场站会重听一遍。

![武鲸语音输入：转写、润色并由用户确认](https://gitee.com/zhihengdeng/kungfu-whale/raw/v0.5.1/docs/assets/feature-voice.jpg)

**会说，也会拍。** 回答可以朗读，教程可以配生成的旁白；v0.5.1 的演示录制技能还能把网页操作录成 GIF 或 MP4。给它现有图片或视频，再配上旁白和你提供的背景音乐，就能合成 MP4。这里的「拍」是**录屏或素材合成**，不是让模型凭空拍一部电影。鲸鱼有嗓子，暂时没有摄制组。

```text
用这三张产品图做一段 30 秒功能介绍。
先写一段旁白，再用我提供的背景音乐合成 MP4，完成后给我预览。
```

![武鲸对话中的旁白与媒体预览](https://i-blog.csdnimg.cn/img_convert/46d7e676d81d8e7497f0bb2c9e50e156.jpeg)

*旁白与成片可以在对话里预览。FFmpeg 随依赖提供，无需单独安装。*

## 03｜Data Studio 实战：保费涨了，是谁在拉动？

先看这张保险销售仪表板：左边的折线显示，**12 月保费比 11 月高**。但折线只告诉你涨了，没告诉你：**是各产品都在涨，还是只有一两款产品在拉动？**

![保险销售仪表板：关键指标、月度保费折线和产品保费矩形树图](https://i-blog.csdnimg.cn/img_convert/0d1c13c2f43ef27c682c0a3f9acf1dd3.jpeg)

*折线用来定位月份；右边的矩形树图显示产品保费结构。占比大，不代表这个月贡献的增量也大。*

在演示里选中 **保险销售 2025（演示）** 数据源，打开 **SQL 编辑器**，按产品线算一次「12 月保费减 11 月保费」。这条查询无需 AI，结果单位是百万元：

```sql
SELECT
    product_line,
    ROUND(SUM(CASE WHEN month = '2025-12' THEN total_premium
                   ELSE -total_premium END) / 1000000.0, 2) AS change_m
FROM insurance_sales
WHERE month IN ('2025-11', '2025-12')
GROUP BY product_line
ORDER BY change_m DESC;
```

**演示数据里的答案：6 条产品线都在增长，寿险和年金险贡献最大**，分别增加约 **604 万元**和 **412 万元**。结论不必停在一句「保费回升」：你可以把查询存下来，让别人复算这两个数。

这套保险演示把销售、客户、渠道和服务放在 **4 个 SQLite 数据库、11 张表**里。换成自己的数据，也可以接入 CSV、JSON、XLSX 等文件；SQL Server、PostgreSQL、MySQL 等连接器按需安装。

![跨库关系图：销售、客户、渠道与服务四个演示库](https://i-blog.csdnimg.cn/img_convert/60a73be85f2305b04e85b933f0c7c1a2.jpeg)

*实线是声明过的外键，虚线和点线分别提示推断关联与共享维度键。两个字段都叫「客户编号」，不代表它们可以直接 JOIN；先核对含义和数据粒度。*

这七个标签页不用背，按手上的活选就行：

| 如果你想…… | 去哪里 |
| --- | --- |
| 找表、看字段、筛数据，顺手把筛选转成 `SELECT` | **数据管理** |
| 核对指标口径，保存只读 SQL，或导出 CSV | **SQL 编辑器** |
| 按产品、地区或月份拆解同一个指标 | **透视表** |
| 看趋势、结构或增减，从 20 种图表里选合适的那张 | **透视图** |
| 把 KPI、图表、透视表和备注放在一页 | **仪表板** |
| 用 Markdown 写分析，或让 AI 按章节起草 | **分析** |
| 按计划刷新、导出，完成后在应用内提醒 | **自动化** |

## 04｜这次保存的不只是月报，还有做月报的方法

```mermaid
graph TD
    A["接入数据，核对字段和表关系"] --> B["保存只读 SQL，固定统计口径"]
    B --> C["用透视表和图表拆解指标"]
    C --> D["仪表板：展示结果"]
    C --> E["分析报告：解释变化"]
    D --> F["自动化：定时刷新、导出和提醒"]
    E --> F
```

刚才的 SQL 是为了回答一个具体问题，**11 月和 12 月是写死的**。做自己的周期报表时，先用「最近一个完整月」之类的规则确定统计区间，再把可复用的查询交给自动化。

打开 **自动化 → 描述一个自动化**，试试这段提示词：

```text
每月 1 日上午 8 点，刷新已保存的销售查询、产品保费透视表和月度趋势图。
将经营仪表板和已保存的分析报告分别导出为 HTML，完成后在应用内通知我。
```

![月度自动化：计划时间、执行步骤和运行记录](https://i-blog.csdnimg.cn/img_convert/b5f2540ee61426427c912a1370b552af.jpeg)

*演示里的运行手册默认不启用定时。在自己的工作区，先核对步骤指向的查询、图表和报告，再点「立即运行」检查导出物。别把第一场测试约在下个月 1 日。*

- **刷新图表不会重写结论。** 要更新报告正文，在导出前加上「生成分析」步骤，并复核新结论。
- **定时任务需要武鲸窗口保持打开。** 不用一直停在自动化页，但它不是后台调度服务。导出的文件在工作目录的 `.kungfu-studio/exports/`。

## 05｜还有几个容易错过的实用功能

- **交付的不一定是代码。** 上一篇还演示了把咖啡店菜单整理成 PDF：先看素材、做版式，再检查裁切和留白。这个例子的验收标准很朴素：交出来的是能打开、能读的文件。
- **Notebook 和文件预览不用另开窗口。** `.ipynb` 有持久内核，可跑 Python、SQL 等单元；PDF、Office、图片和音视频可以直接预览。分析思路还在试，就先留在 Notebook；指标稳定了，再把查询和图表放进 Data Studio。
- **老会话还能接着聊。** 对话结束后可点推荐追问，过几天也能打开原会话继续。适合那个说好「明天再看」、结果下周才想起来的问题。
- **流程可以存成技能（Skills）。** 例如把「发布前跑哪些检查」「录屏用什么规格」写成可复用的 `SKILL.md`，让 Agent 按需加载。发布的 v0.5.1 自带 **17 个技能**，包括发布准备、文档润色和演示录制。

## 06｜上手：先看演示，觉得对路再配 Key

**Windows 安装版：**下载 [v0.5.1 安装包](https://gitee.com/zhihengdeng/kungfu-whale/releases/download/v0.5.1/KungFuWhale-Setup-0.5.1.exe) 和 [SHA-256 校验文件](https://gitee.com/zhihengdeng/kungfu-whale/releases/download/v0.5.1/KungFuWhale-Setup-0.5.1.exe.sha256)。安装器需要 Python 3.12+，会为武鲸创建独立虚拟环境。安装包未签名，若被 Windows 智能应用控制拦截，建议改用源码，不必关掉系统防护。

**源码运行：**准备 Python 3.12 和 Chrome / Edge。以下是 Windows PowerShell 示例；macOS / Linux 可按[项目 README](https://gitee.com/zhihengdeng/kungfu-whale/blob/v0.5.1/README.md)操作。

```powershell
git clone --branch v0.5.1 https://gitee.com/zhihengdeng/kungfu-whale.git
cd kungfu-whale
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

打开 `http://127.0.0.1:8888`，选个工作目录。想试查数，点 **数据库图标 → 演示**；想试写代码、语音或 Data Studio 的 AI 副驾，再配置 [DeepSeek API Key](https://platform.deepseek.com/api_keys)。

**两个常见问题：**

- **要花钱吗？** 软件按 Apache 2.0 开源；浏览演示、手写 SQL 和看图表不用 Key。使用模型和语音等 API 可能产生费用，对话里会显示用量或费用估算。
- **本地运行，就是什么数据都不外发吗？** 不是。文件和工作区在本地，Data Studio 的 SQL 由服务端强制只读。但调用 AI 时，相关提示词、代码、截图或音频等可能发给 DeepSeek；Data Studio 副驾也可能发送表结构、少量样本及聚合结果，不会整批上传查询结果。处理敏感数据前先确认哪些内容允许外发。

---

如果你今天只想试一件事，**不用装数据库，也不用先配 Key**：打开保险演示，把上面的 SQL 跑一遍，再看看那份月度运行手册里写了什么。

- [Gitee 主仓](https://gitee.com/zhihengdeng/kungfu-whale) · [GitHub 镜像](https://github.com/dengzhiheng666/KungFuWhale) · [更新日志](https://gitee.com/zhihengdeng/kungfu-whale/blob/v0.5.1/CHANGELOG.md)
- [Data Studio 指南](https://gitee.com/zhihengdeng/kungfu-whale/blob/v0.5.1/docs/data-studio.md) · [上一篇：武鲸的编程、视觉与语音能力](https://blog.csdn.net/jaydeng666/article/details/171721731)

**如果可以从下个月的工作日历里划掉一个重复动作，你会选哪个：手动验收页面、重跑月报，还是给演示视频录第三遍旁白？** 欢迎在评论区说说。觉得有用，也欢迎给这只鲸点一颗 Star。
