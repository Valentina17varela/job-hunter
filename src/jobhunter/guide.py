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
from jobhunter.i18n import translator

Tr = Callable[..., str]
_EN: Tr = translator("en")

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


def opening(tr: Tr, first: bool, question: Question | None, setup: Setup) -> tuple[str, str]:
    """The two lines of the bubble. The long hello is only for the very first visit; after that
    the opening follows the flow: resuming the questions, the CV that is still missing, or the
    menu. While a question is on screen the question itself is the second line."""
    hello = tr("guide.greet", guide=GUIDE_NAME)
    if question is not None:
        if first:
            return hello, ""
        if question.kind == "cv":
            return tr("guide.cv_line"), ""
        return f"{tr('guide.back')} {tr('guide.resume_ask')}", ""
    if first:
        return hello, tr("guide.today") if setup.done else tr("guide.cv_ask")
    if setup.done:
        return tr("guide.back"), tr("guide.today")
    return tr("guide.cv_line"), tr("guide.cv_ask")


# (key, icon, href, has_hint); the label and the hint are the catalog keys `opt.<key>.label`
# and `.hint`. "Search" has no hint on purpose.
OPTIONS = [
    ("matches", "target", "/jobs?status=best", True),
    ("search", "search", "/search?start=1", False),
    ("packages", "doc", "/packages", True),
    ("applications", "board", "/pipeline", True),
    ("dashboard", "grid", "/dashboard", True),
    ("settings", "gear", "/settings", True),
]


# --- the setup conversation (spec 27 §13) -----------------------------------------------------


def _plain(
    fn: Callable[[str, Tr], guide_parse.Parsed],
) -> Callable[[str, Config, Tr], guide_parse.Parsed]:
    return lambda text, _config, tr: fn(text, tr)


@dataclass(frozen=True)
class Question:
    key: str
    parse: Callable[[str, Config, Tr], guide_parse.Parsed]
    unset: Callable[[Config], bool]  # True while the field still has its default value
    skippable: bool = True
    kind: str = "text"  # "cv" is answered with the CV box, not with a sentence

    @property
    def ask_key(self) -> str:
        return f"q.{self.key}.ask"

    @property
    def example_key(self) -> str:
        return f"q.{self.key}.example"


