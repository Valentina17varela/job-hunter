"""The guide on the stage (specs/27): what Seeker says and which options he offers.

Everything here is derived from the real config and files each time, so there is no hidden
wizard state to go stale. Texts live in one table so the language switch (slice 2) only adds a
second column.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from jobhunter import config_edit, guide_parse, latex
from jobhunter.config import Config, load_config

GUIDE_NAME = "Seeker"  # the mascot's name; the app calls the person "Hunter"


@dataclass(frozen=True)
class Setup:
    cv: bool
    criteria: bool

    @property
    def done(self) -> bool:
        return self.cv and self.criteria

    @property
    def missing(self) -> list[str]:
        return [name for name, ok in (("cv", self.cv), ("criteria", self.criteria)) if not ok]


def has_cv(path: Path) -> bool:
    """A CV counts when it exists, is not empty and parses with its `% jh:` markers."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    if not text.strip():
        return False
    try:
        return bool(latex.parse(text).sections)
    except latex.CvError:
        return False


def setup_status(config: Config) -> Setup:
    return Setup(cv=has_cv(config.paths.cv_master), criteria=bool(config.search.titles_include))


# Texts by language; only English until the language switch lands (spec 27, slice 2).
STRINGS = {
    "en": {
        "greet": "Hello, Hunter! I'm {guide}, and I'll help you with the hunt.",
        "setup": "To start our search I need to know a little about you.",
        "setup_cv": "First, your CV.",
        "setup_go": "Let's set it up",
        "today": "What do you want to do today?",
        "dashboard": "See where everything stands",
        "send": "Send",
        "skip": "Skip for now",
        "resume": "Answer what I skipped",
        "previous": "Previous option",
        "next": "Next option",
    },
}

# (key, icon, href, label, hint). The first ones need nothing; the rest are plain pages.
OPTIONS = [
    ("matches", "target", "/jobs?status=best", "See your matches", "Your best postings, ranked"),
    ("search", "search", "/jobs", "Search for new jobs", "Free: no AI"),
    ("packages", "doc", "/packages", "Your documents", "CVs and letters built for you"),
    ("applications", "board", "/pipeline", "Your applications", "Where each one stands"),
    ("dashboard", "grid", "/dashboard", "See where everything stands", "The whole pipeline"),
    ("settings", "gear", "/settings", "Settings", "What the guide saved"),
]


# --- the setup conversation (spec 27 §13) -----------------------------------------------------


def _plain(fn: Callable[[str], guide_parse.Parsed]) -> Callable[[str, Config], guide_parse.Parsed]:
    return lambda text, _config: fn(text)


@dataclass(frozen=True)
class Question:
    key: str
    ask: str
    example: str
    parse: Callable[[str, Config], guide_parse.Parsed]
    unset: Callable[[Config], bool]  # True while the field still has its default value
    skippable: bool = True


QUESTIONS: list[Question] = [
    Question(
        "titles",
        "Which roles do you want?",
        "backend engineer, platform engineer",
        _plain(guide_parse.parse_titles),
        lambda c: not c.search.titles_include,
        skippable=False,
    ),
    Question(
        "avoid",
        'Any words you do not want in the title? Say "none" if there are none.',
        "intern, manager",
        _plain(guide_parse.parse_avoid),
        lambda c: not c.search.titles_exclude,
    ),
    Question(
        "seniority",
        "What seniority are you looking for?",
        "senior or lead",
        _plain(guide_parse.parse_seniority),
        lambda c: not c.search.seniority,
    ),
    Question(
        "mode",
        "Remote, hybrid or on-site?",
        "remote or hybrid",
        _plain(guide_parse.parse_mode),
        lambda c: c.search.work_mode == ["remote"],
    ),
    Question(
        "where",
        "Where can you work? Name the countries or regions you hold work rights in.",
        "Colombia, Spain",
        _plain(guide_parse.parse_where),
        lambda c: not c.search.locations_allowed and not c.search.eligibility.can_work_in,
    ),
    Question(
        "languages",
        "Which languages do you speak, and how well?",
        "English C1, Spanish native",
        _plain(guide_parse.parse_languages),
        lambda c: not c.search.languages,
    ),
    Question(
        "pay",
        "What is the minimum pay you would take? Any currency or period works.",
        "4000 usd a month",
        lambda text, c: guide_parse.parse_pay(text, c.fx_rates_to_usd),
        lambda c: c.search.salary.min_usd == 0,
    ),
    Question(
        "keywords",
        "Which technologies do you want to see in a posting?",
        "python, postgres, kafka",
        _plain(guide_parse.parse_keywords),
        lambda c: not c.search.keywords_include,
    ),
    Question(
        "context",
        "Anything the AI should know about you, like where you live or deal-breakers?",
        "I live in Medellín and do not want on-call weeks.",
        _plain(guide_parse.parse_context),
        lambda c: not c.scoring.candidate_context.strip(),
    ),
]
BY_KEY = {q.key: q for q in QUESTIONS}
# list fields behind a question's chips, as dotted paths (so a chip can be removed again)
CHIP_FIELDS = {
    "titles": ["search.titles_include"],
    "avoid": ["search.titles_exclude"],
    "seniority": ["search.seniority"],
    "mode": ["search.work_mode"],
    "where": ["search.locations_allowed", "search.eligibility.can_work_in"],
    "keywords": ["search.keywords_include"],
}


