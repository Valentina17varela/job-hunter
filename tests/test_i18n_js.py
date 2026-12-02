"""The texts app.js builds: every key it uses exists in both languages (specs/27 §15)."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jobhunter import i18n
from jobhunter.web.app import create_app

SRC = Path(__file__).resolve().parents[1] / "src" / "jobhunter" / "web"
APP_JS = (SRC / "static" / "app.js").read_text(encoding="utf-8")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
USED = set(re.findall(r"""window\.t\(\s*['"](js\.app\.[\w.]+)['"]""", APP_JS))


def _fragment(lang: str) -> dict[str, str]:
    return json.loads((SRC / "i18n" / lang / "js_app.json").read_text(encoding="utf-8"))


def test_app_js_uses_only_window_t_with_literal_keys():
    assert USED
    assert not re.search(r"window\.t\(\s*[^'\s]", APP_JS.replace("window.t(dark", ""))


def test_every_key_app_js_uses_exists_in_both_languages_with_equal_placeholders():
    en, es = _fragment("en"), _fragment("es")
    assert en.keys() == es.keys()
    for key in USED:
        assert key in en or f"{key}.one" in en, key
    for key, text in en.items():
        assert text.strip() and es[key].strip(), key
        assert set(PLACEHOLDER.findall(text)) == set(PLACEHOLDER.findall(es[key])), key


def test_every_key_in_the_fragments_is_used():
    base = {re.sub(r"\.(one|other)$", "", k) for k in _fragment("en")}
    assert base - USED == set()


def test_plural_keys_come_in_pairs():
    en = _fragment("en")
    for key in en:
        if key.endswith(".one"):
            assert key[:-4] + ".other" in en


def test_the_catalog_merges_the_fragments():
    assert i18n.translate("js.app.undo", "es") == "Deshacer"
    assert i18n.translate("js.app.undo", "en") == "Undo"
    assert i18n.translate("js.app.top.score", "es", count=2) == "Calificar 2 reemplazos"


@pytest.fixture
def client(tmp_path):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(f"paths:\n  db: {tmp_path}/t.db\n  out: {tmp_path}/out\n")
    return TestClient(create_app(cfg, allowed_hosts={"testserver"}))


def test_the_spanish_page_embeds_the_spanish_app_strings(client):
    html = client.get("/", headers={"host": "testserver", "cookie": "jh_lang=es"}).text
    block = re.search(r'<script type="application/json" id="i18n">(.*?)</script>', html, re.S)
    strings = json.loads(block.group(1))
    assert strings["js.app.undo"] == "Deshacer"
    english = json.loads(
        re.search(
            r'<script type="application/json" id="i18n">(.*?)</script>',
            client.get("/", headers={"host": "testserver"}).text,
            re.S,
        ).group(1)
    )
    assert english["js.app.undo"] == "Undo"
