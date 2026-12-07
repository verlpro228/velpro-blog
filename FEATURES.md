# Velpro Blog 功能文档

> 依据当前源码核对整理，覆盖前台、知识库、AI 能力、后台 CMS、数据接口与工程化能力。
> 最后核对时间：2026-12-07

## 1. 产品定位

Velpro Blog 是一个 **Vue 3 单页应用 + FastAPI REST API + MySQL** 的全栈个人技术博客，同一个仓库同时承载前台展示、内容管理后台与后端服务。

按使用者划分三类角色：

| 角色 | 能做什么 | 入口 |
| --- | --- | --- |
| 访客 | 浏览首页 / 知识库 / 归档 / 统计 / 项目 / 介绍 / 留言板 / 友链，搜索、阅读、点赞、收藏、导出、订阅 | `/` 等公开页面 |
| AI 使用者 | 在任意页面唤起 AI 助手；在文章页让助手结合当前文章回答；一键生成文章要点总结 | 右下角悬浮球、文章头部按钮、右上角总结胶囊 |
| 管理员 | 登录后台，管理文档、项目、个人介绍，查看看板，修改账号资料与密码 | `/login` → `/admin/*` |

部署形态上，前端静态资源与 Python Serverless 函数由同一平台托管（`vercel.json`），因此前后端同域，无需跨域配置。

---

## 2. 功能总览

| 模块 | 已实现功能 |
| --- | --- |
| 首页 | Hero 标题动效、Three.js 写实地球、文档星球标签、实时统计卡数字滚动、一言卡片、网站特点、使用路径、AI 悬浮球 |
| 知识库 | 文档列表与全文检索、Markdown 渲染与代码高亮、目录、阅读进度、断点续读、点赞、收藏、阅读量、上下篇、相关阅读、评论、图片灯箱、导出、AI 总结 |
| 全局检索 | `Ctrl/Cmd + K` 命令面板，标题 / 标签 / 正文模糊匹配，键盘操作，正文片段高亮 |
| 归档 | 按年份时间线浏览、标签云筛选 |
| 站点统计 | 公开数字卡、浏览量 Top 10、标签分布、近 12 个月产出趋势、近 30 天按日浏览趋势、今日浏览 |
| 项目展示 | 分类筛选、模糊搜索、项目卡片、详情抽屉 |
| 个人介绍 | 简介、联系方式、技能树、工作经验、项目经验、教育背景、成长路径、区块锚点 |
| 留言板 | 基于 GitHub Discussions 的独立留言讨论串 |
| 友情链接 | 友链卡片与申请指引（后台可管理增删改、拖拽排序、显示开关、审核申请） |
| AI 能力 | 流式对话、多轮上下文、边读边问、随时终止、清空会话、文章要点总结、摘要复制 / 收起 / 重新生成 |
| 后台 CMS | JWT 登录、数据看板、文档管理、项目管理（拖拽排序）、介绍管理、友链管理、账号设置 |
| 内容分发 | 文章独立 URL、RSS 2.0 全文输出、运行时 `sitemap.xml`、`robots.txt`、页面级 OG 社交分享卡（服务端注入 + 固定位图配图）、页面级 title / description |
| 工程化 | 类型检查、CI、按需分包、GZip、短缓存、每周数据库内容备份 |

---

## 3. 前台功能

### 3.1 首页 `/`

- **Hero 区**：逐字入场标题、说明文案、能力标签、毛玻璃质感卡片与按钮；桌面端带 GSAP 视差，`prefers-reduced-motion` 时跳过动画。
- **知识星球（Three.js 地球）**：
  - NASA 地球贴图 + 地形法线 + 海洋高光 + 独立云层 + 大气辉光。
  - 每篇文档对应一颗星球标签，随地球自转；悬停显示文章预览气泡，点击直达文章。
  - 贴图加载失败降级为纯色星球；窄屏降级为渐变背景。
  - 视口宽度小于 768px 时**直接卸载** WebGL 场景，避免后台渲染消耗 GPU。
- **实时统计卡**：已发布文档数、在线项目数、累计阅读量，数据来自公开接口与 Pinia 缓存，数字 1.2s 滚动到目标值；数据未就绪时显示占位动效。
- **一言卡片**：请求 hitokoto 免费接口（文学 / 诗词 / 哲学），失败时使用内置语录兜底。
- **网站特点 / 使用路径**：延迟到首屏空闲（`requestIdleCallback`）后再渲染并播放入场动画，不拖慢首屏。
- **全局常驻**：顶部导航、页脚、AI 助手悬浮球与命令面板；文章页额外显示 AI 总结胶囊。

