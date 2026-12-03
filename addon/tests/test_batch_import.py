import io
import os
import sys
import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor

import pytest

HERE = os.path.dirname(__file__)
ADDON_DIR = os.path.join(HERE, "..", "lichess_study_importer")

if "lsi" not in sys.modules:
    pkg = types.ModuleType("lsi")
    pkg.__path__ = [ADDON_DIR]
    sys.modules["lsi"] = pkg

from lsi import batch_import, i18n, lichess_api  # noqa: E402
from lsi.batch_import import (  # noqa: E402
    BULK_THRESHOLD,
    BatchItem,
    BatchOptions,
    FetchedStudy,
    fetch_batch,
    is_bulk,
    items_from_deck_list,
    items_from_files,
    items_from_links,
    partition_skipped,
    plan_batch_cards,
)
from lsi.lichess_api import AUTH_CONCURRENCY, ANON_CONCURRENCY, LichessError, study_concurrency  # noqa: E402


@pytest.fixture(autouse=True)
def english():
    i18n.set_language("en")
    yield
    i18n.set_language(i18n.DEFAULT_LANGUAGE)


class _Resp(io.BytesIO):
    def __init__(self, body: bytes, **headers):
        super().__init__(body)
        self.headers = {k.replace("_", "-"): v for k, v in headers.items()}


def test_study_concurrency_depends_on_token():
    assert study_concurrency("") == ANON_CONCURRENCY == 1
    assert study_concurrency("   ") == 1
    assert study_concurrency("lip_secret") == AUTH_CONCURRENCY == 3


def test_authenticated_requests_run_up_to_3_concurrently_and_cap_at_3(monkeypatch):
    barrier = threading.Barrier(3, timeout=3.0)
    active = 0
    peak = 0
    lock = threading.Lock()

    def fake_urlopen(req, timeout=30):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        try:
            # First 3 requests must all be inside urlopen simultaneously
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass
            time.sleep(0.03)
            return _Resp(b'[Event "ok"]', Last_Modified="Fri, 04 Dec 2026 21:41:00 GMT")
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(lichess_api.urllib.request, "urlopen", fake_urlopen)
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(lambda i: lichess_api.fetch_study(f"abcd000{i}", token="lip_tok"), range(5)))

    assert len(results) == 5
    assert all(pgn == '[Event "ok"]' for pgn, _ in results)
    # Proves 3 ran simultaneously, and the 4th/5th waited on the 3-slot semaphore
    assert peak == 3


def test_unauthenticated_requests_stay_serialized(monkeypatch):
    active = 0
    peak = 0
    lock = threading.Lock()

    def fake_urlopen(req, timeout=30):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        try:
            time.sleep(0.02)
            return _Resp(b'[Event "anon"]')
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(lichess_api.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(lichess_api, "_pause", lambda _s: None)
    monkeypatch.setattr(lichess_api, "_last_study", -100.0)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda i: lichess_api.fetch_study(f"anon000{i}", token=""), range(3)))

    assert peak == 1


def test_is_bulk_and_item_builders():
    assert not is_bulk(BULK_THRESHOLD - 1)
    assert is_bulk(BULK_THRESHOLD)

    links = [("aaaaaaaa", "chap0001"), ("aaaaaaaa", "chap0002"), ("bbbbbbbb", None)]
    assert [(i.study_id, i.chapter_id) for i in items_from_links(links, whole=False)] == links
    assert [(i.study_id, i.chapter_id) for i in items_from_links(links, whole=True)] == [
        ("aaaaaaaa", None),
        ("bbbbbbbb", None),
    ]

    files = items_from_files(["/tmp/a.pgn", "/tmp/b.pgn", "/tmp/a.pgn"])
    assert [f.path for f in files] == ["/tmp/a.pgn", "/tmp/b.pgn"]
    assert all(f.is_file for f in files)

    deck_items = items_from_deck_list({"s1111111": "Chess::A", "s2222222": "Chess::B"})
    assert [(i.study_id, i.chapter_id) for i in deck_items] == [("s1111111", None), ("s2222222", None)]


