"""Work-rights and language gates (specs/26 §2.1)."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from jobhunter import config_edit
from jobhunter.config import SearchConfig
from jobhunter.filters import JobFilter
from jobhunter.gates import find_languages
from jobhunter.models import Job

NOW = datetime(2026, 10, 9, tzinfo=UTC)
RIGHTS = {"can_work_in": ["Colombia", "LATAM"]}


def job(description: str, **kw) -> Job:
    base = dict(
        source="greenhouse", external_id="1", company="Acme", title="Backend Engineer",
        location="Remote", remote="remote", description=description, url="u", posted_at=None,
    )  # fmt: skip
    return Job(**(base | kw))


def verdict(description: str, **search):
    return JobFilter(SearchConfig(work_mode=[], **search)).evaluate(job(description), NOW)


def eligibility(description: str, mode: str = "flag", **extra):
    return verdict(description, eligibility={"mode": mode, **RIGHTS, **extra})


# --- eligibility -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "You must be a US citizen to apply.",
        "U.S. citizenship is required for this role.",
        "Must be authorized to work in the United States.",
        "Active TS/SCI security clearance required.",
    ],
)
def test_requirement_outside_your_rights_is_rejected_in_reject_mode(text):
    result = eligibility(text, "reject")
    assert not result.passed and result.reason.startswith("eligibility:")
    assert text.rstrip(".") in result.reason  # the quoted sentence is the evidence


def test_flag_mode_keeps_the_posting_and_quotes_the_sentence():
    result = eligibility("Must be authorized to work in the US.")
    assert result.passed and result.flags == ["eligibility"]
    assert "authorized to work in the US" in result.notes["eligibility"][0]


def test_a_country_you_can_work_in_passes():
    assert not eligibility("Candidates must be authorized to work in Colombia.").flags
    assert not eligibility("Must be a resident of Brazil.").flags  # LATAM covers Brazil


def test_open_to_your_country_next_to_a_restriction_passes():
    assert not eligibility("Open to candidates in Colombia or the US only.", "reject").flags


def test_silence_produces_no_finding_and_is_never_called_eligible():
    result = eligibility("We build things with Python and AWS.", "reject")
    assert result.passed and not result.flags and not result.notes


def test_negations_and_boilerplate_are_not_requirements():
    for text in (
        "We do not require citizenship.",
        "We hire regardless of citizenship status.",
        "As an equal opportunity employer we do not discriminate by citizenship.",
    ):
        assert not eligibility(text, "reject").flags, text


def test_a_rule_without_a_country_is_only_ever_a_flag():
    result = eligibility("Permanent residency is required.", "reject")
    assert result.passed and result.flags == ["eligibility"]


def test_clearance_is_fine_when_you_hold_one():
    assert not eligibility("Security clearance required.", "reject", clearance=True).flags


def test_gate_is_off_without_work_rights_and_manual_postings_skip_it():
    assert not verdict("Must be a US citizen.").flags
    manual = job("Must be a US citizen.", source="manual")
    cfg = SearchConfig(work_mode=[], eligibility={"mode": "reject", **RIGHTS})
    assert JobFilter(cfg).evaluate(manual, NOW).passed


# --- languages ---------------------------------------------------------------------------

LANGS = {"es": "native", "en": "b2"}


def languages(description: str, mode: str = "flag"):
    return verdict(description, languages=LANGS, language_mode=mode)


def test_a_language_you_do_not_list_is_rejected_in_reject_mode_and_flagged_otherwise():
    assert languages("Fluent Polish required.", "reject").reason.startswith("language:")
    flagged = languages("Fluent Polish required.")
    assert flagged.passed and flagged.flags == ["language"]


def test_a_higher_bar_than_yours_is_only_a_flag_with_both_sides_quoted():
    result = languages("Fluent English required.", "reject")
    assert result.passed and result.flags == ["language"]
    note = result.notes["language"][0]
    assert "fluent English" in note and "B2" in note


def test_levels_at_or_below_yours_pass():
    for text in (
        "Conversational English is enough.",
        "Business level English.",
        "Native Spanish speaker.",
        "English (B2) required.",
    ):
        assert not languages(text).flags, text


def test_optional_languages_and_the_ads_own_language_do_not_count():
    assert not languages("German is a plus.", "reject").flags
    assert not languages("Wir suchen einen Backend Engineer. Python und AWS.").flags


def test_unknown_phrasing_and_empty_table_do_nothing():
    assert not verdict("Fluent Polish required.").flags  # gate off without a language table


def test_language_finder_reads_cefr_and_qualifiers():
    found = {
        (r.code, r.bar) for r in find_languages("Excellent written and spoken German. English C1.")
    }
    assert found == {("de", 5), ("en", 5)}


# --- config ------------------------------------------------------------------------------


def test_languages_are_validated_and_normalised():
    assert SearchConfig(languages={"ES": "Native", "en": "B2"}).languages == {
        "es": "native", "en": "b2",
    }  # fmt: skip
    with pytest.raises(ValidationError):
        SearchConfig(languages={"xx": "b2"})
    with pytest.raises(ValidationError):
        SearchConfig(languages={"en": "fluent"})


def test_removing_a_language_from_the_ui_actually_removes_it(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("search:\n  languages:\n    es: native\n    en: b2\n", encoding="utf-8")
    config_edit.save_updates(path, {"search": {"languages": {"es": "native"}}})
    assert SearchConfig(**__import__("yaml").safe_load(path.read_text())["search"]).languages == {
        "es": "native"
    }


def test_existing_configs_without_the_new_keys_filter_exactly_as_before():
    cfg = SearchConfig(work_mode=[])
    result = JobFilter(cfg).evaluate(job("Must be a US citizen. Fluent Polish required."), NOW)
    assert result.passed and not result.flags and not result.notes