### 3.2 知识库 `/knowledge` 与文章页 `/knowledge/:id`

**检索与列表**

- 基于 Fuse.js 的模糊检索，字段为**标题、标签、正文**，阈值 0.3，输入 220ms 防抖。
- 命中正文时显示关键词前后文片段并高亮命中词；标题 / 标签命中时直接展示摘要。
- 左侧文档列表按创建时间倒序，显示标题、日期与标签；正文命中时额外标记「正文匹配」。
- 列表接口不返回正文大字段，打开单篇时才按需加载全文；空闲 2 秒后渐进预热全部正文，供正文级搜索使用。
- 标签可点击，点击后把标签填入搜索框完成筛选。

**正文阅读**

- Markdown 渲染（markdown-it），代码高亮（highlight.js 按需注册 bash / css / html / js / json / ts / vue）。
- 代码块显示语言标签与「复制」按钮，复制后 1.6s 内反馈；非 HTTPS 环境降级 `execCommand`。
- 图片点击打开灯箱预览。
- 目录（TOC）提取 `h2~h4`：xl 断点右侧粘性常驻并高亮当前章节；小屏折叠在文章顶部。
- 顶部阅读进度条；滚动时实时计算百分比。
- 断点续读：阅读进度在 5%~95% 之间保存到服务端（按匿名访客 ID），再次进入提示「上次读到 x%」，可继续或从头开始；读到 95% 以上自动清除。
- 文章头部显示发布日期、标签数、预计阅读分钟数、阅读量、点赞、收藏、AI 总结、导出。
- 底部上一篇 / 下一篇按列表顺序切换；相关阅读按共同标签数取前 2 篇。
- 评论区基于 Giscus（GitHub Discussions），每篇文档一个独立讨论串，滚动接近时才懒加载，主题随站点深浅色切换。

**互动**

- **阅读量**：每个浏览器会话每篇只上报一次（sessionStorage 去重）。
- **点赞**：可点赞 / 取消，服务端计数；前端乐观更新并本地记录已赞状态，失败自动回滚。
- **收藏**：服务端按匿名访客 ID 存储，可在侧栏「我的收藏」查看，跨页面、跨浏览器不丢。
- **阅读足迹**：服务端存储最近 20 条，支持单条删除与一键清空；列表已过滤掉已删除 / 已转草稿的文档。

**导出（纯前端）**

| 格式 | 说明 |
| --- | --- |
| Markdown | 下载原始 `.md` 内容 |
| JSON | 导出 id、标题、摘要、标签、日期、正文与导出时间 |
| PDF | A4 纵向，按块级元素逐块分页避免文字被切断；html2canvas + jsPDF 动态加载，不进入首屏 |

**页面行为**

- 文章有独立 URL，刷新、收藏、前进后退均可还原；文章确定后用 `router.replace` 补全地址栏，点击切文用 `push` 保留历史。
- 旧版 Hash 链接（`/#/knowledge`）在路由初始化前自动重写为 History 路径。
- 单篇文章会覆盖页面 title 与 description，提升搜索结果质量。
- 文章 URL 由后端直出带文章级 OG meta 的 HTML，社交爬虫不执行 JS 也能抓到标题、摘要与配图（详见第 9 节）。

### 3.3 全局命令面板

- 任意页面 `Ctrl + K`（macOS 为 `Cmd + K`）或点击导航栏搜索按钮唤起。
- 搜索标题、标签、正文，最多展示 8 条结果，正文命中显示片段高亮。
- `↑` / `↓` 切换候选项，`Enter` 打开，`Esc` 关闭。
- 没有输入关键词时展示「最近阅读」5 条作为快捷入口。
- 打开时锁定页面滚动，点击遮罩关闭。

### 3.4 归档 `/archive`

- 全部已发布文档按年份分组、时间倒序展示，每年显示篇数。
- 标签云按出现次数排序，点击标签跳转知识库并自动筛选。
- 点击任意条目进入文章独立 URL。

### 3.5 站点统计 `/stats`

公开数据页，无需登录，接口禁缓存以保证实时：

