"""Read the guide's answers with plain rules, no model (specs/27 §13.4).

Each parser turns what the person typed into config updates, the chips shown back to them and
the sentence Seeker says. An answer that cannot be read raises ``Unreadable`` and nothing is
saved: guessing a setting is worse than asking again.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from jobhunter.config import LANGUAGE_CODES
from jobhunter.i18n import translator

Tr = Callable[..., str]
_EN: Tr = translator("en")

MAX_CONTEXT = 2000
YEAR_HOURS, YEAR_DAYS, YEAR_WEEKS, YEAR_MONTHS = 2080, 260, 52, 12


class Unreadable(ValueError):
    """The answer could not be understood; the message (already in the person's language) says
    why."""


@dataclass
class Parsed:
    updates: dict[str, Any]
    chips: list[dict[str, str]] = field(default_factory=list)  # {label shown, value stored}
    reply: str = ""
    # True when the answer is "nothing": the question counts as answered although the field
    # stays at its default.
    empty: bool = False


_SPLIT = re.compile(r"\s*(?:,|;|\n|/|\band\b|\by\b|\bor\b|\bo\b|&)\s*", re.IGNORECASE)
_NOTHING = {"none", "no", "nothing", "nada", "ninguno", "ninguna", "n/a", "-"}


def split_list(text: str) -> list[str]:
    """Items of a list typed in prose, trimmed and de-duplicated, order and case kept."""
    seen: dict[str, str] = {}
    for part in _SPLIT.split(text.strip()):
        item = " ".join(part.split()).strip(" .")
        if item and item.casefold() not in seen:
            seen[item.casefold()] = item
    return list(seen.values())


def _is_nothing(text: str) -> bool:
    return text.strip().strip(".").casefold() in _NOTHING


def _chips(values: list[str], label: Callable[[str], str] | None = None) -> list[dict[str, str]]:
    return [{"label": label(v) if label else v, "value": v} for v in values]


def _got(chips: list[dict[str, str]], tr: Tr) -> str:
    return tr("parse.got", items=", ".join(c["label"] for c in chips))


def parse_titles(text: str, tr: Tr = _EN) -> Parsed:
    items = split_list(text)
    if not items or _is_nothing(text):
        raise Unreadable(tr("parse.titles.need"))
    chips = _chips(items)
    return Parsed({"search": {"titles_include": items}}, chips, _got(chips, tr))


def parse_avoid(text: str, tr: Tr = _EN) -> Parsed:
    if _is_nothing(text):
        return Parsed({"search": {"titles_exclude": []}}, [], tr("parse.avoid.none"), True)
    items = split_list(text)
    if not items:
        raise Unreadable(tr("parse.avoid.need"))
    chips = _chips(items)
    return Parsed({"search": {"titles_exclude": items}}, chips, _got(chips, tr))


def _choices(text: str, table: dict[str, str], what: str, tr: Tr) -> list[str]:
    out: list[str] = []
    for item in split_list(text):
        key = re.sub(r"[\s_-]+", "", item.casefold())
        if key not in table:
            raise Unreadable(tr(f"parse.{what}.unknown", item=item))
        if table[key] not in out:
            out.append(table[key])
    if not out:
        raise Unreadable(tr(f"parse.{what}.none"))
    return out


SENIORITY = {
    "junior": "junior", "jr": "junior", "entry": "junior", "entrylevel": "junior",
    "mid": "mid", "midlevel": "mid", "middle": "mid", "intermediate": "mid",
    "senior": "senior", "sr": "senior",
    "lead": "lead", "principal": "lead", "lider": "lead", "líder": "lead",
    "semisenior": "mid", "ssr": "mid",
}  # fmt: skip
WORK_MODE = {
    "remote": "remote", "remoto": "remote",
    "hybrid": "hybrid", "hibrido": "hybrid", "híbrido": "hybrid",
    "onsite": "onsite", "presencial": "onsite", "office": "onsite", "inoffice": "onsite",
}  # fmt: skip


def parse_seniority(text: str, tr: Tr = _EN) -> Parsed:
    levels = _choices(text, SENIORITY, "level", tr)
    chips = _chips(levels, lambda v: tr(f"seniority.{v}"))
    return Parsed({"search": {"seniority": levels}}, chips, _got(chips, tr))


def parse_mode(text: str, tr: Tr = _EN) -> Parsed:
    modes = _choices(text, WORK_MODE, "mode", tr)
    chips = _chips(modes, lambda v: tr(f"mode.{v}"))
    return Parsed({"search": {"work_mode": modes}}, chips, _got(chips, tr))


def parse_where(text: str, tr: Tr = _EN) -> Parsed:
    """Places are kept as typed: the filters match them against the posting's own words."""
    places = split_list(text)
    if not places or _is_nothing(text):
        raise Unreadable(tr("parse.where.need"))
    updates = {"search": {"locations_allowed": places, "eligibility": {"can_work_in": places}}}
    chips = _chips(places)
    return Parsed(updates, chips, _got(chips, tr))


LANGUAGE_NAMES = {
    "english": "en", "inglés": "en", "ingles": "en", "spanish": "es", "español": "es",
    "espanol": "es", "castellano": "es", "portuguese": "pt", "portugués": "pt",
    "portugues": "pt", "french": "fr", "francés": "fr", "frances": "fr", "german": "de",
    "alemán": "de", "aleman": "de", "italian": "it", "italiano": "it", "dutch": "nl",
    "polish": "pl", "russian": "ru", "chinese": "zh", "mandarin": "zh", "japanese": "ja",
    "korean": "ko", "arabic": "ar", "hindi": "hi", "turkish": "tr", "danish": "da",
    "swedish": "sv", "norwegian": "no", "finnish": "fi", "hebrew": "he",
}  # fmt: skip
LEVEL_WORDS = {"native": "native", "nativo": "native", "nativa": "native", "mother": "native"}
_PAIR = re.compile(
    r"^\s*(?P<lang>[^\W\d_]+)(?:\s+|\s*[:\-–(]\s*)(?P<level>[A-Za-z]\d|[^\W\d_]+)\s*\)?\s*$"
)


def _level(level: str, tr: Tr) -> str:
    return tr("level.native") if level == "native" else level.upper()


def parse_languages(text: str, tr: Tr = _EN) -> Parsed:
    found: dict[str, str] = {}
    for item in split_list(text):
        match = _PAIR.match(item)
        if not match:
            bare = item.casefold()
            if bare in LANGUAGE_NAMES or bare in LANGUAGE_CODES:
                raise Unreadable(tr("parse.lang.how_well", item=item))
            raise Unreadable(tr("parse.lang.unreadable", item=item))
        name = match["lang"].casefold()
        code = LANGUAGE_NAMES.get(name, name if name in LANGUAGE_CODES else "")
        if not code:
            raise Unreadable(tr("parse.lang.unknown", item=match["lang"]))
        raw = match["level"].casefold()
        level = LEVEL_WORDS.get(raw, raw)
        if level not in {"a1", "a2", "b1", "b2", "c1", "c2", "native"}:
            raise Unreadable(tr("parse.lang.bad_level", item=match["level"]))
        found[code] = level
    if not found:
        raise Unreadable(tr("parse.lang.need"))
    chips = [
        {
            "label": f"{tr(f'language.{code}')} {_level(lv, tr)}",
            "value": code,
        }
        for code, lv in found.items()
    ]
    return Parsed({"search": {"languages": found}}, chips, _got(chips, tr))


CURRENCY_WORDS = {
    "$": "USD", "usd": "USD", "dollar": "USD", "dollars": "USD", "dolares": "USD", "dólares": "USD",
    "€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR",
    "£": "GBP", "gbp": "GBP", "pound": "GBP", "pounds": "GBP",
}  # fmt: skip
PERIODS = {
    "year": 1.0, "yr": 1.0, "annual": 1.0, "annually": 1.0, "año": 1.0,
    "anual": 1.0, "month": YEAR_MONTHS, "mo": YEAR_MONTHS, "monthly": YEAR_MONTHS,
    "mes": YEAR_MONTHS, "mensual": YEAR_MONTHS, "week": YEAR_WEEKS, "weekly": YEAR_WEEKS,
    "semana": YEAR_WEEKS, "day": YEAR_DAYS, "daily": YEAR_DAYS, "dia": YEAR_DAYS,
    "día": YEAR_DAYS, "hour": YEAR_HOURS, "hourly": YEAR_HOURS, "hora": YEAR_HOURS,
    "hr": YEAR_HOURS,
}  # fmt: skip
PAY_FILLER = {"per", "por", "net", "una", "the", "del", "year", "mes", "usd", "los", "sin"}
_AMOUNT = re.compile(r"(?<![\w.])(\d[\d,. ]*\d|\d)\s*(k\b)?", re.IGNORECASE)


def _number(raw: str, tr: Tr) -> float:
    cleaned = raw.strip().replace(" ", "")
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", cleaned):
        cleaned = cleaned.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", cleaned):
        cleaned = cleaned.replace(".", "").replace(",", ".")
    else:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError as exc:
        raise Unreadable(tr("parse.pay.unreadable")) from exc


def parse_pay(text: str, fx_rates: dict[str, float], tr: Tr = _EN) -> Parsed:
    """Yearly USD from an amount, an optional currency and an optional period."""
    match = _AMOUNT.search(text)
    if not match:
        raise Unreadable(tr("parse.pay.no_amount"))
    amount = _number(match.group(1), tr) * (1000 if match.group(2) else 1)
    words = re.findall(r"[€£$]|[^\W\d_]+", text[: match.start()] + " " + text[match.end() :])
    currency, factor = "USD", None
    for word in (w.casefold() for w in words):
        if word in CURRENCY_WORDS:
            currency = CURRENCY_WORDS[word]
        elif word in PERIODS:
            factor = PERIODS[word]
        elif re.fullmatch(r"[a-z]{3}", word) and word not in PAY_FILLER:
            currency = word.upper()  # a code such as COP: the rate comes from the config
    rate = 1.0
    if currency != "USD":
        by_code = {k.upper(): v for k, v in fx_rates.items()}
        if currency not in by_code:
            raise Unreadable(tr("parse.pay.no_rate", currency=currency))
        rate = float(by_code[currency])
    periods = factor or 1.0
    yearly = round(amount * rate * periods)
    parts = [f"{amount:,.0f}".replace(",", " ")]
    if currency != "USD":
        parts[0] += f" {currency}"
        parts.append(f"{rate:g}")
    if periods != 1:
        parts.append(f"{periods:g}")
    arithmetic = " × ".join(parts)
    shown = f"{yearly:,}".replace(",", " ")
    chip = tr("parse.pay.chip", shown=shown)
    reply = (
        tr("parse.pay.reply", arithmetic=arithmetic, shown=shown)
        if len(parts) > 1
        else tr("parse.pay.reply_simple", shown=shown)
    )
    updates = {"search": {"salary": {"min_usd": yearly}}}
    return Parsed(updates, [{"label": chip, "value": str(yearly)}], reply)


def parse_keywords(text: str, tr: Tr = _EN) -> Parsed:
    items = split_list(text)
    if _is_nothing(text):
        return Parsed({"search": {"keywords_include": []}}, [], tr("parse.keywords.none"), True)
    if not items:
        raise Unreadable(tr("parse.keywords.need"))
    chips = _chips(items)
    return Parsed({"search": {"keywords_include": items}}, chips, _got(chips, tr))


def parse_context(text: str, tr: Tr = _EN) -> Parsed:
    value = text.strip()
    if not value:
        raise Unreadable(tr("parse.context.need"))
    if len(value) > MAX_CONTEXT:
        raise Unreadable(tr("parse.context.long", n=len(value), limit=MAX_CONTEXT))
    return Parsed({"scoring": {"candidate_context": value}}, [], tr("parse.context.saved"))
