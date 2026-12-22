#!/usr/bin/env python3
"""
Automated publication sync pipeline for Dr-YitingLin.github.io.

Workflow:
  1. Load existing `_publications/*.md` (DOIs, normalized titles, and reusable venue metrics
     such as `journal_index`, `jcr`, `impact_factor`, `ei` for journals already on the site).
  2. Fetch candidate works from:
     - ORCID Public API v3.0 (0000-0003-4159-3132)
     - Google Scholar crawler output (`gs_data.json` from `google-scholar-stats` branch, if provided)
     - (or `--mock-json <path>` for offline verification/testing)
  3. Enrich newly discovered works via Crossref API (`api.crossref.org/works/<doi>`):
     - Exact `published-online` date (`YYYY-MM-DD`) so NEWS & Publications sort by online order
     - Full author list, journal/proceedings full name, volume, issue, page/article-number, ISSN
  4. Look up `data/venue_metrics.db` (CAS 2025 + Xinrui 2026 + CCF 7th Edition 2026) and
     existing site venue metrics to populate front matter badges consistently.
  5. Generate `_publications/<slug>.md` matching the site's exact Jekyll front matter & citation style.
  6. For first-author (`Yiting Lin`) top-tier papers (IEEE Trans, ACM Trans, 中科院一区, CCF-A/CCF-B),
     insert `{ doi: <doi>, new: true }` at the top of `_data/homepage.yml` under `featured_heading`
     while preserving all existing representative papers, awards, and ESI Hot / Highly Cited subgroups.
  7. Write a clear Markdown summary (`sync_summary.md`) for the Pull Request body.
"""

from __future__ import annotations

import argparse
import difflib
import html
import json
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from venue_db import VenueMetricsDB, is_top_tier_venue, normalize_name

ORCID_ID = os.environ.get("ORCID_ID", "0000-0003-4159-3132")
USER_AGENT = "Dr-YitingLin-PublicationSync/1.0 (mailto:YitingLin@ieee.org)"

# Preprint / non-peer-reviewed servers to skip automatically
PREPRINT_PREFIXES = (
    "10.48550/arxiv",
    "10.21203/rs.",
    "10.2139/ssrn",
    "10.36227/techrxiv",
    "10.20944/preprints",
    "10.1101/",
)
PREPRINT_VENUES = (
    "arxiv",
    "research square",
    "ssrn",
    "techrxiv",
    "preprints",
    "biorxiv",
    "medrxiv",
)

# Non-research-article titles (corrections, errata, retractions, editorials) to skip
NON_PAPER_TITLE_RE = re.compile(
    r"^(?:"
    r"author\s+correction|publisher\s+correction|correction(?:\s+to)?|"
    r"erratum(?:\s+to)?|corrigendum(?:\s+to)?|retraction(?:\s+note)?|"
    r"editorial|addendum(?:\s+to)?|expression\s+of\s+concern|"
    r"comment\s+on|reply\s+to"
    r")\s*[:\-–—]",
    flags=re.I,
)
NON_PAPER_CROSSREF_TYPES = {
    "erratum",
    "correction",
    "retraction",
    "editorial",
    "peer-review",
    "dataset",
    "component",
    "posted-content",
    "grant",
}


def normalize_doi(doi: str | None) -> str:
    if not doi:
        return ""
    s = str(doi).strip()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s, flags=re.I)
    s = s.strip().rstrip(".")
    return s.lower()


def clean_html_title(title: str | None) -> str:
    if not title:
        return ""
    s = html.unescape(str(title))
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def normalize_title(title: str | None) -> str:
    if not title:
        return ""
    s = unicodedata.normalize("NFKD", clean_html_title(title))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"\[ESI Hot Paper\]|\[ESI Highly Cited Paper\]", "", s, flags=re.I)
    s = s.lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def compact_title(title: str | None) -> str:
    """Space- and punctuation-free lowercase title (catches '3D' vs '3-D', 'DetectionEmbedded' vs 'detection-embedded')."""
    return re.sub(r"[^a-z0-9]+", "", normalize_title(title))