- 数字卡：已发布文档、在线项目、总浏览量、总点赞数、今日浏览。
- 近 30 天按日浏览趋势折线图，缺失日期补 0；数据来自按日聚合表（非逐条日志，低内存友好）。
- 浏览量 Top 10 横向条形图。
- 标签分布环形图（取前 10）。
- 近 12 个月文档产出折线图，缺失月份补 0 保证 x 轴连续。
- 图表按深色 / 浅色主题分别设置文字与坐标轴颜色。

### 3.6 项目展示 `/projects`

- 分类筛选（全部 + 数据中出现的分类），搜索匹配标题、摘要、技术栈、亮点、核心功能。
- 卡片展示标题、摘要、技术栈与最多 3 条亮点；统一卡片高度，加载中显示骨架屏。
- 「查看项目详情」抽屉展示：分类与周期、摘要、完整技术栈、职责与角色、核心能力点、项目结果。

### 3.7 个人介绍 `/about`

- 头部：姓名、求职目标、个人简介、联系方式链接。
- 右栏区块：专业技能（技能组 + 详细描述）、工作经验、项目经验（复用项目展示数据）、教育背景、成长路径时间线。
- 右侧悬浮锚点菜单定位各区块，滚动时自动高亮当前区块。
- 数据全部来自后台「介绍管理」；项目经验来自项目表，项目改动会同步反映。

### 3.8 留言板 `/guestbook`

- 独立页面，复用 Giscus 评论区，讨论串固定为 `guestbook`。
- 使用 GitHub 账号登录后发言；未配置 Giscus 时整个评论区不渲染。

### 3.9 友情链接 `/links`

- 友链卡片：站点名首字母头像、名称、URL、一句话简介。
- 展示友链申请要求（可访问、已添加本站链接）。
- 前台提供「申请友链」表单（限提交防滥用），提交进入后台待审队列。
- 友链数据存于数据库，后台可增删改、拖拽排序、显示开关、审核申请（见 §5.7）。

### 3.10 主题、响应式与可访问性

- 提供深色 / 浅色两套主题，首次访问跟随系统 `prefers-color-scheme`；手动切换后写入 localStorage，并持续监听系统变化（仅在用户未手动选择时生效）。
- 深色底色采用 GitHub Dark（`#0d1117` / `#161b22`），非纯黑；ECharts、表格气泡、编辑器预览、评论区均单独适配。
- 导航在 `lg`（1024px）起为桌面单行；更窄时改为「图标行 + 胶囊导航行」两行。
- 首页地球、后台表格、统计卡、项目筛选条、文章目录等均按断点调整或降级。
- 装饰性图标带 `aria-hidden`，交互按钮提供 `aria-label` / `title`；灯箱、抽屉、命令面板支持 `Esc` 关闭。

---

## 4. AI 能力

### 4.1 流式对话助手

- 右下角悬浮球，点击打开面板；支持多轮对话、Markdown 渲染、打字机式增量输出。
- `Enter` 发送、`Shift + Enter` 换行；生成中可「停止」，也可点「新对话」回到欢迎语。
- 悬浮球可在视口内**任意位置拖动**：位置写入 localStorage，刷新后恢复；越界自动夹回；两个悬浮球（AI 助手 / AI 总结）重叠时自动上下避让；面板与气泡按球所在半屏自动换边。
- 请求失败会在气泡内追加错误说明并弹出提示；未收到内容时给出兜底文案。
- `VITE_ENABLE_AI_ASSISTANT=false` 可整体隐藏该悬浮球。

### 4.2 边读边问

- 仅在知识库文章页且文章全文已加载时生效。
- 每次提问自动向模型注入一条系统消息：当前文章标题 + 全文，并要求优先结合文章回答；与文章无关的问题按通用助手处理。
- 面板顶部展示关联状态，用户可直接就文中概念追问。

### 4.3 文章 AI 要点总结

- 两个入口：文章头部「AI 总结」按钮、页面右上角 AI 总结胶囊（仅文章页且正文存在时显示）。
- 流式生成 3~5 条核心要点；文章内的摘要卡支持收起 / 展开与重新生成，右上角胶囊面板额外支持一键复制。
- 同一会话内按文档 id 缓存摘要，切换文章保留各自结果；刷新页面后缓存清空。
- 收起只折叠不销毁，不打断后台生成；切换文章会终止进行中的请求。
- 胶囊面板会按球在视口上下半部决定向上或向下展开，并限制最大高度。

