"""
ExistingNotes finds, with two searches for a whole list of cards, the notes find_existing
finds with one or two searches per card. On a real collection: needs the anki package
(skipped without it).
"""

import os
import sys
import tempfile
import types
from types import SimpleNamespace

import pytest

pytest.importorskip("anki.collection")

from anki.collection import Collection  # noqa: E402

HERE = os.path.dirname(__file__)
ADDON_DIR = os.path.join(HERE, "..", "lichess_study_importer")

# Load the add-on modules as a package without running __init__ (it needs aqt)
if "lsi" not in sys.modules:
    pkg = types.ModuleType("lsi")
    pkg.__path__ = [ADDON_DIR]
    sys.modules["lsi"] = pkg

ID = "study/AbCdEfGh/IjKlMnOp"


def _model(col, name, fields):
    mm = col.models
    m = mm.new(name)
    for field in fields:
        mm.add_field(m, mm.new_field(field))
    t = mm.new_template("Card 1")
    t["qfmt"], t["afmt"] = "{{%s}}" % fields[0], "{{FrontSide}}"
    mm.add_template(m, t)
    mm.add(m)
    return mm.by_name(name)


@pytest.fixture
def col(anki_ops):
    from lsi.pgn_field import pgn_to_field

    folder = tempfile.mkdtemp(prefix="ankichess-existing-")
    col = Collection(os.path.join(folder, "collection.anki2"))
    chess = _model(col, "AnkiChess", ["PGN", "textField"])
    lower = _model(col, "Other chess", ["pgn", "notes"])  # field names ignore case
    basic = col.models.by_name("Basic")

    def add(model, **fields):
        note = col.new_note(model)
        for name, value in fields.items():
            note[name] = value
        col.add_note(note, col.decks.id("Default"))
        return note.id

    pgn = lambda *tags: pgn_to_field("\n".join(tags) + "\n\n1. e4 e5 *\n")  # noqa: E731
    col.ids = {
        "exact": add(chess, PGN=pgn(f'[AnkiChessId "{ID}"]')),
        "other case": add(lower, pgn=pgn('[ANKICHESSID "STUDY/abcdefgh/ijklmnop"]')),
        "two ids": add(chess, PGN=pgn('[AnkiChessId "pgn/0123456789ab"]', '[AnkiChessId "puzzle/X1y2Z"]')),
        "longer id": add(chess, PGN=pgn('[AnkiChessId "study/AbCdEfGh/IjKlMnOpQ"]')),
        "legacy": add(chess, PGN=pgn('[ChapterURL "https://lichess.org/study/Legacy01/Chapter1"]')),
        "legacy twice": add(lower, pgn=pgn('[Site "https://lichess.org/study/Legacy01/Chapter1"]')),
        "wildcards": add(chess, PGN=pgn('[AnkiChessId "book/a_b*c"]')),
        "id outside the PGN": add(chess, PGN=pgn('[Event "x"]'), textField='[AnkiChessId "study/InText01/Chapter1"]'),
        "not chess": add(basic, Front='[AnkiChessId "study/InBasic1/Chapter1"]', Back=""),
        "empty": add(chess, PGN=""),
    }
    yield col
    col.close()


KEYS = [
    ID,
    ID.lower(),  # Anki's search ignores case
    "pgn/0123456789ab",
    "puzzle/X1y2Z",
    "study/AbCdEfGh/IjKlMnO",  # a prefix of an id is another card
    "study/Legacy01/Chapter1",  # notes from before the id: by the key in their PGN
    "Legacy01",
    "book/a_b*c",
    "book/aXbYc",  # "_" and "*" are no wildcards
    "study/InText01/Chapter1",
    "study/InBasic1/Chapter1",
    "study/Missing1/Chapter1",
    None,
    "",
]


@pytest.mark.parametrize("key", KEYS)
def test_finds_what_find_existing_finds(anki_ops, col, key):
    card = SimpleNamespace(dedupe_key=key)
    assert anki_ops.ExistingNotes(col).find(card) == sorted(anki_ops.find_existing(col, card))


def test_finds_by_id_then_by_key(anki_ops, col):
    existing = anki_ops.ExistingNotes(col)
    find = lambda key: existing.find(SimpleNamespace(dedupe_key=key))  # noqa: E731
    assert find(ID) == sorted([col.ids["exact"], col.ids["other case"]])
    assert find("puzzle/X1y2Z") == [col.ids["two ids"]]
    assert find("study/Legacy01/Chapter1") == sorted([col.ids["legacy"], col.ids["legacy twice"]])
    assert find("study/InBasic1/Chapter1") == []


def test_statuses_of_cards_as_one_by_one(anki_ops, col, monkeypatch):
    monkeypatch.setattr(anki_ops, "note_fields", lambda card, strip_anno: card.fields)
    cards = [
        SimpleNamespace(dedupe_key=ID, fields=[col.get_note(col.ids["exact"])["PGN"], ""]),
        SimpleNamespace(dedupe_key="puzzle/X1y2Z", fields=["changed", ""]),
        SimpleNamespace(dedupe_key="study/Missing1/Chapter1", fields=["", ""]),
    ]
    one_by_one = [anki_ops.card_status(col, card, True) for card in cards]
    together = anki_ops.card_statuses(col, cards, True)
    assert [s for s, _ in together] == [s for s, _ in one_by_one] == ["changed", "changed", "new"]
    assert [sorted(n) for _, n in together] == [sorted(n) for _, n in one_by_one]


def test_imported_study_title_decodes_pgn_and_html_escapes(anki_ops, col):
    from lsi.pgn_field import pgn_to_field
    from lsi.pgn_split import escape_tag_value

    title = '"Lances inocentes" & plano \\ defesa'
    note = col.new_note(col.models.by_name("AnkiChess"))
    note["PGN"] = pgn_to_field(f'[StudyName "{escape_tag_value(title)}"]\n\n1. e4 *')
    note.add_tag("lichess::study::AbCdEfGh")
    col.add_note(note, col.decks.id("Default"))

    assert anki_ops.imported_studies(col) == [("AbCdEfGh", title, 1)]
