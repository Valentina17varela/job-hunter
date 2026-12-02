"""Interface texts in two languages (specs/27 §15).

Catalogs are flat JSON maps (`web/i18n/en.json`, `es.json`, plus one fragment per area in
`web/i18n/en/` and `web/i18n/es/`) with `{name}` placeholders. English
is the source and the fallback: a key missing in Spanish renders the English text, and a key
missing everywhere renders the key itself, so a page never breaks over a text.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from functools import lru_cache, partial
from pathlib import Path

LANGS = ("en", "es")
DEFAULT = "en"
FOLDER = Path(__file__).parent / "web" / "i18n"
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


@lru_cache
def catalog(lang: str) -> dict[str, str]:
    """`<lang>.json` plus every `<lang>/*.json` fragment (one per area), merged."""
    merged: dict[str, str] = {}
    for path in [FOLDER / f"{lang}.json", *sorted((FOLDER / lang).glob("*.json"))]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        merged.update({str(k): str(v) for k, v in data.items()})
    return merged


def pick(cookie: str | None) -> str:
    """The language of a request: the cookie when it is one we have, English otherwise."""
    return cookie if cookie in LANGS else DEFAULT


def translate(key: str, lang: str = DEFAULT, **values: object) -> str:
    """The text for ``key``. With ``count`` the key's `.one` or `.other` form is used."""
    if "count" in values:
        form = f"{key}.one" if values["count"] == 1 else f"{key}.other"
        if form in catalog(lang) or form in catalog(DEFAULT):
            key = form
    text = catalog(lang).get(key) or catalog(DEFAULT).get(key) or key
    return _PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), m.group(0))), text)


def translator(lang: str) -> Callable[..., str]:
    return partial(translate, lang=lang)


def script_strings(lang: str) -> dict[str, str]:
    """The `js.*` texts a page script needs, in the language with English filling the gaps."""
    english = {k: v for k, v in catalog(DEFAULT).items() if k.startswith("js.")}
    return {**english, **{k: v for k, v in catalog(lang).items() if k in english}}
