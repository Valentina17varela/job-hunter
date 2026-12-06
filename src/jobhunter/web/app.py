"""FastAPI application for the local UI. Server-rendered pages + a small JSON API."""

from __future__ import annotations

import asyncio
import json
import math
import sqlite3
import time
from collections.abc import Callable, Iterator, Mapping
from contextvars import ContextVar
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlparse

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from jobhunter import (
    applications,
    config_edit,
    doctor,
    favorites,
    fetch_url,
    guide,
    i18n,
    latex,
    postings,
    tailoring,
)
from jobhunter import top as top_board
from jobhunter.config import Config, ConfigError, load_config
from jobhunter.db import connect
from jobhunter.doctor import run_checks, source_keys
from jobhunter.filters import JobFilter, job_from_row, normalize_company
from jobhunter.gates import LANGUAGE_NAMES
from jobhunter.sources import registry as sources_registry
from jobhunter.web.localize import (
    localize_check_detail,
    localize_check_name,
    localize_error,
)
from jobhunter.web.runner import (
    RUN_SPECS,
    RUN_VERBS,
    SPECS_BY_ID,
    Busy,
    RunError,
    RunManager,
)

HERE = Path(__file__).parent
# The pages of the light top bar (the stage and the redesigned pages).
LIGHT_NAV = ("home", "search", "jobs", "pipeline", "settings")
# The author, shown in the stage footer. A link with an empty address is not drawn.
AUTHOR = {
    "name": "Valentina Varela",
    "github": "https://github.com/Valentina17varela",
    "linkedin": "https://www.linkedin.com/in/valentinavarelaalzate",
}
SEEKER = json.loads((HERE / "static" / "img" / "seeker" / "manifest.json").read_text())
PAGE_SIZE = 50
SERVED_SUFFIXES = {".pdf", ".tex", ".md", ".json", ".txt"}
ACTIVE_STATUSES = (
    "passed", "scored", "selected", "packaged", "below_threshold", "score_failed",
    "applied", "replied", "rejected",
)  # fmt: skip
STATUS_LABELS = {
    "new": "New", "filtered": "Filtered out", "passed": "Passed filter", "scored": "Scored",
    "selected": "Selected", "packaged": "Packaged", "below_threshold": "Below match score",
    "score_failed": "Score failed", "applied": "Applied", "replied": "In process",
    "rejected": "Rejected", "closed": "Closed", "duplicate": "Duplicate", "ignored": "Ignored",
}  # fmt: skip
STAGE_LABELS = {
    "applied": "Applied", "screening": "Screening", "interviewing": "Interviewing",
    "offer": "Offer", "accepted": "Accepted", "rejected": "Rejected",
    "withdrawn": "Withdrawn", "ghosted": "No response",
}  # fmt: skip


FLAG_LABELS = {
    "eligibility": "Check eligibility", "language": "Check language",
    "unknown_mode": "Work mode not stated", "unknown_location": "Location not stated",
    "no_salary": "No salary published", "unknown_currency": "Currency not recognised",
    "manual": "Added by hand",
}  # fmt: skip
MODE_LABELS = {"remote": "Remote", "hybrid": "Hybrid", "onsite": "On-site", "unknown": "Not stated"}
SOURCE_LABELS = {
    "getonboard": "Get on Board", "himalayas": "Himalayas", "themuse": "The Muse",
    "weworkremotely": "We Work Remotely", "remoteok": "RemoteOK", "remotive": "Remotive",
    "arbeitnow": "Arbeitnow", "jobicy": "Jobicy", "greenhouse": "Greenhouse", "lever": "Lever",
    "ashby": "Ashby", "manual": "Added by hand",
}  # fmt: skip

Translator = Callable[..., str]
# The language of the page being rendered, so filters and globals that templates call without
# a request (also from imported macros) answer in it. Python callers pass `tr` instead.
_LANG: ContextVar[str] = ContextVar("jh_lang", default=i18n.DEFAULT)


def _tr(tr: Translator | None = None) -> Translator:
    return tr or i18n.translator(_LANG.get())


class LocalizedLabels(Mapping[str, str]):
    """A label table (`STATUS_LABELS`...) that answers in the language being rendered."""

    def __init__(self, prefix: str, ids: Mapping[str, str]) -> None:
        self._prefix = prefix
        self._ids = tuple(ids)

    def __getitem__(self, key: str) -> str:
        if key not in self._ids:
            raise KeyError(key)
        return _tr()(f"{self._prefix}.{key}")

    def __iter__(self) -> Iterator[str]:
        return iter(self._ids)

    def __len__(self) -> int:
        return len(self._ids)


def score_options(
    current: int | None, threshold: int, tr: Translator | None = None
) -> list[dict[str, Any]]:
    tr = _tr(tr)
    values = sorted({*SCORE_FLOORS, threshold, *([current] if current is not None else [])})
    return [
        {"value": v, "label": tr("py.score_option.threshold" if v == threshold else
                                 "py.score_option", value=v)}
        for v in values
    ]  # fmt: skip


def active_filters(
    q: str, source: str, mode: str, days: int | None, score: int | None,
    tr: Translator | None = None,
) -> list[dict[str, str]]:  # fmt: skip
    """What the person has narrowed the list by, as removable chips (name = form control)."""
    tr = _tr(tr)
    chips = []
    if q:
        chips.append({"name": "q", "label": f"“{q}”"})
    if source:
        chips.append(
            {"name": "source", "label": tr("py.chip.source", name=source_label(source, tr))}
        )
    if days is not None:
        chips.append({"name": "fresh", "label": tr("py.chip.fresh", count=days)})
    if score is not None:
        chips.append({"name": "min_score", "label": tr("py.chip.score", score=score)})
    if mode:
        chips.append(
            {"name": "mode", "label": tr("py.chip.mode", mode=mode_label(mode, tr, fallback=mode))}
        )
    return chips


def _since(value: str) -> str:
    """A search's start time from the address, as the stored ISO form; '' when it is not one."""
    try:
        moment = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).replace(microsecond=0).isoformat()


class CachedStatic(StaticFiles):
    """Versioned (`?v=`) assets are immutable; fonts and images last a week; rest revalidates."""

    async def get_response(self, path: str, scope):  # type: ignore[no-untyped-def]
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            if b"v=" in scope.get("query_string", b""):
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            elif path.startswith(("fonts/", "img/")):
                response.headers["Cache-Control"] = "public, max-age=604800"
            else:
                response.headers["Cache-Control"] = "no-cache"
        return response