### 4.4 服务端代理与降级

- 前端统一请求 `POST /api/ai/chat`，后端用 `httpx` 转发到智谱 GLM（默认 `glm-4-flash-250414`）。
- 上游为 SSE 时逐块透传，非流式响应自动降级为普通 JSON。
- 错误统一转换为 `{ error: { message } }`；未配置 API Key 时返回 500，前端提示但不影响博客其他功能。
- API Key 只存在于服务端环境变量，浏览器不接触凭证。

---

## 5. 后台 CMS

### 5.1 登录与鉴权

- `/login` 账号密码登录，成功后跳转 `redirect` 参数指定页或 `/admin/dashboard`。
- 密码使用 Argon2 哈希存储；JWT HS256，默认有效期 168 小时（7 天）。
- 前端 Pinia 持久化 token 与用户资料；请求自动附带 `Authorization: Bearer`。
- 401 自动清除会话并跳登录页；后台路由 `requiresAuth` 守卫；登录后访问 `/login` 自动跳看板。
- 登录接口限流：同一 IP 5 分钟最多 10 次。
- 首次启动若配置了 `ADMIN_PASSWORD` 且库中无该用户，自动创建管理员；之后以数据库为准。
- `ENVIRONMENT=production` 时若 `JWT_SECRET` 仍为默认值，后端拒绝启动。

### 5.2 数据看板 `/admin/dashboard`

- 六张数字卡：已发布文档、草稿箱、项目数量、今日浏览、总浏览量、总点赞数。
- 浏览量 Top 10 横向条形图、标签分布环形图、近 12 个月产出折线图、近 30 天按日浏览趋势折线图（缺失日期补 0，数据来自 `doc_view_daily`）。
- 加载中显示旋转指示；无数据时展示引导文案。
- ECharts 按需引入，深浅色文字显式适配。

### 5.3 文档管理 `/admin/editor`

- 列表展示标题、简介、标签、发布状态、阅读 / 点赞数、创建时间，可编辑与删除；支持刷新。
- 新增 / 编辑弹窗：
  - 字段：标题、简介、标签（可输入创建）、发布状态（已发布 / 草稿）、Markdown 正文。
  - 三种视图：仅编辑、分栏、仅预览；预览实时渲染。
  - 快捷工具栏：插入 H2、代码块、引用、列表。
  - 统计卡：字数、标题数、预计阅读分钟数、本地草稿保存时间。
  - 本地草稿：内容变化后 500ms 防抖写入 localStorage，按文档 id 分键；新增文档使用 `new` 键，打开新增时清空旧的新增草稿；保存成功后删除对应草稿。
  - 关闭弹窗时若有未保存修改会二次确认。
  - 图片：选择图片后先压缩（最大边 1920、目标 ≤1MB；透明区域铺白底后转 JPEG），再以 blob URL 插入 Markdown 并生成缩略图预览。
- 删除需二次确认，删除后同时清理本地草稿。
- 后台列表包含草稿；草稿在前台列表与详情接口中均不可见（详情返回 404）。

### 5.4 项目管理 `/admin/projects`

- 列表包含前台已隐藏项目；开关直接控制前台可见性，保存后使前台缓存失效，立即生效。
- 拖拽排序：拖动行首手柄调整顺序，显示插入指示线；松手后把 `sortOrder` 归一化为 `0..n-1`，只提交变化的行，失败强制刷新回滚。编辑弹窗不再手工输入序号，新项目默认追加末位。
- 编辑字段：标题、摘要、封面地址、分类、周期、职责角色、技术栈、亮点、核心功能、交付成果、个人职责、量化指标；排序由列表拖拽控制，弹窗内不提供手工序号。
- 多行字段按行拆分为数组；指标为「名称 + 数值」键值对；删除需确认。

### 5.5 介绍管理 `/admin/profile`

- 站点资料：姓名、求职目标、个人简介。
- 联系方式：多组「标签 + 展示值 + 链接」。
- 技能树：多组「技能组标题 + 子项列表」。
- 专业技能详细描述：纯文本，支持换行。
- 工作经验：公司、职位、时间、内容。
- 教育背景：学校、专业、时间、荣誉。
- 成长路径：标题、时间、描述。
- 保存时过滤空行 / 空项，并补齐时间线 id。

### 5.6 账号设置 `/admin/settings`