def test_partition_skipped_is_case_insensitive():
    items = [
        BatchItem(study_id="AbCdEfGh"),
        BatchItem(study_id="IjKlMnOp"),
        BatchItem(path="/tmp/local.pgn", label="local"),
    ]
    keep, skipped = partition_skipped(items, {"abcdefgh"})
    assert [i.study_id for i in skipped] == ["AbCdEfGh"]
    assert len(keep) == 2 and keep[0].study_id == "IjKlMnOp" and keep[1].is_file


def test_fetch_batch_runs_3_in_parallel_with_token_and_preserves_order():
    items = [BatchItem(study_id=f"stdy000{i}") for i in range(6)]
    barrier = threading.Barrier(3, timeout=3.0)
    active = 0
    peak = 0
    lock = threading.Lock()
    done_log = []

    def fake_fetch(study_id, chapter_id=None, token="", wait=None):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        try:
            try:
                barrier.wait()
            except threading.BrokenBarrierError:
                pass
            time.sleep(0.01)
            return f'[StudyName "{study_id}"]\n\n1. e4 *', f"Mon, 0{study_id[-1]} Dec 2026 10:00:00 GMT"
        finally:
            with lock:
                active -= 1

    res = fetch_batch(
        items,
        token="lip_token",
        on_item_done=lambda item, ok, err: done_log.append((item.study_id, ok)),
        fetch_fn=fake_fetch,
    )
    assert peak == 3
    assert not res.errors and not res.pending and not res.rate_limited and not res.cancelled
    assert [s.item.study_id for s in res.downloaded] == [i.study_id for i in items]
    assert len(res.versions) == 6
    assert len(done_log) == 6


def test_fetch_batch_continues_past_per_study_errors():
    items = [BatchItem(study_id=f"s000000{i}") for i in range(4)]

    def fake_fetch(study_id, chapter_id=None, token="", wait=None):
        if study_id == "s0000001":
            raise LichessError("error.no_access", code=403, hint="error.no_access.token_hint")
        return f'[Event "{study_id}"]\n\n1. e4 *', "Fri, 04 Dec 2026 21:41:00 GMT"

    res = fetch_batch(items, token="lip_tok", fetch_fn=fake_fetch)
    assert [s.item.study_id for s in res.downloaded] == ["s0000000", "s0000002", "s0000003"]
    assert [e.item.study_id for e in res.errors] == ["s0000001"]
    assert res.pending == []
    assert not res.rate_limited and not res.cancelled


def test_fetch_batch_stop_keeps_downloaded_and_preserves_pending():
    items = [BatchItem(study_id=f"s000000{i}") for i in range(6)]
    stop = False

    def fake_fetch(study_id, chapter_id=None, token="", wait=None):
        nonlocal stop
        if study_id == "s0000001":
            stop = True
        return f'[Event "{study_id}"]\n\n1. e4 *', ""

    res = fetch_batch(items, token="", cancelled=lambda: stop, fetch_fn=fake_fetch, workers=1)
    assert res.cancelled is True
    assert [s.item.study_id for s in res.downloaded] == ["s0000000", "s0000001"]
    assert [p.study_id for p in res.pending] == ["s0000002", "s0000003", "s0000004", "s0000005"]
    assert len(res.downloaded) + len(res.errors) + len(res.pending) == len(items)


def test_fetch_batch_rate_limit_halts_and_preserves_pending():
    items = [BatchItem(study_id=f"s000000{i}") for i in range(5)]

    def fake_fetch(study_id, chapter_id=None, token="", wait=None):
        if study_id == "s0000001":
            raise LichessError("error.rate_limited")
        return f'[Event "{study_id}"]\n\n1. e4 *', ""

    res = fetch_batch(items, token="", fetch_fn=fake_fetch, workers=1)
    assert res.rate_limited is True
    assert [s.item.study_id for s in res.downloaded] == ["s0000000"]
    assert [p.study_id for p in res.pending] == ["s0000001", "s0000002", "s0000003", "s0000004"]
    assert res.errors == []


