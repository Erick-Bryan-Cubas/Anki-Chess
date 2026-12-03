"""
Bulk / batch study import engine: downloads or reads studies in chunks and plans their
cards for incremental commits to Anki, bypassing the interactive chapter table when
importing many studies at once.

With a Lichess personal token, up to 3 study downloads run concurrently (matching Lichess'
ConcurrencyLimit[UserId](3)); without a token, 1 runs at a time. A global 429 rate-limit
pause is shared across workers so none hammer the API during cooldown, while a "busy" 429
only backs off the affected worker. Every item is accounted for in downloaded, errors, or
pending, so Stop or a rate limit never loses studies and Resume picks up cleanly.

Pure Python (no aqt/anki imports) so it can be unit tested outside Anki.
"""

from __future__ import annotations

import math
import os
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait as wait_futures
from dataclasses import dataclass, field
from typing import Callable

from . import chapter_plan, decks
from .lichess_api import LichessError, fetch_study, study_concurrency, whole_studies
from .pgn_split import KIND_EMPTY, KIND_STRUCTURE, KIND_UNSUPPORTED, split_games
from .structures import StructureCard

# From this many studies onward, imports switch to the batch mechanism instead of loading
# every chapter into the interactive preview table.
BULK_THRESHOLD = 10
DEFAULT_BATCH_SIZE = 15  # multiple of 3 (5 waves of 3 concurrent token downloads)
DEFAULT_FILE_BATCH_SIZE = 30
MIN_BATCH_SIZE = 3
MAX_BATCH_SIZE = 200

_clock = time.monotonic
_pause = time.sleep


def is_bulk(count: int) -> bool:
    """Whether an import of `count` studies should use the batch pipeline."""
    return count >= BULK_THRESHOLD


@dataclass(frozen=True)
class BatchItem:
    """One study (Lichess link or local .pgn file) queued for batch import."""

    study_id: str | None = None
    chapter_id: str | None = None
    path: str = ""
    label: str = ""

    @property
    def is_file(self) -> bool:
        return bool(self.path)

    @property
    def display_name(self) -> str:
        return self.label or self.study_id or os.path.basename(self.path) or "?"


def items_from_links(studies: list[tuple[str, str | None]], whole: bool = False) -> list[BatchItem]:
    """Build deduplicated batch items from parsed (study_id, chapter_id) tuples."""
    pairs = whole_studies(studies) if whole else list(dict.fromkeys(studies))
    return [
        BatchItem(
            study_id=study_id,
            chapter_id=chapter_id,
            label=f"{study_id}/{chapter_id}" if chapter_id else study_id,
        )
        for study_id, chapter_id in pairs
    ]


def items_from_files(paths: list[str]) -> list[BatchItem]:
    """Build batch items from local .pgn file paths."""
    return [
        BatchItem(path=path, label=os.path.splitext(os.path.basename(path))[0] or os.path.basename(path))
        for path in dict.fromkeys(paths)
        if path
    ]


def items_from_deck_list(deck_map: dict[str, str]) -> list[BatchItem]:
    """Build whole-study batch items from a parsed deck_list mapping ({study_id: deck})."""
    return [BatchItem(study_id=study_id, chapter_id=None, label=study_id) for study_id in deck_map]


@dataclass
class BatchOptions:
    """Import options applied uniformly to every batch."""

    include_games: bool = False
    split_lines: bool = False
    key_moves: bool = False
    update_existing: bool = False
    skip_imported: bool = True
    strip_anno: bool = True
    batch_size: int = DEFAULT_BATCH_SIZE


@dataclass
class FetchedStudy:
    """A study downloaded from Lichess or read from disk, ready to be committed."""

    item: BatchItem
    pgn: str
    source: str
    complete: bool
    version: str = ""  # Last-Modified header when downloaded as a whole study


@dataclass
class ItemError:
    """A per-study failure that does not stop the rest of the batch."""

    item: BatchItem
    error: Exception


@dataclass
class BatchFetchResult:
    """Outcome of fetching one batch chunk; every input item lands in exactly one bucket."""

    downloaded: list[FetchedStudy] = field(default_factory=list)
    errors: list[ItemError] = field(default_factory=list)
    pending: list[BatchItem] = field(default_factory=list)
    versions: dict[str, str] = field(default_factory=dict)
    rate_limited: bool = False
    cancelled: bool = False


@dataclass
class PlannedBatch:
    """Cards planned from a fetched batch, ready for anki_ops.import_chapters."""

    cards: list[tuple[object, str | None, decks.Placement]] = field(default_factory=list)
    errors: list[ItemError] = field(default_factory=list)
    skipped_studies: int = 0