- 修改昵称与签名，保存后同步到后台侧栏与站点。
- 修改密码：校验原密码，新密码 6~128 位且两次一致；成功后清除会话并跳转登录页。
- 原密码错误返回 400（而非 401），避免被前端拦截器误判为登录失效。

### 5.7 友链管理 `/admin/links`

- 列表含已上架友链与待审核申请；可新增 / 编辑 / 删除，`visible` 开关控制前台展示。
- 拖拽排序：拖动行首手柄调整顺序，保存后把 `sortOrder` 归一化为 `0..n-1`。
- 审核队列：前台提交的申请可「通过」（转为正式友链）或「拒绝」；拒绝可附原因。
- 新增/编辑字段：站点名、URL、一句话简介、头像地址（可选）。

---

## 6. 数据模型

| 表 | 主键 | 关键字段 | 说明 |
| --- | --- | --- | --- |
| `docs` | `id`（`doc-时间戳-随机串`） | `title`、`summary`、`content`(LONGTEXT)、`tags`(JSON)、`create_time`(YYYY-MM-DD)、`views`、`likes`、`status` | `status` 为 `published` / `draft`；正文为大字段，列表接口不查询 |
| `projects` | `id`（`proj-随机串`） | `title`、`summary`、`cover`、`category`、`period`、`role`、`tech_stacks`、`highlights`、`features`、`outcomes`、`responsibilities`、`metrics`、`sort_order`、`visible` | `visible` 控制前台展示；`metrics` 为 `[{label, value}]` |
| `site_profile` | 固定 `main` | `name`、`target`、`summary`、`contacts`、`skill_groups`、`skill_details`、`experiences`、`education`、`timeline` | 单例，个人介绍页数据源 |
| `users` | `id` | `username`、`password_hash`、`name`、`role`、`avatar`、`tagline` | 备份永远不会导出此表 |
| `friend_links` | `id` | `name`、`url`、`description`、`avatar`、`sort_order`、`visible` | 已上架友链，后台可管理 |
| `friend_link_applications` | `id` | `name`、`url`、`description`、`avatar`、`email`/`contact`、`status`、`reason` | 申请人候选；`status` 为 `pending` / `approved` / `rejected` |
| `doc_view_daily` | `doc_id + view_date` | `count` | 按日聚合浏览量（非逐条日志），供按日趋势与今日浏览 |
| `visitor_doc_state` | `visitor_id + doc_id` | `read_at`、`starred`、`starred_at`、`progress`、`updated_at` | 访客阅读状态三合一（历史 / 收藏 / 进度），联合主键天然去重；时间均为毫秒时间戳；文档删除时手动清理 |

表结构由 SQLAlchemy 在应用启动时自动创建（`Base.metadata.create_all`），当前未引入迁移工具。

---

## 7. API 一览

所有接口以 `/api` 为前缀，统一返回 `{ code, data, message }`，`code === 0` 表示成功；根级例外为 `/sitemap.xml`、`/knowledge/:id`（文章级 OG）。分享卡配图为静态文件 `/og-cover.jpg`（1200x630 位图，QQ/飞书/微信不认 SVG，故不用动态 SVG）。

