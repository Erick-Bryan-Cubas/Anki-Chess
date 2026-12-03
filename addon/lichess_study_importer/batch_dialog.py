"""
Batch study import dialog and Anki commit helper.

Used for bulk imports (many links, many .pgn files, large JSON deck lists, or "Batch
import…" in More sources): instead of loading thousands of chapters into the interactive
table, studies are fetched/read in batches (up to 3 concurrent downloads with a Lichess
token, 1 without), committed incrementally to Anki via CollectionOp, and checkpointed via
study_versions so Stop, Resume, and Retry never redo completed batches.
"""

from __future__ import annotations

import json
import math
import os
from typing import Callable

from aqt import mw
from aqt.operations import CollectionOp
from aqt.qt import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFont,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    Qt,
    QVBoxLayout,
)
from aqt.utils import askUser, showWarning, tooltip

from . import anki_ops, batch_import, decks
from .batch_import import (
    DEFAULT_BATCH_SIZE,
    DEFAULT_FILE_BATCH_SIZE,
    MAX_BATCH_SIZE,
    MIN_BATCH_SIZE,
    BatchFetchResult,
    BatchItem,
    BatchOptions,
    FetchedStudy,
    ItemError,
)
from .i18n import tr
from .lichess_api import LichessError, parse_study_urls, study_concurrency
from .ui_common import (
    apply_dialog_palette,
    browse,
    divider,
    error_text,
    footer_button,
    get_config,
    lichess_token,
    mono_font,
    muted_label,
    restore_window,
    result_color,
    save_window,
    section_header,
    style_danger,
    style_primary,
    style_progress_bar,
    update_config,
)

WINDOW_KEY = "ankiChessBatchImport"


class _BatchModels:
    """Resolves and lazily creates AnkiChess mode note types (Flipped / Study) for a batch."""

    def __init__(self, col, base: dict):
        self.col = col
        self.base = base
        self.choices = anki_ops.note_type_choices(base)
        self.models: dict[str, dict] = {}

    def for_mode(self, mode: str | None) -> dict:
        if mode is None:
            return self.base
        if mode not in self.models:
            name = next((n for n, m, _ in self.choices if m == mode), "")
            self.models[mode] = self.col.models.by_name(name) or anki_ops.ensure_mode_note_type(self.base, mode)
        return self.models[mode]


def commit_batch(
    col,
    downloaded: list[FetchedStudy],
    options: BatchOptions,
    config: dict,
    stats: dict,
    batch_errors: list[ItemError],
    undo_label: str = "",
    skip_ids: set[str] = (),
):
    """
    Plan and import one fetched batch into Anki inside a CollectionOp.
    Returns the OpChanges from import_chapters.
    """
    base = anki_ops.default_base(config.get("base_note_type", ""))
    if base is None:
        raise anki_ops.ChessImportError(tr("plan.no_template"))
    root = decks.root_name(config.get("deck_root"))
    study_decks = config.get("study_decks", {})
    chapter_decks = config.get("chapter_decks", {})
    builds_structures = anki_ops.builds_structures(col, base)
    collection_decks = anki_ops.study_decks_in_collection(col)
    existing = anki_ops.ExistingNotes(col)

    planned = batch_import.plan_batch_cards(
        downloaded=downloaded,
        options=options,
        root=root,
        chapter_decks=chapter_decks,
        deck_lookup=lambda sid: anki_ops.linked_study_deck(col, sid, study_decks, collection_decks),
        builds_structures=builds_structures,
        structure_side_lookup=lambda card: anki_ops.structure_side(col, card, existing.find(card)),
        skip_ids=skip_ids,
    )
    batch_errors.extend(planned.errors)
    stats["skipped_studies"] = stats.get("skipped_studies", 0) + planned.skipped_studies

    models = _BatchModels(col, base)
    rows = [(card, models.for_mode(mode), placement) for card, mode, placement in planned.cards]
    return anki_ops.import_chapters(
        col, rows, options.update_existing, options.strip_anno, stats, undo_label
    )


