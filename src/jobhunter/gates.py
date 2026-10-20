"""Work-rights and language gates: deterministic detection in posting text (specs/26 §2.1).

Both detectors read the posting sentence by sentence, quote the sentence that triggered a finding
and never decide anything on their own: ``JobFilter`` turns a finding into a flag or a rejection
according to the person's configured mode. Silence is not permission: a posting that says nothing
produces no finding, and the UI says "no requirement found", never "eligible".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from jobhunter.config import EligibilityConfig

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|[\n\r]+|[•;]")
_NEGATION = re.compile(
    r"\b(?:not|no|never|without|regardless|irrespective|doesn't|don't|does not|do not|any)\b|"
    r"discriminat|protected|equal opportunity|national origin|citizenship status",
    re.I,
)
_OPTIONAL = re.compile(
    r"\b(?:plus|nice to have|bonus|preferred|desirable|advantage|asset|a plus)\b", re.I
)
_CUE = re.compile(
    r"\b(?:must|required|requires?|requirements?|only|need(?:s)? to|have to|mandatory|eligible|"
    r"authori[sz]ed|authori[sz]ation|entitled|restricted|limited to|right to work|hold)\b",
    re.I,
)
_TRIGGER = re.compile(
    r"citizen|permanent residen|green card|security clearance|\bclearance\b|\bTS/SCI\b|"
    r"top secret|authori[sz]ed to work|authori[sz]ation to work|work authori[sz]ation|"
    r"right to work|eligible to work|legally (?:entitled|authori[sz]ed|allowed) to work",
    re.I,
)
_CLEARANCE = re.compile(r"clearance|\bTS/SCI\b|top secret", re.I)


_ABBREVIATIONS = re.compile(r"\b(?:U\.S\.A|U\.S|U\.K|e\.g|i\.e|etc|Inc|Ltd|vs|Mr|Ms|Dr)\.")
_DOT = "\u2024"  # stands in for the period of an abbreviation while splitting


def sentences(text: str) -> list[str]:
    """Split on sentence ends without breaking "U.S. citizens" or "e.g. Python"."""
    safe = _ABBREVIATIONS.sub(lambda m: m.group(0).replace(".", _DOT), text)
    parts = _SENTENCE_SPLIT.split(safe)
    return [p.replace(_DOT, ".").strip() for p in parts if p and p.strip()]


def quote(sentence: str, limit: int = 160) -> str:
    one = " ".join(sentence.split())
    return one if len(one) <= limit else one[: limit - 1].rstrip() + "…"


# -- countries --------------------------------------------------------------------------------

_COUNTRIES: dict[str, tuple[str, ...]] = {
    "United States": ("United States", "America", "American", "USA", "U.S.A.", "U.S.", "US"),
    "United Kingdom": ("United Kingdom", "Great Britain", "British", "UK", "U.K."),
    "Canada": ("Canada", "Canadian"),
    "Germany": ("Germany", "German"),
    "France": ("France", "French"),
    "Spain": ("Spain", "Spanish"),
    "Italy": ("Italy", "Italian"),
    "Netherlands": ("Netherlands", "Dutch"),
    "Ireland": ("Ireland", "Irish"),
    "Portugal": ("Portugal", "Portuguese"),
    "Poland": ("Poland", "Polish"),
    "Sweden": ("Sweden", "Swedish"),
    "Denmark": ("Denmark", "Danish"),
    "Norway": ("Norway", "Norwegian"),
    "Finland": ("Finland", "Finnish"),
    "Switzerland": ("Switzerland", "Swiss"),
    "Australia": ("Australia", "Australian"),
    "New Zealand": ("New Zealand",),
    "India": ("India", "Indian"),
    "Singapore": ("Singapore",),
    "Japan": ("Japan", "Japanese"),
    "Israel": ("Israel", "Israeli"),
    "Mexico": ("Mexico", "Mexican"),
    "Brazil": ("Brazil", "Brazilian"),
    "Argentina": ("Argentina", "Argentine", "Argentinian"),
    "Chile": ("Chile", "Chilean"),
    "Colombia": ("Colombia", "Colombian"),
    "Peru": ("Peru", "Peruvian"),
    "Uruguay": ("Uruguay", "Uruguayan"),
    "Costa Rica": ("Costa Rica",),
    "Panama": ("Panama",),
    "Ecuador": ("Ecuador",),
    "Bolivia": ("Bolivia",),
    "Paraguay": ("Paraguay",),
    "Venezuela": ("Venezuela",),
    "Austria": ("Austria", "Austrian"),
    "Belgium": ("Belgium", "Belgian"),
}
# acronyms are case-sensitive ("us" in "contact us" is not a country)
_ACRONYMS = {"US", "USA", "U.S.", "U.S.A.", "UK", "U.K."}
_REGIONS: dict[str, set[str]] = {
    "latam": {
        "Mexico",
        "Brazil",
        "Argentina",
        "Chile",
        "Colombia",
        "Peru",
        "Uruguay",
        "Costa Rica",
        "Panama",
        "Ecuador",
        "Bolivia",
        "Paraguay",
        "Venezuela",
    },
    "latin america": set(),  # filled below (same as latam)
    "americas": set(),
    "eu": {
        "Germany",
        "France",
        "Spain",
        "Italy",
        "Netherlands",
        "Ireland",
        "Portugal",
        "Poland",
        "Sweden",
        "Denmark",
        "Finland",
        "Austria",
        "Belgium",
    },
    "europe": set(),
    "emea": set(),
}
_REGIONS["latin america"] = _REGIONS["latam"]
_REGIONS["americas"] = _REGIONS["latam"] | {"United States", "Canada"}
_REGIONS["europe"] = _REGIONS["eu"] | {"United Kingdom", "Switzerland", "Norway"}
_REGIONS["emea"] = _REGIONS["europe"] | {"Israel"}


def _term_regex(term: str) -> re.Pattern[str]:
    flags = 0 if term in _ACRONYMS else re.I
    return re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", flags)


_COUNTRY_RES = [(name, [_term_regex(t) for t in terms]) for name, terms in _COUNTRIES.items()]


def countries_in(sentence: str) -> list[str]:
    """Canonical countries named in ``sentence`` (acronyms matched case-sensitively)."""
    return [name for name, patterns in _COUNTRY_RES if any(p.search(sentence) for p in patterns)]


def expand_places(tokens: list[str]) -> set[str]:
    """Countries covered by the person's ``can_work_in`` entries (a region covers its members)."""
    covered: set[str] = set()
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        found = countries_in(token)
        if found:
            covered.update(found)
        covered |= _REGIONS.get(token.lower(), set())
    return covered


