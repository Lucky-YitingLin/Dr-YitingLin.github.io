from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
import multiprocessing
import os
import sys
import urllib.error
import urllib.parse
import urllib.request


RESULTS_DIR = "results"
STATE_FILE = os.path.join(RESULTS_DIR, "gs_crawler_state.json")
# 6 consecutive normal-fetch failures -> ~5 API calls per 30-day month (matches Scrapingdog's 25 monthly free credits)
API_FALLBACK_THRESHOLD = 6


def gh_notice(msg):
    print(f"::notice::{msg}", flush=True)


def gh_warning(msg):
    print(f"::warning::{msg}", flush=True)


def safe_int(value):
    if value is None:
        return 0
    cleaned = str(value).replace(",", "").strip()
    if not cleaned:
        return 0
    try:
        return int(cleaned)
    except ValueError:
        return 0


def load_crawler_state():
    if not os.path.exists(STATE_FILE):
        return {"consecutive_normal_failures": 0}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as infile:
            data = json.load(infile)
            if isinstance(data, dict):
                data["consecutive_normal_failures"] = safe_int(
                    data.get("consecutive_normal_failures", 0)
                )
                return data
    except Exception:
        pass
    return {"consecutive_normal_failures": 0}


def save_crawler_state(state):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as outfile:
        json.dump(state, outfile, ensure_ascii=False, indent=2)


def fetch_json_url(url, headers=None, timeout=25):
    req_headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="ignore").strip()[:200]
        except Exception:
            pass
        detail = f"{exc} — {body}" if body else str(exc)
        raise RuntimeError(detail) from exc


def _extract_pub_id(art, fallback_index):
    pub_id = (art.get("citation_id") or "").strip()
    if pub_id:
        return pub_id
    link = art.get("link") or ""
    if link:
        parsed = urllib.parse.urlparse(link)
        qs = urllib.parse.parse_qs(parsed.query)
        vals = qs.get("citation_for_view")
        if vals and vals[0]:
            return vals[0].strip()
    return f"paper_{fallback_index}"


def _parse_author_api_payload(author_id, author_info, cited_by_table, all_articles, source_name):
    citedby = 0
    hindex = 0
    i10index = 0
    for row in cited_by_table or []:
        if not isinstance(row, dict):
            continue
        if "citations" in row and isinstance(row["citations"], dict):
            citedby = safe_int(row["citations"].get("all"))
        elif "h_index" in row and isinstance(row["h_index"], dict):
            hindex = safe_int(row["h_index"].get("all"))
        elif "i10_index" in row and isinstance(row["i10_index"], dict):
            i10index = safe_int(row["i10_index"].get("all"))

    publications = {}
    for idx, art in enumerate(all_articles):
        if not isinstance(art, dict):
            continue
        pub_id = _extract_pub_id(art, idx)
        cited_obj = art.get("cited_by") or {}
        if isinstance(cited_obj, dict):
            num_citations = safe_int(cited_obj.get("value") or cited_obj.get("total"))
            citedby_url = cited_obj.get("link") or ""
        else:
            num_citations = safe_int(cited_obj)
            citedby_url = ""

        pub_entry = {
            "author_pub_id": pub_id,
            "bib": {
                "title": (art.get("title") or "").strip(),
                "pub_year": str(art.get("year") or "").strip(),
                "citation": (art.get("publication") or "").strip(),
            },
            "num_citations": num_citations,
        }
        if citedby_url:
            pub_entry["citedby_url"] = citedby_url
        if art.get("link"):
            pub_entry["pub_url"] = art["link"]
        publications[pub_id] = pub_entry

    return {
        "scholar_id": author_id,
        "name": (author_info.get("name") or "").strip(),
        "affiliation": (author_info.get("affiliations") or "").strip(),
        "citedby": citedby,
        "hindex": hindex,
        "i10index": i10index,
        "updated": str(datetime.now()),
        "source": source_name,
        "publications": publications,
    }


def fetch_scholar_via_scrapingdog(author_id, api_key):
    """Fetch author profile & all publications via Scrapingdog Google Scholar Author API."""
    base_url = "https://api.scrapingdog.com/google_scholar/author"
    all_articles = []
    cstart = 0
    page_size = 100
    author_info = {}
    cited_by_table = []

    while True:
        params = {
            "api_key": api_key,
            "author_id": author_id,
            "language": "en",
            "results": page_size,
        }
        if cstart > 0:
            params["cstart"] = cstart

        data = fetch_json_url(f"{base_url}?{urllib.parse.urlencode(params)}", timeout=30)
        if isinstance(data, dict) and data.get("success") is False:
            raise RuntimeError(f"Scrapingdog error: {data.get('message') or data}")
        if isinstance(data, dict) and data.get("error"):
            raise RuntimeError(f"Scrapingdog error: {data['error']}")

        if not author_info:
            author_info = data.get("author") or {}
            cited_by = data.get("cited_by") or {}
            cited_by_table = cited_by.get("table") or []

        articles = data.get("articles") or []
        all_articles.extend(articles)

        if len(articles) >= page_size:
            cstart += page_size
        else:
            break

    return _parse_author_api_payload(
        author_id, author_info, cited_by_table, all_articles, "scrapingdog"
    )


