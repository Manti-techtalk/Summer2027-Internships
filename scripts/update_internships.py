#!/usr/bin/env python3
"""Build the public internship snapshot from Flow's public jobs API."""

from __future__ import annotations

import csv
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen
from xml.etree.ElementTree import Element, SubElement, tostring


ROOT = Path(__file__).resolve().parents[1]
API_URL = os.getenv("FLOW_API_URL", "https://api.autonlabs.co/jobs/public/internships/")
FALLBACK_API_URL = os.getenv("FLOW_FALLBACK_API_URL", "https://api.autonlabs.co/jobs/search/")
API_TOKEN = os.getenv("FLOW_API_TOKEN", "")
PAGE_SIZE = 56
MAX_PAGES = int(os.getenv("FLOW_MAX_PAGES", "200"))
FALLBACK_MAX_PAGES = int(os.getenv("FLOW_FALLBACK_MAX_PAGES", "10"))
REQUEST_TIMEOUT_SECONDS = int(os.getenv("FLOW_REQUEST_TIMEOUT_SECONDS", "45"))
STALE_AFTER_DAYS = int(os.getenv("STALE_AFTER_DAYS", "120"))
MIN_JOBS = int(os.getenv("MIN_JOBS", "50"))
SEARCH_TERM = os.getenv("FLOW_SEARCH_TERM", "intern")
CAMPAIGN = "summer_2027_internships"

ELIGIBLE_ATS = frozenset(
    value.strip().lower().replace("-", "_").replace(" ", "_")
    for value in os.getenv(
        "ELIGIBLE_ATS",
        "greenhouse,recruitee,smartrecruiters,jazzhr,adp,adp_recruiting,paycom,paylocity,jobvite,ukg,ultipro,oracle,oracle_taleo,taleo,icims,workday,ashby",
    ).split(",")
    if value.strip()
)

TRACKING_QUERY_KEYS = {
    "gh_src",
    "source",
    "src",
    "ref",
    "referrer",
    "trk",
    "tracking",
}
ROLE_PATTERNS = (
    ("Data and AI", re.compile(r"\b(data|machine learning|ml|ai|artificial intelligence|analytics)\b", re.I)),
    (
        "Software",
        re.compile(
            r"\b(software|swe|developer|devops|backend|back-end|frontend|front-end|full[- ]?stack|mobile|ios|android|web|cloud|cyber ?security|security|platform|firmware|embedded|it)\b",
            re.I,
        ),
    ),
    (
        "Engineering",
        re.compile(r"\b(engineer|engineering|mechanical|electrical|civil|manufacturing|hardware|chemical|aerospace|robotics|process)\b", re.I),
    ),
    ("Finance", re.compile(r"\b(financ\w*|accounting|audit|tax|investment|banking|treasury|actuarial|equity|capital|wealth|credit|risk|economics?)\b", re.I)),
    ("Health", re.compile(r"\b(nurs\w*|clinical|health\w*|medical|pharm\w*|patient|therap\w*|laborator\w*|biolog\w*)\b", re.I)),
    ("Business", re.compile(r"\b(sales|market\w*|business|operations?|hr|human resources|recruit\w*|talent|communications?|pr|product|project|program|supply chain|logistics|legal|law|policy|consult\w*|strategy|customer|people)\b", re.I)),
)
FIELD_ORDER = ["Data and AI", "Software", "Engineering", "Finance", "Health", "Business", "Other"]
INTERNSHIP_RE = re.compile(r"\b(intern(?:ship)?s?|co[- ]?op)\b", re.I)


class UpdateError(RuntimeError):
    """A safe-to-report update failure."""


def parse_datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            parsed = datetime.strptime(text, "%Y-%m-%d")
        except ValueError:
            return None
    return parsed.replace(tzinfo=parsed.tzinfo or timezone.utc)


def canonical_url(value: object) -> str:
    if not isinstance(value, str):
        return ""
    parsed = urlparse(value.strip())
    if parsed.scheme.lower() != "https" or not parsed.netloc:
        return ""
    query = [
        (key, item)
        for key, item in parse_qsl(parsed.query, keep_blank_values=True)
        if key.lower() not in TRACKING_QUERY_KEYS and not key.lower().startswith("utm_")
    ]
    return urlunparse(("https", parsed.netloc.lower(), parsed.path.rstrip("/") or "/", "", urlencode(query), ""))


def normalize_ats(value: object) -> str:
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


def role_category(title: str) -> str:
    for label, pattern in ROLE_PATTERNS:
        if pattern.search(title):
            return label
    return "Other"


def role_category_key(field: str) -> str:
    return {
        "Data and AI": "data_ai",
        "Software": "software_engineering",
        "Engineering": "engineering",
        "Finance": "finance",
        "Health": "health",
        "Business": "business",
    }.get(field, "other")


