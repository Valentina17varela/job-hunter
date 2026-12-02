"""The main pages in Spanish: job, matches, documents, actions, settings and the shared dialogs
and dock (specs/27 §15)."""

import re

from jobhunter import applications, i18n, top
from jobhunter.web.runner import RUN_SPECS
from test_web import env  # noqa: F401  (a populated database, shared with the web tests)

HOST = {"host": "testserver"}
ES = {**HOST, "cookie": "jh_lang=es"}
EN_CAT = i18n.catalog("en")
ES_CAT = i18n.catalog("es")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
PREFIXES = ("job.", "jobs.", "pkg.", "run.", "set.", "add.", "nfm.", "base.")
MINE = {k for k in EN_CAT if k.startswith(PREFIXES)}


def _visible(html: str) -> str:
    return re.sub(r"<script.*?</script>", "", html, flags=re.S)


def test_the_fragment_has_the_same_keys_and_placeholders_in_both_languages():
    assert MINE and ES_CAT.keys() >= MINE
    for key in MINE:
        assert set(PLACEHOLDER.findall(EN_CAT[key])) == set(PLACEHOLDER.findall(ES_CAT[key])), key
        assert (
            ES_CAT[key] != EN_CAT[key]
            or key.startswith(("job.manual", "pkg.cv"))
            or len(EN_CAT[key]) < 12
        ), key


def test_keys_built_from_a_name_exist_for_every_name_in_both_languages():
    keys = [f"job.kind.{k}" for k in applications.INTERVIEW_KINDS]
    keys += [f"job.outcome.{o}" for o in applications.INTERVIEW_OUTCOMES]
    keys += [f"nfm.reason.{r}" for r in top.REASONS]
    keys += [f"set.sen.{s}" for s in ("junior", "mid", "senior", "lead")]
    keys += [f"jobs.sort.{s}" for s in ("score", "recent", "company", "favorites")]
    keys += [f"run.status.{s}" for s in ("ok", "failed", "running")]
    keys += [
        f"run.group.{g}" for g in ("search", "score", "package", "all", "single", "maintenance")
    ]
    for spec in RUN_SPECS:
        keys += [f"run.spec.{spec.id}.label", f"run.spec.{spec.id}.desc"]
    for key in keys:
        assert key in EN_CAT and key in ES_CAT, key


def test_the_english_texts_are_the_ones_the_code_had():
    for spec in RUN_SPECS:
        assert EN_CAT[f"run.spec.{spec.id}.label"] == spec.label
        assert EN_CAT[f"run.spec.{spec.id}.desc"] == spec.description
    for key, text in top.REASONS.items():
        assert EN_CAT[f"nfm.reason.{key}"] == text
    for kind in applications.INTERVIEW_KINDS:
        assert EN_CAT[f"job.kind.{kind}"] == kind.replace("_", " ").capitalize()
    for outcome in applications.INTERVIEW_OUTCOMES:
        assert EN_CAT[f"job.outcome.{outcome}"] == outcome.capitalize()


def test_plural_forms_come_in_pairs():
    for key in MINE:
        if key.endswith(".one"):
            assert f"{key[:-4]}.other" in EN_CAT and f"{key[:-4]}.other" in ES_CAT, key


PAGES = ("/jobs", "/jobs?status=all", "/jobs/1", "/jobs/2", "/jobs/3", "/packages", "/run",
         "/settings")  # fmt: skip

ENGLISH = (
    "Add a posting by hand", "Fetch details", "Posting text", "Why it matches",
    "Application package", "Your application", "Save notes", "Add interview", "Mark as applied",
    "Build package", "More filters", "Search title or company", "Showing only", "Best score",
    "Recent actions", "More tools", "Preview only", "Only some postings", "uses AI",
    "What you're looking for", "Roles you want", "Save &amp; re-filter", "Save list",
    "Find their job boards", "System check", "Refresh page", "Working…", "Check &amp; compile",
    "Cover letter template", "Nothing run since", "Where you can work", "Letter tone",
    "Flag it and keep it", "Not for me", "Reason", "Cancel",
)  # fmt: skip


def test_the_main_pages_render_in_spanish_with_no_key_and_no_english_left(env):  # noqa: F811
    client = env[0]
    assert (
        client.post("/api/jobs/3/stage", json={"stage": "applied"}, headers=HOST).status_code == 200
    )
    seen = ""
    for path in PAGES:
        res = client.get(path, headers=ES)
        assert res.status_code == 200, path
        text = _visible(res.text)
        seen += text
        assert not re.search(r">(?:job|jobs|pkg|run|set|add|nfm|base)\.[a-z_.\-]+<", text), path
        for key in MINE:
            assert f'"{key}"' not in text and f">{key}<" not in text, (path, key)
        leftover = [s for s in ENGLISH if re.search(rf"(?<!\w){re.escape(s)}(?!\w)", text)]
        assert not leftover, (path, leftover)
    for spanish in (
        "Agregar una oferta a mano", "Por qué encaja", "Documentos de la postulación",
        "Tu postulación", "Guardar notas", "Aún no hay entrevistas", "Agregar entrevista",
        "Marcar como postulada",
        "Más filtros", "Acciones recientes", "Más herramientas", "Solo vista previa",
        "Solo algunas ofertas", "Lo que buscas", "Roles que quieres",
        "Guardar y volver a filtrar",
        "Guardar lista", "Encontrar sus tableros de empleo", "Revisión del sistema",
        "Actualizar página", "Trabajando…", "Plantilla de la carta de presentación",
        "Dónde puedes trabajar", "Tono de la carta", "Marcarla y conservarla", "No es para mí",
        "Revisar y compilar", "Cancelar", "Motivo",
    ):  # fmt: skip
        assert spanish in seen, spanish


def test_english_stays_byte_identical_for_the_texts_with_markup_and_apostrophes(env):  # noqa: F811
    html = env[0].get("/settings", headers=HOST).text
    assert "What you're looking for</h2>" in html
    assert "AI &amp; documents</h2>" in html
    assert "<b>Save &amp; re-filter</b> applies them" in html
    assert "Letter and CV follow the posting&#39;s language" in html
    job = env[0].get("/jobs/3", headers=HOST).text
    assert "Confirm on the company's site before you apply." in job or "Passes" in job
    assert "this is the AI's fit score" not in job.lower()


def test_the_plural_and_markup_texts_use_the_language_of_the_request(env):  # noqa: F811
    client = env[0]
    es = client.get("/jobs", headers=ES).text
    assert re.search(r"<b>[\d,]+</b> mejores? ofertas? de <b>[\d,]+</b>", es)
    assert "ordenadas según qué tan bien encajan con tu CV" in es
    job = client.get("/jobs/2", headers=ES).text
    assert "Aún sin puntuar" in job or "Sin puntuar" in job