# -- eligibility ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Requirement:
    kind: str  # citizenship | clearance | authorization
    countries: tuple[str, ...]
    quote: str


def find_eligibility(text: str) -> list[Requirement]:
    """Sentences that state a citizenship, residency, clearance or work-authorization rule."""
    found: list[Requirement] = []
    for sentence in sentences(text):
        if not _TRIGGER.search(sentence) or not _CUE.search(sentence):
            continue
        if _NEGATION.search(sentence) or _OPTIONAL.search(sentence):
            continue
        if _CLEARANCE.search(sentence):
            kind = "clearance"
        elif re.search(r"citizen|permanent residen|green card", sentence, re.I):
            kind = "citizenship"
        else:
            kind = "authorization"
        found.append(Requirement(kind, tuple(countries_in(sentence)), quote(sentence)))
    return found


@dataclass(frozen=True)
class Finding:
    """A gate result: ``mismatch`` follows the configured mode, ``flag`` is always a flag."""

    severity: str  # mismatch | flag
    reason: str  # short, no quotes: "requires US citizenship"
    quote: str


def eligibility_findings(text: str, cfg: EligibilityConfig) -> list[Finding]:
    if not cfg.can_work_in:
        return []
    covered = expand_places(cfg.can_work_in)
    out: list[Finding] = []
    for req in find_eligibility(text):
        if req.kind == "clearance":
            if not cfg.clearance:
                out.append(Finding("mismatch", "requires a security clearance", req.quote))
            continue
        what = "citizenship or residency" if req.kind == "citizenship" else "work authorization"
        if not req.countries:  # a rule we cannot attribute to a country: always a flag
            out.append(Finding("flag", f"states a {what} requirement", req.quote))
        elif not covered.intersection(req.countries):
            where = " or ".join(req.countries)
            out.append(Finding("mismatch", f"requires {what} in {where}", req.quote))
    return out


# -- languages --------------------------------------------------------------------------------