def fetch_scholar_via_serpapi(author_id, api_key):
    """Fetch author profile & all publications via SerpApi."""
    base_url = "https://serpapi.com/search.json"
    all_articles = []
    start = 0
    page_size = 100
    author_info = {}
    cited_by_table = []

    while True:
        params = urllib.parse.urlencode(
            {
                "engine": "google_scholar_author",
                "author_id": author_id,
                "hl": "en",
                "num": page_size,
                "start": start,
                "api_key": api_key,
            }
        )
        data = fetch_json_url(f"{base_url}?{params}", timeout=25)
        if "error" in data:
            raise RuntimeError(f"SerpApi error: {data['error']}")

        if not author_info:
            author_info = data.get("author") or {}
            cited_by_table = (data.get("cited_by") or {}).get("table") or []

        articles = data.get("articles") or []
        all_articles.extend(articles)

        pagination = data.get("serpapi_pagination") or {}
        if pagination.get("next") and len(articles) >= page_size:
            start += page_size
        else:
            break

    return _parse_author_api_payload(
        author_id, author_info, cited_by_table, all_articles, "serpapi"
    )


def _scholarly_worker(author_id, use_proxy, queue):
    try:
        from scholarly import ProxyGenerator, scholarly

        if use_proxy:
            pg = ProxyGenerator()
            if pg.FreeProxies():
                scholarly.use_proxy(pg)

        author = scholarly.search_author_id(author_id)
        scholarly.fill(author, sections=["basics", "indices", "counts", "publications"])
        author["updated"] = str(datetime.now())
        author["source"] = "scholarly_proxy" if use_proxy else "scholarly_direct"
        author["publications"] = {
            v["author_pub_id"]: v for v in author.get("publications", []) if v.get("author_pub_id")
        }
        queue.put(("ok", author))
    except Exception as exc:
        queue.put(("err", str(exc)))


def fetch_scholar_via_scholarly(author_id, use_proxy=False, timeout=45):
    """Run scholarly inside an isolated process with a strict hard timeout."""
    ctx = multiprocessing.get_context("spawn")
    queue = ctx.Queue()
    proc = ctx.Process(target=_scholarly_worker, args=(author_id, use_proxy, queue))
    proc.start()
    proc.join(timeout)

    if proc.is_alive():
        proc.terminate()
        proc.join(5)
        if proc.is_alive():
            proc.kill()
            proc.join(2)
        mode = "proxy" if use_proxy else "direct"
        raise TimeoutError(f"scholarly ({mode}) timed out after {timeout}s")

    if queue.empty():
        raise RuntimeError("scholarly worker exited without returning data")

    status, payload = queue.get()
    if status != "ok":
        raise RuntimeError(payload)
    return payload


def save_scholar_results(author):
    os.makedirs(RESULTS_DIR, exist_ok=True)
    with open(os.path.join(RESULTS_DIR, "gs_data.json"), "w", encoding="utf-8") as outfile:
        json.dump(author, outfile, ensure_ascii=False)

    shieldio_data = {
        "schemaVersion": 1,
        "label": "citations",
        "message": f"{author['citedby']}",
    }
    with open(os.path.join(RESULTS_DIR, "gs_data_shieldsio.json"), "w", encoding="utf-8") as outfile:
        json.dump(shieldio_data, outfile, ensure_ascii=False)

    shieldio_data_hindex = {
        "schemaVersion": 1,
        "label": "hindex",
        "message": f"{author['hindex']}",
    }
    with open(
        os.path.join(RESULTS_DIR, "gs_data_shieldsio_hindex.json"), "w", encoding="utf-8"
    ) as outfile:
        json.dump(shieldio_data_hindex, outfile, ensure_ascii=False)


