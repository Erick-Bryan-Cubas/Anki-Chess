import copy
import sys
import types
from pathlib import Path

import pytest

# The add-on entry point requires Anki. The bundled template itself is plain Python.
if "lsi" not in sys.modules:
    pkg = types.ModuleType("lsi")
    pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "lichess_study_importer")]
    sys.modules["lsi"] = pkg

from lsi import template_install as ti  # noqa: E402

FORK = "_ankiChessFork1.4.0.js"
STOCKFISH = "_stockfish-18.0.5-asm.js"
OFFICIAL = "_ankiChess1.3.00.js"
PREVIEW = "_ankiChess1.3.00-preview-20261030120000.js"


def front(script):
    return f'''<script>window.USER_CONFIG = {{"flipBoard": true}};</script>
<script src="./{script}"></script>
<div id="chessRs-root"></div><custom-element>{{{{PGN}}}}</custom-element>'''


@pytest.fixture
def template(tmp_path, monkeypatch):
    shipped = tmp_path / "template"
    media = shipped / "collection.media"
    media.mkdir(parents=True)
    for name, contents in {"version.txt": "1.4.0", "Front.html": front(FORK),
                           "Back.html": "{{FrontSide}}", "style.css": ".card {}"}.items():
        (shipped / name).write_text(contents, encoding="utf-8")
    (media / FORK).write_bytes(b"AnkiChessMode")
    (media / STOCKFISH).write_bytes(b"stockfish")
    monkeypatch.setattr(ti, "TEMPLATE_DIR", shipped)
    return ti.bundled()


def test_the_bundled_template_has_all_card_assets(template):
    assert template.version == "1.4.0" and ti.is_fork(template.front)
    assert template.back == "{{FrontSide}}" and template.css == ".card {}"
    assert {file.name for file in template.media} == {FORK, STOCKFISH}
    next(file for file in template.media if file.name == STOCKFISH).unlink()
    with pytest.raises(OSError):
        ti.bundled()


def test_missing_template_in_a_source_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(ti, "TEMPLATE_DIR", tmp_path / "missing")
    assert ti.bundled() is None


@pytest.mark.parametrize("script", (OFFICIAL, PREVIEW, "_ankiChessFork1.3.9.js"))
def test_compatible_scripts_migrate_in_place(template, script):
    assert ti.update_script(front(script), template) == front(FORK)


@pytest.mark.parametrize("script", (FORK, "_ankiChessFork1.4.1.js", "_ankiChess1.2.23.js", "_ankiChess1.3.01.js"))
def test_current_newer_and_other_upstream_versions_are_preserved(template, script):
    assert ti.update_script(front(script), template) == front(script)


def test_migration_preserves_custom_templates_and_repairs_missing_media(tmp_path, template, anki_ops):
    media = tmp_path / "media"
    media.mkdir()
    legacy = {"id": 42, "name": "AnkiChess", "ankiChessVersion": "2.0", "css": ".custom {}",
              "tmpls": [{"ord": 0, "name": "Puzzle", "qfmt": front(PREVIEW), "afmt": "{{FrontSide}}"}]}
    models = {42: legacy, 43: {"id": 43, "tmpls": [{"qfmt": "{{Front}}", "afmt": "{{Back}}"}]}}
    mm = types.SimpleNamespace(all=lambda: list(models.values()), update_dict=lambda model: models.update({model["id"]: model}))
    col = types.SimpleNamespace(models=mm, media=types.SimpleNamespace(dir=lambda: str(media)))

    assert anki_ops.update_templates(col, template) == 1
    expected = copy.deepcopy(legacy)
    expected.pop("ankiChessVersion")
    expected["tmpls"][0]["qfmt"] = front(FORK)
    assert models[42] == expected
    assert models[43]["tmpls"][0]["qfmt"] == "{{Front}}"
    assert anki_ops.builds_structures(col, models[42])

    (media / STOCKFISH).unlink()
    assert anki_ops.update_templates(col, template) == 0
    assert (media / STOCKFISH).read_bytes() == b"stockfish"


def test_saving_config_preserves_other_settings_and_html(anki_ops):
    original = front(FORK)
    updated = anki_ops.set_template_config(original, {"hints": False, "theme": "</script>"})
    assert anki_ops.template_config(updated) == {"flipBoard": True, "hints": False, "theme": "</script>"}
    assert updated.count("</script>") == original.count("</script>")
    assert ti.script_of(updated) == FORK
    assert updated.splitlines()[-1] == original.splitlines()[-1]
