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


def test_study_lookups_with_one_query_as_with_a_search_per_study(anki_ops, col):
    """removed_chapter_notes_of and studies_imported_at find what Anki's tag search finds."""
    from lsi.pgn_field import pgn_to_field
    from lsi.pgn_split import CHAPTER_URL_RE

    def add(tags: str, url: str) -> int:
        note = col.new_note(col.models.by_name("AnkiChess"))
        note["PGN"] = pgn_to_field(f'[ChapterURL "https://lichess.org/study/{url}"]\n\n1. e4 *')
        note.tags = tags.split()
        col.add_note(note, col.decks.id("Default"))
        return note.id

    add("lichess::study::Removed1", "Removed1/Chapter1")
    add("lichess::study::Removed1", "Removed1/Gone0001")
    add("Lichess::Study::removed1::Lines", "Removed1/Gone0002")  # tag under it, other case
    add("lichess::study::Removed1x", "Removed1/Gone0003")  # another tag that starts the same
    add("lichess::study::Other001", "Removed1/Gone0004")  # its tag is another study's
    add("lichess::study::Other001 leech", "Other001/Gone0005")
    add("xlichess::study::Other001", "Other001/Gone0006")  # not a study tag
    chapters = {"Removed1": {"Chapter1"}, "Other001": set(), "Missing1": {"x"}}

    def one_study(study_id: str, ids: set[str]) -> list[int]:
        """The search per study (and a note read per note) that the query replaces."""
        removed = []
        for nid in col.find_notes(f'"tag:lichess::study::{study_id}"'):
            m = CHAPTER_URL_RE.search(" ".join(col.get_note(nid).fields))
            if m and m.group(1) == study_id and m.group(2) not in ids:
                removed.append(nid)
        return sorted(removed)

    together = anki_ops.removed_chapter_notes_of(col, chapters)
    for study_id, ids in chapters.items():
        assert together.get(study_id, []) == one_study(study_id, ids), study_id
    assert len(together["Removed1"]) == 2 and len(together["Other001"]) == 1

    imported = anki_ops.studies_imported_at(col)
    for study_id in ("Removed1", "Removed1x", "Other001", "Missing1"):
        assert imported.get(study_id.lower(), 0) == anki_ops.study_imported_at(col, study_id), study_id


def test_study_decks_in_collection_with_one_query(anki_ops, col):
    """study_decks_in_collection and linked_study_deck match per-study card searches."""
    from lsi.pgn_field import pgn_to_field

    def add(tags: str, deck_name: str, pgn: str = "1. e4 *") -> int:
        note = col.new_note(col.models.by_name("AnkiChess"))
        note["PGN"] = pgn_to_field(pgn)
        note.tags = tags.split()
        col.add_note(note, col.decks.id(deck_name))
        return note.id

    add("lichess::study::StudyOne", "Xadrez::Antigo::Táticas")
    add("Lichess::Study::studyone::Lines", "Xadrez::Novo::Linhas de abertura")
    nid_filtered = add("lichess::study::StudyOne", "Xadrez::Novo::Táticas")
    # Card temporarily in a filtered deck still counts at its home deck (odid)
    filtered_did = col.decks.id("Filtrado")
    cid = col.db.scalar("select id from cards where nid = ?", nid_filtered)
    col.db.execute("update cards set odid = did, did = ? where id = ?", filtered_did, cid)
    add("lichess::study::StudyTwo", "Xadrez::Curso::Aula 1::Partidas comentadas")
    add("xlichess::study::StudyTwo", "Outro")  # not a study tag

    by_study = anki_ops.study_decks_in_collection(col)
    for study_id in ("StudyOne", "StudyTwo", "Missing1"):
        assert by_study.get(study_id.lower()) == anki_ops.study_deck_in_collection(col, study_id), study_id
    assert by_study["studyone"] == "Xadrez::Novo"
    assert by_study["studytwo"] == "Xadrez::Curso::Aula 1"

    study_decks = {
        "StudyOne": "Xadrez::NaoExiste",  # deleted/uncreated: falls back to collection deck
        "StudyTwo": "Xadrez::Novo",  # exists in collection: kept
        "Missing1": "Xadrez::Lista::Aula 9",  # not imported yet: kept
    }
    for study_id in ("StudyOne", "StudyTwo", "Missing1"):
        assert anki_ops.linked_study_deck(col, study_id, study_decks, by_study) == anki_ops.linked_study_deck(
            col, study_id, study_decks
        )