def sprite_version() -> int:
    """Newest mtime among the sprite files, so a regenerated sprite is never served from cache."""
    folder = HERE / "static" / "img" / "seeker"
    try:
        return max(int(p.stat().st_mtime) for p in folder.glob("*"))
    except (OSError, ValueError):
        return 0


def asset_url(name: str) -> str:
    """`/static/<name>?v=<mtime>`: a changed file is never served from the browser cache."""
    try:
        version = int((HERE / "static" / name).stat().st_mtime)
    except OSError:
        version = 0
    return f"/static/{name}?v={version}"


FRESH_DAYS = (1, 3, 7, 14, 30, 60, 90)
SCORE_FLOORS = (50, 60, 70, 75, 80, 90)


def fresh_options(rule_days: int, tr: Translator | None = None) -> list[dict[str, Any]]:
    """Choices for the *Posted* filter; the configured rule is included and marked."""
    tr = _tr(tr)
    days = sorted({*FRESH_DAYS, rule_days})
    out = []
    for d in days:
        label = tr("py.fresh.option", count=d)
        out.append(
            {"days": d, "label": tr("py.fresh.rule", label=label) if d == rule_days else label}
        )
    return out


def source_label(name: str, tr: Translator | None = None) -> str:
    """Brand names stay as they are; only the manual source has words to translate."""
    if name == "manual":
        return _tr(tr)("py.source.manual")
    return SOURCE_LABELS.get(name, name)


def mode_label(value: Any, tr: Translator | None = None, fallback: str | None = None) -> str:
    if value in MODE_LABELS:
        return _tr(tr)(f"py.mode.{value}")
    return fallback if fallback is not None else str(value).capitalize()


def flag_label(value: str, tr: Translator | None = None) -> str:
    return _tr(tr)(f"py.flag.{value}") if value in FLAG_LABELS else value


def run_label(spec_id: str, tr: Translator | None = None) -> str:
    return _tr(tr)(f"py.run.{spec_id}.label") if spec_id in SPECS_BY_ID else spec_id


def run_verb(spec_id: str, tr: Translator | None = None) -> str:
    tr = _tr(tr)
    return tr(f"py.run.{spec_id}.verb") if spec_id in RUN_VERBS else tr("py.run.verb.default")


def state_label(value: Any, tr: Translator | None = None) -> str:
    tr = _tr(tr)
    if value in STATUS_LABELS:
        return tr(f"py.status.{value}")
    if value in STAGE_LABELS:
        return tr(f"py.stage.{value}")
    return value or "—"


def localized_specs(tr: Translator) -> list[Any]:
    """The run cards in the person's language (the specs themselves stay in English)."""
    return [
        replace(s, label=tr(f"py.run.{s.id}.label"), description=tr(f"py.run.{s.id}.description"))
        for s in RUN_SPECS
    ]


JOB_TABS = (
    ("best", "Best matches", ("selected", "packaged")),
    ("evaluated", "All evaluated",
     ("scored", "selected", "packaged", "below_threshold", "applied", "replied", "rejected")),
    ("applied", "Applied", ("applied", "replied", "rejected")),
    ("filtered", "Filtered out", ("filtered",)),
    ("all", "Everything", None),
)  # fmt: skip
RULE_LABELS = {
    "titles_include": "Title is not one of your target roles",
    "titles_exclude": "Title contains a word you excluded (frontend, mobile, QA...)",
    "work_mode": "Not a remote role",
    "seniority": "Seniority does not match (junior / staff / lead...)",
    "locations_allowed": "Not open to your location",
    "keywords_include": "None of your key technologies mentioned",
    "keywords_exclude": "Mentions something you cannot do (e.g. citizenship)",
    "eligibility": "Asks for work rights you do not have (citizenship, clearance...)",
    "language": "Requires a language you do not list",
    "salary": "Pay below your minimum",
    "max_age_days": "Posted too long ago",
    "companies_exclude": "Company is on your block list",
}


def reason_text(reason: str | None, tr: Translator | None = None) -> str:
    """'locations_allowed: location "X" is not in the allowed list' -> plain words + the detail.

    The detail is stored data (the posting's own words) and stays as it is.
    """
    if not reason:
        return ""
    rule, _, detail = reason.partition(":")
    rule = rule.strip()
    if rule not in RULE_LABELS:
        return reason
    label = _tr(tr)(f"py.rule.{rule}")
    return f"{label}. {detail.strip()}" if detail.strip() else label


def reason_parts(reason: str | None, tr: Translator | None = None) -> dict[str, str]:
    """The same reason split in two for the card: the rule in plain words and the detail."""
    if not reason:
        return {"label": "", "detail": ""}
    rule, _, detail = reason.partition(":")
    rule = rule.strip()
    if rule not in RULE_LABELS:
        return {"label": reason, "detail": ""}
    return {"label": _tr(tr)(f"py.rule.{rule}"), "detail": detail.strip()}


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def bar_width(n: int, total: int) -> float:
    """Funnel bar width in %, log-scaled so small stages stay visible next to huge ones."""
    if not n or not total:
        return 0.0
    return max(3.0, round(100 * math.log10(n + 1) / math.log10(total + 1), 1))


def kpis(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, int]:
    """The two counts the Home pipeline states are built from."""
    by = data["by_status"]
    ready = conn.execute(
        "SELECT COUNT(*) FROM jobs WHERE status = 'packaged' AND id NOT IN "
        "(SELECT job_id FROM applications)"
    ).fetchone()[0]
    return {
        "matches": by.get("selected", 0) + by.get("packaged", 0) + by.get("scored", 0),
        "ready": ready,
    }