def _try_api_fallback(author_id, scrapingdog_key, serpapi_key):
    if scrapingdog_key:
        try:
            print("Fetching Google Scholar data via Scrapingdog API...", flush=True)
            author = fetch_scholar_via_scrapingdog(author_id, scrapingdog_key)
            save_scholar_results(author)
            return author, "scrapingdog"
        except Exception as exc:
            gh_warning(f"Scrapingdog API failed ({exc}); checking next fallback...")

    if serpapi_key:
        try:
            print("Fetching Google Scholar data via SerpApi...", flush=True)
            author = fetch_scholar_via_serpapi(author_id, serpapi_key)
            save_scholar_results(author)
            return author, "serpapi"
        except Exception as exc:
            gh_warning(f"SerpApi failed ({exc}).")

    if not scrapingdog_key and not serpapi_key:
        gh_warning("Neither SCRAPINGDOG_API_KEY nor SERPAPI_KEY secret is configured.")

    return None, None


def update_google_scholar():
    author_id = os.environ.get("GOOGLE_SCHOLAR_ID", "").strip()
    scrapingdog_key = os.environ.get("SCRAPINGDOG_API_KEY", "").strip()
    serpapi_key = os.environ.get("SERPAPI_KEY", "").strip()
    force_api = os.environ.get("FORCE_API_FALLBACK", "false").strip().lower() == "true"

    if not author_id:
        gh_warning("GOOGLE_SCHOLAR_ID secret is not set; skipping Google Scholar update.")
        return False

    state = load_crawler_state()
    now_str = str(datetime.now())
    state["last_attempt_at"] = now_str

    # Step 1: Always try normal (free) scholarly channels first
    normal_error = ""
    try:
        print("Fetching Google Scholar data via scholarly (direct, 45s timeout)...", flush=True)
        author = fetch_scholar_via_scholarly(author_id, use_proxy=False, timeout=45)
        save_scholar_results(author)
        state["consecutive_normal_failures"] = 0
        state["last_success_source"] = "scholarly_direct"
        state["last_success_at"] = now_str
        save_crawler_state(state)
        gh_notice(
            f"Google Scholar updated via scholarly (direct): citedby={author['citedby']}, "
            f"hindex={author['hindex']}, publications={len(author['publications'])}"
        )
        return True
    except Exception as exc:
        normal_error = str(exc)
        print(f"Warning: scholarly direct failed ({exc}); retrying with FreeProxies...", flush=True)

    try:
        print("Fetching Google Scholar data via scholarly (FreeProxies, 60s timeout)...", flush=True)
        author = fetch_scholar_via_scholarly(author_id, use_proxy=True, timeout=60)
        save_scholar_results(author)
        state["consecutive_normal_failures"] = 0
        state["last_success_source"] = "scholarly_proxy"
        state["last_success_at"] = now_str
        save_crawler_state(state)
        gh_notice(
            f"Google Scholar updated via scholarly (proxy): citedby={author['citedby']}, "
            f"hindex={author['hindex']}, publications={len(author['publications'])}"
        )
        return True
    except Exception as exc:
        normal_error = str(exc)
        print(f"Warning: scholarly proxy failed ({exc}).", flush=True)

    # Normal scholarly failed today -> increment consecutive failure counter
    failures = state.get("consecutive_normal_failures", 0) + 1
    state["consecutive_normal_failures"] = failures

    # Step 2: Only call paid/quota API after 6 consecutive days of normal failure (or manual force_api)
    if failures < API_FALLBACK_THRESHOLD and not force_api:
        save_crawler_state(state)
        gh_warning(
            f"Normal scholarly fetch failed ({failures}/{API_FALLBACK_THRESHOLD} consecutive days: "
            f"{normal_error}). Skipping API today to save credits and preserving cached gs_data.json."
        )
        return False

    trigger_reason = (
        "manual force_api=true"
        if force_api and failures < API_FALLBACK_THRESHOLD
        else f"{failures} consecutive days of normal fetch failure"
    )
    print(f"Triggering API fallback ({trigger_reason})...", flush=True)
    author, api_source = _try_api_fallback(author_id, scrapingdog_key, serpapi_key)
    if author is not None:
        state["consecutive_normal_failures"] = 0
        state["last_success_source"] = api_source
        state["last_success_at"] = now_str
        save_crawler_state(state)
        gh_notice(
            f"Google Scholar updated via {api_source} API ({trigger_reason}): "
            f"citedby={author['citedby']}, hindex={author['hindex']}, "
            f"publications={len(author['publications'])}"
        )
        return True

    save_crawler_state(state)
    existing = os.path.join(RESULTS_DIR, "gs_data.json")
    if os.path.exists(existing):
        gh_warning(
            "Both normal scholarly and API fallback failed. "
            "Preserved cached gs_data.json so citation counts were NOT updated."
        )
    else:
        gh_warning("Both normal scholarly and API fallback failed and no cached gs_data.json exists.")
    return False


