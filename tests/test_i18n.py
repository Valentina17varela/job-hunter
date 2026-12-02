"""The interface language: catalogs, lookup, the cookie and the guide in both languages
(specs/27 §15)."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jobhunter import guide, guide_parse, i18n
from jobhunter.config import LANGUAGE_CODES
from jobhunter.web.app import create_app

HOST = {"host": "testserver"}
ES = {**HOST, "cookie": "jh_lang=es"}
SRC = Path(__file__).resolve().parents[1] / "src" / "jobhunter"
EN_CAT = i18n.catalog("en")
ES_CAT = i18n.catalog("es")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


# --- the catalogs -----------------------------------------------------------------------------


def test_both_catalogs_have_the_same_keys_and_placeholders_and_no_empty_text():
    assert EN_CAT.keys() == ES_CAT.keys()
    for key, english in EN_CAT.items():
        assert english.strip() and ES_CAT[key].strip(), key
        assert set(PLACEHOLDER.findall(english)) == set(PLACEHOLDER.findall(ES_CAT[key])), key


def test_no_placeholder_is_called_like_a_parameter_of_translate():
    # `t("key", lang=...)` would override the page language instead of filling a placeholder
    for catalog in (EN_CAT, ES_CAT):
        clash = [k for k, v in catalog.items() if {"lang", "key"} & set(PLACEHOLDER.findall(v))]
        assert not clash, clash


def _used_keys() -> set[str]:
    used: set[str] = set()
    pattern = re.compile(r"""\b(?:t|tr)\(\s*["']([a-z][\w.]*)["']""")
    files = [*(SRC / "web" / "templates").glob("*.html"), *(SRC / "web" / "static").glob("*.js")]
    files += [SRC / "guide.py", SRC / "guide_parse.py", SRC / "web" / "app.py"]
    for path in files:
        used |= set(pattern.findall(path.read_text(encoding="utf-8")))
    # a key that ends in `.` or `_` is a prefix completed by a name (checked just below)
    return {k for k in used if not k.endswith((".", "_"))}


def test_every_key_the_code_uses_exists():
    missing = sorted(k for k in _used_keys() if k not in EN_CAT and f"{k}.one" not in EN_CAT)
    assert not missing, f"keys used but not in the catalog: {missing}"


def test_keys_built_from_a_name_exist_for_every_name():
    keys = [f"q.{q.key}.{part}" for q in guide.QUESTIONS for part in ("ask", "example")]
    keys += [f"opt.{o[0]}.label" for o in guide.OPTIONS]
    keys += [f"opt.{o[0]}.hint" for o in guide.OPTIONS if o[3]]  # search has no hint
    keys += [f"language.{code}" for code in LANGUAGE_CODES]
    keys += [f"mode.{m}" for m in ("remote", "hybrid", "onsite")]
    keys += [f"seniority.{s}" for s in ("junior", "mid", "senior", "lead")]
    keys += [f"parse.{w}.{p}" for w in ("level", "mode") for p in ("unknown", "none")]
    keys += [f"nav.{n}" for n in ("home", "dashboard", "jobs", "pipeline", "packages", "run")]
    keys += ["nav.settings", "top.lang_en", "top.lang_es"]
    assert [k for k in keys if k not in EN_CAT] == []


# --- lookup -----------------------------------------------------------------------------------


def test_lookup_fills_placeholders_picks_plural_forms_and_never_raises():
    assert i18n.translate("guide.greet", "es", guide="Seeker").startswith("¡Hola, Hunter!")
    assert i18n.translate("js.cv.sections", "en", count=1) == "1 section"
    assert i18n.translate("js.cv.sections", "en", count=3) == "3 sections"
    assert i18n.translate("js.cv.sections", "es", count=1) == "1 sección"
    assert i18n.translate("no.such.key", "es") == "no.such.key"
    assert i18n.translate("guide.greet", "es").count("{guide}") == 1  # a missing value stays


def test_a_key_missing_in_spanish_falls_back_to_english(tmp_path, monkeypatch):
    (tmp_path / "en.json").write_text(json.dumps({"a": "A", "b": "B {x}"}))
    (tmp_path / "es.json").write_text(json.dumps({"a": "Á"}))
    monkeypatch.setattr(i18n, "FOLDER", tmp_path)
    i18n.catalog.cache_clear()
    try:
        assert i18n.translate("a", "es") == "Á"
        assert i18n.translate("b", "es", x=1) == "B 1"
    finally:
        monkeypatch.undo()
        i18n.catalog.cache_clear()


def test_the_cookie_value_is_checked():
    assert i18n.pick("es") == "es" and i18n.pick("en") == "en"
    assert [i18n.pick(v) for v in (None, "fr", "", "ES", "../x")] == ["en"] * 5


def test_scripts_only_get_the_js_strings():
    strings = i18n.script_strings("es")
    assert strings and all(k.startswith("js.") for k in strings)
    assert strings["js.skip"] == "Saltar por ahora"


# --- the pages --------------------------------------------------------------------------------


@pytest.fixture
def client(tmp_path):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(f"paths:\n  db: {tmp_path}/t.db\n  out: {tmp_path}/out\n")
    return TestClient(create_app(cfg, allowed_hosts={"testserver"}))


def _visible(html: str) -> str:
    return re.sub(r"<script.*?</script>", "", html, flags=re.S)


def test_english_is_the_default_and_nothing_changes_without_the_switch(client):
    html = client.get("/", headers=HOST).text
    assert '<html lang="en">' in html and "Which roles do you want?" in html
    assert 'data-lang="en"' in html and 'aria-pressed="true"' in html


def test_the_cookie_switches_the_stage_the_top_bar_and_the_questions(client):
    html = client.get("/", headers=ES).text
    assert '<html lang="es">' in html and "¿Qué roles quieres?" in html
    assert "Inicio" in html and "Ajustes" in html and "Which roles" not in html
    assert "¡Hola, Hunter!" in html
    again = client.get("/", headers=ES).text
    assert "Qué bueno verte de nuevo" in again or "Sigamos donde nos quedamos" in again


def test_a_bad_cookie_falls_back_to_english(client):
    html = client.get("/", headers={**HOST, "cookie": "jh_lang=fr"}).text
    assert '<html lang="en">' in html and "Which roles do you want?" in html


def test_no_page_renders_a_raw_key_in_either_language(client):
    for headers in (HOST, ES):
        for path in ("/", "/dashboard", "/settings", "/jobs", "/nope"):
            text = _visible(client.get(path, headers=headers).text)
            leaked = [k for k in EN_CAT if k.count(".") >= 1 and f">{k}<" in text]
            assert not leaked, (path, leaked)
            assert not re.search(r"(?:nav|guide|opt|top|parse|cv)\.[a-z_]+", _visible(text)) or (
                path == "/settings"  # config key names such as `cv.…` are data, not texts
            )


def test_the_page_embeds_only_what_its_script_needs(client):
    html = client.get("/", headers=ES).text
    block = re.search(r'<script type="application/json" id="i18n">(.*?)</script>', html, re.S)
    strings = json.loads(block.group(1))
    assert strings["js.skip"] == "Saltar por ahora" and all(k.startswith("js.") for k in strings)


# --- the guide in both languages ----------------------------------------------------------------


def test_the_parsers_give_the_same_settings_in_both_languages():
    en, es = i18n.translator("en"), i18n.translator("es")
    assert (
        guide_parse.parse_mode("remote, on-site", en).updates
        == guide_parse.parse_mode("remoto, presencial", es).updates
    )
    assert (
        guide_parse.parse_languages("english c1, spanish native", en).updates
        == guide_parse.parse_languages("inglés C1, español nativo", es).updates
    )
    spanish = guide_parse.parse_pay("4000 usd al mes", {}, es)
    assert spanish.updates == guide_parse.parse_pay("4000 usd a month", {}, en).updates
    assert (
        "al año" in spanish.reply
        and "a year" in guide_parse.parse_pay("4000 usd a month", {}).reply
    )


def test_spanish_words_work_with_an_english_page_and_the_other_way_round():
    assert guide_parse.parse_seniority("semi senior y líder").updates["search"]["seniority"] == [
        "mid",
        "lead",
    ]
    assert guide_parse.parse_languages("Inglés C1").updates["search"]["languages"] == {"en": "c1"}
    es = i18n.translator("es")
    assert guide_parse.parse_mode("remote or hybrid", es).updates["search"]["work_mode"] == [
        "remote",
        "hybrid",
    ]


def test_errors_and_chips_come_in_the_page_language(client):
    def post(action, **body):
        return client.post(f"/api/guide/{action}", json=body, headers=ES).json()

    bad = post("answer", question="mode", text="anywhere")
    assert not bad["ok"] and "No conozco la modalidad" in bad["reason"]
    assert bad["example"] == "remoto o híbrido"
    ok = post("answer", question="titles", text="backend")
    assert ok["reply"].startswith("¡Anotado!") and ok["next"]["ask"].startswith("¿")
    modes = post("answer", question="mode", text="remote, on-site")
    assert [c["label"] for c in modes["chips"]] == ["remoto", "presencial"]
    assert [c["value"] for c in modes["chips"]] == ["remote", "onsite"]  # stored values stay
    english = client.post(
        "/api/guide/answer", json={"question": "mode", "text": "nope"}, headers=HOST
    ).json()
    assert "I do not know the work mode" in english["reason"]
