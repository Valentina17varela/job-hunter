"""Home, the strip, the shared macros, Applications and the error page in both languages."""

import re

import pytest

from jobhunter import applications as apps
from jobhunter import i18n
from test_web import env  # noqa: F401  (the populated-database fixture)

HOST = {"host": "testserver"}
ES = {"host": "testserver", "cookie": "jh_lang=es"}
EN_CAT, ES_CAT = i18n.catalog("en"), i18n.catalog("es")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def test_dynamic_key_families_exist_in_both_languages():
    keys = [f"dash.kind.{k}" for k in apps.INTERVIEW_KINDS]
    keys += [f"strip.{part}.{n}" for part in ("title", "unit") for n in (1, 2, 3, 4)]
    for key in keys:
        assert key in EN_CAT and key in ES_CAT, key


def test_the_fragment_has_the_same_keys_and_placeholders_in_both_languages():
    en = {k: v for k, v in EN_CAT.items() if k.split(".")[0] in ("dash", "strip", "board")}
    for key, text in en.items():
        assert set(PLACEHOLDER.findall(text)) == set(PLACEHOLDER.findall(ES_CAT[key])), key


@pytest.mark.parametrize("url", ["/dashboard", "/pipeline", "/jobs", "/missing-page"])
def test_pages_render_in_spanish_without_raw_keys(env, url):  # noqa: F811
    client = env[0]
    client.post("/api/jobs/1/stage", json={"stage": "interviewing"}, headers=HOST)
    client.post(
        "/api/jobs/1/interviews", headers=HOST,
        json={"kind": "system_design", "scheduled_at": "2026-10-22T09:30"},
    )  # fmt: skip
    html = client.get(url, headers=ES).text
    assert not re.search(r"\b(?:dash|strip|board|macro|pipe|err)\.[a-z_]+", html), url


def test_the_dashboard_speaks_spanish(env):  # noqa: F811
    html = env[0].get("/dashboard", headers=ES).text
    for text in (
        "Tu proceso",
        "Buscar vacantes nuevas",
        "Mejores ofertas",
        "Revisión del sistema",
        "Cientos de vacantes entran.",
    ):
        assert text in html, text
    for english in ("Your pipeline", "Search for new jobs", "System check", "Hundreds of postings"):
        assert english not in html, english


def test_pipeline_and_error_pages_speak_spanish(env):  # noqa: F811
    client = env[0]
    html = client.get("/pipeline", headers=ES).text
    ready = client.get("/pipeline?view=ready", headers=ES).text
    for text in ("Listas para postular", "Cerradas", "En curso"):
        assert text in html, text
    assert "Marcar como postulada" in ready
    for english in ("Ready to apply", "Mark as applied", "Nothing waiting"):
        assert english not in html and english not in ready, english
    missing = client.get("/jobs/999", headers=ES).text
    assert "Volver a Inicio" in missing and "Back to Home" not in missing


def test_english_is_unchanged(env):  # noqa: F811
    html = env[0].get("/dashboard", headers=HOST).text
    assert "Your pipeline" in html and "Hundreds of postings in." in html