def partition_skipped(
    items: list[BatchItem], imported_ids: set[str]
) -> tuple[list[BatchItem], list[BatchItem]]:
    """Split items into (to_process, skipped) using known study IDs already in the collection."""
    if not imported_ids:
        return list(items), []
    known = {sid.lower() for sid in imported_ids}
    keep, skipped = [], []
    for item in items:
        if item.study_id and item.study_id.lower() in known:
            skipped.append(item)
        else:
            keep.append(item)
    return keep, skipped


class _RateGate:
    """Coordinates global 429 cooldowns across concurrent workers without blocking busy retries."""

    def __init__(self):
        self._lock = threading.Lock()
        self._until = 0.0

    def hold(self, seconds: float) -> None:
        with self._lock:
            self._until = max(self._until, _clock() + seconds)

    def wait_if_held(
        self,
        halt: threading.Event,
        cancelled: Callable[[], bool],
        on_wait: Callable[[int, str], None] | None,
    ) -> bool:
        while True:
            if halt.is_set() or cancelled():
                return False
            with self._lock:
                left = self._until - _clock()
            if left <= 0:
                return True
            if on_wait:
                on_wait(math.ceil(left), "lichess.rate_wait")
            _pause(min(0.2, left))


def _sleep_cancellable(
    seconds: float,
    key: str,
    halt: threading.Event,
    cancelled: Callable[[], bool],
    on_wait: Callable[[int, str], None] | None,
) -> bool:
    end = _clock() + seconds
    last_shown = None
    while (left := end - _clock()) > 0:
        if halt.is_set() or cancelled():
            if on_wait:
                on_wait(0, "")
            return False
        ceil_left = math.ceil(left)
        if on_wait and ceil_left != last_shown:
            on_wait(ceil_left, key)
            last_shown = ceil_left
        _pause(min(0.2, left))
    if on_wait:
        on_wait(0, "")
    return not (halt.is_set() or cancelled())


def _default_read_file(path: str) -> str:
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def fetch_batch(
    items: list[BatchItem],
    token: str = "",
    cancelled: Callable[[], bool] = lambda: False,
    on_item_done: Callable[[BatchItem, bool, Exception | None], None] | None = None,
    on_wait: Callable[[int, str], None] | None = None,
    fetch_fn: Callable = fetch_study,
    read_file_fn: Callable[[str], str] = _default_read_file,
    workers: int | None = None,
) -> BatchFetchResult:
    """
    Fetch one batch of studies (local .pgn files sequentially, or Lichess links with up to
    3 concurrent workers when a token is present and 1 without).

    Guarantees len(downloaded) + len(errors) + len(pending) == len(items), preserving input
    order so stopping or hitting a rate limit never drops or duplicates a study.
    """
    result = BatchFetchResult()
    if not items:
        return result

    if all(item.is_file for item in items):
        for i, item in enumerate(items):
            if cancelled():
                result.cancelled = True
                result.pending.extend(items[i:])
                break
            try:
                text = read_file_fn(item.path)
            except (OSError, UnicodeDecodeError) as e:
                result.errors.append(ItemError(item, e))
                if on_item_done:
                    on_item_done(item, False, e)
                continue
            source = os.path.splitext(os.path.basename(item.path))[0] or item.display_name
            result.downloaded.append(FetchedStudy(item=item, pgn=text, source=source, complete=True))
            if on_item_done:
                on_item_done(item, True, None)
        return result

    max_workers = max(1, workers if workers is not None else study_concurrency(token))
    halt = threading.Event()
    gate = _RateGate()

    def worker(item: BatchItem) -> FetchedStudy | ItemError:
        if item.is_file:
            if halt.is_set() or cancelled():
                return ItemError(item, LichessError("error.cancelled"))
            try:
                text = read_file_fn(item.path)
            except (OSError, UnicodeDecodeError) as e:
                return ItemError(item, e)
            source = os.path.splitext(os.path.basename(item.path))[0] or item.display_name
            return FetchedStudy(item=item, pgn=text, source=source, complete=True)

        if not gate.wait_if_held(halt, cancelled, on_wait):
            return ItemError(item, LichessError("error.cancelled"))

        def item_wait(seconds: float, key: str) -> bool:
            if key == "lichess.rate_wait":
                gate.hold(seconds)
            return _sleep_cancellable(seconds, key, halt, cancelled, on_wait)

        try:
            text, version = fetch_fn(item.study_id, item.chapter_id, token=token, wait=item_wait)
        except Exception as e:
            return ItemError(item, e)
        return FetchedStudy(
            item=item,
            pgn=text,
            source=f"lichess.org/study/{item.study_id}",
            complete=item.chapter_id is None,
            version=version if item.chapter_id is None else "",
        )

    downloaded_by_idx: dict[int, FetchedStudy] = {}
    errors_by_idx: dict[int, ItemError] = {}
    pending_by_idx: dict[int, BatchItem] = {}
    in_flight: dict = {}
    next_idx = 0

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        while True:
            if not halt.is_set() and cancelled():
                result.cancelled = True
                halt.set()

            while not halt.is_set() and len(in_flight) < max_workers and next_idx < len(items):
                idx = next_idx
                item = items[idx]
                next_idx += 1
                in_flight[pool.submit(worker, item)] = (idx, item)

            if not in_flight:
                break

            done, _ = wait_futures(in_flight.keys(), timeout=0.2, return_when=FIRST_COMPLETED)
            for fut in done:
                idx, item = in_flight.pop(fut)
                outcome = fut.result()
                if isinstance(outcome, FetchedStudy):
                    downloaded_by_idx[idx] = outcome
                    if on_item_done:
                        on_item_done(item, True, None)
                    continue
                err = outcome.error
                if isinstance(err, LichessError) and err.key == "error.cancelled":
                    pending_by_idx[idx] = item
                    result.cancelled = True
                    halt.set()
                elif isinstance(err, LichessError) and err.key == "error.rate_limited":
                    pending_by_idx[idx] = item
                    result.rate_limited = True
                    halt.set()
                else:
                    errors_by_idx[idx] = outcome
                    if on_item_done:
                        on_item_done(item, False, err)

    for idx in range(next_idx, len(items)):
        pending_by_idx[idx] = items[idx]

    result.downloaded = [downloaded_by_idx[i] for i in sorted(downloaded_by_idx)]
    result.errors = [errors_by_idx[i] for i in sorted(errors_by_idx)]
    result.pending = [pending_by_idx[i] for i in sorted(pending_by_idx)]
    result.versions = {
        s.item.study_id: s.version
        for s in result.downloaded
        if s.complete and s.item.study_id and s.version
    }
    return result


