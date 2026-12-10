# Yiting Lin's Academic Homepage

**English** | [简体中文](README_zh.md)

Source repository for the personal academic homepage of **Yiting Lin (林一挺)**, deployed on GitHub Pages at **[https://www.yitinglin.top/](https://www.yitinglin.top/)**.

Built with **Jekyll** (based on Academic Pages / Minimal Mistakes), the site features a full **English / Simplified Chinese** bilingual layout, single-source publication management, automated **Google Scholar** citation tracking, and CI/CD deployment via GitHub Actions.

## Key Features

- **Bilingual Architecture (`/` & `/zh/`)**: Full English and Simplified Chinese versions of the homepage, publications, talks, teaching, portfolio, blog posts, CV, research guide, and academic service pages, sharing a single underlying data source.
- **Single-Source Publication Management**: Each paper is maintained as one Markdown file in `_publications/`. During build, Jekyll automatically generates bilingual publication lists (grouped by online publication year with continuous reverse numbering), individual detail pages, and the homepage **NEWS** feed.
- **Highlighted Representative Publications**: Configurable via `_data/homepage.yml`, supporting **Main Representative Publications** and categorized **Other Representative Publications** (`ESI Hot Paper` and `ESI Highly Cited Paper` subgroups), with color-coded cards by priority (`New` in light blue, `ESI Hot Paper` in light red, `ESI Highly Cited Paper` in light green).
- **Automated Google Scholar Metrics**: A scheduled GitHub Actions workflow crawls Google Scholar daily to keep total citations and H-index up to date on the `google-scholar-stats` branch.
- **Automated Deployment**: Pushing to `main` triggers GitHub Actions to build and deploy the site to GitHub Pages with custom domain support (`CNAME`).

## Repository Structure

```text
.
├── _config.yml                 # Core Jekyll configuration, author profile, collections & plugins
├── _data/
│   ├── homepage.yml            # Research metrics, representative publications, and bilingual labels
│   ├── navigation.yml          # Header navigation menus for English (main) and Chinese (zh)
│   ├── ui-text.yml             # Localized UI strings and publication badge labels
│   └── authors.yml             # Author metadata
├── _includes/                  # Reusable Liquid templates (representative publications, metrics, badges, news)
├── _layouts/                   # Page layouts
├── _pages/                     # English pages (about.md, publications.html, cv.md, Reviewer.html, etc.)
│   └── zh/                     # Simplified Chinese mirrored pages (/zh/)
├── _publications/              # Single-source Markdown records for all papers
├── _sass/                      # SCSS stylesheets (including _publications.scss for cards and badges)
├── _talks/                     # Academic talks collection
├── _teaching/                  # Teaching experience collection
├── _portfolio/                 # Portfolio items collection
├── _posts/                     # Blog posts
├── assets/                     # Compiled CSS, JS, fonts, and static assets
├── google_scholar_crawler/     # Python script to fetch Google Scholar citations and H-index
├── .github/workflows/
│   ├── jekyll-gh-pages.yml     # Build & deploy Jekyll site to GitHub Pages
│   └── google_scholar_crawler.yaml  # Scheduled Google Scholar citation crawler
├── Certificates/               # Academic and service certificates
├── files/                      # Downloadable documents (e.g., PDFs, CV)
├── images/                     # Site and profile images
├── CNAME                       # Custom domain configuration (www.yitinglin.top)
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
| `publication_year` | Optional display year for the detail page when the formal volume/issue year differs from the online publication year. |
| `full_citation` | Full citation including all authors (falls back to `citation` if omitted). |
| `code_url` | Optional GitHub repository URL for the paper's source code. |
| `invited` | Set to `true` to display the **Invited Paper** badge. |
| `esi_hot` | Set to `true` to display the **ESI Hot Paper** badge and highlight styling. |
| `esi_highly_cited` | Set to `true` to display the **ESI Highly Cited Paper** badge and highlight styling. |

> During GitHub Pages builds, both the English and Chinese **Publications** pages and the homepage **NEWS** section update automatically. Entries are grouped by online publication year and numbered continuously in descending order across years.

### 2. Updating Representative Publications & Metrics (`_data/homepage.yml`)

- **Research Metrics (`research_metrics`)**: Update `first_publication_year`, `publication_count_floor`, `esi_hot_papers`, and `esi_highly_cited_papers` manually here. Citations and H-index are fetched automatically by the Google Scholar workflow.
- **Representative Publications (`representative_publications`)**:
  - **Main Representative Publications (`featured_heading`)**: List papers by `doi`. Set `new: true` to highlight a newly published paper, and optionally add a bilingual `award` (`en` / `zh`).
  - **Other Representative Publications (`other_heading`)**: Organized into `subgroups` (`other_hot_heading` for **ESI Hot Paper** and `other_cited_heading` for **ESI Highly Cited Paper**).
- **Card Highlight Priority**: In the homepage Representative Publications section, card backgrounds follow a mutually exclusive priority order: **`New` (light blue) > `ESI Hot Paper` (light red) > `ESI Highly Cited Paper` (light green) > Default (no background)**.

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

## GitHub Actions Workflows

- **Deploy Jekyll (`jekyll-gh-pages.yml`)**: Automatically builds and deploys the site to GitHub Pages whenever commits are pushed to `main` (also supports manual runs via `workflow_dispatch`).
- **Get Citation Data (`google_scholar_crawler.yaml`)**: Runs daily at `00:00 UTC`, on `page_build`, or via manual trigger. Requires the `GOOGLE_SCHOLAR_ID` secret in repository settings and pushes updated JSON data to the `google-scholar-stats` branch.

## License

This repository is licensed under the [MIT License](LICENSE), built upon the Academic Pages / Minimal Mistakes Jekyll theme.