QUESTIONS: list[Question] = [
    Question(
        "titles",
        _plain(guide_parse.parse_titles),
        lambda c: not c.search.titles_include,
        skippable=False,
    ),
    Question(
        "avoid",
        _plain(guide_parse.parse_avoid),
        lambda c: not c.search.titles_exclude,
    ),
    Question(
        "seniority",
        _plain(guide_parse.parse_seniority),
        lambda c: not c.search.seniority,
    ),
    Question(
        "mode",
        _plain(guide_parse.parse_mode),
        lambda c: c.search.work_mode == ["remote"],
    ),
    Question(
        "where",
        _plain(guide_parse.parse_where),
        lambda c: not c.search.locations_allowed and not c.search.eligibility.can_work_in,
    ),
    Question(
        "languages",
        _plain(guide_parse.parse_languages),
        lambda c: not c.search.languages,
    ),
    Question(
        "pay",
        lambda text, c, tr: guide_parse.parse_pay(text, c.fx_rates_to_usd, tr),
        lambda c: c.search.salary.min_usd == 0,
    ),
    Question(
        "keywords",
        _plain(guide_parse.parse_keywords),
        lambda c: not c.search.keywords_include,
    ),
    Question(
        "context",
        _plain(guide_parse.parse_context),
        lambda c: not c.scoring.candidate_context.strip(),
    ),
    Question(
        "cv",
        lambda _text, _config, _tr: guide_parse.Parsed({}),
        lambda c: not has_cv(c.paths.cv_master),
        kind="cv",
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
    skipped_only = set(_marked(conn, "guide_skipped"))
    return [
        q for q in QUESTIONS
        if q.key not in (skipped_only if q.kind == "cv" else answered) and q.unset(config)
    ]  # fmt: skip


def skipped(conn: sqlite3.Connection) -> list[str]:
    return _marked(conn, "guide_skipped")


def current(conn: sqlite3.Connection, config: Config) -> Question | None:
    """The question the stage asks now, if any. Without roles, or inside a round that was
    started by answering them, every pending question is asked in order. Otherwise only a
    missing CV is asked, so a person whose settings are done is not interrogated."""
    rest = pending(conn, config)
    if not rest:
        return None
    if not config.search.titles_include or get_state(conn, "guide_active", False):
        return rest[0]
    return next((q for q in rest if q.kind == "cv"), None)


def _next(conn: sqlite3.Connection, config: Config, tr: Tr) -> dict | None:
    rest = pending(conn, config)
    if not rest:
        set_state(conn, "guide_active", False)
        return None
    q = rest[0]
    return {
        "key": q.key, "ask": tr(q.ask_key), "example": tr(q.example_key),
        "skippable": q.skippable, "kind": q.kind,
    }  # fmt: skip


def answer(conn: sqlite3.Connection, config_path: Path, key: str, text: str, tr: Tr = _EN) -> dict:
    """Parse one answer and save it through the same writer as Settings. Never raises."""
    q = BY_KEY.get(key)
    if q is None or q.kind != "text":
        return {"ok": False, "reason": tr("guide.unknown_question"), "example": ""}
    example = tr(q.example_key)
    try:
        parsed = q.parse(text, load_config(config_path), tr)
        config_edit.save_updates(config_path, parsed.updates)
    except guide_parse.Unreadable as exc:
        return {"ok": False, "reason": f"{exc}.", "example": example}
    except config_edit.ConfigUpdateError as exc:  # field errors keep the config model's wording
        return {"ok": False, "reason": f"{exc}.", "example": example}
    mark(conn, "guide_answered", key)
    unmark(conn, "guide_skipped", key)
    if key == "titles":
        set_state(conn, "guide_active", True)
    config = load_config(config_path)
    nxt = _next(conn, config, tr)
    return {
        "ok": True, "chips": parsed.chips, "removable": key in CHIP_FIELDS, "reply": parsed.reply,
        "question": key, "next": nxt,
    }  # fmt: skip


def remove_chip(
    conn: sqlite3.Connection, config_path: Path, key: str, chip: str, tr: Tr = _EN
) -> dict:
    """Rewrite a list answer without one item (the person fixed what Seeker understood)."""
    fields = CHIP_FIELDS.get(key)
    if not fields:
        return {"ok": False, "reason": tr("guide.nothing_to_remove"), "example": ""}
    config = load_config(config_path)
    updates: dict = {}
    for path in fields:
        node: object = config
        for part in path.split("."):
            node = getattr(node, part)
        kept = [str(x) for x in node if str(x) != chip]  # type: ignore[attr-defined]
        if key == "titles" and not kept:
            return {"ok": False, "reason": tr("guide.keep_one_role"), "example": ""}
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


def skip(conn: sqlite3.Connection, config_path: Path, key: str, tr: Tr = _EN) -> dict:
    q = BY_KEY.get(key)
    if q is None or not q.skippable:
        return {"ok": False, "reason": tr("guide.cannot_skip"), "example": ""}
    mark(conn, "guide_skipped", key)
    return {"ok": True, "next": _next(conn, load_config(config_path), tr)}


def resume(conn: sqlite3.Connection, config_path: Path, tr: Tr = _EN) -> dict:
    set_state(conn, "guide_skipped", [])
    set_state(conn, "guide_active", True)
    return {"ok": True, "next": _next(conn, load_config(config_path), tr)}


# --- the CV step (spec 27 §14) ----------------------------------------------------------------


def answer_cv(config_path: Path, content: str, tr: Tr = _EN) -> dict:
    """Check the markers and save the CV through the same writer as Settings. Never raises."""
    config = load_config(config_path)
    path = config.paths.cv_master
    try:
        if len(content.encode()) > config_edit.MAX_FILE_BYTES:
            raise ValueError(tr("cv.too_big", kb=config_edit.MAX_FILE_BYTES // 1024))
        if not content.strip():
            raise ValueError(tr("cv.empty"))
        doc = latex.parse(content)  # marker errors keep the parser's wording (shared with the CLI)
    except (ValueError, latex.CvError) as exc:
        reason = str(exc)
        return {"ok": False, "reason": reason[:1].upper() + reason[1:] + ".", "markers": True}
    if not doc.sections:
        return {
            "ok": False, "markers": False,
            "reason": tr("cv.no_markers"),
        }  # fmt: skip
    config_edit.write_atomic(path, content if content.endswith("\n") else content + "\n")
    entries = sum(isinstance(c, latex.Entry) for sec in doc.sections for c in sec.children)
    return {
        "ok": True, "sections": len(doc.sections), "entries": entries,
        "warnings": latex.sensitive_warnings(doc),
    }  # fmt: skip


def compile_cv(
    config_path: Path,
    compile_fn: Callable[[Path, str, int], tuple[bool, str]],
    tr: Tr = _EN,
) -> dict:
    """Compile the saved CV. A failure or a missing engine is reported; the save stays."""
    config = load_config(config_path)
    try:
        ok, detail = compile_fn(
            config.paths.cv_master, config.latex.engine, config.latex.timeout_seconds
        )
    except OSError as exc:  # no LaTeX engine installed
        return {
            "ok": False,
            "detail": tr("cv.engine_failed", engine=config.latex.engine, error=exc),
        }
    return {"ok": ok, "detail": detail}


def propose_cv(content: str, tr: Tr = _EN) -> dict:
    """Markers proposed by code (`cv init`) for plain LaTeX; shown for review, never saved."""
    if not content.strip():
        return {"ok": False, "reason": tr("cv.paste_first")}
    if len(content.encode()) > config_edit.MAX_FILE_BYTES:
        return {"ok": False, "reason": tr("cv.too_big", kb=config_edit.MAX_FILE_BYTES // 1024)}
    return {"ok": True, "content": latex.propose_markers(content)}
