"""Workable job boards: apply.workable.com/api/v1/widget/accounts/{slug} (public widget feed)."""

from __future__ import annotations

from typing import Any

from jobhunter.http import HttpClient
from jobhunter.models import Job
from jobhunter.sources.base import collect, parse_iso
from jobhunter.sources.registry import SourceInfo, register
from jobhunter.text import extract_salary, html_to_text, infer_remote

URL = "https://apply.workable.com/api/v1/widget/accounts/{slug}"


def _location(raw: dict[str, Any]) -> str | None:
    parts = [raw.get("city"), raw.get("state"), raw.get("country")]
    return ", ".join(p for p in parts if p) or None


def _parse_one(raw: Any, company: str) -> Job | None:
    location = _location(raw)
    description = html_to_text(raw.get("description"))
    salary = extract_salary(description)
    remote = "remote" if raw.get("telecommuting") else infer_remote(location, raw["title"])
    return Job(
        source="workable",
        external_id=raw["shortcode"],
        company=company,
        title=raw["title"],
        location=location,
        remote=remote,
        description=description,
        url=raw["url"],
        salary_min=salary[0] if salary else None,
        salary_max=salary[1] if salary else None,
        salary_currency=salary[2] if salary else None,
        posted_at=parse_iso(raw.get("published_on") or raw.get("created_at")),
    )


def parse(data: dict[str, Any], company: str) -> list[Job]:
    return collect(data.get("jobs", []), lambda raw: _parse_one(raw, company))


class WorkableSource:
    name = "workable"

    def __init__(self, company: str, slug: str) -> None:
        self.company = company
        self.target = slug

    async def fetch(self, http: HttpClient) -> list[Job]:
        data = await http.get_json(URL.format(slug=self.target), params={"details": "true"})
        return parse(data, self.company)


register(
    SourceInfo(
        name="workable",
        kind="ats",
        description="Company job boards on Workable",
        terms_url="https://help.workable.com/hc/en-us/articles/115012771647",
        fixtures=("workable.json",),
        factory=WorkableSource,
        probe_url="https://apply.workable.com/api/v1/widget/accounts/{slug}",
    )
)