def is_duplicate_title(cand_title: str, existing_titles: set[str], existing_compacts: set[str]) -> bool:
    """
    Match candidate title against existing site titles, resilient to Google Scholar noise:
      - exact normalized match
      - space/hyphen-stripped compact match ('3D S-box' == '3-D S-box')
      - prefix/containment match (truncated GS title or trailing ': Author et al.')
      - high SequenceMatcher ratio (>= 0.88) for minor OCR/punctuation drift
    """
    norm = normalize_title(cand_title)
    if not norm:
        return False
    if norm in existing_titles:
        return True

    comp = compact_title(cand_title)
    if not comp:
        return False
    if comp in existing_compacts:
        return True

    for ex_comp in existing_compacts:
        shorter, longer = (comp, ex_comp) if len(comp) <= len(ex_comp) else (ex_comp, comp)
        # Prefix / containment check when the shorter string is substantial (>= 30 alnum chars)
        if len(shorter) >= 30 and (longer.startswith(shorter) or shorter in longer):
            return True
        # Fuzzy similarity safety net for titles of comparable length
        if len(shorter) >= 25 and (len(shorter) / len(longer)) >= 0.78:
            if difflib.SequenceMatcher(None, comp, ex_comp).ratio() >= 0.88:
                return True

    return False


def max_title_similarity(cand_title: str, existing_compacts: set[str]) -> float:
    """Return highest SequenceMatcher ratio between cand_title and existing titles."""
    comp = compact_title(cand_title)
    if not comp or not existing_compacts:
        return 0.0
    best = 0.0
    for ex in existing_compacts:
        r = difflib.SequenceMatcher(None, comp, ex).ratio()
        if r > best:
            best = r
    return best


def assess_confidence(
    *,
    final_doi: str,
    crossref_verified: bool,
    exact_online_date: bool,
    authors: list[str],
    venue: str,
    category: str,
    db_metrics: dict[str, Any],
    jcr: str | None,
    impact_factor: str | None,
    max_sim: float,
) -> tuple[bool, list[str]]:
    """
    Evaluate whether a newly discovered publication has high enough confidence
    for automatic direct push to `main`, or should be routed to a Pull Request.
    """
    reasons: list[str] = []
    if not final_doi or not crossref_verified:
        reasons.append("缺少 DOI 或未经 Crossref 权威校验")
    if not exact_online_date:
        reasons.append("缺少精确 online 日期（仅年份回退）")
    if not authors:
        reasons.append("缺少作者列表")
    elif not any(is_yiting_lin(a) for a in authors):
        reasons.append("作者列表中未确认包含 Yiting Lin（防重名误抓）")
    if not venue:
        reasons.append("缺少期刊/会议名称")
    if not db_metrics.get("matched"):
        reasons.append("期刊/会议未在指标数据库中命中")
    if category == "manuscripts" and (not jcr or not impact_factor):
        reasons.append("新期刊缺少 JCR 分区或影响因子，需人工核补")
    if max_sim >= 0.75:
        reasons.append(f"标题与已有论文较相似（相似度 {max_sim:.2f}），请确认非重复")
    return (len(reasons) == 0, reasons)


def is_non_paper(title: str, crossref_type: str = "") -> bool:
    if crossref_type and crossref_type.lower() in NON_PAPER_CROSSREF_TYPES:
        return True
    if NON_PAPER_TITLE_RE.match(clean_html_title(title)):
        return True
    return False


def slugify_title(title: str) -> str:
    s = unicodedata.normalize("NFKD", clean_html_title(title)).encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > 120:
        s = s[:120].rstrip("-")
    return s or "untitled-publication"


def is_preprint(doi: str, venue: str) -> bool:
    d = normalize_doi(doi)
    v = normalize_name(venue)
    if any(d.startswith(p) for p in PREPRINT_PREFIXES):
        return True
    if any(pv in v for pv in PREPRINT_VENUES):
        return True
    return False


def is_yiting_lin(author_name: str) -> bool:
    """Check whether an author string refers to Yiting Lin."""
    if not author_name:
        return False
    norm = normalize_name(author_name)
    tokens = norm.split()
    if norm in ("yiting lin", "lin yiting", "y lin", "lin y", "yi ting lin", "lin yi ting"):
        return True
    if len(tokens) >= 2 and "lin" in tokens and ("yiting" in tokens or "yt" in tokens):
        return True
    return False


def http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 20) -> dict[str, Any] | None:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[warn] GET {url} failed: {exc}", file=sys.stderr)
        return None


def parse_front_matter(md_path: Path) -> dict[str, Any]:
    text = md_path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---", text, flags=re.S)
    if not m:
        return {}
    try:
        return yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        return {}