def pipeline_steps(
    data: dict[str, Any], counts: dict[str, int], next_id: str, tr: Translator | None = None
) -> list[dict[str, Any]]:
    """The four pipeline stages (strip on every page, steps on Home); `current` is the next one."""
    tr = _tr(tr)
    by = data["by_status"]
    funnel = data["funnel"]
    fetched = funnel["fetched"]
    unscored = by.get("passed", 0) + by.get("score_failed", 0)
    unpackaged = by.get("selected", 0)
    ready = counts["ready"]
    if not fetched:
        search = tr("py.step.search.none")
    elif data["last_fetch"]:
        search = tr(
            "py.step.search.dated", n=f"{fetched:,}", when=fmt_dt(data["last_fetch"][0]["at"], tr)
        )
    else:
        search = tr("py.step.search.found", n=f"{fetched:,}")
    if unscored:
        review = tr("py.step.score.waiting", count=unscored)
    elif counts["matches"]:
        review = tr("py.step.score.matches", count=counts["matches"])
    else:
        review = tr("py.step.score.idle")
    if unpackaged:
        package = tr("py.step.package.todo", count=unpackaged)
    else:
        package = tr("py.step.package.idle")
    apply_parts = []
    if ready:
        apply_parts.append(tr("py.step.apply.ready", count=ready))
        if not unpackaged:
            apply_parts.append(tr("py.step.apply.mark", count=ready))
    if not apply_parts:
        apply_parts.append(tr("py.step.apply.idle"))
    current = {"search": 1, "score": 2, "tailor": 3}.get(next_id, 4 if ready else 1)
    stages = (
        (1, "search", search, fetched, "found", "/jobs?status=all"),
        (2, "score", review, funnel["scored"], "scored", "/jobs?status=best"),
        (3, "package", package, funnel["packaged"], "packages", "/packages"),
        (4, "apply", " ".join(apply_parts), funnel["applied"], "applied", "/pipeline"),
    )
    return [
        {
            "n": n, "title": tr(f"py.step.{step}"), "state": state, "count": count,
            "unit": tr(f"py.unit.{unit}"), "href": href, "current": current == n,
        }
        for n, step, state, count, unit, href in stages
    ]  # fmt: skip


def build_suggestions(
    conn: sqlite3.Connection, data: dict[str, Any], config: Config | None = None,
    tr: Translator | None = None,
) -> list[dict[str, Any]]:  # fmt: skip
    """The Home header action (`run`) first, then side notes (`note`) the steps do not cover."""
    tr = _tr(tr)
    by = data["by_status"]
    out: list[dict[str, Any]] = []
    if data["total"] == 0:
        return [{"run": {"id": "search", "label": tr("py.sugg.search")}}]
    unscored = by.get("passed", 0) + by.get("score_failed", 0)
    if unscored:
        out.append(
            {
                "run": {
                    "id": "score",
                    "label": tr("py.sugg.score", count=unscored),
                    "llm": True,
                }
            }
        )
    unpackaged = by.get("selected", 0)
    if unpackaged:
        out.append(
            {
                "run": {
                    "id": "tailor",
                    "label": tr("py.sugg.package", count=unpackaged),
                    "llm": True,
                }
            }
        )
    stale = conn.execute(
        "SELECT COUNT(*) FROM applications WHERE stage IN ('applied', 'screening') AND "
        "updated_at < ?",
        ((datetime.now(UTC) - timedelta(days=7)).isoformat(),),
    ).fetchone()[0]
    if stale:
        out.append(
            {
                "note": True,
                "tone": "warn",
                "text": tr("py.sugg.stale", count=stale),
                "link": {"href": "/pipeline", "label": tr("py.sugg.stale.link")},
            }
        )
    if config is not None:
        off = [n for n in sources_registry.aggregators() if n not in config.sources.aggregators]
        if off:
            names = ", ".join(source_label(n, tr) for n in off)
            out.append(
                {
                    "note": True,
                    "tone": "info",
                    "text": tr("py.sugg.sources", count=len(off), names=names),
                    "link": {"href": "/settings#sources", "label": tr("py.sugg.sources.link")},
                }
            )
    last = conn.execute("SELECT MAX(created_at) FROM fetch_log").fetchone()[0]
    if last and datetime.fromisoformat(last) < datetime.now(UTC) - timedelta(days=2):
        out.append({"run": {"id": "search", "label": tr("py.sugg.search_again")}})
    return out


class LocalOnlyMiddleware(BaseHTTPMiddleware):
    """Reject foreign Host/Origin (DNS rebinding, cross-site posts) and non-JSON writes."""

    def __init__(self, app: Any, allowed_hosts: set[str]) -> None:
        super().__init__(app)
        self.allowed = allowed_hosts

    async def dispatch(self, request: Request, call_next: Any) -> Any:
        if request.headers.get("host", "") not in self.allowed:
            return JSONResponse({"error": "forbidden host"}, status_code=403)
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc not in self.allowed:
            return JSONResponse({"error": "forbidden origin"}, status_code=403)
        if request.method not in ("GET", "HEAD", "OPTIONS") and not request.headers.get(
            "content-type", ""
        ).startswith("application/json"):
            return JSONResponse({"error": "JSON body required"}, status_code=415)
        return await call_next(request)


