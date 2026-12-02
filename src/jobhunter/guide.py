"""The guide on the stage (specs/27): what Seeker says and which options he offers.

Everything here is derived from the real config and files each time, so there is no hidden
wizard state to go stale. Texts live in one table so the language switch (slice 2) only adds a
second column.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from jobhunter import latex
from jobhunter.config import Config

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
