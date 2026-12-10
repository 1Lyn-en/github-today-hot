# GitHub 今日热点（Trending）

每日追踪正在升温的 GitHub 开源项目。零框架静态站，验证对原 Next.js 应用的轻量化优化：构建期单次渲染、数据只序列化一份、无 React 运行时、无外部字体、无图表库、无第三方请求（除 GitHub 头像）。

## 目录

```
.github/workflows/daily.yml  GitHub Actions：定时 采集→截断→翻译→构建→回写→Pages 部署
collect.py                   零依赖采集脚本（仅标准库）：Search + Trending + 快照增速 + 评分截断 + 可选翻译
snapshots/                   每日星标快照（仓库名 → stars），用于计算周期增长
source_editions/             按日期分片的刊物 JSON，由 collect.py 生成（同 schema 也兼容手工/历史刊物）
assets/vendor/mvp.css        复用的 classless 排版框架 MVP.css v1.18（MIT，本地 vendor，零外部请求）
assets/vendor/glass-ui.css   复用的玻璃拟态表面配方，改编自 8-321/glass-ui-generator（README 声明 MIT）
assets/vendor/LICENSE        MVP.css 的 MIT 许可原文（Copyright (c) 2025 Andy Brewer）
assets/style.css             主题层：DeepSeek 浅色首页参考 + 蓝白网格 + 分类胶囊 + 系统无衬线
assets/app.js                单选分类、计数、全部恢复（不重排）
ui.py                        小组件：本地 Feather 图标、当期分类按钮
taxonomy.py                  首页/归档/趋势共享的保守用途分类
assets/vendor/feather-LICENSE Feather v4.29.2 MIT 许可（构建时一并复制）
build.py                     构建脚本：裁剪字段、双语卡片、趋势页（纯 SVG/CSS 图表）静态多页渲染
dist/                        构建产物（部署目录，含 index.html、archive/、trends.html）
```

## 自动化出刊流水线

`.github/workflows/daily.yml` 北京时间上午设置 4 个冗余窗口（10:15 / 10:45 / 11:15 / 11:45，对应 cron `15/45 2`、`15/45 3` UTC）确保 12:00 前出刊，另在 20:15（cron `15 12 * * *`）晚间兜底；也支持手动 `workflow_dispatch`（可传入 `target_count`）：

1. **采集**：`collect.py` 调用 3 个 GitHub Search 查询（≤150 条候选）+ 抓取 Trending daily HTML，任一来源失败只降级、不阻塞，状态写入 `sourceStatus` 由前端显式透出。
2. **截断**：程序按星标增速、总量、更新新鲜度、Trending 交叉、快照增长评分排序，截断到 `TARGET_COUNT`（默认 15）。
3. **翻译**：调用 OpenAI 兼容网关把英文描述批量译为简体中文，写入 `descriptionZh`，英文原文保留；未配置密钥则整步跳过。
4. **构建**：`build.py` 渲染刊物页与热点趋势页 `trends.html`。
5. **回写**：当日刊物与全量星标快照自动 commit/push，保证次日能算 `recentGrowth`。
6. **部署**：官方 `deploy-pages` 发布到 GitHub Pages，无常驻进程。

本地手动执行：

```bash
# 只采集（无翻译密钥时自动跳过中文翻译）
TARGET_COUNT=15 GITHUB_TOKEN=ghp_xxx python3 collect.py
# 采集 + 翻译（任一 OpenAI 兼容网关均可）
LLM_MODEL=your-model OPENAI_BASE_URL=https://api.example.com/v1 OPENAI_API_KEY=sk-xxx python3 collect.py
python3 build.py   # 构建到 dist/
```

要点：

- **零第三方依赖**：采集、翻译与构建只用 Python 标准库，Actions 不需要 `pip install`。
- **配额**：Actions 自带 `GITHUB_TOKEN` 自动注入，Search 提额到 30 次/分钟；全流程仅 3 次 Search + 1 次 HTML 请求，不做全量 Repository 探针。
- **翻译降级**：网关未配置、限流或返回异常时对应译文留空，卡片自动只展示英文，绝不阻塞出刊；翻译状态记录在 `sourceStatus`。
- **可信边界**：星标、语言、增长等事实字段只来自 GitHub 官方接口，模型只参与描述翻译；`editorMode=programmatic` 标识自动化刊物。
- **首次启用 Pages**：仓库 Settings → Pages → Source 选择「GitHub Actions」即可；翻译密钥在 Settings → Secrets and variables → Actions 配置 `LLM_MODEL`、`OPENAI_BASE_URL`、`OPENAI_API_KEY`；若改部署到对象存储/CDN，替换 workflow 末尾三个 Pages 步骤即可。

