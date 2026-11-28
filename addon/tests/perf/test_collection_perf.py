"""
How long the importer takes on a large collection (see conftest.py for its size).

- statuses: the importer lists a study's chapters with their status (new, same,
  changed), as the Studies tab does each time the list is refreshed.
- update: importing the study again with "update existing", as "Update imported
  Lichess studies" does.
- split: reading the study's PGN into chapters.
"""

from collections import Counter

import pytest

from conftest import IMPORTED_CHAPTERS, STUDY_CHAPTERS

pytestmark = pytest.mark.perf


@pytest.fixture(scope="module")
def chapters(perf_collection):
    from lsi.pgn_split import split_games

    _, study_pgn = perf_collection
    found = split_games(study_pgn)
    assert len(found) == STUDY_CHAPTERS
    return found


def test_statuses_of_a_study(benchmark, perf_collection, chapters, lsi_ops):
    col, _ = perf_collection
    statuses = benchmark(lambda: [status for status, _ in lsi_ops.card_statuses(col, chapters, True)])
    counts = Counter(statuses)
    assert counts["new"] == STUDY_CHAPTERS - IMPORTED_CHAPTERS
    assert counts["same"] + counts["changed"] == IMPORTED_CHAPTERS


def test_update_of_an_imported_study(benchmark, perf_collection, chapters, lsi_ops):
    from lsi.decks import Placement

    col, _ = perf_collection
    model = col.models.by_name("AnkiChess")
    rows = [(ch, model, Placement(deck="Chess::Study", tags=[])) for ch in chapters]

    def update():
        stats: dict = {}
        lsi_ops.import_chapters(col, rows, True, True, stats, "Update")
        return stats

    update()  # The first import creates the new chapters: the rounds measure updates
    stats = benchmark(update)
    assert stats["created"] == 0
    assert stats["updated"] + stats["unchanged"] == STUDY_CHAPTERS


def test_split_of_a_study(benchmark, perf_collection):
    from lsi.pgn_split import split_games

    _, study_pgn = perf_collection
    assert len(benchmark(split_games, study_pgn)) == STUDY_CHAPTERS
