"""The setup conversation: parsers, saving, and what is asked next (specs/27 §13)."""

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
    assert shown.chips == ["Spanish native", "English C1"]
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
    assert r["ok"] and r["chips"] == ["backend engineer", "platform engineer"]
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
    client.post("/api/guide/chip", json={"question": "mode", "remove": "on-site"}, headers=HOST)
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


def test_a_person_with_roles_already_set_does_not_get_the_questions(env):
    client, cfg, conn = env
    cfg.write_text(cfg.read_text() + "search:\n  titles_include: [x]\n")
    assert 'id="answer"' not in client.get("/", headers=HOST).text


def test_the_script_maps_the_four_moods_to_clips_and_the_endpoints_reject_foreign_hosts(env):
    client, *_ = env
    js = client.get("/static/seeker.js", headers=HOST).text
    for clip in ("'talk'", "'notes'", "'celebrate'", "'confused'"):
        assert f"play({clip}" in js
    bad = client.post("/api/guide/answer", json={"question": "titles", "text": "x"},
                      headers={"host": "evil.example"})  # fmt: skip
    assert bad.status_code in (400, 403)
    assert client.post("/api/guide/oops", json={}, headers=HOST).status_code == 400