## 双语卡片

- 卡片以**中文译文为主行**（系统无衬线，最多两行），**英文原文为副行**（小号弱化，保留专业名词原貌），消除语言障碍又不丢原始信息。
- 译文存 `descriptionZh`、原文存 `description`；无译文时只渲染一行，不会重复展示。
- 首页与归档改为用途分类单选，默认全部，仅生成当期存在的分类；取消关键词搜索与语言下拉。

## 热点趋势页（trends.html）

零图表库，全部用构建期数据 + 纯 SVG/CSS 生成，无前端计算、无额外请求：

- **KPI 概览**：入选项目数、合计星标、编程语言数、项目类型数。
- **项目用途分类**：与首页共享 `taxonomy.py`，依据完整 topics/editorialTags 和明确用途描述，特定用途优先于 AI 标签；不根据名称、语言或泛化 AI/agent 字样推断。六类上限为 AI 与智能体、开发工具、设计创作、游戏与多媒体、数据与网络、其他，无项目不显示。分类是展示启发式，不是 GitHub 官方分类。
- **编程语言分布**：纯 SVG 环形图（`stroke-dasharray` 拼接）+ 图例。
- **星标 Top 10 / 周期增长榜**：横向条形排行，项目名可直达仓库；增长榜在无快照差异时自动隐藏。
- **各期平均星标**：随刊物积累自动变长，单期也能正常渲染。

## 排版减法与字体

- 卡片展示仓库名、双语摘要、语言/星标/真实增长和一个主分类；长介绍与入选理由保留在 `title`，不增加细碎标签。
- 首页只展示标题、筛选与项目；移除品牌装饰词、首页期号日期和技术页脚。归档保留日期与历史提示，演示始终有明确标签。采集时间、来源降级和非当日说明保存在底部默认折叠的原生“数据说明”中，可键盘展开；过期／未知时入口显示“数据待更新”，正常状态不重复占据首屏。
- 字体全部走系统中文无衬线栈、零网络加载；数字统一 `tabular-nums`。桌面三列、平板两列、手机单列，保留每期 15 项及原始排序，不将第一名包装为人工精选。
- 标题下只有一排低调分类胶囊和 `aria-live` 计数。每项目一个主分类；按钮 `aria-pressed` 单选，只修改 `hidden`，不改变 DOM/原始热度顺序，点击全部恢复；无 JS 时按钮禁用、全部项目可读。

## 复用的 GitHub 成熟模板

