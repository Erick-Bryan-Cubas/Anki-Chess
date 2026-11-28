"""
Benchmarks of the add-on against a real Anki collection, built once per session.

They need the `anki` package (the same version as the supported Anki) and
pytest-benchmark, which the unit tests don't install: without them the folder is
skipped. Run them with `npm run test:addon:perf`.
"""

import os
import random
import string
import sys
import tempfile
import types

import pytest

pytest.importorskip("anki.collection")
pytest.importorskip("pytest_benchmark")

from anki.collection import AddNoteRequest, Collection  # noqa: E402

HERE = os.path.dirname(__file__)
ADDON_DIR = os.path.join(HERE, "..", "..", "lichess_study_importer")

# Load the add-on modules as a package without running __init__ (it needs aqt)
if "lsi" not in sys.modules:
    pkg = types.ModuleType("lsi")
    pkg.__path__ = [ADDON_DIR]
    sys.modules["lsi"] = pkg

# Collection size: the chess notes of someone who syncs puzzles and imports studies
CHESS_NOTES = int(os.environ.get("PERF_CHESS_NOTES", "20000"))
OTHER_NOTES = int(os.environ.get("PERF_OTHER_NOTES", "5000"))
# The study being imported again: its chapters already in the collection, and new ones
STUDY_ID = "PerfStdy"
STUDY_CHAPTERS = 64
IMPORTED_CHAPTERS = 48
LEGACY_CHAPTERS = 8  # imported before the [AnkiChessId] tag was written

MOVES = (
    "1. e4 { The king's pawn opening. } 1... e5 2. Nf3 Nc6 3. Bb5 { The Ruy Lopez, one of the oldest "
    "openings. } 3... a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 d6 8. c3 O-O 9. h3 { A useful waiting "
    "move. } (9. d4 Bg4 10. d5 Na5 11. Bc2 c6) 9... Nb8 10. d4 Nbd7 11. Nbd2 Bb7 12. Bc2 Re8 13. Nf1 "
    "Bf8 14. Ng3 g6 15. a4 c5 16. d5 c4 17. Bg5 h6 18. Be3 Nc5 19. Qd2 h5 20. Bg5 Be7 *"
)


def _id(rng: random.Random, n: int = 8) -> str:
    return "".join(rng.choice(string.ascii_letters + string.digits) for _ in range(n))


def chapter_pgn(study_id: str, chapter_id: str, n: int, with_id: bool) -> str:
    url = f"https://lichess.org/study/{study_id}/{chapter_id}"
    tags = [
        f'[Event "Study {study_id}: Chapter {n}"]',
        f'[Site "{url}"]',
        f'[StudyName "Study {study_id}"]',
        f'[ChapterURL "{url}"]',
    ]
    if with_id:
        tags.append(f'[AnkiChessId "study/{study_id}/{chapter_id}"]')
    return "\n".join(tags) + f"\n\n{MOVES}\n"


def puzzle_pgn(puzzle_id: str) -> str:
    return (
        f'[Event "Lichess puzzle {puzzle_id}"]\n[Site "https://lichess.org/training/{puzzle_id}"]\n'
        f'[AnkiChessId "puzzle/{puzzle_id}"]\n[FEN "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"]'
        f"\n\n3. Bb5 a6 4. Ba4 Nf6 5. O-O *\n"
    )


def _chess_model(col):
    mm = col.models
    m = mm.new("AnkiChess")
    for name in ("PGN", "textField"):
        mm.add_field(m, mm.new_field(name))
    t = mm.new_template("Card 1")
    t["qfmt"] = "<script>window.USER_CONFIG = {};</script>{{PGN}}"
    t["afmt"] = "{{FrontSide}}"
    mm.add_template(m, t)
    mm.add(m)
    return mm.by_name("AnkiChess")


@pytest.fixture(scope="session")
def perf_collection():
    """(collection, the benchmark study's PGN): a collection of CHESS_NOTES + OTHER_NOTES notes."""
    from lsi.pgn_field import pgn_to_field

    rng = random.Random(1)
    folder = tempfile.mkdtemp(prefix="ankichess-perf-")
    col = Collection(os.path.join(folder, "collection.anki2"))
    model = _chess_model(col)
    basic = col.models.by_name("Basic")
    deck = col.decks.id("Chess")

    def chess_note(pgn: str, tags: str):
        note = col.new_note(model)
        note["PGN"] = pgn_to_field(pgn)
        note.tags = tags.split()
        return AddNoteRequest(note=note, deck_id=deck)

    requests = []
    # The study imported again: most chapters with their id, a few from before the id
    study_pgns = []
    for n in range(STUDY_CHAPTERS):
        chapter_id = f"Ch{n:06d}"
        study_pgns.append(chapter_pgn(STUDY_ID, chapter_id, n, with_id=False))
        if n < IMPORTED_CHAPTERS:
            pgn = chapter_pgn(STUDY_ID, chapter_id, n, with_id=n >= LEGACY_CHAPTERS)
            requests.append(chess_note(pgn, f"lichess::study::{STUDY_ID}"))
    # Other studies (a third of the chess notes) and synced puzzles (the rest)
    studies = CHESS_NOTES // 3
    for n in range(studies):
        study_id = f"S{n // 40:07d}"
        requests.append(chess_note(chapter_pgn(study_id, _id(rng), n, with_id=True), f"lichess::study::{study_id}"))
    for _ in range(CHESS_NOTES - studies - IMPORTED_CHAPTERS):
        requests.append(chess_note(puzzle_pgn(_id(rng, 5)), "lichess::puzzle"))
    for n in range(OTHER_NOTES):
        note = col.new_note(basic)
        note["Front"] = f"Question {n} " + " ".join(_id(rng, 6) for _ in range(20))
        note["Back"] = f"Answer {n}"
        requests.append(AddNoteRequest(note=note, deck_id=deck))
    col.add_notes(requests)

    yield col, "\n\n".join(study_pgns)
    col.close()


@pytest.fixture(scope="session")
def lsi_ops():
    """anki_ops bound to the real anki package (aqt is still a stand-in)."""
    sys.modules.setdefault("aqt", types.SimpleNamespace(mw=None))
    # A unit test may have imported it with the stand-ins of anki: import it again
    for name in ("lsi.anki_ops",):
        sys.modules.pop(name, None)
    from lsi import anki_ops

    return anki_ops
