# 林一挺（Yiting Lin）个人学术主页

[English](README.md) | **简体中文**

本仓库为 **林一挺（Yiting Lin）** 的个人学术主页源码，基于 **Jekyll**（Academic Pages / Minimal Mistakes 主题）构建，并通过 GitHub Pages 部署于 **[https://www.yitinglin.top/](https://www.yitinglin.top/)**。

站点支持**中英文双语切换**、**单源论文管理**、**Google Scholar 引用与 H 指数自动更新**以及 **GitHub Actions 自动构建部署**。

## 核心特性

- **完整中英文双语架构（`/` 与 `/zh/`）**：主页、发表论文、学术报告、教学经历、作品集、博客文章、个人简历、研究指南及学术兼职/获奖页面均提供中英文版本，底层共用同一套论文与配置数据。
- **单源论文数据维护**：每篇论文仅需在 `_publications/` 中维护一份 Markdown 文件，构建时自动同步更新中英文 Publications 列表（按在线发表年份分组、跨年倒序连续编号）、论文详情页及首页 **NEWS** 动态。
- **首页代表性论文分组与高亮**：通过 `_data/homepage.yml` 统一配置 **Main Representative Publications** 与 **Other Representative Publications**（细分 `ESI Hot Paper` 和 `ESI Highly Cited Paper` 两个子分组），并按优先级自动呈现卡片背景色（`New` 浅蓝 > `ESI Hot Paper` 浅红 > `ESI Highly Cited Paper` 浅绿）。
- **Google Scholar 指标自动抓取**：通过定时 GitHub Actions 工作流每日自动抓取引用次数与 H 指数，并推送至 `google-scholar-stats` 分支。
- **自动化部署**：推送至 `main` 分支后自动触发 GitHub Actions 构建并发布至 GitHub Pages，绑定自定义域名（`CNAME`）。

## 仓库目录结构

```text
.
├── _config.yml                 # Jekyll 核心配置、作者信息、集合与插件配置
├── _data/
│   ├── homepage.yml            # 学术指标、首页代表性论文分组及中英文文案
│   ├── navigation.yml          # 英文（main）与中文（zh）顶部导航栏配置
│   ├── ui-text.yml             # 界面多语言文本与论文标签文案
│   └── authors.yml             # 作者扩展信息
├── _includes/                  # 可复用 Liquid 局部模板（代表作列表、学术指标、标签、NEWS 等）
├── _layouts/                   # 页面布局模板
├── _pages/                     # 英文页面（about.md、publications.html、cv.md、Reviewer.html 等）
│   └── zh/                     # 简体中文镜像页面（/zh/）
├── _publications/              # 全部论文的单源 Markdown 记录
├── _sass/                      # SCSS 样式表（含 _publications.scss 卡片与标签样式）
├── _talks/                     # 学术报告集合
├── _teaching/                  # 教学经历集合
├── _portfolio/                 # 作品集集合
├── _posts/                     # 博客文章
├── assets/                     # CSS、JS、字体等静态资源
├── google_scholar_crawler/     # Google Scholar 引用数据抓取 Python 脚本
├── .github/workflows/
│   ├── jekyll-gh-pages.yml     # Jekyll 构建与 GitHub Pages 自动部署工作流
│   └── google_scholar_crawler.yaml  # 定时抓取 Google Scholar 引用数据工作流
├── Certificates/               # 学术与审稿证书文件
├── files/                      # 可下载文档（如简历、PDF 等）
├── images/                     # 站点图片与头像
├── CNAME                       # 自定义域名配置（www.yitinglin.top）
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
| `publication_year` | 可选。当正式卷期年份与在线发表年份不同时，引用保留正式卷期年份，可用此字段指定详情页展示年份。 |
| `full_citation` | 包含全体作者的完整引用；未单独设置时默认回退使用 `citation`。 |
| `code_url` | 可选。该论文对应的 GitHub 代码仓库链接。 |
| `invited` | 设为 `true` 时显示 **Invited Paper** 标记。 |
| `esi_hot` | 设为 `true` 时显示 **ESI Hot Paper** 标记及对应高亮样式。 |
| `esi_highly_cited` | 设为 `true` 时显示 **ESI Highly Cited Paper** 标记及对应高亮样式。 |

> GitHub Pages 构建时会自动更新中英文 **Publications** 页面与首页 **NEWS**。论文按在线发表年份分组，并按收录总数跨年倒序连续编号。

### 2. 更新首页代表性论文与学术指标（`_data/homepage.yml`）

- **学术指标（`research_metrics`）**：`first_publication_year`、`publication_count_floor`、`esi_hot_papers`、`esi_highly_cited_papers` 在此手动维护；引用次数和 H 指数由 Google Scholar 工作流自动更新。
- **代表性论文（`representative_publications`）**：
  - **主要代表性论文（`featured_heading`）**：通过 `doi` 清单选取；可设置 `new: true` 标记最新论文，并可通过 `award` 字段添加中英文获奖信息。
  - **其他代表性论文（`other_heading`）**：通过 `subgroups` 划分为 `other_hot_heading`（**ESI Hot Paper / ESI 热点论文**）和 `other_cited_heading`（**ESI Highly Cited Paper / ESI 高被引论文**）两个小节。
- **卡片背景色优先级**：首页 Representative Publications 区域按互斥优先级渲染卡片背景：**`New`（浅蓝色） > `ESI Hot Paper`（浅红色） > `ESI Highly Cited Paper`（浅绿色） > 普通论文（无背景）**。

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

## GitHub Actions 工作流

- **站点构建部署（`jekyll-gh-pages.yml`）**：推送到 `main` 分支或手动触发（`workflow_dispatch`）时，自动执行 Jekyll 构建并部署至 GitHub Pages。
- **引用数据更新（`google_scholar_crawler.yaml`）**：每日 `UTC 00:00` 定时运行（同时支持 `page_build` 与手动触发），依赖仓库 Secret 中的 `GOOGLE_SCHOLAR_ID`，抓取结果强制推送至 `google-scholar-stats` 分支。

## 开源许可

本仓库基于 Academic Pages / Minimal Mistakes 模板定制，遵循 [MIT License](LICENSE) 开源协议。
