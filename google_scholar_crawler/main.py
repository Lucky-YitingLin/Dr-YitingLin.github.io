from scholarly import scholarly
import jsonpickle
import json
from datetime import datetime
import os
import urllib.request
import urllib.error

author: dict = scholarly.search_author_id(os.environ['GOOGLE_SCHOLAR_ID'])
scholarly.fill(author, sections=['basics', 'indices', 'counts', 'publications'])
name = author['name']
author['updated'] = str(datetime.now())
author['publications'] = {v['author_pub_id']: v for v in author['publications']}
print(json.dumps(author, indent=2))
os.makedirs('results', exist_ok=True)
with open('results/gs_data.json', 'w') as outfile:
    json.dump(author, outfile, ensure_ascii=False)

shieldio_data = {
    "schemaVersion": 1,
    "label": "citations",
    "message": f"{author['citedby']}",
}

with open('results/gs_data_shieldsio.json', 'w') as outfile:
    json.dump(shieldio_data, outfile, ensure_ascii=False)

shieldio_data_hindex = {
    "schemaVersion": 1,
    "label": "hindex",
    "message": f"{author['hindex']}",
}

with open('results/gs_data_shieldsio_hindex.json', 'w') as outfile:
    json.dump(shieldio_data_hindex, outfile, ensure_ascii=False)


def fetch_json_url(url, headers=None, timeout=15):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))


def fetch_orcid_peer_reviews(orcid_id):
    orcid_url = f"https://pub.orcid.org/v3.0/{orcid_id}/peer-reviews"
    data = fetch_json_url(
        orcid_url,
        headers={
            "Accept": "application/json",
            "User-Agent": "Dr-YitingLin-Homepage-Crawler/1.0 (mailto:yitinglin@ieee.org)",
        },
    )
    journal_names = set()
    issn_cache = {}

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

            resolved = ""
            if group_id.lower().startswith("issn:"):
                issn = group_id.split(":", 1)[1].strip()
                if issn in issn_cache:
                    resolved = issn_cache[issn]
                else:
                    try:
                        cr = fetch_json_url(
                            f"https://api.crossref.org/journals/{issn}",
                            headers={
                                "User-Agent": "Dr-YitingLin-Homepage-Crawler/1.0 (mailto:yitinglin@ieee.org)"
                            },
                            timeout=10,
                        )
                        resolved = (cr.get("message", {}).get("title") or "").strip()
                    except Exception:
                        resolved = ""
                    issn_cache[issn] = resolved

            final_name = resolved or org_name
            if final_name:
                journal_names.add(final_name)

    return sorted(journal_names, key=lambda s: s.lower())


try:
    orcid_id = os.environ.get('ORCID_ID', '0000-0003-4159-3132').strip()
    if orcid_id:
        journals = fetch_orcid_peer_reviews(orcid_id)
        orcid_payload = {
            "orcid_id": orcid_id,
            "updated": str(datetime.now()),
            "journals": journals,
        }
        with open('results/orcid_reviews.json', 'w', encoding='utf-8') as outfile:
            json.dump(orcid_payload, outfile, ensure_ascii=False, indent=2)
        print(f"Fetched {len(journals)} ORCID peer-review journals.")
except Exception as exc:
    print(f"Warning: failed to fetch ORCID peer reviews: {exc}")