def test_structure_side_with_existing_notes_snapshot(anki_ops, col):
    """structure_side with pre-fetched nids matches find_existing."""
    from lsi.pgn_field import pgn_to_field

    note = col.new_note(col.models.by_name("AnkiChess"))
    note["PGN"] = pgn_to_field('[AnkiChessId "structure/AbCdEfGh/Chap0001"]\n[Orientation "black"]\n\n*')
    col.add_note(note, col.decks.id("Default"))

    card = SimpleNamespace(dedupe_key="structure/AbCdEfGh/Chap0001")
    missing = SimpleNamespace(dedupe_key="structure/AbCdEfGh/Missing1")
    existing = anki_ops.ExistingNotes(col)
    assert anki_ops.structure_side(col, card, existing.find(card)) == anki_ops.structure_side(col, card) == "b"
    assert anki_ops.structure_side(col, missing, existing.find(missing)) is None


def test_has_expanded_tracks_variation_and_key_move_notes(anki_ops, col):
    """ExistingNotes knows which chapters have /var/ or /move/ cards without scanning PGNs."""
    from lsi.pgn_field import pgn_to_field

    def add(key: str) -> None:
        note = col.new_note(col.models.by_name("AnkiChess"))
        note["PGN"] = pgn_to_field(f'[AnkiChessId "{key}"]\n\n1. e4 *')
        col.add_note(note, col.decks.id("Default"))

    add("study/AbCdEfGh/WithVars/var/0123456789")
    add("study/AbCdEfGh/WithMove/move/12")
    add("study/AbCdEfGh/PlainOne")

    existing = anki_ops.ExistingNotes(col)
    with_vars = SimpleNamespace(dedupe_key="study/AbCdEfGh/WithVars")
    with_move = SimpleNamespace(dedupe_key="study/AbCdEfGh/WithMove")
    plain = SimpleNamespace(dedupe_key="study/AbCdEfGh/PlainOne")
    assert existing.has_expanded(with_vars, "var") and not existing.has_expanded(with_vars, "move")
    assert existing.has_expanded(with_move, "move") and not existing.has_expanded(with_move, "var")
    assert not existing.has_expanded(plain, "var") and not existing.has_expanded(plain, "move")


def test_import_chapters_with_many_nested_decks_keeps_undo_entry(anki_ops, col):
    """Creating/moving across >40 nested decks in one import must not overflow Anki's undo queue."""
    from lsi import decks
    from lsi.pgn_split import Chapter

    model = col.models.by_name("AnkiChess")
    rows = []
    for i in range(45):
        ch = Chapter(
            tags={
                "Event": f"Study {i}: Chapter 1",
                "ChapterURL": f"https://lichess.org/study/Stdy{i:04d}/Chap{i:04d}",
            },
            movetext="1. e4 e5 *",
        )
        placement = decks.Placement(f"Xadrez::Curso::Módulo {i // 5}::Aula {i}::Táticas", [])
        rows.append((ch, model, placement))

    stats = {}
    before_count = col.note_count()
    anki_ops.import_chapters(col, rows, False, True, stats, "Batch 45 nested decks")
    assert stats["created"] == 45
    assert col.note_count() == before_count + 45
    assert col.undo_status().undo == "Batch 45 nested decks"

    # Moving all 45 notes to 45 new target decks must also stay within Anki's undo queue
    moved_rows = [
        (ch, model, decks.Placement(f"Xadrez::Outro::Módulo {i // 5}::Aula {i}::Táticas", []))
        for i, (ch, _, _) in enumerate(rows)
    ]
    move_stats = {}
    anki_ops.import_chapters(col, moved_rows, True, True, move_stats, "Move 45 decks")
    assert move_stats["unchanged"] == 45
    assert col.undo_status().undo == "Move 45 decks"

    # Both operations undo cleanly
    col.undo()
    col.undo()
    assert col.note_count() == before_count