def create_app(
    config_path: Path, *, port: int = 8765, allowed_hosts: set[str] | None = None,
    runner: RunManager | None = None,
) -> FastAPI:  # fmt: skip
    config_path = config_path.resolve()
    hosts = allowed_hosts or {f"127.0.0.1:{port}", f"localhost:{port}"}
    app = FastAPI(title="Job Hunter", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(LocalOnlyMiddleware, allowed_hosts=hosts)
    app.mount("/static", CachedStatic(directory=HERE / "static"), name="static")

    def language_context(request: Request) -> dict[str, Any]:
        """`t`, `lang` and the script strings for every page, errors included."""
        lang = i18n.pick(request.cookies.get("jh_lang"))
        _LANG.set(lang)
        return {
            "lang": lang,
            "t": i18n.translator(lang),
            "i18n_strings": i18n.script_strings(lang),
            "sprite_v": sprite_version(),
        }

    def request_tr(request: Request) -> Translator:
        return i18n.translator(i18n.pick(request.cookies.get("jh_lang")))

    templates = Jinja2Templates(directory=HERE / "templates", context_processors=[language_context])
    manager = runner or RunManager(config_path, Path.cwd(), log_dir=None)
    # Filters and globals answer in the language of the page being rendered (`_LANG`).
    templates.env.filters["dt"] = lambda v: fmt_dt(v)
    templates.env.filters["ago"] = lambda v: ago(v)
    templates.env.filters["flag_label"] = lambda v: flag_label(v)
    templates.env.filters["reason_text"] = lambda v: reason_text(v)
    templates.env.filters["reason_parts"] = lambda v: reason_parts(v)
    templates.env.filters["gate_flags"] = lambda v: [
        f for f in (v or "").split(",") if f in ("eligibility", "language")
    ]
    templates.env.filters["mode_label"] = lambda v: mode_label(v)
    templates.env.filters["run_label"] = lambda v: run_label(v)
    templates.env.filters["state_label"] = lambda v: state_label(v)
    templates.env.filters["money"] = money
    templates.env.filters["bar_width"] = bar_width
    templates.env.filters["norm_company"] = normalize_company
    # `t` also as a global: macros imported without context still translate
    templates.env.globals["t"] = lambda key, **values: _tr()(key, **values)
    templates.env.globals.update(
        AGGREGATORS=list(sources_registry.aggregators()),
        LANGUAGE_NAMES={c: n[0] for c, n in LANGUAGE_NAMES.items()},
        NOT_FOR_ME_REASONS=LocalizedLabels("py.nfm", top_board.REASONS),
        asset=asset_url,
        SEEKER=SEEKER,
        AUTHOR=AUTHOR,
        run_verb=lambda i: run_verb(i),
        MODE_LABELS=LocalizedLabels("py.mode", MODE_LABELS),
        source_label=lambda n: source_label(n),
        STATUS_LABELS=LocalizedLabels("py.status", STATUS_LABELS),
        STAGE_LABELS=LocalizedLabels("py.stage", STAGE_LABELS),
        STAGES=applications.STAGES, KINDS=applications.INTERVIEW_KINDS,
        OUTCOMES=applications.INTERVIEW_OUTCOMES,
    )  # fmt: skip

    def cfg() -> Config:
        return load_config(config_path)

    def db(config: Config) -> sqlite3.Connection:
        return connect(config.paths.db)

    def blocked_set(config: Config) -> set[str]:
        return {n for n in map(normalize_company, config.search.companies_exclude) if n}

    def render(request: Request, name: str, **ctx: Any) -> Any:
        config = cfg()
        conn = db(config)
        data = applications.stats(conn)
        tr = request_tr(request)
        suggestions = build_suggestions(conn, data, config, tr)
        nxt = next((x["run"] for x in suggestions if "run" in x), None)
        strip = pipeline_steps(data, kpis(conn, data), nxt["id"] if nxt else "search", tr)
        return templates.TemplateResponse(
            request, name, {"active": ctx.pop("active", ""), "strip": strip, **ctx}
        )

    @app.exception_handler(ConfigError)
    async def config_error(request: Request, exc: ConfigError) -> Any:
        return templates.TemplateResponse(request, "error.html", {"message": str(exc)}, 500)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> Any:
        """Pages answer with the normal layout; the JSON API keeps JSON."""
        path = request.url.path
        if path.startswith(("/api/", "/static/", "/files/")) or request.method != "GET":
            return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)
        tr = request_tr(request)
        known = exc.status_code in (404, 405)
        message = tr(f"py.err_page.{exc.status_code}.message") if known else str(exc.detail)
        title = tr(f"py.err_page.{exc.status_code}.title" if known else "py.err_page.default.title")
        return templates.TemplateResponse(
            request, "error.html", {"message": message, "title": title}, exc.status_code
        )

    @app.exception_handler(applications.TrackingError)
    async def tracking_error(request: Request, exc: applications.TrackingError) -> Any:
        message = localize_error(str(exc), request_tr(request))
        return JSONResponse({"error": message}, status_code=400)

    # -- pages -----------------------------------------------------------------------------

    @app.get("/")
    def stage(request: Request) -> Any:
        config = cfg()
        conn = db(config)
        question = guide.current(conn, config)
        setup = guide.setup_status(config)
        first = not guide.get_state(conn, "guide_greeted", False)
        guide.set_state(conn, "guide_greeted", True)
        lang = i18n.pick(request.cookies.get("jh_lang"))
        line, ask = guide.opening(i18n.translator(lang), first, question, setup)
        return render(
            request, "stage.html", active="home", setup=setup, line=line, ask=ask,
 guide_name=guide.GUIDE_NAME, options=guide.OPTIONS,
            nav=LIGHT_NAV, question=question, can_resume=bool(guide.skipped(conn)),
        )  # fmt: skip

    @app.post("/api/guide/{action}")
    async def api_guide(request: Request, action: str) -> Any:
        body = await read_json(request)
        actions = {"answer", "chip", "skip", "resume", "cv", "cvcompile", "cvpropose"}
        if not isinstance(body, dict) or action not in actions:
            return JSONResponse({"error": "unknown request"}, status_code=400)
        question = str(body.get("question", ""))
        conn = db(cfg())
        tr = i18n.translator(i18n.pick(request.cookies.get("jh_lang")))
        if action == "answer":
            result = guide.answer(conn, config_path, question, str(body.get("text", "")), tr)
        elif action == "chip":
            result = guide.remove_chip(conn, config_path, question, str(body.get("remove", "")), tr)
        elif action == "cv":
            result = guide.answer_cv(config_path, str(body.get("content", "")), tr)
        elif action == "cvcompile":
            result = await asyncio.to_thread(guide.compile_cv, config_path, doctor.compile_tex, tr)
        elif action == "cvpropose":
            result = guide.propose_cv(str(body.get("content", "")), tr)
        elif action == "skip":
            result = guide.skip(conn, config_path, question, tr)
        else:
            result = guide.resume(conn, config_path, tr)
        return result

    @app.get("/dashboard")
    def dashboard(request: Request) -> Any:
        config = cfg()
        conn = db(config)
        data = applications.stats(conn)
        suggestions = build_suggestions(conn, data, config, request_tr(request))
        nxt = next((x["run"] for x in suggestions if "run" in x), None)
        return render(
            request, "dashboard.html", active="dashboard", stats=data,
            notes=[x for x in suggestions if x.get("note")], nxt=nxt,
            upcoming=applications.upcoming_interviews(conn),
            rule_labels=LocalizedLabels("py.rule", RULE_LABELS),
            max_calls=config.budget.max_llm_calls_per_run, backend=config.llm.backend,
            running=manager.active(), favorites_open=favorites.count_without_application(conn),
            plan=top_board.plan(conn, config),
            unscored=data["by_status"].get("passed", 0) + data["by_status"].get("score_failed", 0),
            unpackaged=data["by_status"].get("selected", 0),
        )  # fmt: skip

    @app.get("/jobs")
    def jobs_page(
        request: Request, status: str = "best", source: str = "", q: str = "",
        min_score: str = "", mode: str = "", sort: str = "score", page: int = 1,
        fresh: str = "", new: str = "", reason: str = "",
    ) -> Any:  # fmt: skip
        config = cfg()
        conn = db(config)
        since = _since(new)  # the postings first fetched since a search began ("only the new")
        days = int(fresh) if fresh.strip().isdigit() and 0 < int(fresh) <= 3650 else None
        score_floor = int(min_score) if min_score.strip().lstrip("-").isdigit() else None
        where, params = ["1=1"], []
        tab_statuses = {key: sts for key, _, sts in JOB_TABS}
        if status == "favorites":
            where.append("f.job_id IS NOT NULL")
        elif status == "active":
            where.append(f"j.status IN ({','.join('?' for _ in ACTIVE_STATUSES)})")
            params += ACTIVE_STATUSES
        elif status in tab_statuses and tab_statuses[status]:
            where.append(f"j.status IN ({','.join('?' for _ in tab_statuses[status])})")
            params += tab_statuses[status]
        elif status not in ("all", *tab_statuses):
            where.append("j.status = ?")
            params.append(status)
        if source:
            where.append("j.source = ?")
            params.append(source)
        if mode:
            where.append("j.remote = ?")
            params.append(mode)
        if q:
            escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            where.append("(j.title LIKE ? ESCAPE '\\' OR j.company LIKE ? ESCAPE '\\')")
            params += [f"%{escaped}%", f"%{escaped}%"]
        if days is not None:  # undated postings stay: a still-listed company posting is open
            cutoff = (datetime.now(UTC) - timedelta(days=days)).replace(microsecond=0)
            where.append("(j.posted_at IS NULL OR j.posted_at >= ?)")
            params.append(cutoff.isoformat())
        if score_floor is not None:
            where.append("s.score >= ?")
            params.append(score_floor)
        if since:
            where.append("j.fetched_at >= ?")
            params.append(since)
        reason = reason if reason in RULE_LABELS else ""
        if reason and status == "filtered":  # why they were filtered out: one rule at a time
            where.append("substr(j.filter_reason, 1, ?) = ?")
            params += [len(reason) + 1, f"{reason}:"]
        order = {
            "score": "s.score IS NULL, s.score DESC, j.id DESC",
            "recent": "j.posted_at IS NULL, j.posted_at DESC",
            "company": "j.company COLLATE NOCASE, j.title",
            "favorites": "f.job_id IS NULL, s.score IS NULL, s.score DESC, j.id DESC",
        }.get(sort, "s.score DESC")
        base = (
            "FROM jobs j LEFT JOIN scores s ON s.job_id = j.id AND s.created_at = "
            "(SELECT MAX(created_at) FROM scores WHERE job_id = j.id) "
            "LEFT JOIN favorites f ON f.job_id = j.id "
            f"WHERE {' AND '.join(where)}"
        )
        total = conn.execute(f"SELECT COUNT(*) {base}", params).fetchone()[0]
        page = min(max(1, page), 100_000)
        rows = conn.execute(
            "SELECT j.id, j.company, j.title, j.location, j.remote, j.source, j.status, "
            "j.salary_min, j.salary_max, j.salary_currency, j.posted_at, j.filter_flags, "
            "j.filter_reason, s.score, "
            "json_extract(s.reasons, '$.verdict') AS verdict, "
            "json_extract(s.reasons, '$.reason') AS reason, "
            "json_array_length(json_extract(s.reasons, '$.red_flags')) AS flags, "
            "EXISTS(SELECT 1 FROM packages WHERE job_id = j.id) AS has_package, "
            "(SELECT stage FROM applications WHERE job_id = j.id) AS stage, "
            "f.job_id IS NOT NULL AS is_favorite, f.note AS favorite_note "
            f"{base} ORDER BY {order} LIMIT ? OFFSET ?",
            [*params, PAGE_SIZE, (page - 1) * PAGE_SIZE],
        ).fetchall()
        counts = {r["status"]: r["n"] for r in conn.execute(
            "SELECT status, COUNT(*) AS n FROM jobs GROUP BY status")}  # fmt: skip
        tr = request_tr(request)
        tabs = [
            {"key": key, "label": tr(f"py.tab.{key}"),
             "n": sum(counts.values()) if sts is None else sum(counts.get(x, 0) for x in sts)}
            for key, label, sts in JOB_TABS
        ]  # fmt: skip
        fav_total = conn.execute("SELECT COUNT(*) FROM favorites").fetchone()[0]
        tabs.append({"key": "favorites", "label": tr("py.tab.favorites"), "n": fav_total})
        per_source = {r[0]: r[1] for r in conn.execute(
            "SELECT source, COUNT(*) FROM jobs GROUP BY source")}  # fmt: skip
        enabled = [*config.sources.aggregators, *sources_registry.company_boards()]
        sources = [
            {"name": n, "label": source_label(n, tr), "count": per_source.get(n, 0)}
            for n in dict.fromkeys([*enabled, *sorted(per_source)])
        ]
        reasons = []
        if status == "filtered":
            counted = conn.execute(
                "SELECT substr(filter_reason, 1, instr(filter_reason, ':') - 1) AS rule, "
                "COUNT(*) AS n FROM jobs WHERE status = 'filtered' "
                "AND instr(filter_reason, ':') > 0 GROUP BY rule ORDER BY n DESC"
            ).fetchall()
            reasons = [
                {"rule": r["rule"], "n": r["n"], "label": tr(f"py.ruleshort.{r['rule']}")}
                for r in counted if r["rule"] in RULE_LABELS
            ]  # fmt: skip
        plan = None
        board_ids: set[int] = set()
        if (
            status == "best"
            and page == 1
            and not (q or source or mode or days or since or score_floor is not None)
        ):
            plan = top_board.plan(conn, config)
            board_ids = {r["id"] for r in plan["board"]}
            rows = [r for r in rows if r["id"] not in board_ids]
        return render(
            request, "jobs.html", active="jobs", nav=LIGHT_NAV,
            threshold=config.scoring.score_threshold,
            rows=rows, total=total, page=page,
            reasons=reasons, plan=plan,
            board_suggestions=top_board.suggestions(conn, tr) if plan else [],
            pages=max(1, -(-total // PAGE_SIZE)), counts=counts, sources=sources, tabs=tabs,
            qs=urlencode({k: v for k, v in {"status": status, "source": source, "q": q,
                          "mode": mode, "sort": sort, "min_score": score_floor,
                          "fresh": days, "new": since,
                          "reason": reason}.items()
                          if v not in ("", None)}),
            f={"status": status, "source": source, "q": q, "min_score": score_floor,
               "mode": mode, "sort": sort, "fresh": days, "new": since,
               "reason": reason},
            fresh_options=fresh_options(config.search.max_age_days, tr),
            score_options=score_options(score_floor, config.scoring.score_threshold, tr),
            active_filters=[
                *active_filters(q, source, mode, days, score_floor, tr),
                *([{"name": "new", "label": tr("mt.new_chip")}] if since else []),
            ],
            blocked=blocked_set(config),
        )  # fmt: skip

    @app.get("/jobs/{job_id}")
    def job_page(request: Request, job_id: int) -> Any:
        config = cfg()
        conn = db(config)
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            return templates.TemplateResponse(
                request,
                "error.html",
                {
                    "message": request_tr(request)("py.err_page.no_posting.message", id=job_id),
                    "title": request_tr(request)("py.err_page.no_posting.title"),
                },
                404,
            )
        score = conn.execute(
            "SELECT * FROM scores WHERE job_id = ? ORDER BY created_at DESC LIMIT 1", (job_id,)
        ).fetchone()
        verdict = JobFilter(config.search, config.fx_rates_to_usd).evaluate(job_from_row(row))
        package = conn.execute(
            "SELECT * FROM packages WHERE job_id = ? ORDER BY created_at DESC LIMIT 1", (job_id,)
        ).fetchone()
        events = conn.execute(
            "SELECT * FROM events WHERE job_id = ? ORDER BY rowid DESC LIMIT 30", (job_id,)
        ).fetchall()
        application = conn.execute(
            "SELECT * FROM applications WHERE job_id = ?", (job_id,)
        ).fetchone()
        return render(
            request, "job.html", active="jobs", nav=LIGHT_NAV, job=row, verdict=verdict,
            threshold=config.scoring.score_threshold,
            score=score, info=json.loads(score["reasons"]) if score else None,
            package=package_view(config, package, request_tr(request)), application=application,
            interviews=applications.list_interviews(conn, job_id), events=events,
            favorite=conn.execute(
                "SELECT * FROM favorites WHERE job_id = ?", (job_id,)
            ).fetchone(),
            blocked=normalize_company(row["company"]) in blocked_set(config),
            config_blocked=config.search.companies_exclude,
        )  # fmt: skip

    @app.get("/pipeline")
    def pipeline_page(request: Request, view: str = "play") -> Any:
        config = cfg()
        conn = db(config)
        cards = applications.list_applications(conn)
        ready = conn.execute(
            "SELECT j.id, j.company, j.title, j.status, j.location, "
            "(SELECT score FROM scores WHERE job_id = j.id ORDER BY created_at DESC LIMIT 1) "
            "AS score FROM jobs j WHERE j.status IN ('selected', 'packaged') AND j.id NOT IN "
            "(SELECT job_id FROM applications) ORDER BY score DESC"
        ).fetchall()
        open_stages = applications.ACTIVE_STAGES
        closed_stages = [s for s in applications.STAGES if s not in open_stages]
        in_play = [c for c in cards if c["stage"] in open_stages]
        closed = [c for c in cards if c["stage"] in closed_stages]
        view = view if view in ("play", "ready", "closed") else "play"
        # Seeker's one line: the next interview, then quiet applications, then ready packages
        week_ago = (datetime.now(UTC) - timedelta(days=7)).replace(microsecond=0).isoformat()
        quiet = [
            c
            for c in in_play
            if c["stage"] in ("applied", "screening") and c["updated_at"] < week_ago
        ]
        upcoming = applications.upcoming_interviews(conn, 1)
        if upcoming:
            say = {"key": "ap.say.interview", "kind": upcoming[0]["kind"],
                   "company": upcoming[0]["company"]}  # fmt: skip
        elif quiet:
            say = {"key": "ap.say.quiet", "count": len(quiet)}
        elif ready:
            say = {"key": "ap.say.ready", "count": len(ready)}
        else:
            say = None
        return render(
            request, "pipeline.html", active="pipeline", nav=LIGHT_NAV, cards=cards, ready=ready,
            threshold=config.scoring.score_threshold,
            view=view, in_play=in_play, closed=closed, open_stages=open_stages,
            closed_stages=closed_stages, say=say,
        )  # fmt: skip

    @app.get("/packages")
    def packages_page(request: Request) -> Any:
        config = cfg()
        conn = db(config)
        rows = conn.execute(
            "SELECT j.id, j.company, j.title, j.status, p.path, p.verified, p.created_at, "
            "(SELECT score FROM scores WHERE job_id = j.id ORDER BY created_at DESC LIMIT 1) "
            "AS score, (SELECT stage FROM applications WHERE job_id = j.id) AS stage "
            "FROM packages p JOIN jobs j ON j.id = p.job_id AND p.created_at = "
            "(SELECT MAX(created_at) FROM packages WHERE job_id = j.id) ORDER BY p.created_at DESC"
        ).fetchall()
        tr = request_tr(request)
        items = [{"row": r, "pkg": package_view(config, r, tr)} for r in rows]
        closed_ids = [
            i["row"]["id"] for i in items if i["row"]["stage"] in applications.CLOSED_STAGES
        ]
        missing = conn.execute("SELECT COUNT(*) FROM jobs WHERE status = 'selected'").fetchone()[0]
        return render(
            request, "packages.html", active="packages", nav=LIGHT_NAV, items=items,
            threshold=config.scoring.score_threshold, missing=missing,
            review=sum(1 for i in items if not i["row"]["verified"]), closed_ids=closed_ids,
        )  # fmt: skip

    @app.get("/search")
    def search_page(request: Request, start: str = "") -> Any:
        return render(
            request,
            "search.html",
            active="search",
            nav=LIGHT_NAV,
            start=bool(start),
            guide_name=guide.GUIDE_NAME,
        )

    @app.get("/run")
    def run_page() -> Any:
        """The old Actions page is gone: searching has its own screen now."""
        return RedirectResponse("/search", status_code=307)

    @app.get("/settings")
    def settings_page(request: Request) -> Any:
        config = cfg()
        cv = None
        if config.paths.cv_master.exists():
            try:
                cv = latex.parse(config.paths.cv_master.read_text())
            except latex.CvError as exc:
                cv = localize_error(str(exc), request_tr(request))
        return render(
            request, "settings.html", active="settings", config=config.model_dump(mode="json"),
            config_path=str(config_path), cv=cv, source_keys=source_keys(config),
        )  # fmt: skip

    # -- files -----------------------------------------------------------------------------

    @app.get("/files/{rel_path:path}")
    def serve_file(rel_path: str) -> Any:
        root = cfg().paths.out.resolve()
        target = (root / rel_path).resolve()
        if (
            root not in target.parents
            or target.suffix not in SERVED_SUFFIXES
            or not target.is_file()
        ):
            return JSONResponse({"error": "not found"}, status_code=404)
        media = "application/pdf" if target.suffix == ".pdf" else "text/plain; charset=utf-8"
        return FileResponse(target, media_type=media, headers={"Content-Disposition": "inline"})

    # -- JSON API --------------------------------------------------------------------------

    health_cache: dict[str, Any] = {"at": 0.0, "data": []}

    @app.get("/api/health")
    def health(request: Request) -> Any:
        """Doctor checks, cached for a minute (they spawn `claude` and compile LaTeX)."""
        if time.monotonic() - health_cache["at"] > 60 or not health_cache["data"]:
            checks = run_checks(config_path)
            health_cache["data"] = [
                {"name": c.name, "ok": c.ok, "detail": c.detail, "required": c.required}
                for c in checks
            ]
            health_cache["at"] = time.monotonic()
        tr = request_tr(request)
        return [
            {
                **c,
                "name": localize_check_name(c["name"], tr),
                "detail": localize_check_detail(c["detail"], tr),
            }
            for c in health_cache["data"]
        ]

    async def read_json(request: Request) -> Any:
        try:
            return await request.json()
        except ValueError:
            return None

    @app.get("/api/config")
    def api_get_config() -> Any:
        return cfg().model_dump(mode="json")

    @app.post("/api/config")
    async def api_save_config(request: Request) -> Any:
        body = await read_json(request)
        updates = body.get("updates") if isinstance(body, dict) else None
        if not isinstance(updates, dict) or not updates:
            return JSONResponse({"error": "updates object required"}, status_code=400)
        try:
            config_edit.save_updates(config_path, updates)
        except config_edit.ConfigUpdateError as exc:
            tr = request_tr(request)
            errors = [{**e, "message": localize_error(e["message"], tr)} for e in exc.errors]
            return JSONResponse({"error": str(exc), "errors": errors}, status_code=422)
        return {"ok": True}

    def editable_file(name: str) -> Path | None:
        config = cfg()
        return {
            "cv": config.paths.cv_master,
            "letter": config.paths.letter_template,
            "candidates": config.sources.candidates_file,
        }.get(name)

    @app.get("/api/files/{name}")
    def api_get_file(request: Request, name: str) -> Any:
        path = editable_file(name)
        if path is None:
            return JSONResponse({"error": "unknown file"}, status_code=404)
        try:
            content = path.read_text(encoding="utf-8") if path.exists() else ""
        except UnicodeDecodeError:
            message = localize_error("the file is not valid UTF-8 text", request_tr(request))
            return JSONResponse({"error": message}, status_code=422)
        return {"path": str(path), "exists": path.exists(), "content": content}

    @app.post("/api/files/{name}")
    async def api_save_file(request: Request, name: str) -> Any:
        path = editable_file(name)
        body = await read_json(request)
        content = body.get("content") if isinstance(body, dict) else None
        if path is None or not isinstance(content, str):
            return JSONResponse({"error": "unknown file or missing content"}, status_code=400)
        try:
            config_edit.check_file_size(content)
            if name in ("cv", "letter") and not content.strip():
                raise ValueError("refusing to save an empty file")
            if name == "cv":
                latex.parse(content)
            elif name == "letter":
                config_edit.validate_letter_template(content)
        except (ValueError, latex.CvError) as exc:
            message = localize_error(str(exc), request_tr(request))
            return JSONResponse({"error": message}, status_code=422)
        config_edit.write_atomic(path, content if content.endswith("\n") else content + "\n")
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/favorite")
    async def api_favorite(request: Request, job_id: int) -> Any:
        body = await read_json(request)
        if not isinstance(body, dict) or not isinstance(body.get("on"), bool):
            return JSONResponse({"error": "{on: bool} required"}, status_code=400)
        note = body.get("note")
        if note is not None and not isinstance(note, str):
            return JSONResponse({"error": "note must be text"}, status_code=400)
        conn = db(cfg())
        if body["on"]:
            favorites.set_favorite(conn, job_id, note)
        else:
            favorites.remove_favorite(conn, job_id)
        return {"ok": True}

    @app.get("/api/favorites")
    def api_favorites() -> Any:
        return favorites.list_favorites(db(cfg()))

    @app.post("/api/jobs/{job_id}/package/delete")
    async def api_delete_package(job_id: int) -> Any:
        config = cfg()
        removed = tailoring.delete_packages(db(config), config.paths.out, job_id)
        return {"ok": True, "deleted": removed}

    @app.post("/api/packages/delete")
    async def api_delete_packages(request: Request) -> Any:
        """Delete the packages of several postings at once (the Documents page's selection)."""
        body = await read_json(request)
        ids = body.get("job_ids") if isinstance(body, dict) else None
        if (
            not isinstance(ids, list)
            or not ids
            or len(ids) > 500
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)
        ):
            return JSONResponse({"error": "job_ids: a list of posting ids"}, status_code=400)
        config = cfg()
        conn = db(config)
        deleted = sum(tailoring.delete_packages(conn, config.paths.out, i) for i in set(ids))
        return {"ok": True, "deleted": deleted}

    @app.post("/api/postings/fetch")
    async def api_fetch_posting(request: Request) -> Any:
        """Fetch ONE page and pre-fill the form; the person reviews before saving."""
        body = await read_json(request)
        url = body.get("url") if isinstance(body, dict) else None
        if not isinstance(url, str) or not url.strip() or len(url) > postings.MAX_URL:
            message = localize_error("a link is required", request_tr(request))
            return JSONResponse({"error": message}, status_code=400)
        try:
            page = fetch_url.fetch_page(url)
        except fetch_url.FetchPageError as exc:
            message = localize_error(str(exc), request_tr(request))
            return JSONResponse({"error": message}, status_code=422)
        fields = fetch_url.extract_posting(page.html, page.url)
        company = fields.get("company") or ""
        fields["blocked"] = bool(company) and normalize_company(company) in blocked_set(cfg())
        return fields

    @app.post("/api/postings")
    async def api_add_posting(request: Request) -> Any:
        body = await read_json(request)
        if not isinstance(body, dict):
            return JSONResponse({"error": "posting fields required"}, status_code=400)
        config = cfg()
        try:
            job_id, created = postings.add_manual(db(config), body)
        except postings.PostingError as exc:
            message = localize_error(str(exc), request_tr(request))
            return JSONResponse({"error": message}, status_code=422)
        blocked = normalize_company(str(body.get("company", ""))) in blocked_set(config)
        return {"ok": True, "id": job_id, "created": created, "blocked": blocked,
                "url": f"/jobs/{job_id}"}  # fmt: skip

    @app.post("/api/jobs/{job_id}/stage")
    async def api_stage(request: Request, job_id: int) -> Any:
        body = await request.json()
        config = cfg()
        conn = db(config)
        stage = str(body.get("stage", ""))
        applications.set_stage(conn, job_id, stage, body.get("note"))
        deleted = 0
        if stage in applications.CLOSED_STAGES and config.tailoring.delete_closed_packages:
            deleted = tailoring.delete_packages(conn, config.paths.out, job_id)  # opt-in setting
        return {"ok": True, "package_deleted": deleted > 0}

    @app.post("/api/jobs/{job_id}/ignore")
    async def api_ignore(request: Request, job_id: int) -> Any:
        body = await request.json()
        reason = body.get("reason")
        if reason:  # "Not for me": hide it and record why (only counted)
            applications.dismiss(db(cfg()), job_id, str(reason), body.get("note"))
        else:
            applications.ignore(db(cfg()), job_id, body.get("note"))
        return {"ok": True}

    @app.get("/api/top")
    def api_top() -> Any:
        """The Top matches plan: how many places are empty and which postings could fill them.

        Read-only. Scoring them is a separate run the person starts (never automatic).
        """
        plan = top_board.plan(db(cfg()), cfg())
        keys = ("target", "need", "above", "below", "fill_ids", "unscored_left")
        return {k: plan[k] for k in keys} | {"board": [r["id"] for r in plan["board"]]}

    @app.post("/api/jobs/{job_id}/notes")
    async def api_notes(request: Request, job_id: int) -> Any:
        body = await request.json()
        applications.set_notes(db(cfg()), job_id, str(body.get("notes", "")))
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/interviews")
    async def api_add_interview(request: Request, job_id: int) -> Any:
        body = await request.json()
        new_id = applications.add_interview(
            db(cfg()),
            job_id,
            str(body.get("kind", "")),
            body.get("scheduled_at"),
            body.get("notes"),
        )
        return {"ok": True, "id": new_id}

    @app.post("/api/interviews/{interview_id}")
    async def api_update_interview(request: Request, interview_id: int) -> Any:
        body = await request.json()
        fields = {k: body[k] for k in ("kind", "scheduled_at", "notes", "outcome") if k in body}
        if not isinstance(body, dict):
            return JSONResponse({"error": "JSON object required"}, status_code=400)
        applications.update_interview(db(cfg()), interview_id, **fields)
        return {"ok": True}

    @app.post("/api/interviews/{interview_id}/delete")
    async def api_delete_interview(request: Request, interview_id: int) -> Any:
        applications.delete_interview(db(cfg()), interview_id)
        return {"ok": True}

    @app.post("/api/runs")
    async def api_start_run(request: Request) -> Any:
        body = await request.json()
        try:
            run = manager.start(
                str(body.get("id", "")), dry_run=bool(body.get("dry_run")),
                jobs=[int(j) for j in body.get("jobs") or []],
                limit=int(body["limit"]) if body.get("limit") else None,
                force=bool(body.get("force")),
            )  # fmt: skip
        except Busy:
            return JSONResponse({"error": request_tr(request)("py.run.busy")}, status_code=409)
        except (RunError, ValueError, TypeError) as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        return run.to_dict()

    @app.get("/api/runs/active")
    def api_active_run() -> Any:
        run = manager.active()
        return run.to_dict(0) if run else {"id": None}

    @app.get("/api/runs/{run_id}")
    def api_get_run(run_id: str, since: int = 0) -> Any:
        run = manager.get(run_id)
        if run is None:
            return JSONResponse({"error": "unknown run"}, status_code=404)
        return run.to_dict(since)

    def package_view(
        config: Config, pkg: sqlite3.Row | None, tr: Translator | None = None
    ) -> dict[str, Any] | None:
        """Files of a package as links under /files, plus the verification result."""
        if pkg is None:
            return None
        root = config.paths.out.resolve()
        folder = Path(pkg["path"]).resolve()
        if root not in folder.parents or not folder.is_dir():
            return None
        meta: dict[str, Any] = {}
        meta_path = folder / "meta.json"
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text())
            except ValueError:
                meta = {"problems": [_tr(tr)("py.err.meta_unreadable")]}
        files = [
            {"name": f.name, "url": f"/files/{f.relative_to(root).as_posix()}"}
            for f in sorted(folder.iterdir())
            if f.suffix in SERVED_SUFFIXES
        ]
        message = folder / "recruiter_message.md"
        return {
            "files": files, "meta": meta, "verified": bool(pkg["verified"]),
            "recruiter_message": message.read_text() if message.exists() else "",
            "folder": str(folder),
        }  # fmt: skip

    return app


def ago(value: str | None, tr: Translator | None = None) -> str:
    """ISO timestamp → 'today', 'yesterday' or '5 days ago' (UTC calendar days)."""
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return value
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    days = (datetime.now(UTC).date() - parsed.astimezone(UTC).date()).days
    tr = _tr(tr)
    if days <= 0:
        return tr("py.ago.today")
    return tr("py.ago.yesterday") if days == 1 else tr("py.ago.days", count=days)


def fmt_dt(value: str | float | None, tr: Translator | None = None) -> str:
    """ISO timestamp (or epoch seconds) → 'Oct 11, 2026 14:05' (UTC)."""
    if not value:
        return "—"
    if isinstance(value, int | float):
        parsed = datetime.fromtimestamp(value, UTC)
    else:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            return value
        if parsed.tzinfo:
            parsed = parsed.astimezone(UTC)
    return _tr(tr)(
        "py.dt",
        month=_tr(tr)(f"py.month.{parsed.month}"),
        day=f"{parsed.day:02d}",
        year=parsed.year,
        time=parsed.strftime("%H:%M"),
    )


def money(amount: int | None, currency: str | None = "USD") -> str:
    if not amount:
        return "—"
    return f"{currency or 'USD'} {amount / 1000:,.0f}k"