| 方法 | 端点 | 说明 | 鉴权 |
| --- | --- | --- | --- |
| POST | `/api/auth/login` | 登录，返回 token 与用户信息（限流 10 次 / 5 分钟） | 否 |
| GET | `/api/auth/profile` | 当前用户信息 | 是 |
| PUT | `/api/auth/profile` | 更新昵称与签名 | 是 |
| PUT | `/api/auth/password` | 修改密码 | 是 |
| GET | `/api/docs` | 已发布文档列表（不含正文，缓存 30s） | 否 |
| GET | `/api/docs/manage` | 全部文档（含草稿） | 是 |
| GET | `/api/docs/{id}` | 文档详情（含正文，缓存 60s；草稿 404） | 否 |
| POST | `/api/docs` | 新建文档 | 是 |
| PUT | `/api/docs/{id}` | 更新文档 | 是 |
| DELETE | `/api/docs/{id}` | 删除文档 | 是 |
| POST | `/api/docs/{id}/view` | 浏览量 +1（限流 30 次 / 分钟 / IP） | 否 |
| POST | `/api/docs/{id}/like` | 点赞 / 取消点赞（body `{ liked }`） | 否 |
| GET | `/api/links` | 前台友链列表（仅 `visible`） | 否 |
| POST | `/api/links/apply` | 前台提交友链申请（限流防滥用） | 否 |
| GET | `/api/links/manage` | 全部友链（含隐藏） | 是 |
| POST | `/api/links` | 新建友链 | 是 |
| PUT | `/api/links/{id}` | 更新友链 | 是 |
| PUT | `/api/links/{id}/visibility` | 切换前台展示 | 是 |
| DELETE | `/api/links/{id}` | 删除友链 | 是 |
| GET | `/api/links/applications` | 友链申请列表 | 是 |
| POST | `/api/links/applications/{id}/review` | 审核申请（通过 / 拒绝转正式友链） | 是 |
| DELETE | `/api/links/applications/{id}` | 删除友链申请 | 是 |
| GET | `/api/projects` | 前台项目列表（仅 `visible`，缓存 30s） | 否 |
| GET | `/api/projects/manage` | 全部项目（含隐藏） | 是 |
| POST | `/api/projects` | 新建项目 | 是 |
| PUT | `/api/projects/{id}` | 更新项目 | 是 |
| PUT | `/api/projects/{id}/visibility` | 切换前台展示 | 是 |
| DELETE | `/api/projects/{id}` | 删除项目 | 是 |
| GET | `/api/profile` | 站点 / 个人介绍资料 | 否 |
| PUT | `/api/profile` | 更新站点资料 | 是 |
| GET | `/api/stats` | 后台看板统计 | 是 |
| GET | `/api/stats/public` | 前台公开统计（不含草稿数，禁缓存） | 否 |
| GET | `/api/reading/state` | 当前访客的阅读历史 / 收藏 / 进度（需 `X-Visitor-Id` 头） | 否 |
| POST | `/api/reading/read` | 记录一次阅读（返回裁剪后的全量状态） | 否 |
| PUT | `/api/reading/star` | 收藏 / 取消收藏 | 否 |
| PUT | `/api/reading/progress` | 上报阅读进度 | 否 |
| DELETE | `/api/reading/history/{docId}` | 删除单条阅读记录 | 否 |
| DELETE | `/api/reading/history` | 清空阅读记录 | 否 |
| POST | `/api/reading/sync` | 首次接入：合并上报本机旧记录 | 否 |
| GET | `/api/rss.xml` | RSS 2.0 全文订阅源（最近 50 篇） | 否 |
| POST | `/api/ai/chat` | AI 流式对话（SSE 透传） | 服务端 Key |
| GET | `/api/health` | 健康检查 | 否 |
| GET | `/sitemap.xml` | 站点地图（固定页 + 全部已发布文章） | 否 |
| GET | `/knowledge/{id}` | 文章级 OG 社交分享 HTML（爬虫读 meta，真实浏览器加载 SPA；配图指向 `/og-cover.jpg`） | 否 |

后端启动后可访问 FastAPI 交互文档：`http://127.0.0.1:8000/docs`。

---

## 8. 缓存与本地存储

**服务端缓存头**

| 接口 | Cache-Control |
| --- | --- |
| 文档列表 / 项目列表 | `public, max-age=30` |
| 文档详情 | `public, max-age=60` |
| RSS / sitemap | `public, s-maxage=1800, stale-while-revalidate=300` |
| 公开统计 | `no-store` |

**前端缓存**

- 文档列表与激活文章持久化到 localStorage；正文按 id 缓存在内存，切换页面不重复请求。
- 项目列表与后台项目列表各有 60 秒 TTL；后台变更后主动失效前台缓存。
- 正文大字段按需加载，响应经 GZip 压缩（≥1KB）降低传输体积。

**localStorage / sessionStorage 键**

| 键 | 用途 |
| --- | --- |
| `velpro_blog_user` | 登录 token 与用户资料 |
| `velpro_blog_docs` | 文档列表、当前文章、关键词、同步时间 |
| `velpro_blog_theme` | 主题偏好 |
| `velpro_blog_editor_draft:<docId\|new>` | 编辑器本地草稿 |
| `velpro_blog_ai_assistant_pos` | AI 助手悬浮球坐标 |
| `velpro_blog_ai_summary_fab_pos` | AI 总结悬浮球坐标 |
| `velpro_blog_liked_docs` | 已点赞文档 id |
| `velpro_blog_reading` | 阅读历史、收藏、阅读进度的**离线缓存**（真实数据源为服务端） |
| `velpro_blog_visitor_id` | 匿名访客标识（UUID），阅读状态靠它归属到人 |
| `velpro_blog_reading_synced` | 本机旧记录已合并上报服务端的标记 |
| `velpro_blog_viewed_docs`（session） | 本会话已上报浏览量的文档 id |

