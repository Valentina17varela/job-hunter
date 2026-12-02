"""The setup conversation: parsers, saving, and what is asked next (specs/27 §13)."""

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from jobhunter import guide, guide_parse
from jobhunter.config import load_config
from jobhunter.db import connect
from jobhunter.web.app import create_app

HOST = {"host": "testserver"}


@pytest.fixture
def env(tmp_path):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        f"# my notes\npaths:\n  db: {tmp_path}/t.db\n  out: {tmp_path}/out\n"
        "fx_rates_to_usd:\n  EUR: 1.1\n"
    )
    client = TestClient(create_app(cfg, allowed_hosts={"testserver"}))
    return client, cfg, connect(tmp_path / "t.db")


def say(client, question, text):
    return client.post(
        "/api/guide/answer", json={"question": question, "text": text}, headers=HOST
    ).json()


# --- parsers ----------------------------------------------------------------------------------


def test_lists_are_split_trimmed_and_deduplicated():
    text = "Backend Engineer, platform engineer and Backend engineer;\nSRE"
    assert guide_parse.split_list(text) == [
        "Backend Engineer", "platform engineer", "SRE",
    ]  # fmt: skip


def test_titles_need_one_role_and_avoid_accepts_none():
    assert guide_parse.parse_titles("backend, platform").updates == {
        "search": {"titles_include": ["backend", "platform"]}
    }
    with pytest.raises(guide_parse.Unreadable):
        guide_parse.parse_titles("none")
    none = guide_parse.parse_avoid("none")
    assert none.updates == {"search": {"titles_exclude": []}} and none.empty


def test_seniority_and_mode_know_their_words_and_refuse_the_rest():
    assert guide_parse.parse_seniority("Senior or lead").updates["search"]["seniority"] == [
        "senior",
        "lead",
    ]
    assert guide_parse.parse_seniority("sr, jr").updates["search"]["seniority"] == [
        "senior",
        "junior",
    ]
    assert guide_parse.parse_mode("remote, on-site and hybrid").updates["search"]["work_mode"] == [
        "remote",
        "onsite",
        "hybrid",
    ]
    with pytest.raises(guide_parse.Unreadable):
        guide_parse.parse_seniority("staff")
    with pytest.raises(guide_parse.Unreadable):
        guide_parse.parse_mode("anywhere")


def test_places_are_kept_as_typed_and_fill_both_fields():
    got = guide_parse.parse_where("Colombia, Spain").updates["search"]
    assert got["locations_allowed"] == ["Colombia", "Spain"]
    assert got["eligibility"]["can_work_in"] == ["Colombia", "Spain"]


def test_languages_read_names_codes_and_levels():
    got = guide_parse.parse_languages("English C1, español nativo, pt b2").updates
    assert got["search"]["languages"] == {"en": "c1", "es": "native", "pt": "b2"}
    assert guide_parse.parse_languages("english (c1); spanish: native").updates["search"][
        "languages"
    ] == {"en": "c1", "es": "native"}
    shown = guide_parse.parse_languages("español nativo, english c1")
    assert [c["label"] for c in shown.chips] == ["Spanish native", "English C1"]
    assert [c["value"] for c in shown.chips] == ["es", "en"]
    assert shown.reply == "Got it! Spanish native, English C1."
    with pytest.raises(guide_parse.Unreadable, match="how well"):
        guide_parse.parse_languages("Spanish")  # a bare name is not split into name + level
    for bad in ("klingon c1", "english z9", ""):
        with pytest.raises(guide_parse.Unreadable):
            guide_parse.parse_languages(bad)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("4000 usd a month", 48000),
        ("$60k", 60000),
        ("60,000 per year", 60000),
        ("25 usd an hour", 52000),
        ("1000 a week", 52000),
        ("200 usd per day", 52000),
        ("3000 euros a month", 3000 * 1.1 * 12),
        ("3000 EUR monthly", 3000 * 1.1 * 12),
    ],
)
def test_pay_is_annualised_in_usd(text, expected):
    got = guide_parse.parse_pay(text, {"EUR": 1.1})
    assert got.updates == {"search": {"salary": {"min_usd": round(expected)}}}
    assert "USD a year" in got.reply


