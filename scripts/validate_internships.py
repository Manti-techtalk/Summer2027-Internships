#!/usr/bin/env python3
"""Validate the public internship data without making network requests."""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "internships.json"
REQUIRED_JOB_KEYS = {"company", "title", "location", "field", "url", "flow_supported", "posted"}
OPTIONAL_ENUMS = {
    "remote_status": {"onsite", "hybrid", "remote", "unknown"},
    "internship_type": {"summer", "fall", "spring", "co_op", "new_grad", "year_round", "unknown"},
    "company_type": {
        "startup",
        "small_business",
        "nonprofit",
        "public_company",
        "government",
        "university",
        "unknown",
    },
}
OPTIONAL_DATE_FIELDS = {"posted_at", "last_verified_at", "application_deadline"}
SECRET_MARKERS = (
    "-----begin private key-----",
    "ghp_",
    "github_pat_",
    "aws_access_key_id",
    "xoxb-",
    "sk_live_",
)
URL_SECRET_KEYS = {"token", "access_token", "api_key", "apikey", "secret", "password", "key"}


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def check_public_https_url(value: object, label: str) -> None:
    if not isinstance(value, str) or not value.startswith("https://"):
        fail(f"{label} must be an HTTPS URL")

    parsed = urlparse(value)
    if not parsed.netloc or parsed.username or parsed.password:
        fail(f"{label} must not contain credentials")

    query_keys = {key.lower() for key in parse_qs(parsed.query)}
    leaked_keys = query_keys & URL_SECRET_KEYS
    if leaked_keys:
        fail(f"{label} contains a secret-like query parameter: {sorted(leaked_keys)}")


def validate() -> int:
    try:
        payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read {DATA_PATH}: {exc}")

    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        fail("data/internships.json must contain a top-level jobs array")

    jobs = payload["jobs"]
    seen_urls: set[str] = set()
    for index, job in enumerate(jobs):
        if not isinstance(job, dict):
            fail(f"jobs[{index}] must be an object")

        missing = REQUIRED_JOB_KEYS - job.keys()
        if missing:
            fail(f"jobs[{index}] is missing: {sorted(missing)}")

        for key in ("company", "title", "field"):
            if not isinstance(job[key], str) or not job[key].strip():
                fail(f"jobs[{index}].{key} must be a non-empty string")
        if not isinstance(job["location"], str):
            fail(f"jobs[{index}].location must be a string")

        check_public_https_url(job["url"], f"jobs[{index}].url")
        if job["url"] in seen_urls:
            fail(f"duplicate posting URL: {job['url']}")
        seen_urls.add(job["url"])

        if not isinstance(job["flow_supported"], bool):
            fail(f"jobs[{index}].flow_supported must be boolean")
        if job["flow_supported"]:
            check_public_https_url(job.get("flow_url"), f"jobs[{index}].flow_url")
            if urlparse(job["flow_url"]).netloc != "flow.autonlabs.co":
                fail(f"jobs[{index}].flow_url must point to flow.autonlabs.co")

        if not isinstance(job["posted"], str):
            fail(f"jobs[{index}].posted must be an ISO timestamp")
        try:
            datetime.fromisoformat(job["posted"].replace("Z", "+00:00"))
        except ValueError:
            fail(f"jobs[{index}].posted is not an ISO timestamp")

        for key, allowed in OPTIONAL_ENUMS.items():
            if key in job and (not isinstance(job[key], str) or job[key] not in allowed):
                fail(f"jobs[{index}].{key} must be one of: {sorted(allowed)}")

        if "role_category" in job and (
            not isinstance(job["role_category"], str) or not job["role_category"].strip()
        ):
            fail(f"jobs[{index}].role_category must be a non-empty string")

        if "ats" in job and (not isinstance(job["ats"], str) or not job["ats"].strip()):
            fail(f"jobs[{index}].ats must be a non-empty string")

        for key in OPTIONAL_DATE_FIELDS:
            if key in job and job[key] is not None:
                if not isinstance(job[key], str):
                    fail(f"jobs[{index}].{key} must be an ISO date, timestamp, or null")
                try:
                    datetime.fromisoformat(job[key].replace("Z", "+00:00"))
                except ValueError:
                    fail(f"jobs[{index}].{key} is not an ISO date or timestamp")

        serialized = json.dumps(job, ensure_ascii=True).lower()
        for marker in SECRET_MARKERS:
            if marker in serialized:
                fail(f"jobs[{index}] contains a secret-like value: {marker}")

    print(f"Validated {len(jobs)} internship records with {len(seen_urls)} unique posting URLs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(validate())