---

## 9. SEO、订阅与内容分发

- History 路由，每篇文章独立 URL，可分享、可被收录；旧 Hash 链接自动重定向。
- 路由守卫按页面设置 `title`、`description`、`robots`；后台与登录页 `noindex,nofollow`。
- `sitemap.xml` 运行时生成：7 个固定页面 + 全部已发布文章（含 `lastmod`）。
- `robots.txt` 放行全站、屏蔽 `/admin` 与 `/login`，声明 sitemap 地址。
- RSS 2.0：最近 50 篇已发布文章，全文放入 CDATA，每篇指向独立 URL。
- **Open Graph 分享卡**：`/knowledge/:id` 由后端返回带文章级 `og:title` / `og:description` / `og:image` 的 HTML（社交爬虫不执行 JS，SPA 首次返回的 index.html 无法按文章区分）；真实浏览器仍会继续加载 SPA。站点级 `index.html` 同样声明了 `og:image`。
- 分享配图为固定位图 `public/og-cover.jpg`（1200×630，约 180KB），并附带 `og:image:width/height/alt`、`og:image:secure_url`、`twitter:card=summary_large_image` 与旧式 `link rel="image_src"`；文章页 favicon 用位图绝对地址（飞书不认 SVG 图标）。
- 页脚提供 RSS 与友链入口。

---

## 10. 备份与持续集成

- **自动备份**：GitHub Actions 每周日 20:00 UTC（北京时间周一 04:00）执行 `scripts/backup_db.py`，导出 `docs` / `projects` / `site_profile` 为 JSON 提交到 `backups/`；可在 Actions 页手动触发；**不导出 `users` 表**。
- **CI**：推送到 `main` 或发起 PR 时运行前端 `pnpm type-check` + `pnpm build`，以及后端 `python -m compileall backend api scripts`。
- 备份提交带 `[skip ci]`，不会触发 CI。

---

## 11. 影响功能的配置项

| 配置 | 影响 |
| --- | --- |
| `DATABASE_URL` | 必填，MySQL 连接串；缺失则所有内容接口失败 |
| `DB_SSL_CA_PATH` | 云数据库 CA 证书路径，留空则加密但不校验证书 |
| `JWT_SECRET` | 生产必填；默认值时 `ENVIRONMENT=production` 拒绝启动 |
| `JWT_EXPIRE_HOURS` | 登录有效期，默认 168 小时 |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` / `ADMIN_NAME` / `ADMIN_AVATAR` / `ADMIN_TAGLINE` | 首次启动创建管理员；密码为空则不创建 |
| `ENVIRONMENT` | `production` 时启用安全校验 |
| `CORS_ORIGINS` | 跨域白名单，同域部署可不配 |
| `LONGCAT_API_KEY`（兼容 `ZHIPU_API_KEY`） | AI 助手与 AI 总结的必需项，缺失时 AI 不可用 |
| `LONGCAT_BASE_URL` / `LONGCAT_MODEL` | 上游地址与模型，默认智谱 `glm-4-flash-250414` |
| `SITE_URL` | RSS / sitemap 中的链接前缀 |
| `VITE_ENABLE_AI_ASSISTANT` | `false` 时隐藏 AI 助手悬浮球 |
| `VITE_AI_PROXY_ENDPOINT` | AI 请求端点，默认 `/api/ai/chat` |
| `VITE_API_PROXY_TARGET` | 开发环境 Vite 代理目标，默认 `http://127.0.0.1:8000` |
| `GISCUS_CONFIG`（`src/constants/app.ts`） | 评论与留言板的仓库 / 分类 id；留空则前台不渲染评论区 |
| `FRIEND_LINKS`（`src/constants/links.ts`） | 友链数据，需改代码 |

---

## 12. 页面路由

