"""SmartRecruiters job boards: api.smartrecruiters.com/v1/companies/{slug}/postings.

The list has no description, so the newest postings are opened one by one (capped).
"""

from __future__ import annotations

from typing import Any

from jobhunter.http import FetchError, HttpClient
from jobhunter.models import Job
from jobhunter.sources.base import collect, parse_iso
from jobhunter.sources.registry import SourceInfo, register
from jobhunter.text import extract_salary, html_to_text, infer_remote

URL = "https://api.smartrecruiters.com/v1/companies/{slug}/postings"
MAX_POSTINGS = 100  # the list comes newest first; big companies are cut here


def _location(raw: dict[str, Any]) -> str | None:
    place = raw.get("location") or {}
    return place.get("fullLocation") or None


def _description(detail: dict[str, Any]) -> str:
    sections = (detail.get("jobAd") or {}).get("sections") or {}
    keys = ("jobDescription", "qualifications", "additionalInformation")
    return html_to_text("\n".join((sections.get(k) or {}).get("text") or "" for k in keys))


def _parse_one(detail: Any, company: str) -> Job | None:
    place = detail.get("location") or {}
    location = _location(detail)
    if place.get("remote"):
        remote = "remote"
    elif place.get("hybrid"):
        remote = "hybrid"
    else:
        remote = infer_remote(location, detail["name"])
    description = _description(detail)
    salary = extract_salary(description)
    return Job(
        source="smartrecruiters",
        external_id=str(detail["id"]),
        company=company,
        title=detail["name"],
        location=location,
        remote=remote,
        description=description,
        url=detail["postingUrl"],
        salary_min=salary[0] if salary else None,
        salary_max=salary[1] if salary else None,
        salary_currency=salary[2] if salary else None,
        posted_at=parse_iso(detail.get("releasedDate")),
    )


def parse(details: list[dict[str, Any]], company: str) -> list[Job]:
    return collect(details, lambda raw: _parse_one(raw, company))


class SmartRecruitersSource:
    name = "smartrecruiters"

    def __init__(self, company: str, slug: str) -> None:
        self.company = company
        self.target = slug

    async def fetch(self, http: HttpClient) -> list[Job]:
        base = URL.format(slug=self.target)
        listing = await http.get_json(base, params={"limit": MAX_POSTINGS})
        details: list[dict[str, Any]] = []
        for item in (listing.get("content") or [])[:MAX_POSTINGS]:
            try:
                details.append(await http.get_json(f"{base}/{item['id']}"))
            except (FetchError, KeyError):
                continue  # one broken posting never loses the rest
        return parse(details, self.company)


register(
    SourceInfo(
        name="smartrecruiters",
        kind="ats",
        description="Company job boards on SmartRecruiters",
        terms_url="https://developers.smartrecruiters.com/docs/posting-api",
        fixtures=("smartrecruiters.json", "smartrecruiters_detail.json"),
        factory=SmartRecruitersSource,
        probe_url="https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=1",
    )
)
