# Yiting Lin's Academic Homepage

**English** | [简体中文](README_zh.md)

Source repository for the personal academic homepage of **Yiting Lin (林一挺)**, deployed on GitHub Pages at **[https://www.yitinglin.top/](https://www.yitinglin.top/)**.

Built with **Jekyll** (based on Academic Pages / Minimal Mistakes), the site features a full **English / Simplified Chinese** bilingual architecture, single-source publication & service data management, automated **Google Scholar** citation tracking & **ORCID** peer-review synchronization, structured **SEO** metadata, and CI/CD deployment via GitHub Actions.

## Key Features

- **Bilingual Architecture (`/` & `/zh/`)**: Full English and Simplified Chinese versions of the homepage, **Publications**, **Reviewer**, **Awards**, **Experience**, **Talks**, **Blog Posts**, and **Others** pages, sharing unified YAML/Markdown data sources.
- **Single-Source Publication Management & Live Per-Paper Citations**: Each paper is maintained as one Markdown file in `_publications/`. Jekyll automatically generates bilingual publication lists (grouped by online publication year with continuous reverse numbering), individual detail pages, and the homepage **NEWS** feed. Inline honor badges (`New`, `Invited`, `ESI Hot`, `ESI Highly Cited`) appear before the citation, while journal metrics (`SCIE`/`ESCI`, `JCR`, `IF`, `CCF-A/B/C`, `EI`), icon-only `GitHub`/`Web` buttons, live per-paper Google Scholar citation counts (`assets/js/scholar-citations.js`), and paper awards render cleanly below.
- **Data-Driven Academic Pages**:
  - **Reviewer (`/Reviewer/` & `/zh/reviewer/`)**: 2-column pastel card grid backed by `_data/reviewer.yml` (25 verified journals with certificates) plus live synchronization of peer-review journals from **ORCID Public API v3.0** (`orcid_reviews.json` + `assets/js/orcid-reviews.js`).
  - **Experience (`/experience/` & `/zh/experience/`)**: Unified Working Experience, Research Experience, Programming Teaching, and Volunteering backed by `_data/teaching.yml` (with redirects from `/teaching/`).
  - **Talks & Conference Service (`/talks/` & `/zh/talks/`)**: Conference presentations & participation (including Inscrypt 2026 · SCIEN 2026) and color-tiered conference peer-review cards (`CCF-A`, `CCF-B`, `CCF-C`, `EI`, and others) backed by `_data/talks.yml`.
  - **Others (`/others/` & `/zh/others/`)**: Research interests, invention patents, and computer software copyrights backed by `_data/others.yml`.
- **Resilient Google Scholar & ORCID Automation**: A scheduled GitHub Actions workflow runs daily at **00:00 Beijing Time (`16:00 UTC`)** with a 10-minute hard timeout, trying free `scholarly` (direct → FreeProxies) first and automatically falling back to **Scrapingdog** or **SerpApi** only after **2 consecutive days** of normal failure, while preserving cached stats and syncing ORCID peer reviews independently.
- **Technical SEO Ready**: Standard `<meta name="description">`, `<meta name="keywords">`, Open Graph metadata, bilingual `hreflang` (`en`, `zh-CN`, `x-default`), Schema.org `Person` & `WebSite` JSON-LD, single canonical `CNAME` (`www.yitinglin.top`), and `robots.txt` pointing to `sitemap.xml`.

## Repository Structure

```text
.
├── _config.yml                 # Core Jekyll config, author profile (incl. Web of Science), SEO & plugins
├── _data/
│   ├── homepage.yml            # Research metrics, representative publications, and bilingual labels
│   ├── navigation.yml          # Header menus: Publications → Reviewer → Awards → Experience → Talks → Blog Posts → Others
│   ├── reviewer.yml            # Verified journal peer-review list & certificate links
│   ├── talks.yml               # Conference presentations & tiered conference peer-review service
│   ├── teaching.yml            # Working, research, teaching, and volunteering experience
│   ├── others.yml              # Research interests, invention patents, and software copyrights
│   ├── ui-text.yml             # Localized UI strings and publication badge labels
│   └── authors.yml             # Author metadata
├── _includes/                  # Reusable Liquid templates (SEO, formatted citations, badges, cards, news)
├── _layouts/                   # Page layouts
├── _pages/                     # English pages (about.md, publications.html, Reviewer.html, talks.html, teaching.html, etc.)
│   └── zh/                     # Simplified Chinese mirrored pages (/zh/)
├── _publications/              # Single-source Markdown records for all papers
├── _sass/                      # SCSS stylesheets (_publications.scss, _sidebar.scss, _page.scss, etc.)
├── _posts/                     # Blog posts
├── assets/
│   └── js/
│       ├── scholar-citations.js  # Frontend per-paper Google Scholar citation loader
│       └── orcid-reviews.js      # Frontend ORCID peer-review journal loader
├── google_scholar_crawler/
│   ├── main.py                 # Tiered Google Scholar + parallel ORCID peer-review crawler
│   └── requirements.txt        # Python dependencies (requests, bibtexparser 1.x, scholarly)
├── .github/workflows/
│   ├── jekyll-gh-pages.yml     # Build & deploy Jekyll site to GitHub Pages
│   └── google_scholar_crawler.yaml  # Daily Google Scholar & ORCID stats workflow
├── Certificates/               # Reviewer & academic certificates
├── files/                      # Downloadable documents (e.g., PDFs, CV)
├── images/                     # Site and profile images
├── CNAME                       # Single canonical custom domain (www.yitinglin.top)
├── robots.txt                  # Crawler directives and sitemap declaration
├── Dockerfile                  # Containerized local build environment
└── Gemfile                     # Ruby / Jekyll dependencies
```

## Maintaining Content

### 1. Adding or Updating Publications (`_publications/`)

Maintain **one Markdown file per publication** inside `_publications/`. Key front matter fields:

| Field | Description |
| :--- | :--- |
| `date` | Online publication date (`YYYY-MM-DD`), used for sorting and year grouping. |
| `doi` | Bare DOI string (without `https://doi.org/`), used to match representative publications. |
| `category` | Publication type: `manuscripts` (Journal Articles), `conferences` (Conference Papers), or `books` (Books). |
| `publication_year` | Optional display year for the detail page when the formal volume/issue year differs from the online year. |
| `full_citation` | Full citation including all authors (falls back to `citation` if omitted). |
| `corresponding_author` | Set to `true` to mark `Yiting Lin*` as corresponding author. |
| `journal_index` | Indexing badge(s), e.g., `SCIE`, `ESCI`, `SSCI`. |
| `jcr` / `impact_factor` | Journal JCR quartile (e.g., `JCR-Q1`) and Impact Factor (e.g., `7.5`). |
| `ccf` / `ei` | CCF rank (`CCF-A`, `CCF-B`, `CCF-C`) and `ei: true` for EI-indexed venues. |
| `scholar_pub_id` | Optional Google Scholar `author_pub_id` for exact citation matching when titles differ slightly. |
| `code_url` | Optional GitHub repository URL (rendered as an icon-only button). |
| `invited` / `esi_hot` / `esi_highly_cited` | Set to `true` to display honor badges and highlight styling. |

### 2. Updating Other Pages (`_data/*.yml`)

- **Homepage (`_data/homepage.yml`)**: Update research metrics floors and representative publications (`new`, `award`, and `ESI Hot` / `ESI Highly Cited` subgroups).
- **Reviewer (`_data/reviewer.yml`)**: Add or update verified journals and certificate links; ORCID peer-review records sync automatically into the live section.
- **Experience (`_data/teaching.yml`)**: Maintain working experience, research experience, programming teaching, and volunteering items in EN/ZH.
- **Talks (`_data/talks.yml`)**: Add conference presentations and conference peer-review entries (`ccf`, `ei`, `tier`).
- **Others (`_data/others.yml`)**: Update research interests, invention patents, and software copyrights.

## Local Development

### Using Ruby / Bundler

```bash
bundle install
bundle exec jekyll serve -l -H localhost
```

Then open `http://localhost:4000` in your browser. Changes to `_config.yml` require restarting the server.

### Using Docker

```bash
docker build -t homepage .
docker run --rm -p 4000:4000 -v "$PWD":/usr/src/app homepage
```

## GitHub Actions Workflows & Secrets

- **Deploy Jekyll (`jekyll-gh-pages.yml`)**: Automatically builds and deploys the site to GitHub Pages on pushes to `main` (or manual `workflow_dispatch`).
- **Get Citation Data (`google_scholar_crawler.yaml`)**:
  - Runs **daily at 00:00 Beijing Time (`0 16 * * *`)** with `timeout-minutes: 10`, plus manual `workflow_dispatch` (with an optional `force_api` boolean input).
  - **Smart Fallback Logic**: Always tries free `scholarly` (45s direct → 60s FreeProxies) first. Tracks consecutive normal failures in `gs_crawler_state.json` on the `google-scholar-stats` branch; only after **2 consecutive days** of normal failure (or `force_api: true`) does it call **Scrapingdog** (or **SerpApi**), then resets the counter on success.
  - Publishes `gs_data.json`, `gs_data_shieldsio.json`, `gs_data_shieldsio_hindex.json`, `orcid_reviews.json`, and `gs_crawler_state.json` to the `google-scholar-stats` branch.

| Repository Secret | Required | Purpose |
| :--- | :---: | :--- |
| `GOOGLE_SCHOLAR_ID` | Yes | Google Scholar author ID (`yh9vRvQAAAAJ`). |
| `SCRAPINGDOG_API_KEY` | Recommended | Scrapingdog Google Scholar Author API fallback key (monthly free tier). |
| `SERPAPI_KEY` | Optional | Secondary SerpApi Google Scholar Author API fallback key. |
| `ORCID_ID` | Optional | ORCID identifier for peer-review sync (defaults to `0000-0003-4159-3132`). |

## License

This repository is licensed under the [MIT License](LICENSE), built upon the Academic Pages / Minimal Mistakes Jekyll theme.