def load_existing_publications(pub_dir: Path) -> tuple[set[str], set[str], set[str], set[str], dict[str, dict[str, Any]]]:
    """
    Scan `_publications/*.md` and return:
      - existing_dois (normalized lowercase)
      - existing_titles (normalized alphanumeric)
      - existing_compacts (space-free alphanumeric for fuzzy/hyphen-tolerant dedup)
      - existing_scholar_ids (Google Scholar pub IDs already on site)
      - site_venue_cache: map[norm_venue] -> {journal_index, jcr, impact_factor, ei, category}
    """
    existing_dois: set[str] = set()
    existing_titles: set[str] = set()
    existing_compacts: set[str] = set()
    existing_scholar_ids: set[str] = set()
    site_venue_cache: dict[str, dict[str, Any]] = {}

    for md_file in sorted(pub_dir.glob("*.md")):
        fm = parse_front_matter(md_file)
        if not fm:
            continue
        doi = normalize_doi(fm.get("doi"))
        if doi:
            existing_dois.add(doi)
        title = normalize_title(fm.get("title"))
        if title:
            existing_titles.add(title)
            comp = compact_title(fm.get("title"))
            if comp:
                existing_compacts.add(comp)
        spid = str(fm.get("scholar_pub_id") or "").strip()
        if spid:
            existing_scholar_ids.add(spid)

        venue = fm.get("venue")
        if venue:
            norm_v = normalize_name(venue)
            # Keep the newest / most complete venue metrics from existing publications
            date_str = str(fm.get("date") or "")
            prev = site_venue_cache.get(norm_v)
            if not prev or date_str >= prev.get("_date", ""):
                entry = dict(prev or {})
                entry["_date"] = date_str
                for key in ("journal_index", "jcr", "impact_factor", "ei", "category"):
                    if fm.get(key) is not None:
                        entry[key] = fm[key]
                site_venue_cache[norm_v] = entry

    return existing_dois, existing_titles, existing_compacts, existing_scholar_ids, site_venue_cache


def extract_date_from_parts(parts: list[int] | None) -> str | None:
    if not parts or not parts[0]:
        return None
    year = int(parts[0])
    month = int(parts[1]) if len(parts) >= 2 and parts[1] else 1
    day = int(parts[2]) if len(parts) >= 3 and parts[2] else 1
    try:
        return datetime(year, month, day).strftime("%Y-%m-%d")
    except ValueError:
        return f"{year:04d}-01-01"


def fetch_orcid_works(orcid_id: str) -> list[dict[str, Any]]:
    url = f"https://pub.orcid.org/v3.0/{orcid_id}/works"
    data = http_get_json(url, headers={"Accept": "application/vnd.orcid+json"})
    if not data:
        return []
    candidates: list[dict[str, Any]] = []
    for group in data.get("group", []):
        summaries = group.get("work-summary", [])
        if not summaries:
            continue
        summary = summaries[0]
        title = (
            ((summary.get("title") or {}).get("title") or {}).get("value")
            or ""
        ).strip()
        venue = ((summary.get("journal-title") or {}).get("value") or "").strip()
        work_type = (summary.get("type") or "").lower()

        # Extract DOI from external-ids
        doi = ""
        for ext in (summary.get("external-ids") or {}).get("external-id", []):
            if (ext.get("external-id-type") or "").lower() == "doi":
                doi = normalize_doi(ext.get("external-id-value"))
                if doi:
                    break

        pub_date = summary.get("publication-date") or {}
        year = ((pub_date.get("year") or {}).get("value"))
        month = ((pub_date.get("month") or {}).get("value"))
        day = ((pub_date.get("day") or {}).get("value"))
        date_parts = [int(x) for x in (year, month, day) if x and str(x).isdigit()]
        date_str = extract_date_from_parts(date_parts)

        candidates.append({
            "source": "orcid",
            "title": title,
            "doi": doi,
            "venue": venue,
            "date": date_str,
            "work_type": work_type,
        })
    return candidates