LANGUAGE_NAMES: dict[str, tuple[str, ...]] = {
    "en": ("English",), "es": ("Spanish", "Español", "Castellano"),
    "pt": ("Portuguese", "Português"), "fr": ("French", "Français"),
    "de": ("German", "Deutsch"), "it": ("Italian", "Italiano"),
    "nl": ("Dutch", "Nederlands"), "pl": ("Polish", "Polski"),
    "ru": ("Russian",), "zh": ("Chinese", "Mandarin", "Cantonese"),
    "ja": ("Japanese",), "ko": ("Korean",), "ar": ("Arabic",), "hi": ("Hindi",),
    "tr": ("Turkish",), "da": ("Danish", "Dansk"), "sv": ("Swedish", "Svenska"),
    "no": ("Norwegian", "Norsk"), "fi": ("Finnish", "Suomi"), "he": ("Hebrew",),
}  # fmt: skip
LEVEL_RANK = {"a1": 1, "a2": 2, "b1": 3, "b2": 4, "c1": 5, "c2": 6, "native": 7}
_BAR_WORDS = {
    "native": 7, "fluent": 5, "fluency": 5, "proficient": 5, "proficiency": 5,
    "advanced": 5, "excellent": 5, "business": 4, "professional": 4, "strong": 4,
    "good": 4, "working": 4, "conversational": 3,
}  # fmt: skip
_NAME_TO_CODE = {name.lower(): code for code, names in LANGUAGE_NAMES.items() for name in names}
_LANG = (
    "(?P<l>"
    + "|".join(sorted((n for ns in LANGUAGE_NAMES.values() for n in ns), key=len, reverse=True))
    + ")"
)
_QUAL = (
    r"(?P<q>native(?:-level)?|fluen\w+|proficien\w+|advanced|excellent|strong|good|"
    r"business(?:[- ]level)?|professional|conversational|working)"
)
_MODE = r"(?:(?:written|spoken|verbal|oral)(?:\s+and\s+(?:written|spoken|verbal|oral))?\s+)?"
_PATTERNS = [
    re.compile(
        rf"\b{_QUAL}\s+{_MODE}(?:(?:in|knowledge of|command of|level of)\s+)?(?-i:{_LANG})\b", re.I
    ),
    re.compile(
        rf"(?-i:{_LANG})\b\s*(?:\(|:|-|–|,)?\s*"
        r"(?P<q>native|fluent|[ABC][12]\+?|required|mandatory)\b",
        re.I,
    ),
    re.compile(
        rf"\b(?:speak|speaking|communicate in|communication in|written and spoken|fluency in|"
        rf"command of)\s+(?-i:{_LANG})\b",
        re.I,
    ),
]


@dataclass(frozen=True)
class LanguageRequirement:
    code: str
    bar: int | None  # rank of the stated level, None when only "required"/"speak"
    bar_text: str
    quote: str


def _bar(word: str | None) -> tuple[int | None, str]:
    if not word:
        return None, ""
    low = word.lower().rstrip("+")
    if low in LEVEL_RANK:
        return LEVEL_RANK[low], word
    for key, rank in _BAR_WORDS.items():
        if low.startswith(key):
            return rank, word
    return None, word


def _shown_bar(word: str) -> str:
    return word.upper() if re.fullmatch(r"[abc][12]\+?", word.lower()) else word.lower()


def find_languages(text: str) -> list[LanguageRequirement]:
    """Languages the posting requires as a job condition (not the language the ad is in)."""
    found: list[LanguageRequirement] = []
    for sentence in sentences(text):
        if _OPTIONAL.search(sentence):
            continue
        seen: set[str] = set()
        for pattern in _PATTERNS:
            for m in pattern.finditer(sentence):
                code = _NAME_TO_CODE.get(m.group("l").lower())
                if not code or code in seen:
                    continue
                seen.add(code)
                rank, word = _bar(m.groupdict().get("q"))
                found.append(LanguageRequirement(code, rank, word, quote(sentence)))
    return found


def language_findings(text: str, languages: dict[str, str]) -> list[Finding]:
    if not languages:
        return []
    out: list[Finding] = []
    for req in find_languages(text):
        name = LANGUAGE_NAMES[req.code][0]
        declared = languages.get(req.code)
        if declared is None:
            out.append(
                Finding("mismatch", f"requires {name}, which is not in your languages", req.quote)
            )
        elif req.bar is not None and req.bar > LEVEL_RANK[declared]:
            shown = declared.upper() if declared != "native" else "native"
            out.append(
                Finding(
                    "flag",
                    f"posting asks for {_shown_bar(req.bar_text)} {name}; you declared {shown}",
                    req.quote,
                )
            )
    return out