def _resolve_issn_title(issn):
    try:
        cr = fetch_json_url(
            f"https://api.crossref.org/journals/{issn}",
            headers={"User-Agent": "Dr-YitingLin-Homepage-Crawler/1.0 (mailto:yitinglin@ieee.org)"},
            timeout=5,
        )
        return issn, (cr.get("message", {}).get("title") or "").strip()
    except Exception:
        return issn, ""


def fetch_orcid_peer_reviews(orcid_id):
    orcid_url = f"https://pub.orcid.org/v3.0/{orcid_id}/peer-reviews"
    data = fetch_json_url(
        orcid_url,
        headers={
            "Accept": "application/json",
            "User-Agent": "Dr-YitingLin-Homepage-Crawler/1.0 (mailto:yitinglin@ieee.org)",
        },
        timeout=15,
    )

    entries = []
    issns = set()
    for group in data.get("group", []):
        for pg in group.get("peer-review-group", []):
            group_id = ""
            org_name = ""
            for summary in pg.get("peer-review-summary", []):
                if not group_id:
                    group_id = summary.get("review-group-id") or ""
                if not org_name:
                    org = summary.get("convening-organization") or {}
                    org_name = (org.get("name") or "").strip()
            issn = ""
            if group_id.lower().startswith("issn:"):
                issn = group_id.split(":", 1)[1].strip()
                if issn:
                    issns.add(issn)
            entries.append((issn, org_name))

    issn_cache = {}
    if issns:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(_resolve_issn_title, issn) for issn in issns]
            for fut in as_completed(futures):
                issn, title = fut.result()
                issn_cache[issn] = title

    journal_names = set()
    for issn, org_name in entries:
        final_name = (issn_cache.get(issn) if issn else "") or org_name
        if final_name:
            journal_names.add(final_name)

    return sorted(journal_names, key=lambda s: s.lower())


def update_orcid_reviews():
    try:
        orcid_id = os.environ.get("ORCID_ID", "").strip() or "0000-0003-4159-3132"
        journals = fetch_orcid_peer_reviews(orcid_id)
        os.makedirs(RESULTS_DIR, exist_ok=True)
        orcid_payload = {
            "orcid_id": orcid_id,
            "updated": str(datetime.now()),
            "journals": journals,
        }
        with open(os.path.join(RESULTS_DIR, "orcid_reviews.json"), "w", encoding="utf-8") as outfile:
            json.dump(orcid_payload, outfile, ensure_ascii=False, indent=2)
        gh_notice(f"ORCID peer-review sync succeeded: {len(journals)} journals.")
        return True
    except Exception as exc:
        gh_warning(f"Failed to fetch ORCID peer reviews: {exc}")
        return False


def update_data_status(gs_ok, orcid_ok):
    """Persist truthful last-updated dates (UTC+8) only for sources that actually updated."""
    from datetime import timedelta, timezone

    bj_today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
    status_path = os.path.join(RESULTS_DIR, "data_status.json")
    status = {}
    if os.path.exists(status_path):
        try:
            with open(status_path, "r", encoding="utf-8") as infile:
                loaded = json.load(infile)
                if isinstance(loaded, dict):
                    status = loaded
        except Exception:
            status = {}

    if gs_ok:
        status["citations_updated"] = bj_today
    elif not status.get("citations_updated"):
        gs_path = os.path.join(RESULTS_DIR, "gs_data.json")
        if os.path.exists(gs_path):
            try:
                with open(gs_path, "r", encoding="utf-8") as infile:
                    gs_obj = json.load(infile)
                    raw_u = str(gs_obj.get("updated") or "").strip()
                    if len(raw_u) >= 10:
                        status["citations_updated"] = raw_u[:10]
            except Exception:
                pass

    if orcid_ok:
        status["orcid_updated"] = bj_today

    dates = [d for d in (status.get("citations_updated"), status.get("orcid_updated")) if d]
    if dates:
        status["last_updated"] = max(dates)
        os.makedirs(RESULTS_DIR, exist_ok=True)
        with open(status_path, "w", encoding="utf-8") as outfile:
            json.dump(status, outfile, ensure_ascii=False, indent=2)


def main():
    os.makedirs(RESULTS_DIR, exist_ok=True)
    gs_ok = update_google_scholar()
    orcid_ok = update_orcid_reviews()
    update_data_status(gs_ok, orcid_ok)
    has_cached_gs = os.path.exists(os.path.join(RESULTS_DIR, "gs_data.json"))

    if not gs_ok and not orcid_ok and not has_cached_gs:
        sys.exit(1)


if __name__ == "__main__":
    main()