def load_google_scholar_works(gs_json_path: Path | None) -> list[dict[str, Any]]:
    if not gs_json_path or not gs_json_path.exists():
        return []
    try:
        data = json.loads(gs_json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[warn] Could not read {gs_json_path}: {exc}", file=sys.stderr)
        return []

    pubs = data.get("publications") or {}
    candidates: list[dict[str, Any]] = []
    for pub_id, pub in pubs.items():
        bib = pub.get("bib") or {}
        title = (bib.get("title") or "").strip()
        if not title:
            continue
        venue = (bib.get("citation") or bib.get("venue") or "").strip()
        pub_year = str(bib.get("pub_year") or "").strip()
        date_str = f"{pub_year}-01-01" if pub_year.isdigit() and len(pub_year) == 4 else None
        author_raw = bib.get("author") or ""
        authors = [a.strip() for a in re.split(r"\s+and\s+|,\s*", author_raw) if a.strip()]
        candidates.append({
            "source": "google_scholar",
            "title": title,
            "doi": "",
            "venue": venue,
            "date": date_str,
            "authors": authors,
            "scholar_pub_id": pub_id,
        })
    return candidates


def fetch_crossref_by_doi(doi: str) -> dict[str, Any] | None:
    if not doi:
        return None
    url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
    data = http_get_json(url)
    if not data or "message" not in data:
        return None
    return data["message"]


def search_crossref_by_title(title: str) -> dict[str, Any] | None:
    """Resolve a DOI & metadata from Crossref by exact normalized title match."""
    if not title:
        return None
    q = urllib.parse.urlencode({"query.title": title, "rows": 3})
    url = f"https://api.crossref.org/works?{q}"
    data = http_get_json(url)
    if not data:
        return None
    norm_target = normalize_title(title)
    for item in (data.get("message") or {}).get("items", []):
        titles = item.get("title") or []
        if titles and normalize_title(titles[0]) == norm_target:
            return item
    return None


def parse_crossref_item(item: dict[str, Any]) -> dict[str, Any]:
    """Extract normalized fields + exact published-online date from a Crossref work item."""
    titles = item.get("title") or []
    title = clean_html_title(titles[0]) if titles else ""
    doi = normalize_doi(item.get("DOI"))
    container = item.get("container-title") or []
    venue = clean_html_title(container[0]) if container else ""
    issns = item.get("ISSN") or []
    cr_type = (item.get("type") or "").lower()

    # Exact online date priority: published-online > created > issued > published-print
    online_date = None
    exact_online_date = False
    for field in ("published-online", "created", "issued", "published-print"):
        dp = (item.get(field) or {}).get("date-parts")
        if dp and dp[0]:
            online_date = extract_date_from_parts(dp[0])
            if online_date:
                exact_online_date = len(dp[0]) >= 3
                break

    # Official publication year (may be next year for early-access/in-press papers)
    pub_year = None
    for field in ("published-print", "issued", "published-online"):
        dp = (item.get(field) or {}).get("date-parts")
        if dp and dp[0] and dp[0][0]:
            pub_year = int(dp[0][0])
            break

    authors: list[str] = []
    for a in item.get("author", []):
        given = (a.get("given") or "").strip()
        family = (a.get("family") or "").strip()
        full = f"{given} {family}".strip() if (given or family) else (a.get("name") or "").strip()
        if full:
            authors.append(full)

    volume = (item.get("volume") or "").strip()
    issue = (item.get("issue") or "").strip()
    page = (item.get("page") or item.get("article-number") or "").strip()

    category = "conferences" if "proceedings" in cr_type else "manuscripts"

    return {
        "title": title,
        "doi": doi,
        "venue": venue,
        "issns": issns,
        "online_date": online_date,
        "exact_online_date": exact_online_date,
        "crossref_verified": True,
        "publication_year": pub_year,
        "authors": authors,
        "volume": volume,
        "issue": issue,
        "page": page,
        "category": category,
        "crossref_type": cr_type,
    }


def format_citation(
    authors: list[str],
    title: str,
    venue: str,
    pub_year: int | None,
    volume: str = "",
    issue: str = "",
    page: str = "",
) -> str:
    """
    Format citation strictly matching the existing site convention:
      "Author1; Author2. Title. Venue Year, Volume (Issue), Pages."
    """
    author_str = "; ".join(authors) if authors else "Yiting Lin"
    clean_title = title.rstrip(".")
    bib_tail = venue.rstrip(".")
    if pub_year:
        bib_tail += f" {pub_year}"
    vol_part = ""
    if volume and issue:
        vol_part = f"{volume} ({issue})"
    elif volume:
        vol_part = volume
    elif issue:
        vol_part = f"({issue})"

    tail_parts = [p for p in (bib_tail, vol_part, page) if p]
    return f"{author_str}. {clean_title}. {', '.join(tail_parts)}."


def yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def render_publication_markdown(record: dict[str, Any]) -> str:
    """Render `_publications/<slug>.md` with exact site front-matter key order and formatting."""
    lines = ["---"]
    lines.append(f"title: {yaml_quote(record['title'])}")
    lines.append(f"category: {record['category']}")
    lines.append(f"date: {record['date']}")
    lines.append(f"venue: {yaml_quote(record['venue'])}")
    lines.append(f"citation: {yaml_quote(record['citation'])}")
    if record.get("doi"):
        lines.append(f"doi: {record['doi']}")
    if record.get("scholar_pub_id"):
        lines.append(f"scholar_pub_id: {yaml_quote(record['scholar_pub_id'])}")
    if record.get("publication_year") and str(record["publication_year"]) != record["date"][:4]:
        lines.append(f"publication_year: {record['publication_year']}")
    if record.get("journal_index"):
        idx_str = ", ".join(yaml_quote(x) for x in record["journal_index"])
        lines.append(f"journal_index: [{idx_str}]")
    if record.get("jcr"):
        lines.append(f"jcr: {yaml_quote(record['jcr'])}")
    if record.get("impact_factor"):
        lines.append(f"impact_factor: {yaml_quote(str(record['impact_factor']))}")
    if record.get("ccf"):
        lines.append(f"ccf: {yaml_quote(record['ccf'])}")
    if record.get("ei"):
        lines.append("ei: true")
    if record.get("esi_hot"):
        lines.append("esi_hot: true")
    if record.get("esi_highly_cited"):
        lines.append("esi_highly_cited: true")
    lines.append("---")
    lines.append("")
    return "\n".join(lines)


def update_homepage_yml(homepage_path: Path, new_featured_dois: list[str], dry_run: bool = False) -> list[str]:
    """
    Insert qualifying first-author top-tier paper DOIs at the top of `featured_heading`
    in `_data/homepage.yml` with `new: true`, preserving all existing entries, awards,
    and ESI Hot / Highly Cited subgroups verbatim.
    """
    if not new_featured_dois or not homepage_path.exists():
        return []

    raw_text = homepage_path.read_text(encoding="utf-8")
    data = yaml.safe_load(raw_text) or {}

    existing_featured: set[str] = set()
    for block in data.get("representative_publications", []):
        for p in block.get("papers", []):
            if p.get("doi"):
                existing_featured.add(normalize_doi(p["doi"]))
        for sub in block.get("subgroups", []):
            for p in sub.get("papers", []):
                if p.get("doi"):
                    existing_featured.add(normalize_doi(p["doi"]))

    to_insert = [d for d in new_featured_dois if normalize_doi(d) not in existing_featured]
    if not to_insert:
        return []

    # Text-preserving insertion right after `papers:` under `heading: featured_heading`
    pattern = re.compile(
        r"(- heading:\s*featured_heading\b.*?\n\s+papers:\s*\n)",
        flags=re.S,
    )
    m = pattern.search(raw_text)
    if not m:
        print("[warn] Could not locate `featured_heading` papers list in _data/homepage.yml", file=sys.stderr)
        return []

    insert_block = "".join(f"      - doi: {doi}\n        new: true\n" for doi in to_insert)
    updated_text = raw_text[:m.end()] + insert_block + raw_text[m.end():]

    if not dry_run:
        homepage_path.write_text(updated_text, encoding="utf-8")
    return to_insert


def sync_publications(
    repo_root: Path,
    db_path: Path,
    gs_json_path: Path | None = None,
    mock_json_path: Path | None = None,
    dry_run: bool = False,
    summary_out: Path | None = None,
    result_json_out: Path | None = None,
) -> dict[str, Any]:
    pub_dir = repo_root / "_publications"
    homepage_path = repo_root / "_data" / "homepage.yml"

    existing_dois, existing_titles, existing_compacts, existing_scholar_ids, site_venue_cache = load_existing_publications(pub_dir)
    print(f"[info] Loaded {len(existing_dois)} existing DOIs and {len(existing_titles)} titles from _publications/")

    # Collect candidates
    candidates: list[dict[str, Any]] = []
    if mock_json_path:
        candidates = json.loads(mock_json_path.read_text(encoding="utf-8"))
        print(f"[info] Loaded {len(candidates)} mock candidates from {mock_json_path}")
    else:
        orcid_works = fetch_orcid_works(ORCID_ID)
        gs_works = load_google_scholar_works(gs_json_path)
        print(f"[info] Fetched {len(orcid_works)} ORCID works and {len(gs_works)} Google Scholar works")
        # Merge ORCID first (has DOIs), then GS works not already seen
        seen_keys: set[str] = set()
        seen_compacts: set[str] = set()
        gs_by_compact = {compact_title(w["title"]): w for w in gs_works if w.get("title")}
        for w in orcid_works:
            ct = compact_title(w["title"])
            if ct in gs_by_compact and gs_by_compact[ct].get("scholar_pub_id"):
                w["scholar_pub_id"] = gs_by_compact[ct]["scholar_pub_id"]
            key = w["doi"] or ct
            if key and key not in seen_keys:
                seen_keys.add(key)
                if ct:
                    seen_compacts.add(ct)
                candidates.append(w)
        for w in gs_works:
            ct = compact_title(w["title"])
            if ct and ct not in seen_compacts:
                seen_compacts.add(ct)
                candidates.append(w)

    added_records: list[dict[str, Any]] = []

    with VenueMetricsDB(str(db_path)) as vdb:
        for cand in candidates:
            cand_doi = normalize_doi(cand.get("doi"))
            cand_title = clean_html_title(cand.get("title"))
            cand_spid = str(cand.get("scholar_pub_id") or "").strip()

            # Fast deduplication & non-paper filtering before hitting Crossref
            if cand_doi and cand_doi in existing_dois:
                continue
            if cand_spid and cand_spid in existing_scholar_ids:
                continue
            if is_duplicate_title(cand_title, existing_titles, existing_compacts):
                continue
            if is_preprint(cand_doi, cand.get("venue") or ""):
                continue
            if is_non_paper(cand_title, cand.get("work_type") or ""):
                continue

            # Enrich via Crossref (or use pre-enriched mock payload)
            enriched: dict[str, Any]
            if mock_json_path:
                odate = cand.get("online_date") or cand.get("date") or datetime.utcnow().strftime("%Y-%m-%d")
                enriched = {
                    "title": cand_title,
                    "doi": cand_doi,
                    "venue": cand.get("venue") or "",
                    "issns": cand.get("issns") or [],
                    "online_date": odate,
                    "exact_online_date": bool(cand.get("exact_online_date", not odate.endswith("-01-01"))),
                    "crossref_verified": bool(cand.get("crossref_verified", bool(cand_doi))),
                    "publication_year": cand.get("publication_year") or int(odate[:4]),
                    "authors": cand.get("authors") or [],
                    "volume": cand.get("volume") or "",
                    "issue": cand.get("issue") or "",
                    "page": cand.get("page") or "",
                    "category": cand.get("category") or ("conferences" if "conference" in (cand.get("work_type") or "") else "manuscripts"),
                    "crossref_type": cand.get("crossref_type") or "",
                }
            else:
                cr_item = fetch_crossref_by_doi(cand_doi) if cand_doi else search_crossref_by_title(cand_title)
                if cr_item:
                    enriched = parse_crossref_item(cr_item)
                else:
                    # Fallback if Crossref has no record yet (e.g., brand-new conference paper)
                    if not cand_title or not cand.get("venue"):
                        continue
                    enriched = {
                        "title": cand_title,
                        "doi": cand_doi,
                        "venue": cand.get("venue") or "",
                        "issns": [],
                        "online_date": cand.get("date") or datetime.utcnow().strftime("%Y-%m-%d"),
                        "exact_online_date": False,
                        "crossref_verified": False,
                        "publication_year": int((cand.get("date") or datetime.utcnow().strftime("%Y"))[:4]),
                        "authors": cand.get("authors") or [],
                        "volume": "",
                        "issue": "",
                        "page": "",
                        "category": "conferences" if "conference" in (cand.get("work_type") or "") else "manuscripts",
                        "crossref_type": "",
                    }

            # Post-enrichment deduplication, preprint & non-paper (Author Correction/Erratum) check
            final_doi = normalize_doi(enriched["doi"])
            final_title = clean_html_title(enriched["title"])
            final_norm_t = normalize_title(final_title)
            if (final_doi and final_doi in existing_dois) or is_duplicate_title(final_title, existing_titles, existing_compacts):
                continue
            if is_preprint(final_doi, enriched["venue"]):
                continue
            if is_non_paper(final_title, enriched.get("crossref_type") or ""):
                continue

            # Borderline title similarity check (computed before adding this paper to existing_compacts)
            max_sim = max_title_similarity(final_title, existing_compacts)

            # Lookup compiled venue metrics database (CAS 2025 + Xinrui 2026 + CCF 7th Edition)
            prefer_conf = enriched["category"] == "conferences"
            db_metrics = vdb.lookup(
                venue_name=enriched["venue"],
                issns=enriched["issns"],
                prefer_conference=prefer_conf,
            )
            if db_metrics["matched"] and db_metrics["venue_type"] == "conference":
                enriched["category"] = "conferences"

            # Inherit existing site journal_index / jcr / impact_factor / ei if this venue is already on the site
            norm_v = normalize_name(enriched["venue"])
            cached = site_venue_cache.get(norm_v, {})

            journal_index = cached.get("journal_index")
            if not journal_index and enriched["category"] == "manuscripts" and (
                db_metrics.get("cas_2025_tier") is not None or db_metrics.get("xinrui_2026_tier") is not None
            ):
                journal_index = ["SCIE"]

            jcr = cached.get("jcr")
            impact_factor = cached.get("impact_factor")
            ccf = db_metrics.get("ccf")
            ei = cached.get("ei")
            if ei is None and enriched["category"] == "conferences":
                if any(k in norm_v for k in ("ieee", "acm", "lncs", "springer")):
                    ei = True

            citation = format_citation(
                authors=enriched["authors"],
                title=final_title,
                venue=enriched["venue"],
                pub_year=enriched["publication_year"],
                volume=enriched["volume"],
                issue=enriched["issue"],
                page=enriched["page"],
            )

            first_author = enriched["authors"][0] if enriched["authors"] else ""
            is_first_author = is_yiting_lin(first_author)
            is_top, top_reasons = is_top_tier_venue(enriched["venue"], db_metrics)
            qualifies_rep = is_first_author and is_top and bool(final_doi)

            high_conf, review_reasons = assess_confidence(
                final_doi=final_doi,
                crossref_verified=bool(enriched.get("crossref_verified")),
                exact_online_date=bool(enriched.get("exact_online_date")),
                authors=enriched["authors"],
                venue=enriched["venue"],
                category=enriched["category"],
                db_metrics=db_metrics,
                jcr=jcr,
                impact_factor=impact_factor,
                max_sim=max_sim,
            )

            slug = slugify_title(final_title)
            target_file = pub_dir / f"{slug}.md"
            # Avoid filename collision
            if target_file.exists():
                target_file = pub_dir / f"{slug}-{enriched['online_date'][:4]}.md"

            record = {
                "filename": target_file.name,
                "title": final_title,
                "category": enriched["category"],
                "date": enriched["online_date"],
                "venue": enriched["venue"],
                "citation": citation,
                "doi": final_doi,
                "scholar_pub_id": cand.get("scholar_pub_id"),
                "publication_year": enriched["publication_year"],
                "journal_index": journal_index,
                "jcr": jcr,
                "impact_factor": impact_factor,
                "ccf": ccf,
                "ei": ei,
                "esi_hot": bool(cand.get("esi_hot")),
                "esi_highly_cited": bool(cand.get("esi_highly_cited")),
                "cas_2025_tier": db_metrics.get("cas_2025_tier"),
                "xinrui_2026_tier": db_metrics.get("xinrui_2026_tier"),
                "is_first_author": is_first_author,
                "qualifies_rep": qualifies_rep,
                "top_reasons": top_reasons,
                "high_confidence": high_conf,
                "review_reasons": review_reasons,
            }

            md_content = render_publication_markdown(record)
            if not dry_run:
                target_file.write_text(md_content, encoding="utf-8")

            added_records.append(record)
            if final_doi:
                existing_dois.add(final_doi)
            existing_titles.add(final_norm_t)
            final_comp = compact_title(final_title)
            if final_comp:
                existing_compacts.add(final_comp)

    # Sort newly added records by online date descending so newest appears first in Representative Publications
    added_records.sort(key=lambda r: r["date"], reverse=True)
    qualifying_dois = [r["doi"] for r in added_records if r["qualifies_rep"]]
    inserted_featured = update_homepage_yml(homepage_path, qualifying_dois, dry_run=dry_run)

    # Determine delivery mode: direct_push vs pull_request vs none
    batch_review_reasons: list[str] = []
    if not added_records:
        sync_mode = "none"
    else:
        if len(added_records) > 3:
            batch_review_reasons.append(f"单次新增 {len(added_records)} 篇论文（超过自动直推上限 3 篇），转 PR 人工确认")
        for r in added_records:
            if not r["high_confidence"]:
                batch_review_reasons.append(f"{r['title'][:60]}: {'; '.join(r['review_reasons'])}")
        sync_mode = "direct_push" if not batch_review_reasons else "pull_request"

    mode_label = {
        "none": "⏭️ No changes",
        "direct_push": "🚀 High Confidence → Auto Direct Push to main",
        "pull_request": "🔍 Needs Review → Pull Request",
    }[sync_mode]

    # Build Markdown summary
    summary_lines = [
        f"## 📚 Auto-Sync Publications Summary ({len(added_records)} new)",
        f"**Mode:** {mode_label}",
        "",
    ]
    if not added_records:
        summary_lines.append("No new publications were detected from ORCID / Google Scholar.")
    else:
        summary_lines.append("### Added Publications (sorted by online date)")
        for r in added_records:
            badges = []
            if r.get("cas_2025_tier"):
                badges.append(f"中科院{r['cas_2025_tier']}区")
            if r.get("xinrui_2026_tier"):
                badges.append(f"新锐{r['xinrui_2026_tier']}区")
            if r.get("ccf"):
                badges.append(r["ccf"])
            if r.get("jcr"):
                badges.append(r["jcr"])
            if r.get("impact_factor"):
                badges.append(f"IF {r['impact_factor']}")
            badge_str = " / ".join(badges) if badges else "Pending manual metrics"
            rep_tag = f" **[Representative: New — {', '.join(r['top_reasons'])}]**" if r["qualifies_rep"] else ""
            conf_tag = "✅ 高置信" if r["high_confidence"] else f"⚠️ 需确认（{'; '.join(r['review_reasons'])}）"
            summary_lines.append(
                f"- `{r['date']}` **{r['title']}** — *{r['venue']}* (`{badge_str}`){rep_tag}\n"
                f"  - File: `_publications/{r['filename']}` | DOI: `{r['doi'] or 'N/A'}` | {conf_tag}"
            )
        if batch_review_reasons:
            summary_lines.extend([
                "",
                "### Why Routed to Pull Request",
                *[f"- {reason}" for reason in batch_review_reasons],
                "",
                "### Manual Review Checklist before Merging",
                "- [ ] Verify `impact_factor`, `jcr`, and `ei` for any newly added journal not previously on the site.",
                "- [ ] Add `corresponding_author: true` or `code_url` if applicable.",
                "- [ ] Add `esi_hot: true` / `esi_highly_cited: true` if later selected as ESI Hot / Highly Cited Paper.",
                "- [ ] Confirm `new: true` flags under `_data/homepage.yml` → `representative_publications`.",
            ])

    summary_md = "\n".join(summary_lines) + "\n"
    if summary_out:
        summary_out.write_text(summary_md, encoding="utf-8")

    result_payload = {
        "sync_mode": sync_mode,
        "added_count": len(added_records),
        "high_confidence_count": sum(1 for r in added_records if r["high_confidence"]),
        "inserted_featured": inserted_featured,
        "batch_review_reasons": batch_review_reasons,
    }
    if result_json_out:
        result_json_out.write_text(json.dumps(result_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        **result_payload,
        "added_records": added_records,
        "summary_md": summary_md,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync new publications from ORCID & Google Scholar")
    parser.add_argument("--repo-root", default=str(SCRIPT_DIR.parent), help="Path to Jekyll repository root")
    parser.add_argument("--db-path", default="", help="Path to venue_metrics.db (default: <repo>/data/venue_metrics.db)")
    parser.add_argument("--gs-json", default="", help="Optional path to gs_data.json from google-scholar-stats")
    parser.add_argument("--mock-json", default="", help="Optional mock candidates JSON for offline testing")
    parser.add_argument("--summary-out", default="", help="Optional path to write Markdown summary")
    parser.add_argument("--result-json", default="", help="Optional path to write machine-readable sync_mode JSON")
    parser.add_argument("--dry-run", action="store_true", help="Run without writing files")
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    db_path = Path(args.db_path).resolve() if args.db_path else (repo_root / "data" / "venue_metrics.db")
    gs_json = Path(args.gs_json).resolve() if args.gs_json else None
    mock_json = Path(args.mock_json).resolve() if args.mock_json else None
    summary_out = Path(args.summary_out).resolve() if args.summary_out else None
    result_json_out = Path(args.result_json).resolve() if args.result_json else None

    result = sync_publications(
        repo_root=repo_root,
        db_path=db_path,
        gs_json_path=gs_json,
        mock_json_path=mock_json,
        dry_run=args.dry_run,
        summary_out=summary_out,
        result_json_out=result_json_out,
    )
    print(result["summary_md"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