def get_state(conn: sqlite3.Connection, key: str, default: object = None) -> object:
    row = conn.execute("SELECT value FROM app_state WHERE key = ?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def set_state(conn: sqlite3.Connection, key: str, value: object) -> None:
    with conn:
        conn.execute(
            "INSERT INTO app_state(key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )


def _marked(conn: sqlite3.Connection, key: str) -> list[str]:
    value = get_state(conn, key, [])
    return [str(x) for x in value] if isinstance(value, list) else []


def mark(conn: sqlite3.Connection, key: str, question: str) -> None:
    seen = _marked(conn, key)
    if question not in seen:
        set_state(conn, key, [*seen, question])


def unmark(conn: sqlite3.Connection, key: str, question: str) -> None:
    set_state(conn, key, [q for q in _marked(conn, key) if q != question])


def pending(conn: sqlite3.Connection, config: Config) -> list[Question]:
    """Questions still to ask: field at its default and neither answered nor skipped."""
    answered = set(_marked(conn, "guide_answered")) | set(_marked(conn, "guide_skipped"))
    return [q for q in QUESTIONS if q.key not in answered and q.unset(config)]


def skipped(conn: sqlite3.Connection) -> list[str]:
    return _marked(conn, "guide_skipped")


def talking(conn: sqlite3.Connection, config: Config) -> bool:
    """The stage asks questions when no role is set yet, or while a started round has more."""
    if not config.search.titles_include:
        return True
    return bool(get_state(conn, "guide_active", False)) and bool(pending(conn, config))


def _next(conn: sqlite3.Connection, config: Config) -> dict[str, str] | None:
    rest = pending(conn, config)
    if not rest:
        set_state(conn, "guide_active", False)
        return None
    q = rest[0]
    return {"key": q.key, "ask": q.ask, "example": q.example, "skippable": q.skippable}


def answer(conn: sqlite3.Connection, config_path: Path, key: str, text: str) -> dict:
    """Parse one answer and save it through the same writer as Settings. Never raises."""
    q = BY_KEY.get(key)
    if q is None:
        return {"ok": False, "reason": "I do not know that question", "example": ""}
    try:
        parsed = q.parse(text, load_config(config_path))
        config_edit.save_updates(config_path, parsed.updates)
    except guide_parse.Unreadable as exc:
        return {"ok": False, "reason": f"{exc}.", "example": q.example}
    except config_edit.ConfigUpdateError as exc:
        return {"ok": False, "reason": f"{exc}.", "example": q.example}
    mark(conn, "guide_answered", key)
    unmark(conn, "guide_skipped", key)
    if key == "titles":
        set_state(conn, "guide_active", True)
    config = load_config(config_path)
    nxt = _next(conn, config)
    return {
        "ok": True, "chips": parsed.chips, "removable": key in CHIP_FIELDS, "reply": parsed.reply,
        "question": key, "next": nxt,
    }  # fmt: skip


def remove_chip(conn: sqlite3.Connection, config_path: Path, key: str, chip: str) -> dict:
    """Rewrite a list answer without one item (the person fixed what Seeker understood)."""
    fields = CHIP_FIELDS.get(key)
    if not fields:
        return {"ok": False, "reason": "That answer has nothing to remove.", "example": ""}
    config = load_config(config_path)
    chip = chip.replace("on-site", "onsite")
    updates: dict = {}
    for path in fields:
        node: object = config
        for part in path.split("."):
            node = getattr(node, part)
        kept = [str(x) for x in node if str(x) != chip]  # type: ignore[attr-defined]
        if key == "titles" and not kept:
            return {"ok": False, "reason": "Keep at least one role.", "example": ""}
        cursor = updates
        *head, last = path.split(".")
        for part in head:
            cursor = cursor.setdefault(part, {})
        cursor[last] = kept
    try:
        config_edit.save_updates(config_path, updates)
    except config_edit.ConfigUpdateError as exc:
        return {"ok": False, "reason": f"{exc}.", "example": ""}
    return {"ok": True, "chips": [], "removable": True, "question": key}


def skip(conn: sqlite3.Connection, config_path: Path, key: str) -> dict:
    q = BY_KEY.get(key)
    if q is None or not q.skippable:
        return {"ok": False, "reason": "That one cannot be skipped.", "example": ""}
    mark(conn, "guide_skipped", key)
    return {"ok": True, "next": _next(conn, load_config(config_path))}


def resume(conn: sqlite3.Connection, config_path: Path) -> dict:
    set_state(conn, "guide_skipped", [])
    set_state(conn, "guide_active", True)
    return {"ok": True, "next": _next(conn, load_config(config_path))}
