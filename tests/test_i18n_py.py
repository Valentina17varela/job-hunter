"""Backend texts in both languages: labels, dates, pipeline notes, run cards, error messages and
the system check (the `py.*` catalog fragment)."""

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from jobhunter import applications, fetch_url, i18n, latex, postings, top
from jobhunter.web import app as web
from jobhunter.web.localize import localize_check_detail, localize_check_name, localize_error
from jobhunter.web.runner import RUN_SPECS, RUN_VERBS
from test_web import env  # noqa: F401  (the populated app fixture)

HOST = {"host": "testserver"}
ES = {"host": "testserver", "cookie": "jh_lang=es"}
SRC = Path(__file__).resolve().parents[1] / "src" / "jobhunter"
EN, ESP = i18n.translator("en"), i18n.translator("es")
EN_CAT, ES_CAT = i18n.catalog("en"), i18n.catalog("es")
PY_KEYS = sorted(k for k in EN_CAT if k.startswith("py."))


def _both(key: str) -> bool:
    return key in EN_CAT and key in ES_CAT


def test_the_fragment_has_the_same_keys_and_placeholders_in_both_languages():
    assert PY_KEYS and sorted(k for k in ES_CAT if k.startswith("py.")) == PY_KEYS
    for key in PY_KEYS:
        assert EN_CAT[key].strip() and ES_CAT[key].strip(), key
        assert sorted(re.findall(r"\{(\w+)\}", EN_CAT[key])) == sorted(
            re.findall(r"\{(\w+)\}", ES_CAT[key])
        ), key


def test_every_py_key_is_used_by_the_code():
    code = "".join(
        (SRC / name).read_text(encoding="utf-8")
        for name in ("web/app.py", "web/localize.py", "top.py")
    )
    families = (
        "py.status", "py.stage", "py.flag", "py.mode", "py.rule", "py.tab", "py.nfm", "py.nfm_hint",
        "py.run", "py.month", "py.field", "py.unit", "py.err_page", "py.step", "py.err",
        "py.check.name", "py.check.detail",
    )  # fmt: skip
    unused = []
    for key in PY_KEYS:
        base = re.sub(r"\.(one|other)$", "", key)
        if f'"{base}"' in code or f'"{key}"' in code:
            continue
        if any(key.startswith(f"{f}.") and f in code for f in families):
            continue
        unused.append(key)
    assert not unused


def test_label_families_exist_for_every_member_and_english_is_unchanged():
    for table, prefix in (
        (web.STATUS_LABELS, "py.status"), (web.STAGE_LABELS, "py.stage"),
        (web.FLAG_LABELS, "py.flag"), (web.MODE_LABELS, "py.mode"),
        (web.RULE_LABELS, "py.rule"), (top.REASONS, "py.nfm"),
    ):  # fmt: skip
        for key, english in table.items():
            assert _both(f"{prefix}.{key}"), (prefix, key)
            assert EN(f"{prefix}.{key}") == english
    assert EN("py.source.manual") == web.SOURCE_LABELS["manual"]
    for key, text in top.REASON_HINTS.items():
        assert _both(f"py.nfm_hint.{key}") and EN(f"py.nfm_hint.{key}") == text
    for key, label, _ in web.JOB_TABS:
        assert EN(f"py.tab.{key}") == label
    assert EN("py.tab.favorites") == "Favorites"
    for spec in RUN_SPECS:
        assert EN(f"py.run.{spec.id}.label") == spec.label
        assert EN(f"py.run.{spec.id}.description") == spec.description
        assert EN(f"py.run.{spec.id}.verb") == RUN_VERBS[spec.id]
        assert all(_both(f"py.run.{spec.id}.{p}") for p in ("label", "description", "verb"))
    assert all(_both(f"py.month.{m}") for m in range(1, 13))


def test_spanish_labels_differ_from_english_where_words_are_translated():
    es = i18n.translator("es")
    assert es("py.status.packaged") == "Con documentos"
    assert es("py.stage.ghosted") == "Sin respuesta"
    assert es("py.mode.onsite") == "Presencial"
    assert web.source_label("greenhouse", es) == "Greenhouse"  # brand names stay
    assert web.source_label("manual", es) == "Agregada a mano"