def internship_type(title: str) -> str:
    lowered = title.lower()
    if "summer" in lowered:
        return "summer"
    if "fall" in lowered:
        return "fall"
    if "spring" in lowered:
        return "spring"
    if re.search(r"\bco[- ]?op\b", lowered):
        return "co_op"
    if "new grad" in lowered or "new graduate" in lowered:
        return "new_grad"
    if "year round" in lowered or "year-round" in lowered:
        return "year_round"
    return "unknown"


def remote_status(location: str, title: str = "") -> str:
    text = f"{location} {title}".lower()
    if "hybrid" in text:
        return "hybrid"
    if "remote" in text or "work from home" in text:
        return "remote"
    if location.strip():
        return "onsite"
    return "unknown"


def fetch_json(url: str) -> dict:
    headers = {"Accept": "application/json", "User-Agent": "Summer2027InternshipsUpdater/1.0"}
    if API_TOKEN:
        headers["Authorization"] = f"Bearer {API_TOKEN}"
    try:
        with urlopen(Request(url, headers=headers), timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise UpdateError(f"Flow API returned HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise UpdateError(f"Flow API request failed: {exc.__class__.__name__}") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise UpdateError("Flow API returned an unexpected response shape")
    return payload


def paginated_jobs(api_url: str, *, max_pages: int = MAX_PAGES) -> list[dict]:
    jobs: list[dict] = []
    if api_url.endswith("/public/internships/"):
        next_url = api_url
    else:
        next_url = f"{api_url}?q={SEARCH_TERM}&ordering=newest&page_size={PAGE_SIZE}"
    visited: set[str] = set()
    for _ in range(max_pages):
        if not next_url or next_url in visited:
            break
        visited.add(next_url)
        payload = fetch_json(next_url)
        jobs.extend(item for item in payload["results"] if isinstance(item, dict))
        next_url = payload.get("next")
    return jobs


def fetch_jobs() -> list[dict]:
    try:
        return paginated_jobs(API_URL)
    except UpdateError as primary_error:
        if not FALLBACK_API_URL or FALLBACK_API_URL == API_URL:
            raise
        print(
            f"WARNING: primary Flow internship feed failed ({primary_error}); "
            f"falling back to {FALLBACK_API_URL}",
            file=sys.stderr,
        )
        try:
            return paginated_jobs(FALLBACK_API_URL, max_pages=FALLBACK_MAX_PAGES)
        except UpdateError as fallback_error:
            raise UpdateError(
                f"primary internship feed failed ({primary_error}); "
                f"fallback jobs feed failed ({fallback_error})"
            ) from None


def normalize_jobs(raw_jobs: list[dict], *, now: datetime) -> list[dict]:
    cutoff = now - timedelta(days=STALE_AFTER_DAYS)
    by_url: dict[str, dict] = {}
    for raw in raw_jobs:
        title = " ".join(str(raw.get("title") or "").split())
        source = normalize_ats(raw.get("source"))
        url = canonical_url(raw.get("url"))
        posted_at = parse_datetime(raw.get("date_posted"))
        if not title or not INTERNSHIP_RE.search(title) or source not in ELIGIBLE_ATS or not url:
            continue
        if raw.get("status") not in (None, "active"):
            continue
        if posted_at and posted_at < cutoff:
            continue
        company = " ".join(str(raw.get("company") or "").split()) or "Unknown company"
        location = " ".join(str(raw.get("location") or "").split())
        field = role_category(title)
        item = {
            "company": company,
            "title": title,
            "location": location,
            "field": field,
            "role_category": role_category_key(field),
            "ats": source or "unknown",
            "remote_status": remote_status(location, title),
            "url": url,
            "flow_supported": source in ELIGIBLE_ATS,
            "flow_url": None,
            "posted": (posted_at or now).isoformat(),
            "posted_at": posted_at.date().isoformat() if posted_at else None,
            "last_verified_at": now.isoformat(),
            "application_deadline": None,
            "internship_type": internship_type(title),
            "company_type": "unknown",
            "status": "active",
        }
        if item["flow_supported"]:
            from urllib.parse import quote

            item["flow_url"] = (
                "https://flow.autonlabs.co/apply?url="
                f"{quote(url, safe='')}&utm_source=github&utm_medium=readme&utm_campaign={CAMPAIGN}"
            )
        current = by_url.get(url)
        if current is None or item["posted"] > current["posted"]:
            by_url[url] = item
    return sorted(by_url.values(), key=lambda item: (item["posted"], item["company"], item["title"]), reverse=True)


def markdown_cell(value: object) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def age_label(value: str, now: datetime) -> str:
    posted = parse_datetime(value)
    if not posted:
        return "unknown"
    days = max(0, (now - posted).days)
    return "today" if days == 0 else f"{days}d"


def render_readme(jobs: list[dict], *, now: datetime) -> str:
    lines = [
        "# Summer 2027 Software, AI, Data & Engineering Internships",
        "",
        "![Summer 2027 Internships](assets/social-preview.png)",
        "",
        "Open US internships for software engineering, AI/ML, data science, robotics, cybersecurity, and other technical students. The list is refreshed daily from the job database behind [Flow](https://flow.autonlabs.co).",
        "",
        "**[Browse the live Flow job search](https://flow.autonlabs.co/?utm_source=github&utm_medium=readme&utm_campaign=summer_2027_internships)** | **[Submit a job link](https://github.com/Manti-techtalk/Summer2027-Internships/issues/new?template=new-internship.yml)** | **[Report an issue](https://github.com/Manti-techtalk/Summer2027-Internships/issues/new/choose)**",
        "",
        '<img src="assets/apply-with-flow.svg" alt="Apply with Flow" width="120" height="28"> opens Flow when automation is available. <img src="assets/apply-direct.svg" alt="Apply directly" width="120" height="28"> opens the employer application.',
        "",
        f"_Last updated {now.strftime('%Y-%m-%d %H:%M UTC')}. {len(jobs)} open roles._",
        "",
        "Generated from Flow's public API. The employer posting is the source of truth; verify availability before applying.",
        "",
    ]
    new_today = [job for job in jobs if age_label(job["posted"], now) == "today"]
    groups = [("New today", new_today)] + [(field, [job for job in jobs if job["field"] == field]) for field in FIELD_ORDER]
    for heading, group in groups:
        if not group:
            continue
        lines += [f"## {heading}", "", "| Company | Role | Location | Apply | Age |", "| --- | --- | --- | --- | ---: |"]
        for job in group:
            if job["flow_supported"]:
                apply = (
                    f'<a href="{job["flow_url"]}"><img src="assets/apply-with-flow.svg" '
                    'alt="Apply with Flow" width="120" height="28"></a><br>'
                    f'<a href="{job["url"]}"><img src="assets/apply-direct.svg" '
                    'alt="Apply directly" width="120" height="28"></a>'
                )
            else:
                apply = (
                    f'<a href="{job["url"]}"><img src="assets/apply-direct.svg" '
                    'alt="Apply directly" width="120" height="28"></a>'
                )
            lines.append(
                f"| {markdown_cell(job['company'])} | {markdown_cell(job['title'])} | {markdown_cell(job['location'])} | {apply} | {age_label(job['posted'], now)} |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


OUTPUT_FIELDS = [
    "company",
    "title",
    "location",
    "field",
    "role_category",
    "ats",
    "remote_status",
    "url",
    "flow_supported",
    "flow_url",
    "posted",
    "posted_at",
    "last_verified_at",
    "application_deadline",
    "internship_type",
    "company_type",
    "status",
]


def render_json(jobs: list[dict], *, now: datetime) -> str:
    return json.dumps({"updated_at": now.isoformat(), "jobs": jobs}, indent=2) + "\n"


def render_csv(jobs: list[dict]) -> str:
    from io import StringIO

    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=OUTPUT_FIELDS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(jobs)
    return output.getvalue()


def render_rss(jobs: list[dict], *, now: datetime) -> str:
    rss = Element("rss", {"version": "2.0"})
    channel = SubElement(rss, "channel")
    SubElement(channel, "title").text = "Summer 2027 Internships"
    SubElement(channel, "link").text = "https://github.com/Manti-techtalk/Summer2027-Internships"
    SubElement(channel, "description").text = "Open US internships refreshed from Flow."
    SubElement(channel, "lastBuildDate").text = format_datetime(now)
    for job in jobs:
        item = SubElement(channel, "item")
        SubElement(item, "title").text = f"{job['title']} - {job['company']}"
        SubElement(item, "link").text = job["url"]
        SubElement(item, "guid", {"isPermaLink": "true"}).text = job["url"]
        SubElement(item, "description").text = f"{job['location']} | {job['field']} | {job['internship_type']}"
        posted = parse_datetime(job["posted"])
        if posted:
            SubElement(item, "pubDate").text = format_datetime(posted)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + tostring(rss, encoding="unicode") + "\n"


def write_outputs(jobs: list[dict], *, now: datetime) -> None:
    outputs = {
        ROOT / "README.md": render_readme(jobs, now=now),
        ROOT / "data" / "internships.json": render_json(jobs, now=now),
        ROOT / "data" / "internships.csv": render_csv(jobs),
        ROOT / "data" / "internships.rss": render_rss(jobs, now=now),
    }
    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8")


def main() -> int:
    now = datetime.now(timezone.utc)
    try:
        jobs = normalize_jobs(fetch_jobs(), now=now)
        if len(jobs) < MIN_JOBS:
            raise UpdateError(f"only {len(jobs)} eligible jobs found; refusing to replace the snapshot below MIN_JOBS={MIN_JOBS}")
        write_outputs(jobs, now=now)
    except UpdateError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Prepared {len(jobs)} active internship records from Flow; stale and duplicate postings removed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