选型对比后采用 [andybrewer/mvp](https://github.com/andybrewer/mvp)（MVP.css v1.18，MIT）：

| 候选 | 体积(raw) | 特点 | 结论 |
| --- | --- | --- | --- |
| **MVP.css** | 10.3KB | classless 语义化，组件/focus/表单完整，活跃维护 | **采用** |
| oxalorg/sakura | 4.1KB | 黄金比例行高，duotone 配色偏粉绿 | 借鉴 1.618 行高 |
| kognise/water.css | 3.4KB | 极简，自动暗色 | 组件过少 |
| HTML5 UP Editorial | 多文件 + jQuery | 杂志侧边栏，CCA 3.0 署名许可 | 过重，排除 |
| Start Bootstrap Clean Blog | 依赖 Bootstrap | 与零框架目标冲突 | 排除 |

复用方式：HTML 改为 `nav/header/article/h2/p/aside` 语义标签后自动承接 MVP 排版基线，自定义 CSS 仅覆盖 CSS 变量（配色、行高、版心宽度、字体栈）并补充榜单专属布局，未修改框架源码。

## 当前视觉参考：DeepSeek 浅色官网首页

当前改版以用户提供的《DeepSeek_Web设计分析_2026-12-09.md》为依据，借鉴 [DeepSeek 官网首页](https://www.deepseek.com/) 的浅色入口语言，**不是 DeepSeek 官方设计系统、官方站点或像素级复制**。附件已完整阅读；其中 `deepseek-design-evidence` 截图、计算样式和原始 CSS 目录未提供，本次未查看这些图片／文件，也未扩展官网调研。

实际映射到开源日报的规则：

- 品牌强调 `#4d6bfe`、选中／操作蓝 `#4176e6`、链接深蓝 `#3a65c2`、正文 `#1e232c`、标题 `#152443`、页面底色 `#f9f8f8`。上一版 Happy Hues 的米白／海军蓝／杏色不再主导主题。
- 移除大玻璃搜索面板，仅保留分类和导航的 100px 胶囊；选中态使用蓝色 alpha .12 背景与 .30 描边。项目卡片 16px 圆角、细描边和轻阴影；200ms ease、鼠标专属 hover、focus-visible 和 reduced-motion 保持。
- 轻量页头和中轴刊头。日报标题较长，使用桌面／平板／手机 36／32／26px 与较小字距，不照搬官网满屏 hero，保留卡片首屏密度。
- 手机侧边距 24px；768／1024px 断点分别用于单／双／三列卡片，窄屏控件重排。所有日期、排名、15 项和数据逻辑保持原样。
- 蓝白光斑与低对比网格由本站 CSS 适配；渐变坐标、透明度、48px 网格不是附件实测值，不宣称精准还原官网背景。
- 只参考浅色官网首页，不混入 Harness 深色、API 文档侧栏或聊天界面，不使用 DeepSeek 鲸鱼标志；字体继续系统中文无衬线，零网络字体。

保留 [Feather Icons](https://feathericons.com/) / [官方 v4.29.2](https://github.com/feathericons/feather/tree/v4.29.2) 的 `star`、`book-open` 两个本地 SVG 路径（MIT），内联在 `ui.py`，许可原文随构建复制到 `assets/vendor/feather-LICENSE`。其来源是上一版用户指定的 [design-resources-for-developers](https://github.com/bradtraversy/design-resources-for-developers) 清单，本次未引入新图标包。

历史 `glass-ui.css` 来自 [8-321/glass-ui-generator](https://github.com/8-321/glass-ui-generator)，保留 vendor 文件／类名以兼容原基线，当前全部视觉由 `style.css` 覆盖。MVP 源码未改，仍是 Python 生成的零框架静态页。

## 构建

```bash
python3 build.py
```

输出 `dist/index.html`（最新一期）、`dist/archive/<date>.html`（历史刊）与 `dist/trends.html`（热点趋势），纯静态，任意静态托管可直接部署。

## 相对原方案的改动

| 维度 | 原方案 | 本版 |
| --- | --- | --- |
| 框架 | Next.js App Router + RSC | 原生 HTML/CSS/JS，零依赖 |
| 数据序列化 | HTML 内双份（RSC flight 占 59.5%） | 构建期单份渲染 |
| 首屏 JS | gzip 156KB（8 个 chunk） | 两个本地小脚本：新鲜度检查与项目筛选，无框架运行时 |
| 首屏视觉 | 原应用页面 | 蓝白光感／低对比网格、居中刊头与用途分类胶囊 |
| 降级/演示标识 | 命令与页面均不透出 | 文字和浅红／浅蓝状态条明确展示 |
| 时效提示 | 无 | 刊头展示发布天数，超 14 天标记"非当日数据" |
| 字段 | 22 个含内部评分信号 | 裁剪到 15 个展示字段 |

说明：旧版本的传输体积与平台注入测量不代表本次产物，本次不沿用未重新测量的 gzip 数字。此工作副本无 remote；UI 改版仅本地提交，不会自动更新线上 Pages。

## 数据可信边界

- 事实字段（URL、star、增长、语言、来源状态）全部来自 GitHub 官方接口，构建脚本只做字段裁剪与展示格式化，不改写数值。
- 模型只用于英文描述的中文翻译，不参与筛选、排序与评分；翻译失败自动降级为纯英文。
- 数据源降级、翻译跳过等状态在 `sourceStatus` 留痕，并由页面提示条显式透出。
- 头像取 GitHub 官方头像地址（`?s=64`），懒加载，加载失败降级为首字母色块。

## 自动更新的真实启用状态与部署目标（2026-12-09 核查）

- 仓库已接通 https://github.com/1Lyn-en/github-today-hot ，默认分支 main；Actions 和 Pages 已实跑成功。
- `daily.yml` 只部署到 **GitHub Pages**，不会更新 `88bb300f9e2c.aime-site.bytedance.net`。Aime 地址是单独上传的静态快照；本次补跑后已手动重部署。
- 启用 Pages 后以 workflow 输出的 `page_url` 为持续更新网址。不要把 Aime 预览地址当作 Pages 地址。
- GitHub 的 cron 是 UTC，且不是精确到秒的服务承诺；高负载时 schedule 可能延迟甚至整次丢弃（2026-12-10 早班即未触发，历史 schedule 运行数为 0）。因此采用多窗口冗余：上午 10:15 / 10:45 / 11:15 / 11:45 四次尝试，全部被丢弃时再由 20:15 晚间窗口补齐。当天已出刊时 `collect.py` 直接跳过写入，回写步骤对无 diff 的变更跳过提交，重复触发无副作用。schedule 只从默认分支运行，还需检查仓库 Actions 是否启用、Pages Source 是否为 GitHub Actions、分支保护是否允许回写。
- GitHub Pages 的 HTML 响应头为 `Cache-Control: max-age=600`（10 分钟 CDN/浏览器缓存）：部署完成后最迟约 10 分钟全网可见最新页面；个人浏览器仍显示旧页时可强制刷新（Ctrl/Cmd+Shift+R），以页面顶部「最近成功采集时间」为准。
- 手动 `workflow_dispatch` 现已传 `FORCE=1`，同日修改入选数可重新采集。空采集结果返回非零并保留已有刊物/快照。
- 原文完全一致时复用历史中文译文；新增/变化描述仍需配置翻译 Secrets。缺失配置会记录降级，不会把旧译文套到新原文。
- 回归测试：`python3 -m unittest discover -s tests -v`。

## 新鲜度提示与数据保留（2026-12-09）

- **首页与趋势页**显示“最近成功采集时间”，使用刊物的 `collectedAt`，按北京时间（UTC+8）呈现。旧刊回退到成功 GitHub 来源的 `fetchedAt`，再回退 `publishedAt`；绝不以重新构建/部署时间刷新采集时间。
- 浏览器每分钟及页面重新获得焦点时检查一次，**超过 26 小时**显示“数据已过期，可能停更，请检查自动任务”。即使自动任务已经停止、旧 HTML 不再构建，提示仍会变为过期；不轮询接口，不额外调用模型。状态依赖设备时钟，时钟明显异常会显示提示。
- 历史归档显示“本期成功采集时间 / 历史归档，非实时数据”，不把旧刊误报为当前站点停更。部分数据源/翻译失败仍由原有降级条单独显示；采集时间正常不等于数据来源全部正常。
- `python3 maintenance.py --days 90` 在成功采集后、构建前清理候选快照，保留含当天在内近 **90 个 UTC 日期**；只删除 `snapshots/YYYY-MM-DD.json` 中早于窗口的普通文件，忽略无效命名与符号链接。当前刊物 `source_editions/` **全部保留**，长期历史策略另定。
- `/dist/` 加入 `.gitignore`，已有产物从 Git 索引移除；Actions 只暂存 `source_editions` 与 `snapshots`（含删除），构建后的 `dist/` 仍通过 Pages artifact 上传发布。拉取仓库后运行 `python3 build.py` 即可重新生成页面。
- 以上保留策略只限制当前分支文件，**不会抹除旧 Git 提交中的快照或 dist**。未重写历史或强推；以后如果历史空间真的过大，再单独评估历史迁移方案。
- 测试：`python3 -m unittest discover -s tests -v` 与 `node --test tests/freshness.test.js tests/filter.test.js`；Node 仅用于 CI 测试，无 npm 依赖，也没有引入前端框架。覆盖分类生成/转义/单选/全部恢复/顺序不变/空页测试及模板真实性/相对路径；CI 同步运行。