def test_helpers_default_to_english_and_take_a_translator():
    assert web.reason_text("work_mode: x") == "Not a remote role. x"
    assert web.reason_text("work_mode: x", ESP) == "No es un rol remoto. x"
    assert web.reason_text("something else", ESP) == "something else"
    assert web.state_label("replied") == "In process"
    assert web.state_label("replied", ESP) == "En proceso"
    assert web.state_label(None, ESP) == "—"
    assert web.mode_label("hybrid", ESP) == "Híbrido"
    assert web.mode_label("weird") == "Weird"
    assert web.flag_label("no_salary", ESP) == "Sin salario publicado"
    assert web.flag_label("other", ESP) == "other"
    assert web.run_label("search", ESP) == "Buscar ofertas nuevas"
    assert web.run_verb("nope", ESP) == "Ejecutar" and web.run_verb("nope") == "Run"
    assert [s.label for s in web.localized_specs(ESP)][0] == "Buscar ofertas nuevas"
    assert RUN_SPECS[0].label == "Search for new jobs"


def test_dates_are_written_in_the_language():
    now = datetime.now(UTC)
    assert web.ago(now.isoformat(), ESP) == "hoy"
    assert web.ago((now - timedelta(days=1)).isoformat(), ESP) == "ayer"
    assert web.ago((now - timedelta(days=5)).isoformat(), ESP) == "hace 5 días"
    assert web.fmt_dt("2026-10-05T14:05:00+00:00") == "Oct 05, 2026 14:05"
    assert web.fmt_dt("2026-10-05T14:05:00+00:00", ESP) == "05 oct 2026 14:05"
    assert web.fmt_dt(86400, ESP) == "02 ene 1970 00:00"


def test_filter_chips_and_options_in_spanish():
    assert [c["label"] for c in web.active_filters("x", "lever", "remote", 1, 70, ESP)] == [
        "“x”", "Fuente: Lever", "Publicada: último 1 día", "Puntaje 70+", "Modalidad: Remoto",
    ]  # fmt: skip
    assert web.active_filters("", "", "", 3, None)[0]["label"] == "Posted: last 3 days"
    assert web.fresh_options(7, ESP)[2]["label"] == "últimos 7 días (tu regla)"
    assert web.score_options(None, 75, ESP)[-3]["label"] == "75+ (tu umbral)"
    assert web.score_options(None, 75)[-3]["label"] == "75+ (your threshold)"


def test_top_suggestions_follow_the_language(env):  # noqa: F811
    conn = env[1]
    for job_id in (1, 2, 3):
        applications.dismiss(conn, job_id, "location")
    (en,) = top.suggestions(conn)
    (es,) = top.suggestions(conn, ESP)
    assert en.startswith("You marked 3 postings") and "tighten *Where you can work*" in en
    assert es == (
        "Marcaste 3 ofertas como «ubicación o visa»: considera acotar *Dónde puedes trabajar*."
    )


# --- messages matched by their English text ------------------------------------------------------


def _fill(text: str) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: {"field": "title", "unit": "KB"}.get(m[1], "7"), text)


def test_every_error_and_check_message_localizes_and_english_round_trips():
    for key in PY_KEYS:
        if not key.startswith(("py.err.", "py.check.")):
            continue
        english = _fill(EN_CAT[key])
        assert localize_error(english, EN) == english if "py.err." in key else True
        if key.startswith("py.err."):
            expected = ES_CAT[key]
            for name, value in (("field", ESP("py.field.title")), ("unit", "KB")):
                expected = expected.replace("{" + name + "}", value)
            expected = re.sub(r"\{\w+\}", "7", expected)
            assert localize_error(english, ESP) == expected, key
        elif key.startswith("py.check.name."):
            assert localize_check_name(english, EN) == english
            assert localize_check_name(english, ESP) == re.sub(r"\{\w+\}", "7", ES_CAT[key])
        else:
            assert localize_check_detail(english, EN) == english
            assert localize_check_detail(english, ESP) == re.sub(r"\{\w+\}", "7", ES_CAT[key])