class BatchImportDialog(QDialog):
    """
    Dedicated bulk/batch importer: fetches studies in parallel (up to 3 with token, 1 without),
    commits each batch to Anki incrementally, and supports Stop, Resume, and Retry failed.
    """

    def __init__(
        self,
        parent=None,
        items: list[BatchItem] | None = None,
        ask_token: Callable[[str, Callable[[], None]], None] | None = None,
        on_imported: Callable[[], None] | None = None,
    ):
        super().__init__(parent)
        apply_dialog_palette(self)
        self.setWindowTitle(tr("batch.title"))
        self.setMinimumWidth(640)
        self.setAcceptDrops(True)
        self.ask_token = ask_token
        self.on_imported = on_imported
        self.reopen_for_token: list[BatchItem] | None = None

        self.source_items: list[BatchItem] = list(items or [])
        self.queue: list[BatchItem] = []
        self.failed_items: list[BatchItem] = []
        self.error_lines: list[str] = []
        self._log_entries: list[tuple[str, bool]] = []
        self.all_nids: list[int] = []
        self.other_type: dict[str, list[int]] = {}
        self.totals = {
            "done": 0,
            "total": 0,
            "created": 0,
            "updated": 0,
            "unchanged": 0,
            "skipped": 0,
            "skipped_studies": 0,
            "errors": 0,
        }
        self.imported_ids: set[str] = set()
        self.batch_index = 0
        self.total_batches = 0
        self.running = False
        self.stop_requested = False
        self.rate_limited = False
        self.needs_token = False
        self._closed = False
        self._current_options = BatchOptions()

        config = get_config()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # --- Source & concurrency ---
        layout.addLayout(self._build_source_section())
        layout.addWidget(divider(self))

        # --- Import options ---
        layout.addLayout(self._build_options_section(config))
        layout.addWidget(divider(self))

        # --- Live progress & activity log ---
        layout.addLayout(self._build_progress_section(), 1)
        layout.addWidget(divider(self))

        # --- Windows dialog footer ---
        layout.addLayout(self._build_footer())

        self._set_items(self.source_items, show_manual=not self.source_items)
        self._update_counts()
        if not self.source_items:
            self.links_input.setFocus()
        else:
            self.start_btn.setFocus()
        restore_window(self, WINDOW_KEY, (680, 560))

    def _build_source_section(self) -> QVBoxLayout:
        section = QVBoxLayout()
        section.setSpacing(8)

        src_row = QHBoxLayout()
        src_row.setSpacing(8)
        self.source_label = section_header("")
        self.source_label.setWordWrap(True)
        self.pick_files_btn = QPushButton(tr("batch.pick_files"))
        self.pick_files_btn.setAutoDefault(False)
        self.pick_files_btn.setMinimumHeight(30)
        self.pick_files_btn.clicked.connect(self.on_pick_files)
        self.pick_list_btn = QPushButton(tr("batch.pick_deck_list"))
        self.pick_list_btn.setAutoDefault(False)
        self.pick_list_btn.setMinimumHeight(30)
        self.pick_list_btn.clicked.connect(self.on_pick_deck_list)
        src_row.addWidget(self.source_label, 1)
        src_row.addWidget(self.pick_files_btn)
        src_row.addWidget(self.pick_list_btn)
        section.addLayout(src_row)

        self.links_input = QPlainTextEdit()
        self.links_input.setFont(mono_font())
        self.links_input.setPlaceholderText(tr("batch.links_placeholder"))
        self.links_input.setMaximumHeight(88)
        self.links_input.textChanged.connect(self._on_links_edited)
        section.addWidget(self.links_input)

        token_row = QHBoxLayout()
        token_row.setSpacing(8)
        self.concurrency_label = muted_label("")
        self.concurrency_label.setWordWrap(True)
        self.token_btn = QPushButton(tr("batch.add_token"))
        self.token_btn.setAutoDefault(False)
        self.token_btn.setMinimumHeight(28)
        self.token_btn.clicked.connect(self.on_add_token)
        token_row.addWidget(self.concurrency_label, 1)
        token_row.addWidget(self.token_btn)
        section.addLayout(token_row)
        return section

    def _build_options_section(self, config: dict) -> QVBoxLayout:
        section = QVBoxLayout()
        section.setSpacing(8)
        section.addWidget(section_header(tr("batch.section_options")))

        opts = QGridLayout()
        opts.setHorizontalSpacing(20)
        opts.setVerticalSpacing(6)
        self.include_games = QCheckBox(tr("filter.include_games"))
        self.include_games.setChecked(bool(config.get("include_games", False)))
        self.split_lines = QCheckBox(tr("option.split_lines"))
        self.split_lines.setToolTip(tr("option.split_lines_tip"))
        self.split_lines.setChecked(bool(config.get("split_lines", False)))
        self.key_moves = QCheckBox(tr("option.key_moves"))
        self.key_moves.setToolTip(tr("option.key_moves_tip"))
        self.key_moves.setChecked(bool(config.get("key_moves", False)))
        self.skip_imported = QCheckBox(tr("batch.skip_imported"))
        self.skip_imported.setToolTip(tr("batch.skip_imported_tip"))
        self.skip_imported.setChecked(True)
        self.update_existing = QCheckBox(tr("form.update_existing"))
        self.update_existing.setToolTip(tr("form.update_existing_tip"))
        self.update_existing.setChecked(
            bool(config.get("study_update_existing", config.get("update_existing", False)))
        )

        self.whole_studies = QCheckBox("")
        self.whole_studies.setChecked(True)
        self.whole_studies.toggled.connect(lambda _: self._refresh_source_summary())

        opts.addWidget(self.include_games, 0, 0)
        opts.addWidget(self.split_lines, 0, 1)
        opts.addWidget(self.key_moves, 1, 0)
        opts.addWidget(self.update_existing, 1, 1)
        opts.addWidget(self.skip_imported, 2, 0, 1, 2)
        opts.addWidget(self.whole_studies, 3, 0, 1, 2)
        section.addLayout(opts)

        size_row = QHBoxLayout()
        size_row.setSpacing(8)
        size_label = QLabel(tr("batch.batch_size"))
        size_label.setToolTip(tr("batch.batch_size_tip"))
        self.batch_spin = QSpinBox()
        self.batch_spin.setRange(MIN_BATCH_SIZE, MAX_BATCH_SIZE)
        self.batch_spin.setSingleStep(3)
        self.batch_spin.setMinimumHeight(28)
        self.batch_spin.setMinimumWidth(68)
        self.batch_spin.setToolTip(tr("batch.batch_size_tip"))
        size_hint = muted_label(tr("batch.batch_size_hint"))
        size_row.addWidget(size_label)
        size_row.addWidget(self.batch_spin)
        size_row.addWidget(size_hint)
        size_row.addStretch(1)
        section.addLayout(size_row)
        return section

    def _build_progress_section(self) -> QVBoxLayout:
        section = QVBoxLayout()
        section.setSpacing(8)

        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        self.status_label = QLabel(tr("batch.intro"))
        self.status_label.setWordWrap(True)
        self.pct_label = QLabel("")
        pct_font = self.pct_label.font()
        pct_font.setWeight(QFont.Weight.DemiBold)
        self.pct_label.setFont(pct_font)
        self.pct_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        status_row.addWidget(self.status_label, 1)
        status_row.addWidget(self.pct_label)
        section.addLayout(status_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        style_progress_bar(self.progress)
        section.addWidget(self.progress)

        self.counts_label = QLabel("")
        self.counts_label.setTextFormat(Qt.TextFormat.RichText)
        self.counts_label.setWordWrap(True)
        section.addWidget(self.counts_label)

        log_header = QHBoxLayout()
        log_header.setSpacing(8)
        log_title = section_header(tr("batch.log_title"))
        self.errors_only_check = QCheckBox(tr("batch.log_errors_only"))
        self.errors_only_check.toggled.connect(self._render_log)
        self.copy_log_btn = QPushButton(tr("batch.copy_log"))
        self.copy_log_btn.setAutoDefault(False)
        self.copy_log_btn.setMinimumHeight(26)
        self.copy_log_btn.setEnabled(False)
        self.copy_log_btn.clicked.connect(self.on_copy_log)
        log_header.addWidget(log_title)
        log_header.addStretch(1)
        log_header.addWidget(self.errors_only_check)
        log_header.addWidget(self.copy_log_btn)
        section.addLayout(log_header)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFont(mono_font())
        self.log.setMaximumBlockCount(500)
        self.log.setMinimumHeight(110)
        section.addWidget(self.log, 1)
        return section

    def _build_footer(self) -> QHBoxLayout:
        btns = QHBoxLayout()
        btns.setSpacing(8)

        self.retry_btn = footer_button(QPushButton(""), min_width=0)
        self.retry_btn.clicked.connect(self.on_retry_failed)
        self.retry_btn.hide()

        self.browse_btn = footer_button(QPushButton(tr("batch.browse")), min_width=0)
        self.browse_btn.clicked.connect(self.on_browse)
        self.browse_btn.hide()

        self.start_btn = footer_button(QPushButton(tr("batch.start")))
        self.start_btn.clicked.connect(self.on_primary)
        style_primary(self.start_btn)

        self.close_btn = footer_button(QPushButton(tr("button.close")))
        self.close_btn.clicked.connect(self.close)

        btns.addWidget(self.retry_btn)
        btns.addWidget(self.browse_btn)
        btns.addStretch(1)
        btns.addWidget(self.start_btn)
        btns.addWidget(self.close_btn)
        return btns

    # --- Drag & drop ---

    def dragEnterEvent(self, event):
        if self.running:
            return
        mime = event.mimeData()
        if mime.hasUrls() or (mime.hasText() and parse_study_urls(mime.text())):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.running:
            return
        mime = event.mimeData()
        files = [u.toLocalFile() for u in mime.urls() if u.isLocalFile()] if mime.hasUrls() else []
        lists = [f for f in files if f.lower().endswith(".json")]
        if lists:
            self._load_deck_list_file(lists[0])
            return
        pgns = [f for f in files if f.lower().endswith(".pgn")]
        if pgns:
            self._set_items(batch_import.items_from_files(pgns), show_manual=False)
            return
        links = " ".join(u.toString() for u in mime.urls()) if mime.hasUrls() else mime.text()
        parsed = parse_study_urls(links)
        if parsed:
            self._set_items(batch_import.items_from_links(parsed, whole=False), show_manual=False)

    # --- Source management ---

    def _set_items(self, items: list[BatchItem], show_manual: bool = False):
        self.source_items = list(items)
        self.queue = []
        self.links_input.setVisible(show_manual)
        all_files = bool(items) and all(item.is_file for item in items)
        self.batch_spin.setValue(DEFAULT_FILE_BATCH_SIZE if all_files else DEFAULT_BATCH_SIZE)
        self._refresh_source_summary()
        self.refresh_token_banner()

    def _on_links_edited(self):
        if self.running:
            return
        parsed = parse_study_urls(self.links_input.toPlainText())
        self.source_items = batch_import.items_from_links(parsed, whole=False)
        self._refresh_source_summary()
        self.refresh_token_banner()

    def _effective_items(self) -> list[BatchItem]:
        if not self.source_items:
            return []
        if any(item.chapter_id for item in self.source_items) and self.whole_studies.isChecked():
            pairs = [(item.study_id, item.chapter_id) for item in self.source_items if item.study_id]
            return batch_import.items_from_links(pairs, whole=True)
        return list(self.source_items)

    def _refresh_source_summary(self):
        chapter_links = sum(1 for item in self.source_items if item.chapter_id)
        if chapter_links and len(self.source_items) > 1:
            self.whole_studies.setText(
                tr("batch.whole_studies", count=chapter_links, total=len(self.source_items))
            )
            self.whole_studies.show()
        else:
            self.whole_studies.hide()

        items = self._effective_items()
        if not items:
            self.source_label.setText(tr("batch.source_empty"))
        elif all(item.is_file for item in items):
            self.source_label.setText(tr("batch.source_files", count=len(items)))
        else:
            self.source_label.setText(tr("batch.source_links", count=len(items)))
        if not self.running:
            self.start_btn.setEnabled(bool(items or self.queue))
            self._update_counts()

    def refresh_token_banner(self):
        items = self.queue or self._effective_items()
        if items and all(item.is_file for item in items):
            self.concurrency_label.setText(tr("batch.concurrency_files"))
            self.token_btn.hide()
            return
        token = lichess_token()
        if token:
            workers = study_concurrency(token)
            self.concurrency_label.setText(tr("batch.concurrency_token", workers=workers))
            self.token_btn.hide()
        else:
            self.concurrency_label.setText(tr("batch.concurrency_anon"))
            self.token_btn.setVisible(self.ask_token is not None and not self.running)

    def on_pick_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            tr("source.file_dialog_title"),
            get_config().get("last_dir", ""),
            tr("source.file_filter"),
        )
        if paths:
            update_config({"last_dir": os.path.dirname(paths[0])})
            self._set_items(batch_import.items_from_files(paths), show_manual=False)

    def on_pick_deck_list(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("deck_list.file_title"),
            get_config().get("last_dir", ""),
            tr("deck_list.file_filter"),
        )
        if path:
            update_config({"last_dir": os.path.dirname(path)})
            self._load_deck_list_file(path)

    def _load_deck_list_file(self, path: str):
        root = decks.root_name(get_config().get("deck_root"))
        try:
            with open(path, encoding="utf-8-sig") as f:
                found = decks.deck_list(json.load(f), root)
        except (OSError, UnicodeDecodeError, ValueError) as e:
            showWarning(tr("deck_list.read_failed", error=e), parent=self)
            return
        if not found.decks:
            showWarning(tr("deck_list.none"), parent=self)
            return
        study_decks = dict(get_config().get("study_decks", {}))
        study_decks.update(found.decks)
        update_config({"study_decks": study_decks})
        self._append_log(tr("deck_list.done", count=len(found.decks), root=root))
        self._set_items(batch_import.items_from_deck_list(found.decks), show_manual=False)

    def on_add_token(self):
        if self.running or not self.ask_token:
            return
        # Close modal dialog so ImportWindow can display the Puzzles token panel, then reopen
        self.reopen_for_token = list(self.queue) if self.queue else self._effective_items()
        self.accept()

    # --- Batch execution ---

    def _set_controls_enabled(self, enabled: bool):
        for widget in (
            self.links_input,
            self.pick_files_btn,
            self.pick_list_btn,
            self.include_games,
            self.split_lines,
            self.key_moves,
            self.skip_imported,
            self.update_existing,
            self.whole_studies,
            self.batch_spin,
        ):
            widget.setEnabled(enabled)
        self.token_btn.setVisible(
            enabled and self.ask_token is not None and not lichess_token() and not self._all_files()
        )

    def _all_files(self) -> bool:
        items = self.queue or self._effective_items()
        return bool(items) and all(item.is_file for item in items)

    def on_primary(self):
        if self.running:
            self.stop_requested = True
            self.start_btn.setEnabled(False)
            self.status_label.setText(tr("batch.stopping"))
            return
        if self.queue:
            self._start_run(list(self.queue), resuming=True)
            return
        items = self._effective_items()
        if not items:
            showWarning(tr("batch.no_items"), parent=self)
            return
        self._start_run(items, resuming=False)

    def on_retry_failed(self):
        if self.running or not self.failed_items:
            return
        retry = list(self.failed_items)
        self.failed_items = []
        self.totals["done"] = max(0, self.totals["done"] - len(retry))
        self.totals["errors"] = max(0, self.totals["errors"] - len(retry))
        self.retry_btn.hide()
        self._start_run(retry, resuming=True)

    def on_browse(self):
        if self.all_nids:
            browse(self.all_nids)

    def on_copy_log(self):
        text = self.log.toPlainText().strip()
        if not text:
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
            tooltip(tr("batch.log_copied"), parent=self)

    def _start_run(self, items: list[BatchItem], resuming: bool):
        config = get_config()
        if anki_ops.default_base(config.get("base_note_type", "")) is None:
            showWarning(tr("plan.no_template"), parent=self)
            return

        options = BatchOptions(
            include_games=self.include_games.isChecked(),
            split_lines=self.split_lines.isChecked(),
            key_moves=self.key_moves.isChecked(),
            update_existing=self.update_existing.isChecked(),
            skip_imported=self.skip_imported.isChecked(),
            strip_anno=bool(config.get("strip_anno", True)),
            batch_size=self.batch_spin.value(),
        )
        self._current_options = options
        update_config(
            {
                "include_games": options.include_games,
                "split_lines": options.split_lines,
                "key_moves": options.key_moves,
                "study_update_existing": options.update_existing,
            }
        )

        self.imported_ids = (
            {sid.lower() for sid, _, _ in anki_ops.imported_studies(mw.col)}
            if options.skip_imported
            else set()
        )
        to_process, pre_skipped = batch_import.partition_skipped(items, self.imported_ids)

        if not resuming:
            self._log_entries.clear()
            self.log.clear()
            self.copy_log_btn.setEnabled(False)
            self.failed_items = []
            self.error_lines = []
            self.all_nids = []
            self.other_type = {}
            self.totals = {
                "done": len(pre_skipped),
                "total": len(items),
                "created": 0,
                "updated": 0,
                "unchanged": 0,
                "skipped": 0,
                "skipped_studies": len(pre_skipped),
                "errors": 0,
            }
        else:
            self.totals["done"] += len(pre_skipped)
            self.totals["skipped_studies"] += len(pre_skipped)
            if self.totals["total"] < self.totals["done"] + len(to_process):
                self.totals["total"] = self.totals["done"] + len(to_process)

        if pre_skipped:
            self._append_log(tr("batch.log_skipped_preflight", count=len(pre_skipped)))

        self.queue = to_process
        self.batch_index = 0
        self.total_batches = math.ceil(len(self.queue) / options.batch_size) if self.queue else 0
        self.stop_requested = False
        self.rate_limited = False
        self.needs_token = False

        self.progress.setRange(0, max(1, self.totals["total"]))
        self.progress.setValue(self.totals["done"])
        self._update_counts()

        if not self.queue:
            self.status_label.setText(tr("batch.done_all_skipped", count=len(pre_skipped)))
            style_primary(self.start_btn)
            self.start_btn.setText(tr("batch.start"))
            self.start_btn.setEnabled(bool(self._effective_items()))
            return

        self.running = True
        self._set_controls_enabled(False)
        self.retry_btn.hide()
        style_danger(self.start_btn)
        self.start_btn.setText(tr("batch.stop"))
        self.start_btn.setEnabled(True)
        self._run_next_batch()

    def _run_next_batch(self):
        if self._closed:
            return
        if self.stop_requested or self.rate_limited or not self.queue:
            self._finish()
            return

        options = self._current_options
        chunk = self.queue[: options.batch_size]
        rest = self.queue[options.batch_size :]
        self.batch_index += 1
        batch_num = self.batch_index
        total_batches = self.total_batches
        token = lichess_token()
        workers = 1 if all(item.is_file for item in chunk) else study_concurrency(token)
        is_files = all(item.is_file for item in chunk)

        def status_text(wait_text: str = "") -> str:
            key = "batch.reading_files" if is_files else "batch.fetching"
            base = tr(
                key,
                batch=batch_num,
                total_batches=total_batches,
                count=len(chunk),
                workers=workers,
                done=self.totals["done"],
                total=self.totals["total"],
            )
            return f"{base} {wait_text}".strip()

        self.status_label.setText(status_text())

        def on_item_done(_item: BatchItem, _ok: bool, _err: Exception | None):
            def update():
                if self._closed:
                    return
                self.totals["done"] += 1
                self.progress.setValue(min(self.totals["done"], self.totals["total"]))
                self.status_label.setText(status_text())
                self._update_counts()

            mw.taskman.run_on_main(update)

        def on_wait(seconds: int, key: str):
            text = tr(key, seconds=seconds) if seconds and key else ""
            mw.taskman.run_on_main(lambda t=text: not self._closed and self.status_label.setText(status_text(t)))

        def fetch_chunk() -> BatchFetchResult:
            return batch_import.fetch_batch(
                chunk,
                token=token,
                cancelled=lambda: self.stop_requested or self._closed,
                on_item_done=on_item_done,
                on_wait=on_wait,
            )

        def on_fetched(fut):
            if self._closed:
                return
            try:
                fetched: BatchFetchResult = fut.result()
            except Exception as e:
                self.queue = [*chunk, *rest]
                self._append_log(tr("batch.log_error", name=f"#{batch_num}", error=error_text(e)), is_error=True)
                self._finish()
                return

            self.queue = [*fetched.pending, *rest]
            if fetched.rate_limited:
                self.rate_limited = True
                self.needs_token = True
            if fetched.cancelled:
                self.stop_requested = True

            for err in fetched.errors:
                self._record_error(err)

            if not fetched.downloaded:
                self._update_counts()
                self._run_next_batch()
                return

            self._commit_fetched_batch(fetched, batch_num, total_batches)

        mw.taskman.run_in_background(fetch_chunk, on_fetched)

    def _commit_fetched_batch(self, fetched: BatchFetchResult, batch_num: int, total_batches: int):
        self.status_label.setText(
            tr("batch.committing", batch=batch_num, total_batches=total_batches, count=len(fetched.downloaded))
        )
        config = get_config()
        options = self._current_options
        batch_stats: dict = {}
        batch_errors: list[ItemError] = []
        undo_label = tr("batch.undo", batch=batch_num, total_batches=total_batches)

        def op(col):
            return commit_batch(
                col,
                fetched.downloaded,
                options,
                config,
                batch_stats,
                batch_errors,
                undo_label=undo_label,
                skip_ids=self.imported_ids,
            )

        def on_committed(_changes):
            if self._closed:
                return
            if fetched.versions:
                versions = dict(get_config().get("study_versions", {}))
                versions.update(fetched.versions)
                update_config({"study_versions": versions})
            for study in fetched.downloaded:
                if study.item.study_id:
                    self.imported_ids.add(study.item.study_id.lower())
            for err in batch_errors:
                self._record_error(err)
            for key in ("created", "updated", "unchanged", "skipped", "skipped_studies"):
                self.totals[key] += batch_stats.get(key, 0)
            new_nids = batch_stats.get("nids", [])
            if new_nids:
                self.all_nids.extend(new_nids)
                self.browse_btn.show()
            for name, nids in (batch_stats.get("other_type") or {}).items():
                self.other_type.setdefault(name, []).extend(nids)
            self._append_log(
                tr(
                    "batch.log_batch_done",
                    batch=batch_num,
                    total_batches=total_batches,
                    studies=len(fetched.downloaded),
                    created=batch_stats.get("created", 0),
                    updated=batch_stats.get("updated", 0),
                    unchanged=batch_stats.get("unchanged", 0),
                )
            )
            self._update_counts()
            self._run_next_batch()

        def on_failed(e: Exception):
            if self._closed:
                return
            # Re-queue this batch's items so Resume doesn't drop them if commit failed before saving
            retry_items = [study.item for study in fetched.downloaded]
            self.queue = [*retry_items, *self.queue]
            self.totals["done"] = max(0, self.totals["done"] - len(retry_items))
            self.progress.setValue(min(self.totals["done"], self.totals["total"]))
            self._append_log(tr("batch.log_error", name=f"#{batch_num}", error=error_text(e)), is_error=True)
            self.stop_requested = True
            self._finish()

        CollectionOp(parent=self, op=op).success(on_committed).failure(on_failed).run_in_background()

    def _record_error(self, item_err: ItemError):
        self.totals["errors"] += 1
        self.failed_items.append(item_err.item)
        err = item_err.error
        if isinstance(err, LichessError) and err.key in ("error.no_access", "error.rate_limited"):
            self.needs_token = True
        msg = error_text(err)
        line = f"{item_err.item.display_name}: {msg}"
        self.error_lines.append(line)
        self._append_log(tr("batch.log_error", name=item_err.item.display_name, error=msg), is_error=True)

    def _finish(self):
        self.running = False
        self._set_controls_enabled(True)
        self._update_counts()

        if self.rate_limited:
            summary = tr("batch.done_rate_limited", pending=len(self.queue))
        elif self.stop_requested and self.queue:
            summary = tr("batch.done_stopped", pending=len(self.queue))
        else:
            summary = tr(
                "batch.done_ok",
                created=self.totals["created"],
                updated=self.totals["updated"],
                unchanged=self.totals["unchanged"],
            )
        self.status_label.setText(summary)

        style_primary(self.start_btn)
        if self.queue:
            self.start_btn.setText(tr("batch.resume", count=len(self.queue)))
            self.start_btn.setEnabled(True)
        else:
            self.start_btn.setText(tr("batch.start"))
            self.start_btn.setEnabled(bool(self._effective_items()))

        if self.failed_items:
            self.retry_btn.setText(tr("batch.retry_failed", count=len(self.failed_items)))
            self.retry_btn.show()
        else:
            self.retry_btn.hide()

        self.refresh_token_banner()

        if self.all_nids and self.on_imported:
            self.on_imported()

        if self.other_type:
            targets = ", ".join(f"{name} ({len(nids)})" for name, nids in self.other_type.items())
            count = sum(len(nids) for nids in self.other_type.values())
            if askUser(tr("result.other_type", count=count, targets=targets), parent=self):
                browse([nid for nids in self.other_type.values() for nid in nids])
        elif self.totals["created"] or self.totals["updated"]:
            tooltip(summary, parent=self)

    def _update_counts(self):
        t = self.totals
        total = t["total"] or len(self._effective_items())
        pct = int(100 * t["done"] / total) if total and (self.running or t["done"]) else 0
        self.pct_label.setText(f"{pct}%" if (self.running or t["done"]) else "")

        parts = [tr("batch.stat_done", done=t["done"], total=total)]
        solved_c = result_color("solved", self)
        failed_c = result_color("failed", self)
        created_txt = tr("batch.stat_created", created=t["created"])
        if t["created"] and solved_c is not None:
            created_txt = f'<span style="color: {solved_c.name()};">{created_txt}</span>'
        parts.append(created_txt)
        if t["updated"]:
            parts.append(tr("batch.stat_updated", updated=t["updated"]))
        if t["skipped_studies"]:
            parts.append(tr("batch.stat_skipped", skipped=t["skipped_studies"]))
        if t["errors"]:
            err_txt = tr("batch.stat_errors", errors=t["errors"])
            if failed_c is not None:
                err_txt = f'<span style="color: {failed_c.name()};">{err_txt}</span>'
            parts.append(err_txt)
        self.counts_label.setText(" &middot; ".join(parts))

    def _append_log(self, line: str, is_error: bool = False):
        self._log_entries.append((line, is_error))
        if not self.errors_only_check.isChecked() or is_error:
            self.log.appendPlainText(line)
        self.copy_log_btn.setEnabled(bool(self.log.toPlainText().strip()))

    def _render_log(self):
        only_errors = self.errors_only_check.isChecked()
        lines = [line for line, is_err in self._log_entries if not only_errors or is_err]
        self.log.setPlainText("\n".join(lines))
        self.copy_log_btn.setEnabled(bool(lines))

    def done(self, result: int):
        save_window(self, WINDOW_KEY)
        super().done(result)

    def closeEvent(self, event):
        if self.running:
            self.stop_requested = True
            self.start_btn.setEnabled(False)
            self.status_label.setText(tr("batch.close_running"))
            event.ignore()
            return
        self._closed = True
        save_window(self, WINDOW_KEY)
        super().closeEvent(event)
