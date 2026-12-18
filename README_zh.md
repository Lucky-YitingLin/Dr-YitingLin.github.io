# 林一挺（Yiting Lin）个人学术主页

[English](README.md) | **简体中文**

本仓库为 **林一挺（Yiting Lin）** 的个人学术主页源码，基于 **Jekyll**（Academic Pages / Minimal Mistakes 主题）构建，并通过 GitHub Pages 部署于 **[https://www.yitinglin.top/](https://www.yitinglin.top/)**。

站点支持**中英文双语切换**、**单源论文与学术服务数据维护**、**Google Scholar 每日智能抓取 + ORCID 审稿自动同步**、**完整 SEO 结构化优化**以及 **GitHub Actions 自动构建部署**。

## 核心特性

- **完整中英文双语架构（`/` 与 `/zh/`）**：覆盖首页、**发表论文（Publications）**、**同行评审（Reviewer）**、**荣誉获奖（Awards）**、**经历（Experience）**、**学术报告（Talks）**、**博客文章（Blog Posts）** 与 **其他（Others）**，全部基于统一的 YAML/Markdown 单源数据渲染。
- **单源论文管理与单篇实时引用数**：每篇论文仅需在 `_publications/` 中维护一份 Markdown 文件，自动同步更新中英文论文列表（按在线发表年份分组、跨年倒序连续编号）、详情页及首页 **NEWS**。荣誉标签（`New`、`Invited`、`ESI Hot`、`ESI Highly Cited`）置顶于论文前，期刊指标（`SCIE`/`ESCI`、`JCR`、`IF`、`CCF-A/B/C`、`EI`）、纯图标 `GitHub`/`Web` 按钮、单篇 Google Scholar 实时引用数（`assets/js/scholar-citations.js`）与获奖信息分层展示于下方。
- **数据驱动的统一卡片化页面**：
  - **同行评审（`/Reviewer/` & `/zh/reviewer/`）**：由 `_data/reviewer.yml` 驱动的自适应双列浅色卡片（25 本含证书期刊），并每日自动同步 **ORCID Public API v3.0** 审稿期刊记录（`orcid_reviews.json` + `assets/js/orcid-reviews.js`）。
  - **经历（`/experience/` & `/zh/experience/`）**：由 `_data/teaching.yml` 统一管理工作经历、科研经历、编程教学与志愿服务（保留 `/teaching/` 跳转兼容）。
  - **学术报告与会议服务（`/talks/` & `/zh/talks/`）**：由 `_data/talks.yml` 驱动，展示会议报告与参会经历（如 Inscrypt 2026 · SCIEN 2026）及按 `CCF-A` / `CCF-B` / `CCF-C` / `EI` 分级着色的会议审稿卡片。
  - **其他（`/others/` & `/zh/others/`）**：由 `_data/others.yml` 管理研究兴趣标签、发明专利与软件著作权卡片。
- **高可用 Google Scholar 与 ORCID 定时同步**：每日北京时间 **00:00（`16:00 UTC`）** 自动运行（10 分钟硬超时保护）；优先尝试免费普通抓取，**连续失败 2 天才自动调用 Scrapingdog / SerpApi 兜底**，并独立并行同步 ORCID 审稿记录，失败时保留旧缓存不覆盖。
- **完善的技术 SEO**：内置 `<meta name="description">`、`<meta name="keywords">`、Open Graph、中英文互指 `hreflang`（`en`、`zh-CN`、`x-default`）、Schema.org `Person` 与 `WebSite` 结构化数据、规范化单域名 `CNAME`（`www.yitinglin.top`）及 `robots.txt`（指向 `sitemap.xml`）。

## 仓库目录结构

```text
.
├── _config.yml                 # Jekyll 核心配置、作者资料（含 Web of Science）、SEO 与插件配置
├── _data/
│   ├── homepage.yml            # 学术指标、首页代表性论文分组及中英文文案
│   ├── navigation.yml          # 中英文顶部导航：Publications → Reviewer → Awards → Experience → Talks → Blog Posts → Others
│   ├── reviewer.yml            # 已核验期刊审稿清单与证书链接
│   ├── talks.yml               # 会议报告与分级会议审稿服务数据
│   ├── teaching.yml            # 工作、科研、教学与志愿经历数据
│   ├── others.yml              # 研究兴趣、发明专利与软件著作权数据
│   ├── ui-text.yml             # 界面多语言文本与论文标签文案
│   └── authors.yml             # 作者扩展信息
├── _includes/                  # 可复用 Liquid 模板（SEO、论文格式化引用、标签、卡片、NEWS 等）
├── _layouts/                   # 页面布局模板
├── _pages/                     # 英文页面（about.md、publications.html、Reviewer.html、talks.html、teaching.html 等）
│   └── zh/                     # 简体中文镜像页面（/zh/）
├── _publications/              # 全部论文的单源 Markdown 记录
├── _sass/                      # SCSS 样式表（_publications.scss、_sidebar.scss、_page.scss 等）
├── _posts/                     # 博客文章
├── assets/
│   └── js/
│       ├── scholar-citations.js  # 前端单篇 Google Scholar 引用数动态加载脚本
│       └── orcid-reviews.js      # 前端 ORCID 审稿期刊动态加载脚本
├── google_scholar_crawler/
│   ├── main.py                 # 分级容错 Google Scholar + 并发 ORCID 审稿同步脚本
│   └── requirements.txt        # Python 依赖（requests、bibtexparser 1.x、scholarly）
├── .github/workflows/
│   ├── jekyll-gh-pages.yml     # Jekyll 构建与 GitHub Pages 自动部署工作流
│   └── google_scholar_crawler.yaml  # 每日定时抓取 Google Scholar 与 ORCID 数据工作流
├── Certificates/               # 审稿与学术证书文件
├── files/                      # 可下载文档（如简历、PDF 等）
├── images/                     # 站点图片与头像
├── CNAME                       # 单一规范主域名（www.yitinglin.top）
├── robots.txt                  # 搜索引擎爬虫规则与 Sitemap 声明
├── Dockerfile                  # 本地容器化构建环境配置
└── Gemfile                     # Ruby / Jekyll 依赖声明
```

## 内容维护指南

### 1. 新增或更新论文（`_publications/`）

每篇论文在 `_publications/` 中只需维护**一份 Markdown 记录**，常用 Front Matter 字段说明如下：

| 字段 | 说明 |
| :--- | :--- |
| `date` | 在线发表日期（`YYYY-MM-DD`），用于论文排序和按年份分组。 |
| `doi` | 裸 DOI（不含 `https://doi.org/` 前缀），用于首页代表性论文匹配。 |
| `category` | 论文类别：`manuscripts`（期刊论文）、`conferences`（会议论文）或 `books`（专著）。 |
| `publication_year` | 可选。正式卷期年份与在线发表年份不同时，用于详情页展示年份。 |
| `full_citation` | 包含全体作者的完整引用；未设置时默认回退使用 `citation`。 |
| `corresponding_author` | 设为 `true` 时将作者名标注为通信作者 `Yiting Lin*`。 |
| `journal_index` | 期刊检索类型，如 `SCIE`、`ESCI`、`SSCI`。 |
| `jcr` / `impact_factor` | JCR 分区（如 `JCR-Q1`）与影响因子（如 `7.5`）。 |
| `ccf` / `ei` | CCF 分级（`CCF-A`、`CCF-B`、`CCF-C`）与 EI 检索标记（`ei: true`）。 |
| `scholar_pub_id` | 可选。当论文标题与 Google Scholar 略有差异时，指定精确的 `author_pub_id` 用于引用数匹配。 |
| `code_url` | 可选。开源代码 GitHub 仓库链接（前端渲染为纯图标按钮）。 |
| `invited` / `esi_hot` / `esi_highly_cited` | 设为 `true` 时展示对应荣誉标签及卡片高亮样式。 |

### 2. 更新其他页面数据（`_data/*.yml`）

- **首页（`_data/homepage.yml`）**：维护学术指标保底值与首页代表作清单（支持 `new`、`award` 及 `ESI Hot` / `ESI Highly Cited` 子分组）。
- **同行评审（`_data/reviewer.yml`）**：维护已核验审稿期刊与证书链接；ORCID 审稿记录由定时脚本自动增量同步。
- **经历（`_data/teaching.yml`）**：统一维护中英文工作经历、科研经历、编程教学与志愿服务。
- **学术报告（`_data/talks.yml`）**：维护会议报告经历及会议审稿列表（支持 `ccf`、`ei`、`tier` 分级配色）。
- **其他（`_data/others.yml`）**：维护研究兴趣、发明专利与软件著作权信息。

## 本地预览

### 使用 Ruby / Bundler

```bash
bundle install
bundle exec jekyll serve -l -H localhost
```

启动后在浏览器访问 `http://localhost:4000`。修改 `_config.yml` 后需重启服务生效。

### 使用 Docker

```bash
docker build -t homepage .
docker run --rm -p 4000:4000 -v "$PWD":/usr/src/app homepage
```

## GitHub Actions 工作流与 Secrets 配置

- **站点构建部署（`jekyll-gh-pages.yml`）**：推送到 `main` 分支或手动触发（`workflow_dispatch`）时自动构建并发布至 GitHub Pages。
- **引用与审稿数据更新（`google_scholar_crawler.yaml`）**：
  - 每日北京时间 **00:00（`0 16 * * *`）** 自动运行（硬超时 `10 分钟`），也支持手动触发并通过 `force_api` 开关按需立即启用 API 兜底。
  - **智能分级抓取策略**：每天先尝试免费 `scholarly`（45 秒直连 → 60 秒 FreeProxies），通过 `google-scholar-stats` 分支中的 `gs_crawler_state.json` 记录连续失败天数；仅在**连续 2 天普通抓取失败**（或手动勾选 `force_api`）时才调用 **Scrapingdog**（或 **SerpApi**）接口，成功后自动清零计数。
  - 每次将 `gs_data.json`、`gs_data_shieldsio.json`、`gs_data_shieldsio_hindex.json`、`orcid_reviews.json` 与 `gs_crawler_state.json` 同步推送至 `google-scholar-stats` 分支。

| Repository Secret | 是否必填 | 用途说明 |
| :--- | :---: | :--- |
| `GOOGLE_SCHOLAR_ID` | 必填 | Google Scholar 作者 ID（如 `yh9vRvQAAAAJ`）。 |
| `SCRAPINGDOG_API_KEY` | 推荐 | Scrapingdog Google Scholar Author API 兜底密钥（每月免费重置额度）。 |
| `SERPAPI_KEY` | 可选 | SerpApi 备用兜底密钥。 |
| `ORCID_ID` | 可选 | 用于同步审稿期刊的 ORCID 号（未设置时默认 `0000-0003-4159-3132`）。 |

## 开源许可

本仓库基于 Academic Pages / Minimal Mistakes 模板定制，遵循 [MIT License](LICENSE) 开源协议。