def test_fetch_batch_global_rate_wait_holds_other_workers(monkeypatch):
    clock = [0.0]
    waited_calls = []

    def fake_pause(seconds):
        clock[0] += seconds

    monkeypatch.setattr(batch_import, "_clock", lambda: clock[0])
    monkeypatch.setattr(batch_import, "_pause", fake_pause)

    items = [BatchItem(study_id=f"s000000{i}") for i in range(3)]
    triggered = threading.Event()

    def fake_fetch(study_id, chapter_id=None, token="", wait=None):
        if study_id == "s0000000" and not triggered.is_set():
            triggered.set()
            assert wait(1.0, "lichess.rate_wait") is True
        return f'[Event "{study_id}"]\n\n1. e4 *', ""

    res = fetch_batch(
        items,
        token="lip_tok",
        on_wait=lambda secs, key: waited_calls.append((secs, key)),
        fetch_fn=fake_fetch,
        workers=2,
    )
    assert len(res.downloaded) == 3
    assert any(key == "lichess.rate_wait" and secs >= 1 for secs, key in waited_calls)
    assert waited_calls[-1] == (0, "")


def test_fetch_batch_local_files_and_read_errors():
    items = items_from_files(["good.pgn", "missing.pgn", "good2.pgn"])

    def fake_read(path):
        if path == "missing.pgn":
            raise OSError("not found")
        return f'[Event "{path}"]\n\n1. e4 *'

    res = fetch_batch(items, read_file_fn=fake_read)
    assert [s.source for s in res.downloaded] == ["good", "good2"]
    assert [e.item.path for e in res.errors] == ["missing.pgn"]
    assert res.pending == []


def test_plan_batch_cards_respects_deck_list_options_and_skip_imported():
    exercise_pgn = (
        '[Event "Study A: Tactic 1"]\n'
        '[StudyName "Study A"]\n'
        '[ChapterName "Tactic 1"]\n'
        '[ChapterURL "https://lichess.org/study/StudyAAA/Chap0001"]\n'
        '[FEN "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"]\n'
        '[SetUp "1"]\n\n'
        "1. Re8# *\n\n"
        '[Event "Study A: Full game"]\n'
        '[StudyName "Study A"]\n'
        '[ChapterName "Full game"]\n'
        '[ChapterURL "https://lichess.org/study/StudyAAA/Chap0002"]\n'
        '[White "Alice"]\n[Black "Bob"]\n[Result "1-0"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 7. Bb3 d6 "
        "8. c3 O-O 9. h3 Na5 10. Bc2 c5 11. d4 Qc7 12. Nbd2 cxd4 13. cxd4 Nc6 1-0\n"
    )
    already_pgn = (
        '[Event "Study B: Tactic"]\n'
        '[StudyName "Study B"]\n'
        '[ChapterURL "https://lichess.org/study/StudyBBB/Chap0001"]\n'
        '[FEN "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"]\n'
        '[SetUp "1"]\n\n'
        "1. Re8# *\n"
    )
    downloaded = [
        FetchedStudy(BatchItem(path="a.pgn", label="a"), exercise_pgn, "a", True),
        FetchedStudy(BatchItem(path="b.pgn", label="b"), already_pgn, "b", True),
    ]
    decks_map = {"StudyAAA": "Chess::Course::Module 1::Lesson 1"}

    # Without include_games, skips the full game and skips StudyBBB (already imported)
    planned = plan_batch_cards(
        downloaded,
        options=BatchOptions(include_games=False, skip_imported=True),
        root="Chess",
        chapter_decks={},
        deck_lookup=decks_map.get,
        builds_structures=True,
        skip_ids={"studybbb"},
    )
    assert planned.skipped_studies == 1
    assert planned.errors == []
    assert len(planned.cards) == 1
    card, _mode, placement = planned.cards[0]
    assert card.chapter_id == "Chap0001"
    assert placement.deck == "Chess::Course::Module 1::Lesson 1::Tactics"

    # With include_games=True and skip_imported=False, includes all 3 chapters
    planned_all = plan_batch_cards(
        downloaded,
        options=BatchOptions(include_games=True, skip_imported=False),
        root="Chess",
        chapter_decks={},
        deck_lookup=decks_map.get,
        builds_structures=True,
        skip_ids={"studybbb"},
    )
    assert planned_all.skipped_studies == 0
    assert len(planned_all.cards) == 3
