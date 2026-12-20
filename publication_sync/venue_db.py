#!/usr/bin/env python3
"""
Lightweight query helper for `data/venue_metrics.db` (Python stdlib sqlite3 only).
Supports lookup by ISSN, normalized full venue name, or acronym/former-name alias,
and evaluates whether a venue qualifies as a top-tier publication venue.
"""

from __future__ import annotations

import os
import re
import sqlite3
import unicodedata
from typing import Any


def normalize_name(name: str) -> str:
    if not name:
        return ""
    s = unicodedata.normalize("NFKC", str(name))
    s = s.replace("&", " and ")
    s = s.lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def normalize_issn(issn: str) -> str:
    if not issn:
        return ""
    s = re.sub(r"[^0-9Xx]", "", str(issn)).upper()
    if len(s) == 8:
        return f"{s[:4]}-{s[4:]}"
    return ""


class VenueMetricsDB:
    def __init__(self, db_path: str):
        if not os.path.exists(db_path):
            raise FileNotFoundError(f"Venue metrics database not found: {db_path}")
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "VenueMetricsDB":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def lookup_journal(
        self,
        venue_name: str = "",
        issns: list[str] | None = None,
    ) -> dict[str, Any] | None:
        cur = self.conn.cursor()

        # 1. Exact ISSN match (highest precision)
        for raw_issn in issns or []:
            issn = normalize_issn(raw_issn)
            if not issn:
                continue
            row = cur.execute(
                """
                SELECT j.* FROM issn_index i
                JOIN journals j ON i.journal_id = j.id
                WHERE i.issn = ?
                LIMIT 1
                """,
                (issn,),
            ).fetchone()
            if row:
                return dict(row)

        # 2. Normalized full name match
        norm = normalize_name(venue_name)
        if not norm:
            return None

        row = cur.execute(
            "SELECT * FROM journals WHERE norm_name = ? LIMIT 1",
            (norm,),
        ).fetchone()
        if row:
            return dict(row)

        # 3. Acronym or former-name alias match
        row = cur.execute(
            """
            SELECT j.* FROM aliases a
            JOIN journals j ON a.venue_id = j.id
            WHERE a.venue_type = 'journal' AND a.norm_alias = ?
            LIMIT 1
            """,
            (norm,),
        ).fetchone()
        if row:
            return dict(row)

        return None

    def lookup_conference(self, venue_name: str = "") -> dict[str, Any] | None:
        norm = normalize_name(venue_name)
        if not norm:
            return None
        cur = self.conn.cursor()

        # 1. Exact normalized conference name
        row = cur.execute(
            "SELECT * FROM conferences WHERE norm_name = ? LIMIT 1",
            (norm,),
        ).fetchone()
        if row:
            return dict(row)

        # 2. Exact acronym or former-name alias
        row = cur.execute(
            """
            SELECT c.* FROM aliases a
            JOIN conferences c ON a.venue_id = c.id
            WHERE a.venue_type = 'conference' AND a.norm_alias = ?
            LIMIT 1
            """,
            (norm,),
        ).fetchone()
        if row:
            return dict(row)

        # 3. Conference proceedings title often wraps the conference name or acronym
        #    e.g., "Proceedings of the 2026 IEEE/CVF Computer Vision and Pattern Recognition Conference (CVPR)"
        #    Check parenthesized acronym first, then substring match against known conference full names
        paren_matches = re.findall(r"\(([A-Za-z0-9 &/\-]{2,20})\)", venue_name)
        for token in paren_matches:
            # Strip trailing year like "CVPR 2026" -> "CVPR"
            cleaned = re.sub(r"\b20\d{2}\b", "", token).strip()
            norm_tok = normalize_name(cleaned)
            if not norm_tok:
                continue
            row = cur.execute(
                """
                SELECT c.* FROM aliases a
                JOIN conferences c ON a.venue_id = c.id
                WHERE a.venue_type = 'conference' AND a.norm_alias = ?
                LIMIT 1
                """,
                (norm_tok,),
            ).fetchone()
            if row:
                return dict(row)

        # Substring match on normalized conference full name (length >= 18 to avoid false positives)
        rows = cur.execute(
            "SELECT * FROM conferences WHERE length(norm_name) >= 18"
        ).fetchall()
        for r in rows:
            if r["norm_name"] in norm:
                return dict(r)

        return None

    def lookup(
        self,
        venue_name: str = "",
        issns: list[str] | None = None,
        prefer_conference: bool = False,
    ) -> dict[str, Any]:
        """
        Unified lookup returning a normalized metrics dict.
        """
        if prefer_conference:
            conf = self.lookup_conference(venue_name)
            if conf:
                return {
                    "matched": True,
                    "venue_type": "conference",
                    "canonical_name": conf["name"],
                    "acronym": conf["acronym"],
                    "ccf": conf["ccf_2026_rank"],
                    "ccf_field": conf["ccf_2026_field"],
                    "cas_2025_tier": None,
                    "cas_2025_top": None,
                    "xinrui_2026_tier": None,
                    "publisher": conf["publisher"],
                }

        journal = self.lookup_journal(venue_name=venue_name, issns=issns)
        if journal:
            return {
                "matched": True,
                "venue_type": "journal",
                "canonical_name": journal["name"],
                "acronym": journal["acronym"],
                "ccf": journal["ccf_2026_rank"],
                "ccf_field": journal["ccf_2026_field"],
                "cas_2025_tier": journal["cas_2025_tier"],
                "cas_2025_top": bool(journal["cas_2025_top"]) if journal["cas_2025_top"] is not None else None,
                "xinrui_2026_tier": journal["xinrui_2026_tier"],
                "publisher": journal["publisher"],
            }

        if not prefer_conference:
            conf = self.lookup_conference(venue_name)
            if conf:
                return {
                    "matched": True,
                    "venue_type": "conference",
                    "canonical_name": conf["name"],
                    "acronym": conf["acronym"],
                    "ccf": conf["ccf_2026_rank"],
                    "ccf_field": conf["ccf_2026_field"],
                    "cas_2025_tier": None,
                    "cas_2025_top": None,
                    "xinrui_2026_tier": None,
                    "publisher": conf["publisher"],
                }

        return {
            "matched": False,
            "venue_type": "conference" if prefer_conference else "journal",
            "canonical_name": venue_name,
            "acronym": None,
            "ccf": None,
            "ccf_field": None,
            "cas_2025_tier": None,
            "cas_2025_top": None,
            "xinrui_2026_tier": None,
            "publisher": None,
        }


def is_top_tier_venue(venue_name: str, metrics: dict[str, Any]) -> tuple[bool, list[str]]:
    """
    Evaluate whether a publication venue qualifies as top-tier for Representative Publications:
      - IEEE Transactions (IEEE Trans.)
      - ACM Transactions (ACM Trans.)
      - 中科院一区 (CAS 2025 Tier 1)
      - CCF-A or CCF-B (2026 7th Edition)
    Returns (is_top, reasons_list).
    """
    reasons: list[str] = []
    norm_venue = normalize_name(venue_name)
    norm_canon = normalize_name(metrics.get("canonical_name") or "")

    for text in (norm_venue, norm_canon):
        if re.search(r"\bieee\b.*\btransactions\b", text):
            if "IEEE Trans" not in reasons:
                reasons.append("IEEE Trans")
        if re.search(r"\bacm\b.*\btransactions\b", text):
            if "ACM Trans" not in reasons:
                reasons.append("ACM Trans")

    if metrics.get("cas_2025_tier") == 1:
        reasons.append("中科院一区")

    ccf = metrics.get("ccf")
    if ccf in ("CCF-A", "CCF-B"):
        reasons.append(ccf)

    return (len(reasons) > 0, reasons)