def test_the_messages_the_code_raises_are_translated():
    def message(call):
        with pytest.raises(Exception) as caught:  # noqa: PT011
            call()
        return str(caught.value)

    cases = [
        (lambda: postings.validate_manual({}), "falta el campo título"),
        (lambda: postings.validate_manual({"title": 1}), "el campo título debe ser texto"),
        (
            lambda: postings.validate_manual(
                {"title": "a", "company": "b", "description": "c", "salary_min": -1}
            ),
            "el campo salario mínimo no puede ser negativo",
        ),
        (lambda: fetch_url.public_addresses("127.0.0.1", 80), "esa dirección no es un sitio"),
        (lambda: latex.parse("% jh:item a\n"), "línea 1: '% jh:item' fuera de una sección"),
    ]
    for call, spanish in cases:
        english = message(call)
        assert localize_error(english, EN) == english
        assert localize_error(english, ESP).startswith(spanish), english
    assert localize_error("an unknown problem", ESP) == "an unknown problem"
    assert localize_error("a link is required", ESP) == "falta el enlace"


def test_check_details_keep_paths_and_translate_the_rest():
    assert localize_check_detail("3.12.4 (need >= 3.12)", ESP) == "3.12.4 (se necesita >= 3.12)"
    assert (
        localize_check_detail("/a/b.tex: compiled OK", ESP) == "/a/b.tex: compilado correctamente"
    )
    assert localize_check_detail("/a/b.tex not found (needed for scoring)", ESP).startswith(
        "no se encontró /a/b.tex"
    )
    assert localize_check_detail("THEMUSE_API_KEY set", ESP) == "THEMUSE_API_KEY definida"
    assert localize_check_name("themuse key", ESP) == "clave de themuse"
    assert localize_check_name("llm (claude_cli)", ESP) == "IA (claude_cli)"
    assert localize_check_name("master CV", ESP) == "CV maestro"
    assert localize_check_detail("some pydantic text", ESP) == "some pydantic text"


# --- rendered pages ----------------------------------------------------------------------------


def test_pages_render_the_backend_texts_in_spanish(env):  # noqa: F811
    client = env[0]
    run = client.get("/run", headers=ES).text
    assert "Armar documentos" in run and "Revisar tableros" in run  # the button verbs
    for english in ("Build packages", "Check boards", "Run everything"):
        assert english not in run
    dash = client.get("/dashboard", headers=ES).text
    assert "listos para revisar" in dash or "listo para revisar" in dash
    for english in ("ready to review", "waiting for AI scoring", "Free, no AI", "has no tailored"):
        assert english not in dash
    jobs = client.get("/jobs?status=all&min_score=70&fresh=7", headers=ES).text
    assert "Puntaje 70+" in jobs and "últimos 7 días" in jobs
    assert "Score 70+" not in jobs
    job = client.get("/jobs/2", headers=ES).text
    assert "No es un rol remoto" in job or "El título no es uno de los roles" in job
    assert "Title is not one of your target roles" not in job
    pipeline = client.get("/jobs/1", headers=ES).text
    assert not re.search(r"\bpy\.[a-z_]+\.", re.sub(r"<[^>]+>", " ", pipeline))


def test_error_pages_and_api_messages_follow_the_cookie(env):  # noqa: F811
    client = env[0]
    assert "Página no encontrada" in client.get("/nope", headers=ES).text
    assert "Page not found" in client.get("/nope", headers=HOST).text
    assert "Oferta no encontrada" in client.get("/jobs/999", headers=ES).text
    assert "No hay ninguna oferta con el id 999." in client.get("/jobs/999", headers=ES).text
    assert "Posting not found" in client.get("/jobs/999", headers=HOST).text
    json = {"url": ""}
    es = client.post("/api/postings/fetch", json=json, headers=ES).json()["error"]
    en = client.post("/api/postings/fetch", json=json, headers=HOST).json()["error"]
    assert (es, en) == ("falta el enlace", "a link is required")
    posted = client.post("/api/postings", json={"company": "x"}, headers=ES)
    assert posted.json()["error"] == "falta el campo título"
    saved = client.post("/api/files/letter", json={"content": " "}, headers=ES)
    assert saved.json()["error"] == "no se guarda un archivo vacío"
    fav = client.post("/api/jobs/999/favorite", json={"on": True}, headers=ES)
    assert fav.json()["error"] == "no hay ninguna oferta con el id 999"
    health = client.get("/api/health", headers=ES).json()
    assert {c["name"] for c in health} >= {"configuración"}
    assert any(c["detail"].endswith("es válido") for c in health)