def test_pay_shows_its_arithmetic_and_refuses_what_it_cannot_convert():
    assert "4 000 × 12 = 48 000" in guide_parse.parse_pay("4000 usd a month", {}).reply
    with pytest.raises(guide_parse.Unreadable, match="COP"):
        guide_parse.parse_pay("5000000 cop a month", {})
    with pytest.raises(guide_parse.Unreadable):
        guide_parse.parse_pay("a lot", {})


def test_context_is_kept_exactly_and_capped():
    assert guide_parse.parse_context("  I live in Medellín.  ").updates == {
        "scoring": {"candidate_context": "I live in Medellín."}
    }
    with pytest.raises(guide_parse.Unreadable):
        guide_parse.parse_context("x" * 2001)


# --- the conversation through the app ---------------------------------------------------------


def test_an_answer_is_saved_keeps_comments_and_asks_the_next_question(env):
    client, cfg, _ = env
    r = say(client, "titles", "backend engineer, platform engineer")
    assert r["ok"] and [c["label"] for c in r["chips"]] == ["backend engineer", "platform engineer"]
    assert r["next"]["key"] == "avoid" and r["reply"].startswith("Got it")
    text = cfg.read_text()
    assert "# my notes" in text and (cfg.parent / "config.yaml.bak").exists()
    assert load_config(cfg).search.titles_include == ["backend engineer", "platform engineer"]


def test_an_unreadable_answer_saves_nothing(env):
    client, cfg, _ = env
    before = cfg.read_bytes()
    r = say(client, "titles", "none")
    assert not r["ok"] and r["example"] and r["reason"]
    assert say(client, "mode", "anywhere")["ok"] is False
    assert say(client, "nope", "x")["ok"] is False
    assert cfg.read_bytes() == before


def test_languages_replace_the_mapping_whole(env):
    client, cfg, _ = env
    say(client, "languages", "english c1, spanish native")
    say(client, "languages", "english c2")
    assert load_config(cfg).search.languages == {"en": "c2"}


def test_pay_uses_the_configured_rates(env):
    client, cfg, _ = env
    r = say(client, "pay", "3000 eur a month")
    assert r["ok"] and load_config(cfg).search.salary.min_usd == 39600
    assert say(client, "pay", "100 cop a day")["ok"] is False


def test_a_chip_can_be_removed_but_the_last_role_stays(env):
    client, cfg, _ = env
    say(client, "titles", "backend, platform")
    r = client.post(
        "/api/guide/chip", json={"question": "titles", "remove": "platform"}, headers=HOST
    ).json()
    assert r["ok"] and load_config(cfg).search.titles_include == ["backend"]
    r = client.post(
        "/api/guide/chip", json={"question": "titles", "remove": "backend"}, headers=HOST
    ).json()
    assert not r["ok"] and load_config(cfg).search.titles_include == ["backend"]
    say(client, "mode", "on-site, hybrid")
    client.post("/api/guide/chip", json={"question": "mode", "remove": "onsite"}, headers=HOST)
    assert load_config(cfg).search.work_mode == ["hybrid"]


def test_skipping_moves_on_does_not_write_and_the_roles_cannot_be_skipped(env):
    client, cfg, conn = env
    before = cfg.read_bytes()
    assert (
        client.post("/api/guide/skip", json={"question": "titles"}, headers=HOST).json()["ok"]
        is False
    )
    say(client, "titles", "backend")
    r = client.post("/api/guide/skip", json={"question": "avoid"}, headers=HOST).json()
    assert r["ok"] and r["next"]["key"] == "seniority"
    assert guide.skipped(conn) == ["avoid"]
    assert "avoid" not in [q.key for q in guide.pending(conn, load_config(cfg))]
    assert cfg.read_bytes() != before  # only the roles answer wrote anything
    assert client.post("/api/guide/resume", json={}, headers=HOST).json()["next"]["key"] == "avoid"