| 路径 | 页面 | 鉴权 |
| --- | --- | --- |
| `/` | 首页 | 否 |
| `/knowledge` | 知识库 | 否 |
| `/knowledge/:id` | 单篇文章（独立 URL） | 否 |
| `/archive` | 归档 | 否 |
| `/stats` | 站点统计 | 否 |
| `/projects` | 项目展示 | 否 |
| `/about` | 个人介绍 | 否 |
| `/guestbook` | 留言板 | 否 |
| `/links` | 友情链接 | 否 |
| `/login` | 登录 | 否（已登录自动跳后台） |
| `/admin/dashboard` | 数据看板 | 是 |
| `/admin/editor` | 文档管理 | 是 |
| `/admin/projects` | 项目管理 | 是 |
| `/admin/profile` | 介绍管理 | 是 |
| `/admin/settings` | 账号设置 | 是 |
| `/admin/links` | 友链管理 | 是 |
| `*` | 404 | 否 |

---

## 13. 快捷键

| 快捷键 | 作用 |
| --- | --- |
| `Ctrl` / `Cmd + K` | 任意页面唤起全局搜索命令面板 |
| `↑` / `↓` | 命令面板切换候选项 |
| `Enter` | 打开选中文章；AI 输入框内发送消息 |
| `Shift + Enter` | AI 输入框内换行 |
| `Esc` | 关闭命令面板 / 图片灯箱 / 详情抽屉（AI 助手面板用「关闭」按钮或点击遮罩） |

---

## 14. 已知限制与未实现项

以下为源码中确认存在的边界，使用或二次开发前需知悉：

1. **编辑器图片不持久化**：图片压缩后以 blob URL 插入 Markdown，仅当前会话可见；未接入对象存储或图床，刷新 / 发布后图片失效。
2. **AI 总结缓存仅在当前会话**：缓存在模块级 Map 中，刷新页面即丢失；未做跨会话缓存或站点级 RAG。
3. **限流为进程内实现**：Serverless 多实例下只能约束单实例，不是分布式限流。
4. **无数据库迁移与自动化测试**：建表靠启动时 `create_all`，未引入 Alembic；仓库无 pytest / Vitest 用例。
5. **评论依赖外部服务**：文章评论与留言板均依赖 GitHub Discussions + Giscus；未配置时整块不渲染，且需要访客拥有 GitHub 账号。
6. **项目 `metrics` 与 `cover` 前台未渲染**：后台可编辑封面与量化指标，前台卡片 / 详情抽屉当前只展示标题、摘要、技术栈、亮点、职责、核心功能与成果。
7. **首页地球在小于 768px 时不渲染**：出于 GPU 与电量考虑主动卸载，移动端以渐变背景替代。
8. **AI 功能依赖服务端 Key**：未配置 `LONGCAT_API_KEY` 时助手与总结不可用，博客其余功能正常。
9. **纯静态托管不可用**：GitHub Pages 等不带后端的托管方式下，知识库、项目、介绍等依赖接口的内容无法加载。
10. **国内 IM 的 PC 端聊天卡片不展示分享配图**：飞书、QQ、微信 PC 端聊天里的链接卡片只渲染站点图标 + 标题 + 描述，不使用 `og:image`（掘金等大站同样如此）；配图在飞书云文档、手机端卡片等场景才生效。站点侧已验证爬虫可正常取图（`og:image` 返回 200 / `image/jpeg`）。
11. **阅读状态依赖本机匿名标识**：阅读历史 / 收藏 / 进度按 `localStorage` 里的匿名访客 ID 归属，换设备或清除站点数据会生成新标识、旧记录读不回来；服务端已有 `updated_at` 索引，但尚未实现定期清理长期不活跃的访客行。

---

## 15. 快速启动与验证

```bash
# 1. 安装依赖
pnpm install
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# 2. 配置环境变量
copy .env.example .env
# 至少填写 DATABASE_URL、JWT_SECRET、ADMIN_PASSWORD；启用 AI 再填 LONGCAT_API_KEY

# 3. 启动后端（8000）
python -m uvicorn backend.app.main:app --reload --reload-dir backend --port 8000

# 4. 启动前端（5173，/api 与 /sitemap.xml 已代理到后端）
pnpm dev
```

验证入口：

- 前台：`http://localhost:5173`
- 后台：`http://localhost:5173/login`（使用 `.env` 中的管理员账号）
- 接口文档：`http://127.0.0.1:8000/docs`
- 健康检查：`http://127.0.0.1:8000/api/health`

可选：导入示例内容

```bash
pnpm dlx tsx scripts/export-docs.ts > scripts/docs-seed.json
python scripts/seed_docs.py
python scripts/seed_content.py
python scripts/backup_db.py   # 手动备份内容到 backups/
```
