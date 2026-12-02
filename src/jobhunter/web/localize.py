"""Shows backend messages (errors, system checks) in the language of the request.

The modules that raise them keep their English text, which the CLI and the logs use. The web
layer matches that text against the English catalog entries (`py.err.*`, `py.check.*`) and
renders the entry of the person's language. A message with no entry is shown as it is.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import lru_cache

from jobhunter import i18n

Translator = Callable[..., str]
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


@lru_cache
def _patterns(prefix: str) -> list[tuple[re.Pattern[str], str]]:
    """One regex per English entry under ``prefix``; the most specific text is tried first."""
    found = []
    for key, text in i18n.catalog("en").items():
        if not key.startswith(prefix):
            continue
        parts = _PLACEHOLDER.split(text)  # literal, name, literal, name, ...
        regex = "".join(
            f"(?P<{part}>.+?)" if i % 2 else re.escape(part) for i, part in enumerate(parts)
        )
        found.append((len("".join(parts[::2])), re.compile(regex, re.DOTALL), key))
    found.sort(key=lambda item: -item[0])
    return [(rx, key) for _, rx, key in found]


def _known(tr: Translator, key: str, value: str) -> str:
    """Field names and units come with their own entries; anything else is kept."""
    text = tr(key)
    return value if text == key else text


def localize(prefix: str, message: str, tr: Translator) -> str:
    """``message`` rendered through the first ``prefix`` entry whose English text fits it."""
    for rx, key in _patterns(prefix):
        match = rx.fullmatch(message)
        if match is None:
            continue
        values = match.groupdict()
        if "field" in values:
            values["field"] = _known(tr, f"py.field.{values['field']}", values["field"])
        if "unit" in values:
            values["unit"] = _known(tr, f"py.unit.{values['unit']}", values["unit"])
        return tr(key, **values)
    return message


def localize_error(message: str, tr: Translator) -> str:
    return localize("py.err.", message, tr)


def localize_check_name(name: str, tr: Translator) -> str:
    return localize("py.check.name.", name, tr)


def localize_check_detail(detail: str, tr: Translator) -> str:
    """A check's detail; "<path>: <detail>" (the master CV) is localized after the path."""
    text = localize("py.check.detail.", detail, tr)
    if text == detail and ": " in detail:
        head, _, tail = detail.partition(": ")
        inner = localize("py.check.detail.", tail, tr)
        if inner != tail:
            return f"{head}: {inner}"
    return text