def test_the_round_ends_when_nothing_is_left_and_the_stage_goes_back_to_normal(env):
    client, cfg, conn = env
    say(client, "titles", "backend")
    for q in guide.QUESTIONS[1:]:
        client.post("/api/guide/skip", json={"question": q.key}, headers=HOST)
    assert guide.get_state(conn, "guide_active") is False
    html = client.get("/", headers=HOST).text
    assert 'data-mode="menu"' in html and 'id="answer"' not in html


def test_pending_is_derived_from_the_config_so_manual_edits_count(env):
    client, cfg, conn = env
    config = load_config(cfg)
    assert [q.key for q in guide.pending(conn, config)][:2] == ["titles", "avoid"]
    cfg.write_text(cfg.read_text() + "search:\n  titles_include: [x]\n  seniority: [senior]\n")
    keys = [q.key for q in guide.pending(conn, load_config(cfg))]
    assert "titles" not in keys and "seniority" not in keys
    assert yaml.safe_load(cfg.read_text())["search"]["seniority"] == ["senior"]


def test_a_person_with_roles_already_set_only_gets_the_cv_question(env):
    client, cfg, conn = env
    cfg.write_text(cfg.read_text() + "search:\n  titles_include: [x]\n")
    html = client.get("/", headers=HOST).text
    assert 'data-kind="cv"' in html and "Which roles do you want?" not in html


def test_the_script_maps_the_four_moods_to_clips_and_the_endpoints_reject_foreign_hosts(env):
    client, *_ = env
    js = client.get("/static/seeker.js", headers=HOST).text
    for clip in ("'talk'", "'notes'", "'celebrate'", "'confused'"):
        assert f"play({clip}" in js
    bad = client.post("/api/guide/answer", json={"question": "titles", "text": "x"},
                      headers={"host": "evil.example"})  # fmt: skip
    assert bad.status_code in (400, 403)
    assert client.post("/api/guide/oops", json={}, headers=HOST).status_code == 400


def test_the_long_hello_is_only_for_the_first_visit_and_then_follows_the_flow(env):
    client, cfg, _ = env
    first = client.get("/", headers=HOST).text
    assert "I&#39;m Seeker, and I&#39;ll help you with your job hunt" in first
    assert "Which roles do you want?" in first
    again = client.get("/", headers=HOST).text
    assert "help you with your job hunt" not in again
    assert "Welcome back, Hunter! Let&#39;s pick up where we left off." in again
    say(client, "titles", "backend")
    for q in guide.QUESTIONS[1:]:
        client.post("/api/guide/skip", json={"question": q.key}, headers=HOST)
    cv = client.get("/", headers=HOST).text  # roles done, CV still missing
    assert "That&#39;s the search side done, Hunter!" in cv and "Now I need your CV." in cv
    assert "help you with your job hunt" not in cv


# --- the CV step (spec 27 §14) ----------------------------------------------------------------

GOOD_CV = (Path(__file__).parents[1] / "config" / "cv.example.tex").read_text()