def plan_batch_cards(
    downloaded: list[FetchedStudy],
    options: BatchOptions,
    root: str,
    chapter_decks: dict[str, str],
    deck_lookup: Callable[[str | None], str | None],
    builds_structures: bool,
    structure_side_lookup: Callable[[object], str | None] = lambda _card: None,
    skip_ids: set[str] = (),
) -> PlannedBatch:
    """
    Convert a fetched batch into (card, mode, Placement) rows using default chapter rules
    and saved study/chapter decks, without loading an interactive table.
    """
    planned = PlannedBatch()
    known_skip = {sid.lower() for sid in skip_ids} if options.skip_imported else set()
    skipped_studies: set[str] = set()
    deck_cache: dict[str, str] = {}

    for fetched in downloaded:
        chapters = split_games(fetched.pgn)
        for ch in chapters:
            study_key = ch.study_id
            if study_key and study_key.lower() in known_skip:
                skipped_studies.add(study_key.lower())
                continue
            if ch.kind in (KIND_EMPTY, KIND_UNSUPPORTED):
                continue
            try:
                kind = decks.suggest_kind(ch)
                if not chapter_plan.checked_by_default(kind, options.include_games):
                    continue
                if kind == KIND_STRUCTURE and not builds_structures:
                    continue
                cache_key = study_key or ch.study_name or fetched.source
                if cache_key not in deck_cache:
                    linked = deck_lookup(study_key) if study_key else None
                    deck_cache[cache_key] = linked or decks.study_deck(ch, root, fetched.source)
                study_deck = deck_cache[cache_key]
                subdeck = chapter_decks.get(ch.dedupe_key)
                if kind == KIND_STRUCTURE:
                    side = ch.player or ch.side_to_move
                    side = structure_side_lookup(StructureCard(ch, side)) or side
                    placement = decks.place_chapter(
                        ch, root, kind=kind, fallback_study=fetched.source, deck=study_deck, subdeck=subdeck
                    )
                    planned.cards.append((StructureCard(ch, side), None, placement))
                else:
                    planned.cards += chapter_plan.default_cards(
                        ch,
                        root,
                        study_deck,
                        subdeck,
                        options.split_lines,
                        options.key_moves,
                        options.strip_anno,
                    )
            except Exception as e:
                planned.errors.append(ItemError(fetched.item, RuntimeError(f"{ch.name}: {e}")))

    planned.skipped_studies = len(skipped_studies)
    return planned
