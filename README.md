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
assets/style.css             主题层：暖色玻璃主题 + 衬线字体 + 趋势页图表样式
assets/app.js                唯一脚本：卡片关键词筛选（0.7KB）
build.py                     构建脚本：裁剪字段、双语卡片、趋势页（纯 SVG/CSS 图表）静态多页渲染
dist/                        构建产物（部署目录，含 index.html、archive/、trends.html）
```

## 自动化出刊流水线

`.github/workflows/daily.yml` 每天 10:15（北京时间，cron `15 2 * * *`）执行，也支持手动 `workflow_dispatch`（可传入 `target_count`）：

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

- 卡片以**中文译文为主行**（衬线字体，最多两行），**英文原文为副行**（小号弱化，保留专业名词原貌），消除语言障碍又不丢原始信息。
- 译文存 `descriptionZh`、原文存 `description`；无译文时只渲染一行，不会重复展示。
- 关键词筛选同时匹配中英文、标签与语言。

## 热点趋势页（trends.html）

零图表库，全部用构建期数据 + 纯 SVG/CSS 生成，无前端计算、无额外请求：

- **KPI 概览**：入选项目数、合计星标、编程语言数、项目类型数。
- **项目类型分类**：基于完整 topics + 名称 + 描述的关键词规则，归入 AI 与智能体、数据与采集、网络与基础设施、开发者工具、其他五类，横向条形图展示占比。
- **编程语言分布**：纯 SVG 环形图（`stroke-dasharray` 拼接）+ 图例。
- **星标 Top 10 / 周期增长榜**：横向条形排行，项目名可直达仓库；增长榜在无快照差异时自动隐藏。
- **各期平均星标**：随刊物积累自动变长，单期也能正常渲染。

## 排版减法与字体

- 卡片默认只露三层信息：仓库名、一句话摘要、事实元信息（语言/星标/增长）+ 最多两个标签；项目长介绍与入选理由不删数据，收进卡片 `title` 悬浮提示，并仍参与关键词筛选。
- 刊头只留「期号 · 日期」与「非当日数据」徽标；发布天数、候选漏斗等细节收进元信息 `title`；刊物长摘要仅保留在 `<meta name="description">`。
- 字体全部走系统栈、零网络加载：标题与一句话摘要用衬线（Georgia + 宋体/Songti SC/Noto Serif SC 族），UI 与数字用无衬线，形成编辑感对比；数字统一 `tabular-nums`。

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

## 复用的玻璃拟态模板

玻璃主题改编自 [8-321/glass-ui-generator](https://github.com/8-321/glass-ui-generator)（项目 README 明确声明页面与生成 CSS 均为 MIT）：

| 玻璃候选 | 形态 | 结论 |
| --- | --- | --- |
| **8-321/glass-ui-generator** | 单文件、无依赖，7 条玻璃工艺规则（无 border、blur 必配 saturate、sheen 55% 截止、不动画 backdrop-filter） | **采用其表面配方** |
| illusionoftalha/glassmorphism | 纯 HTML/CSS 基础配方（rgba + blur + 白边），仓库无 LICENSE | 未复用，仅参考 |
| themesberg/glass-ui | Next.js 工程 | 与零框架冲突，排除 |
| teddys48/glassmorphism-landing-page | React + Vite + Tailwind | 与零框架冲突，排除 |

适配方式：取其 paper 浅色暖调主题并把强调色改为砖红；玻璃效果需要有色背景才成立，故用纯 CSS 渐变 + 4 个慢速漂浮光斑（只动画 transform，不动画 backdrop-filter）；导航改为 sticky 悬浮玻璃浮岛，卡片/筛选条/页脚均为玻璃表面。兼顾可读性：浅色玻璃配深色文字，并按视觉复查加深了次级文字灰度。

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
| 首屏 JS | gzip 156KB（8 个 chunk） | gzip 0.5KB（1 个文件） |
| 首屏总传输 | gzip 约 236KB | 首屏入口 gzip 约 17KB（MVP 排版 + 玻璃配方 + 衬线系统字体） |
| 降级/演示标识 | 命令与页面均不透出 | 琥珀/红色横幅强制展示 |
| 时效提示 | 无 | 刊头展示发布天数，超 14 天标记"非当日数据" |
| 字段 | 22 个含内部评分信号 | 裁剪到 15 个展示字段 |

说明：Aime 静态托管会在 HTML 注入平台 SDK 与 `data-aime-*` 追踪属性，部署后整页 gzip 约 35KB（平台行为，与站点代码无关）；部署到对象存储 + CDN 时传输体积即产物自身的约 17KB。

## 数据可信边界

- 事实字段（URL、star、增长、语言、来源状态）全部来自 GitHub 官方接口，构建脚本只做字段裁剪与展示格式化，不改写数值。
- 模型只用于英文描述的中文翻译，不参与筛选、排序与评分；翻译失败自动降级为纯英文。
- 数据源降级、翻译跳过等状态在 `sourceStatus` 留痕，并由页面提示条显式透出。
- 头像取 GitHub 官方头像地址（`?s=64`），懒加载，加载失败降级为首字母色块。

## 自动更新的真实启用状态与部署目标（2026-12-09 核查）

- 仓库已接通 https://github.com/1Lyn-en/github-today-hot ，默认分支 main；Actions 和 Pages 已实跑成功。
- `daily.yml` 只部署到 **GitHub Pages**，不会更新 `88bb300f9e2c.aime-site.bytedance.net`。Aime 地址是单独上传的静态快照；本次补跑后已手动重部署。
- 启用 Pages 后以 workflow 输出的 `page_url` 为持续更新网址。不要把 Aime 预览地址当作 Pages 地址。
- GitHub 的 cron 是 UTC，`15 2 * * *` 对应北京时间 10:15，不是精确到秒的服务承诺；schedule 只从默认分支运行，还需检查仓库 Actions 是否启用、Pages Source 是否为 GitHub Actions、分支保护是否允许回写。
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
- 测试：`python3 -m unittest discover -s tests -v` 与 `node --test tests/freshness.test.js`；Node 仅用于 CI 测试，无 npm 依赖，也没有引入前端框架。