@pytest.fixture
def cv_env(tmp_path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cv = tmp_path / "cv" / "master.tex"
    cfg.write_text(
        f"paths:\n  db: {tmp_path}/t.db\n  out: {tmp_path}/out\n  cv_master: {cv}\n"
        "search:\n  titles_include: [backend]\n"
    )
    calls = []

    def fake_compile(path, engine, timeout):
        calls.append(path)
        return True, "ok"

    monkeypatch.setattr("jobhunter.doctor.compile_tex", fake_compile)
    client = TestClient(create_app(cfg, allowed_hosts={"testserver"}))
    return client, cfg, cv, calls


def cv_post(client, action, **body):
    return client.post(f"/api/guide/{action}", json=body, headers=HOST).json()


def test_a_valid_cv_is_saved_and_setup_is_done(cv_env):
    client, cfg, cv, _ = cv_env
    r = cv_post(client, "cv", content=GOOD_CV)
    assert r["ok"] and r["sections"] >= 1 and "entries" in r and isinstance(r["warnings"], list)
    assert cv.read_text().startswith(GOOD_CV.splitlines()[0])
    assert guide.setup_status(load_config(cfg)).done
    html = client.get("/", headers=HOST).text
    assert 'data-setup="done"' in html and 'data-kind="cv"' not in html


def test_a_broken_cv_names_the_line_and_writes_nothing(cv_env):
    client, _, cv, _ = cv_env
    broken = "\\begin{document}\n% jh:item orphan\nsome text\n"
    r = cv_post(client, "cv", content=broken)
    assert not r["ok"] and "Line 2" in r["reason"] and not cv.exists()
    assert not cv_post(client, "cv", content="   ")["ok"]
    assert not cv_post(client, "cv", content="x" * (512 * 1024 + 1))["ok"]
    assert not cv.exists()


def test_plain_latex_gets_a_reviewable_proposal_that_is_not_saved(cv_env):
    client, _, cv, _ = cv_env
    plain = "\n".join(
        ["\\begin{document}", "\\section{Skills}", "\\begin{itemize}", "\\item Python and Go"]
        + ["\\end{itemize}", "\\end{document}", ""]
    )
    r = cv_post(client, "cv", content=plain)
    assert not r["ok"] and r["markers"] is False and not cv.exists()
    proposal = cv_post(client, "cvpropose", content=plain)
    assert proposal["ok"] and "% jh:" in proposal["content"] and not cv.exists()
    assert cv_post(client, "cv", content=proposal["content"])["ok"]


def test_contact_details_warn_after_saving_and_the_cv_is_kept(cv_env):
    client, _, cv, _ = cv_env
    with_phone = GOOD_CV.replace(
        "% jh:endsection", "Call +57 300 123 4567 or me@example.com\n% jh:endsection", 1
    )
    r = cv_post(client, "cv", content=with_phone)
    assert r["ok"] and r["warnings"] and cv.exists()


def test_the_compile_result_is_reported_and_never_undoes_the_save(cv_env, monkeypatch):
    client, _, cv, calls = cv_env
    cv_post(client, "cv", content=GOOD_CV)
    assert cv_post(client, "cvcompile") == {"ok": True, "detail": "ok"} and calls
    monkeypatch.setattr("jobhunter.doctor.compile_tex", lambda *a: (False, "! Undefined control"))
    assert cv_post(client, "cvcompile") == {"ok": False, "detail": "! Undefined control"}

    def missing(*_args):
        raise FileNotFoundError("xelatex")

    monkeypatch.setattr("jobhunter.doctor.compile_tex", missing)
    r = cv_post(client, "cvcompile")
    assert r["ok"] is False and "xelatex" in r["detail"] and cv.exists()


def test_without_a_cv_i_do_not_have_one_skips_it_and_a_valid_cv_is_never_asked(cv_env):
    client, cfg, cv, _ = cv_env
    before = cfg.read_bytes()
    r = client.post("/api/guide/skip", json={"question": "cv"}, headers=HOST).json()
    assert r["ok"] and cfg.read_bytes() == before and not cv.exists()
    cv.parent.mkdir(parents=True)
    cv.write_text(GOOD_CV)
    assert "cv" not in [
        q.key for q in guide.pending(connect(cfg.parent / "t.db"), load_config(cfg))
    ]


def test_the_last_answer_leads_to_the_cv_question_in_the_same_round(env):
    client, cfg, _ = env
    say(client, "titles", "backend")
    for q in guide.QUESTIONS[1:-2]:
        client.post("/api/guide/skip", json={"question": q.key}, headers=HOST)
    r = say(client, "context", "I live in Medellín")
    assert r["ok"] and r["next"]["key"] == "cv" and r["next"]["kind"] == "cv"
    assert say(client, "cv", "x")["ok"] is False  # the CV is not answered with a sentence
