"""Recruitee job boards: {slug}.recruitee.com/api/offers/ (public careers-site feed)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from jobhunter.http import HttpClient
from jobhunter.models import Job, RemoteMode
from jobhunter.sources.base import collect, parse_iso
from jobhunter.sources.registry import SourceInfo, register
from jobhunter.text import annualize, extract_salary, html_to_text, infer_remote

URL = "https://{slug}.recruitee.com/api/offers/"


def _date(value: str | None) -> datetime | None:
    """Recruitee writes `2026-12-03 13:26:40 UTC`."""
    return parse_iso(value.replace(" UTC", "+00:00").replace(" ", "T", 1)) if value else None


def _remote(raw: dict[str, Any], location: str | None) -> RemoteMode:
    if raw.get("remote"):
        return "remote"
    if raw.get("hybrid"):
        return "hybrid"
    if raw.get("on_site"):
        return "onsite"
    return infer_remote(location, raw["title"])


def _salary(raw: dict[str, Any], description: str) -> tuple[int, int, str] | None:
    pay = raw.get("salary") or {}
    if pay.get("min") and pay.get("max") and pay.get("currency"):
        period = pay.get("period")
        return (
            annualize(float(pay["min"]), period),
            annualize(float(pay["max"]), period),
            pay["currency"],
        )
    return extract_salary(description)


def _parse_one(raw: Any, company: str) -> Job | None:
    if raw.get("status") not in (None, "published"):
        return None
    location = raw.get("location") or None
    description = html_to_text(f"{raw.get('description') or ''}\n{raw.get('requirements') or ''}")
    salary = _salary(raw, description)
    return Job(
        source="recruitee",
        external_id=str(raw["id"]),
        company=company,
        title=raw["title"],
        location=location,
        remote=_remote(raw, location),
        description=description,
        url=raw["careers_url"],
        salary_min=salary[0] if salary else None,
        salary_max=salary[1] if salary else None,
        salary_currency=salary[2] if salary else None,
        posted_at=_date(raw.get("published_at") or raw.get("created_at")),
    )


def parse(data: dict[str, Any], company: str) -> list[Job]:
    return collect(data.get("offers", []), lambda raw: _parse_one(raw, company))


class RecruiteeSource:
    name = "recruitee"

    def __init__(self, company: str, slug: str) -> None:
        self.company = company
        self.target = slug

    async def fetch(self, http: HttpClient) -> list[Job]:
        return parse(await http.get_json(URL.format(slug=self.target)), self.company)


register(
    SourceInfo(
        name="recruitee",
        kind="ats",
        description="Company job boards on Recruitee",
        terms_url="https://docs.recruitee.com/reference/intro-to-careers-site-api",
        fixtures=("recruitee.json",),
        factory=RecruiteeSource,
        probe_url="https://{slug}.recruitee.com/api/offers/",
    )
)
