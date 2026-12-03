"""
Puzzles tab of the import window, from what you see first to what you do least:

- Puzzle links and history. The Lichess token editor opens when a command needs
  it or the user chooses to edit it.
- Overview: your Lichess puzzles in Anki (all, failed, solved), the last sync and the
  account, with Sync now (see puzzle_sync.py), Themes and training
  (puzzle_themes_dialog.py) and a menu with the token and "Remove solved puzzles".
- Sync and cards: what the sync imports (only the failed ones by default) and when, the
  deck (a subdeck per main theme) and "Start with the opponent's move", for the sync and
  for importing here.
- Pick from your history: your activity (the latest puzzles or all of them, from the
  activity cache: only what is new is read from Lichess) or puzzle links, to check and
  import. Only the failed ones are listed unless "Include solved". The checked ones are
  fetched with their game when imported, so the card starts with the opponent's last move.
"""

from __future__ import annotations

import io
import math
import time
from typing import Callable

import aqt
from aqt import mw
from aqt.operations import CollectionOp, QueryOp
from aqt.operations.note import remove_notes
from aqt.qt import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QKeySequence,
    QLabel,
    QLineEdit,
    QPushButton,
    QShortcut,
    QSignalBlocker,
    QSize,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStyle,
    Qt,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from aqt.utils import askUser, showWarning, tooltip

from . import anki_ops, decks, puzzle_cache, puzzle_sync
from .chess_lib import chess
from .i18n import tr
from .lichess_api import parse_puzzle_ids
from .puzzle_themes import puzzle_stats, solved_search, theme_names
from .puzzle_themes_dialog import PuzzleThemesDialog
from .puzzles import REQUEST_PAUSE, PuzzleCard, activity_card, load_puzzles, readable
from .sync_flow import stop_text
from .token_panel import TokenPanel, token_events
from .ui_common import (
    BoardPreview,
    LichessProgress,
    SortKeyItem,
    StatusLabel,
    browse,
    divider,
    error_text,
    footer_button,
    get_config,
    lichess_token,
    menu_button,
    muted_label,
    paint_status,
    plan_text,
    readonly_item,
    restore_columns,
    result_color,
    save_columns,
    section_header,
    source_row,
    style_primary,
    update_config,
)

COL_CHECK, COL_PUZZLE, COL_DATE, COL_RATING, COL_RESULT, COL_STATUS, COL_DECK, COL_THEMES = range(8)
COLUMN_WIDTHS = {
    COL_CHECK: 28,
    COL_PUZZLE: 80,
    COL_DATE: 90,
    COL_RATING: 60,
    COL_RESULT: 80,
    COL_STATUS: 90,
    COL_DECK: 190,
}
COLUMNS_KEY = "puzzleImportColumns3"  # the Deck column and the new order changed the layout
MAX_LATEST = 10000
SECONDS_PER_PUZZLE = REQUEST_PAUSE + 0.3  # fetching a puzzle's game, with the pause
PAGE_EMPTY, PAGE_LIST = range(2)


def date_text(ms: int | None) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ms / 1000)) if ms else ""


def result_key(card: PuzzleCard) -> str:
    return {True: "solved", False: "failed"}.get(card.win, "")


def result_text(card: PuzzleCard) -> str:
    """Your result: Solved or Failed (coloured by result_color)."""
    return {True: tr("puzzle.solved"), False: tr("puzzle.failed")}.get(card.win, "")


def activity_cards(entries: list[dict]) -> tuple[list[PuzzleCard], int]:
    """Cards of activity entries, without requests, and how many couldn't be read."""
    cards, unreadable = [], 0
    for entry in entries:
        try:
            cards.append(activity_card(entry))
        except (KeyError, TypeError, ValueError, AssertionError):  # a position python-chess can't read
            unreadable += 1
    return cards, unreadable


class PuzzleSources(QWidget):
    """Keep the two independent sources on one row while both inputs fit."""

    def __init__(self, links: QWidget, history: QWidget):
        super().__init__()
        self.links, self.history = links, history
        self.rows = QBoxLayout(QBoxLayout.Direction.TopToBottom, self)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(8)
        self.rows.addWidget(links, 1)
        self.rows.addWidget(history)

    def minimumSizeHint(self):
        links, history = self.links.minimumSizeHint(), self.history.minimumSizeHint()
        height = max(links.height(), history.height())
        if self.rows.direction() == QBoxLayout.Direction.TopToBottom:
            height = links.height() + self.rows.spacing() + history.height()
        return QSize(max(links.width(), history.width()), height)

    def resizeEvent(self, event):
        needed = self.links.minimumSizeHint().width() + self.rows.spacing() + self.history.minimumSizeHint().width()
        direction = (
            QBoxLayout.Direction.LeftToRight
            if event.size().width() >= needed else QBoxLayout.Direction.TopToBottom
        )
        if direction != self.rows.direction():
            self.rows.setDirection(direction)
            self.updateGeometry()
        super().resizeEvent(event)


class PuzzleImportPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.config = get_config()
        self.cards: list[PuzzleCard] = []
        self.statuses: list[str] = []
        self.summary_note = ""  # under the count: how the last load or import went
        self.entries: dict[str, dict] = {}  # your activity, by puzzle id: the card without the game
        self.last_nids: list[int] = []
        # Loading checks only the failed puzzles (the last of the two buttons clicked)
        self.failed_first = bool(self.config.get("puzzle_failed_only", True))
        self.base = anki_ops.default_base(self.config.get("base_note_type", ""))
        root = decks.root_name(self.config.get("deck_root"))
        self.default_deck = f"{root}::{tr('deck.puzzles')}"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)
        self.token_panel = TokenPanel(self)
        layout.addLayout(self.sources_section())
        layout.addWidget(self.token_panel)
        layout.addWidget(divider(self))
        layout.addLayout(self.overview())
        layout.addWidget(divider(self))
        layout.addLayout(self.settings_section())
        layout.addWidget(divider(self))
        layout.addLayout(self.history_section(), 1)
        self.add_shortcuts()
        # Without a note type, the window's banner says so above the tabs
        self.update_sync_status()
        token_events.changed.connect(self.update_sync_status)
        puzzle_sync.add_listener(self.after_sync)

    def set_base(self, base):
        self.base = base
        self.update_plan()

    # --- Sections ---

    def option_check(self, key: str, tip: str, config_key: str, default: bool) -> QCheckBox:
        """A checkbox saved in the config as soon as it changes."""
        check = QCheckBox(tr(key))
        check.setToolTip(tr(tip))
        check.setChecked(bool(self.config.get(config_key, default)))
        check.toggled.connect(lambda _: self.save_options(config_key))
        return check

    def overview(self) -> QHBoxLayout:
        """Your puzzles in Anki at a glance, and what you do most: sync, train a theme."""
        row = QHBoxLayout()
        row.setSpacing(12)

        text = QVBoxLayout()
        text.setSpacing(4)
        title = section_header(tr("puzzle.overview_title"))
        self.counts_label = QLabel("")
        self.counts_label.setTextFormat(Qt.TextFormat.RichText)
        self.counts_label.setWordWrap(True)
        self.sync_status = muted_label("")
        self.sync_status.setWordWrap(True)
        text.addWidget(title)
        text.addWidget(self.counts_label)
        text.addWidget(self.sync_status)
        row.addLayout(text, 1)

        btn_themes = footer_button(QPushButton(tr("puzzle.themes_button")), min_width=0)
        btn_themes.setToolTip(tr("puzzle.themes_button_tip"))
        btn_themes.clicked.connect(self.on_themes)
        self.sync_btn = footer_button(QPushButton(tr("puzzle.sync_now")), min_width=0)
        self.sync_btn.setToolTip(tr("puzzle.sync_now_tip"))
        self.sync_btn.clicked.connect(self.on_sync)
        style_primary(self.sync_btn)

        # Seldom used, and one of them deletes notes: out of the way, in a menu
        more = menu_button(tr("puzzle.more"))
        menu = more.menu()
        menu.setToolTipsVisible(True)
        self.token_action = menu.addAction(tr("puzzle.menu_change_token"), self.on_change_token)
        self.remove_token_action = menu.addAction(tr("puzzle.menu_remove_token"), self.on_remove_token)
        menu.addSeparator()
        remove = menu.addAction(tr("puzzle.remove_solved"), self.on_remove_solved)
        remove.setToolTip(tr("puzzle.remove_solved_tip"))
        menu.aboutToShow.connect(self.update_menu)

        for widget in (btn_themes, self.sync_btn, more):
            row.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def settings_section(self) -> QVBoxLayout:
        """What the sync imports and when, and where the cards go (the sync's and the import's)."""
        section = QVBoxLayout()
        section.setSpacing(8)
        section.addWidget(section_header(tr("puzzle.section_settings")))

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)

        self.sync_mode = QComboBox()
        self.sync_mode.setMinimumHeight(30)
        self.sync_mode.addItem(tr("puzzle.failed_only"), True)
        self.sync_mode.addItem(tr("puzzle.sync_all"), False)
        self.sync_mode.setCurrentIndex(1 if self.config.get("puzzle_sync_solved", False) else 0)
        self.sync_mode.setToolTip(tr("puzzle.sync_mode_tip"))
        self.sync_mode.currentIndexChanged.connect(lambda _: self.save_options("puzzle_sync_solved"))
        self.sync_on_open = self.option_check(
            "puzzle.sync_on_open", "puzzle.sync_on_open_tip", "puzzle_sync_on_open", True
        )
        self.sync_hourly = self.option_check("puzzle.sync_hourly", "puzzle.sync_hourly_tip", "puzzle_sync_hourly", True)
        self.sync_button = self.option_check(
            "puzzle.sync_button_check", "puzzle.sync_button_tip", "puzzle_sync_button", True
        )
        sync = QHBoxLayout()
        sync.setSpacing(14)
        for check in (self.sync_on_open, self.sync_hourly, self.sync_button):
            sync.addWidget(check)
        sync.addStretch(1)

        self.deck_edit = QLineEdit(self.config.get("puzzle_deck") or self.default_deck)
        self.deck_edit.setMinimumHeight(30)
        self.deck_edit.setToolTip(tr("puzzle.deck_tip"))
        self.deck_edit.editingFinished.connect(lambda: self.save_options("puzzle_deck"))
        self.fetch_games = QCheckBox(tr("puzzle.fetch_games"))
        self.fetch_games.setToolTip(tr("puzzle.fetch_games_tip"))
        self.fetch_games.setChecked(bool(self.config.get("puzzle_fetch_games", True)))
        self.fetch_games.toggled.connect(lambda _: (self.update_plan(), self.save_options("puzzle_fetch_games")))
        deck = QHBoxLayout()
        deck.setSpacing(8)
        deck.addWidget(self.deck_edit, 1)
        deck.addWidget(self.fetch_games)
        hint = muted_label(tr("puzzle.deck_hint"))
        hint.setWordWrap(True)

        grid.addWidget(QLabel(tr("puzzle.sync_import")), 0, 0)
        grid.addWidget(self.sync_mode, 0, 1, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(QLabel(tr("puzzle.automatically")), 1, 0)
        grid.addLayout(sync, 1, 1)
        grid.addWidget(QLabel(tr("puzzle.deck_label")), 2, 0)
        grid.addLayout(deck, 2, 1)
        grid.addWidget(hint, 3, 1)
        section.addLayout(grid)
        return section

    def sources_section(self) -> QVBoxLayout:
        section = QVBoxLayout()
        section.setSpacing(8)
        history = QWidget()
        history_row = QHBoxLayout(history)
        history_row.setContentsMargins(0, 0, 0, 0)
        history_row.setSpacing(8)
        self.max_spin = QSpinBox()
        self.max_spin.setAccessibleName(tr("puzzle.history_limit"))
        self.max_spin.setRange(1, MAX_LATEST)
        self.max_spin.setValue(int(self.config.get("puzzle_max", 50)))
        self.all_check = QCheckBox(tr("puzzle.all"))
        self.all_check.setToolTip(tr("puzzle.all_tip"))
        self.all_check.toggled.connect(lambda on: self.max_spin.setEnabled(not on))
        self.all_check.setChecked(bool(self.config.get("puzzle_all", False)))
        self.max_spin.setEnabled(not self.all_check.isChecked())
        btn_activity = QPushButton(tr("puzzle.load_activity"))
        btn_activity.setAutoDefault(False)
        btn_activity.setToolTip(tr("puzzle.token_tip"))
        btn_activity.clicked.connect(self.on_load_activity)
        btn_reload = QToolButton()
        btn_reload.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
        btn_reload.setToolTip(tr("puzzle.reload_tip"))
        btn_reload.setAccessibleName(tr("puzzle.reload_label"))
        btn_reload.clicked.connect(self.on_reload)
        self.links_edit = QLineEdit()
        self.links_edit.setPlaceholderText(tr("puzzle.links_placeholder"))
        self.links_edit.setAccessibleName(tr("puzzle.links_label"))
        self.links_edit.setMinimumWidth(155)
        self.links_edit.setClearButtonEnabled(True)
        self.links_edit.returnPressed.connect(self.on_load_links)
        btn_links = QPushButton(tr("puzzle.load_links"))
        btn_links.clicked.connect(self.on_load_links)
        links = QWidget()
        links_row = source_row(self.links_edit, btn_links)
        links_row.setContentsMargins(0, 0, 0, 0)
        links.setLayout(links_row)
        for control in (self.max_spin, btn_activity, btn_reload):
            control.setMinimumHeight(30)
        for widget in (QLabel(tr("puzzle.last")), self.max_spin, self.all_check, btn_activity, btn_reload):
            history_row.addWidget(widget)
        history_row.addStretch(1)
        section.addWidget(PuzzleSources(links, history))
        return section

    def history_section(self) -> QVBoxLayout:
        rows = QVBoxLayout()
        rows.setSpacing(8)
        rows.addWidget(section_header(tr("puzzle.section_history")))

        # Only while there is something to say: what was loaded or imported
        self.summary = StatusLabel("")
        self.summary.setWordWrap(True)
        self.summary.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.summary.linkActivated.connect(lambda _: self.last_nids and browse(self.last_nids))
        rows.addWidget(self.summary)

        # Nothing loaded yet: what this part is for; then the list
        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty_page())
        self.stack.addWidget(self.list_page())
        rows.addWidget(self.stack, 1)
        return rows

    def empty_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel(f"<h3>{tr('puzzle.empty_title')}</h3>")
        text = muted_label(tr("puzzle.empty_hint"))
        text.setWordWrap(True)
        for label in (title, text):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addStretch(2)
        layout.addWidget(title)
        layout.addWidget(text)
        layout.addStretch(3)
        return page

    def list_page(self) -> QWidget:
        page = QWidget()
        rows = QVBoxLayout(page)
        rows.setContentsMargins(0, 0, 0, 0)

        # Filter, the solved ones, and checking many puzzles at once
        selection = QHBoxLayout()
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText(tr("puzzle.filter_placeholder"))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self.apply_filter)
        selection.addWidget(self.filter_edit, 1)
        # The solved puzzles are hidden unless asked for, as the sync leaves them out by default
        self.show_solved = QCheckBox(tr("puzzle.show_solved"))
        self.show_solved.setToolTip(tr("puzzle.show_solved_tip"))
        self.show_solved.setChecked(bool(self.config.get("puzzle_show_solved", False)))
        self.show_solved.toggled.connect(self.on_show_solved)
        selection.addWidget(self.show_solved)
        selection.addSpacing(12)
        selection.addWidget(muted_label(tr("puzzle.check")))
        for key, tip, slot in (
            ("puzzle.check_all", "puzzle.check_all_tip", self.check_all),
            ("puzzle.check_failed", "puzzle.check_failed_tip", self.check_failed),
            ("puzzle.check_none", "", self.uncheck_all),
        ):
            btn = QPushButton(tr(key))
            btn.setAutoDefault(False)
            if tip:
                btn.setToolTip(tr(tip))
            btn.clicked.connect(slot)
            selection.addWidget(btn)
        rows.addLayout(selection)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            [
                "",
                tr("puzzle.table.puzzle"),
                tr("puzzle.table.date"),
                tr("puzzle.table.rating"),
                tr("puzzle.table.result"),
                tr("table.status"),
                tr("puzzle.table.deck"),
                tr("puzzle.table.themes"),
            ]
        )
        self.table.horizontalHeaderItem(COL_DECK).setToolTip(tr("puzzle.table.deck_tip"))
        for col, width in COLUMN_WIDTHS.items():
            self.table.setColumnWidth(col, width)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.itemChanged.connect(lambda item: self.update_plan())
        self.table.currentCellChanged.connect(lambda row, *_: self.show_preview(row))
        restore_columns(self.table, COLUMNS_KEY)
        self.preview = BoardPreview(none_text=tr("puzzle.preview_none"))
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.table)
        splitter.addWidget(self.preview)
        splitter.setStretchFactor(0, 1)
        splitter.setCollapsible(0, False)
        rows.addWidget(splitter, 1)

        bottom = QHBoxLayout()
        self.update_existing = QCheckBox(tr("form.update_existing"))
        self.update_existing.setToolTip(tr("form.update_existing_tip"))
        self.update_existing.setChecked(bool(self.config.get("puzzle_update_existing", self.config.get("update_existing"))))
        self.update_existing.toggled.connect(lambda _: self.update_plan())
        self.plan_label = muted_label("")
        self.plan_label.setWordWrap(True)
        self.import_btn = QPushButton(tr("button.import"))
        self.import_btn.setToolTip(tr("puzzle.import_tip"))
        self.import_btn.setAutoDefault(False)
        self.import_btn.setEnabled(False)
        self.import_btn.clicked.connect(self.on_import)
        style_primary(self.import_btn)
        bottom.addWidget(self.update_existing)
        bottom.addWidget(self.plan_label, 1)
        bottom.addWidget(self.import_btn)
        rows.addLayout(bottom)
        return page

    def add_shortcuts(self):
        """Ctrl+F: the filter; Ctrl+Enter: import; Space: check or uncheck the selected rows."""
        for keys, slot in (
            ("Ctrl+F", lambda: (self.filter_edit.setFocus(), self.filter_edit.selectAll())),
            ("Ctrl+Return", self.on_import),
        ):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)
        space = QShortcut(QKeySequence("Space"), self.table)
        space.setContext(Qt.ShortcutContext.WidgetShortcut)
        space.activated.connect(self.toggle_selected)

    def save_layout(self):
        save_columns(self.table, COLUMNS_KEY)

    def preset_settings(self) -> dict:
        return {
            "latest": self.max_spin.value(),
            "all_history": self.all_check.isChecked(),
            "failed_first": self.failed_first,
            "show_solved": self.show_solved.isChecked(),
            "fetch_games": self.fetch_games.isChecked(),
            "update_existing": self.update_existing.isChecked(),
            "deck": decks.clean_deck_name(self.deck_edit.text()) or self.default_deck,
        }

    def apply_preset(self, settings: dict) -> None:
        previous = self.preset_settings()
        self.max_spin.setValue(settings.get("latest", previous["latest"]))
        self.all_check.setChecked(settings.get("all_history", previous["all_history"]))
        self.deck_edit.setText(settings.get("deck", previous["deck"]))
        for key, check in (
            ("show_solved", self.show_solved),
            ("fetch_games", self.fetch_games),
            ("update_existing", self.update_existing),
        ):
            with QSignalBlocker(check):
                check.setChecked(settings.get(key, previous[key]))
        self.failed_first = settings.get("failed_first", self.failed_first)
        if self.cards:
            if previous["deck"] != self.deck_edit.text():
                for row in range(self.table.rowCount()):
                    card = self.cards[self.card_index(row)]
                    deck = f"{self.deck_edit.text()}::{decks.puzzle_subdeck(card.themes)}"
                    self.table.item(row, COL_DECK).setToolTip(deck)
            if self.show_solved.isChecked() != previous["show_solved"]:
                self.on_show_solved(self.show_solved.isChecked(), remember=False)
            if self.failed_first != previous["failed_first"]:
                if self.failed_first:
                    self.check_failed()
                else:
                    self.check_all()
            else:
                self.update_plan()

    def save_options(self, *keys: str) -> dict:
        """Save the options used by this action into the current config."""
        deck = decks.clean_deck_name(self.deck_edit.text()) or self.default_deck
        values = {
            "puzzle_max": self.max_spin.value(),
            "puzzle_all": self.all_check.isChecked(),
            "puzzle_failed_only": self.failed_first,
            "puzzle_fetch_games": self.fetch_games.isChecked(),
            "puzzle_deck": "" if deck == self.default_deck else deck,
            "puzzle_sync_solved": not self.sync_mode.currentData(),
            "puzzle_sync_on_open": self.sync_on_open.isChecked(),
            "puzzle_sync_hourly": self.sync_hourly.isChecked(),
            "puzzle_sync_button": self.sync_button.isChecked(),
            "puzzle_show_solved": self.show_solved.isChecked(),
            "puzzle_update_existing": self.update_existing.isChecked(),
        }
        config = update_config({key: values[key] for key in keys})
        if "puzzle_sync_button" in keys:
            puzzle_sync.update_button(config)
        return config

    # --- Overview: sync, themes, the token, removing the solved ones ---

    def update_sync_status(self):
        """The counts of your puzzles in Anki, the last sync and the Lichess account."""
        col = mw.col
        total, failed, _themes = puzzle_stats(anki_ops.puzzle_tag_strings(col)) if col else (0, 0, {})
        solved = len(col.find_notes(solved_search())) if col and total else 0
        counts = [tr("puzzle.chip_total", count=total)]
        if failed > 0:
            c = result_color("failed", self)
            txt = tr("puzzle.chip_failed", count=failed)
            counts.append(f'<span style="color: {c.name()};">{txt}</span>' if c is not None else txt)
        if solved > 0:
            c = result_color("solved", self)
            txt = tr("puzzle.chip_solved", count=solved)
            counts.append(f'<span style="color: {c.name()};">{txt}</span>' if c is not None else txt)
        self.counts_label.setText(" &middot; ".join(counts))
        parts = [puzzle_sync.last_sync_text()]
        if lichess_token():
            user = get_config().get("lichess_token_user", "")
            parts.append(tr("puzzle.account", user=user) if user else tr("token.status_saved"))
        else:
            parts.append(tr("puzzle.no_account"))
        self.sync_status.setText(" · ".join(parts))

    def update_menu(self):
        """The token's entries say what they do now: add one, or change and remove it."""
        has_token = bool(lichess_token())
        self.token_action.setText(tr("puzzle.menu_change_token" if has_token else "puzzle.menu_add_token"))
        self.remove_token_action.setEnabled(has_token)

    def has_token(self) -> bool:
        """Your puzzle activity needs the token: without one, its field says so."""
        if lichess_token():
            return True
        self.token_panel.ask(tr("puzzle.token_needed"))
        return False

    def on_change_token(self):
        self.token_panel.show_editor(True)
        self.token_panel.edit.setFocus()

    def on_remove_token(self):
        if askUser(tr("puzzle.remove_token_ask"), parent=self, defaultno=True):
            self.token_panel.on_remove()

    def on_sync(self):
        if self.has_token():
            self.save_options("puzzle_deck", "puzzle_fetch_games")
            puzzle_sync.sync_puzzles(self, True)

    def after_sync(self, message: str):
        """A sync ended (from here, the menu bar button or on its own)."""
        self.update_sync_status()
        if self.cards:  # the statuses of the puzzles listed
            self.show_cards(self.cards, message, checked_ids=self.checked_ids())

    def on_remove_solved(self):
        """
        Delete the Lichess puzzles you solved from Anki (imported by mistake, say), with
        their cards and reviews, after asking; Edit > Undo brings them back.
        """
        if not mw.col:
            return
        nids = list(mw.col.find_notes(solved_search()))
        if not nids:
            tooltip(tr("puzzle.remove_solved_none"), parent=self)
            return
        if not askUser(tr("puzzle.remove_solved_ask", count=len(nids)), parent=self, defaultno=True):
            return
        def removed(out):
            tooltip(tr("puzzle.remove_solved_done", count=out.count), parent=mw)
            self.update_sync_status()
            if self.cards:  # their statuses: not imported any more (the checks stay as they were)
                self.show_cards(self.cards, self.summary_note, checked_ids=self.checked_ids())

        remove_notes(parent=self, note_ids=nids).success(removed).run_in_background()

    def on_themes(self):
        dialog = PuzzleThemesDialog(self)
        if not dialog.exec() or not dialog.search:
            return
        search = dialog.search
        # This window is modal: Anki's filtered deck window opens once it is closed
        self.window().reject()
        mw.progress.single_shot(
            0, lambda: aqt.dialogs.open("FilteredDeckConfigDialog", mw, search=search), False
        )

    # --- Loading ---

    def on_load_activity(self):
        if not self.has_token():
            return
        token = lichess_token()
        all_history, latest = self.all_check.isChecked(), self.max_spin.value()
        config = self.save_options("puzzle_max", "puzzle_all", "puzzle_failed_only")
        user = puzzle_sync.cache_user(config)
        progress = LichessProgress()

        def load(col):
            # From the activity cache: only the puzzles it lacks come from Lichess. A 429 is
            # waited out in the progress window; Esc stops and keeps what came
            cache, stopped = puzzle_cache.refresh_cached(
                puzzle_cache.FOLDER,
                user,
                token,
                back_to=0 if all_history else None,
                need=None if all_history else latest,
                progress=lambda count: progress.set(tr("puzzle.loading_activity", count=count)),
                cancelled=progress.cancelled,
                wait=progress.wait(),
            )
            entries = cache.entries if all_history else cache.entries[:latest]
            return stopped, entries, *activity_cards(entries)

        QueryOp(parent=self, op=load, success=self.show_activity).failure(
            lambda e: showWarning(error_text(e), parent=self)
        ).with_progress(tr("puzzle.loading_activity", count=0)).without_collection().run_in_background()

    def on_reload(self):
        """Forget the activity cache and load again: results changed on Lichess come with it."""
        if not self.has_token() or not askUser(tr("puzzle.reload_ask"), parent=self):
            return
        puzzle_cache.clear_cache(puzzle_cache.FOLDER, puzzle_sync.cache_user(get_config()))
        self.on_load_activity()

    def show_activity(self, loaded):
        stopped, entries, cards, unreadable = loaded
        self.entries = {e["puzzle"]["id"]: e for e in entries}
        notes = []
        if stopped:
            notes.append(tr(f"puzzle.activity_{stopped}", count=len(entries)))
        if unreadable:
            notes.append(tr("puzzle.unreadable", count=unreadable))
        self.show_cards(cards, "<br>".join(notes))

    def fetch_puzzles(self, entries: list[tuple[str, bool | None, dict | None]], done: Callable):
        """Fetch each puzzle with its game in the background, then done((cards, error))."""
        progress = LichessProgress()

        def fetching(count: int, total: int):
            progress.set(tr("puzzle.loading", done=count, total=total), count, total)

        # A 429 is waited out in the progress window; Esc stops and keeps the ones fetched
        QueryOp(
            parent=self,
            op=lambda col: load_puzzles(entries, fetching, progress.wait(), progress.cancelled),
            success=done,
        ).failure(lambda e: showWarning(error_text(e), parent=self)).with_progress(
            tr("puzzle.loading", done=0, total=len(entries))
        ).without_collection().run_in_background()

    def on_load_links(self):
        ids = parse_puzzle_ids(self.links_edit.text())
        if not ids:
            showWarning(tr("puzzle.invalid_links"), parent=self)
            return
        self.fetch_puzzles([(i, None, None) for i in ids], lambda fetched: self.show_links(fetched, len(ids)))

    def show_links(self, fetched, total: int):
        cards, error = fetched
        if error is not None and not cards and error.key != "error.cancelled":
            showWarning(error_text(error), parent=self)
            return
        self.entries = {}
        self.show_cards(cards, stop_text(error, len(cards), total) if error else "")

    def statuses_of(self, cards: list[PuzzleCard]) -> list[str]:
        """card_status of every card, with one search for the imported puzzles."""
        imported = anki_ops.imported_puzzles(mw.col)
        statuses = []
        for card in cards:
            nids = imported.get(card.puzzle_id)
            if not nids:
                statuses.append("new")
            elif card.opponent_move_first:
                statuses.append(anki_ops.card_status(mw.col, card, True, nids)[0])
            else:
                statuses.append("same")  # from your activity: no game to compare it with
        return statuses

    def show_cards(self, cards: list[PuzzleCard], summary: str = "", checked_ids: set[str] | None = None):
        """
        Fill the table. The puzzles not imported yet are checked (only the failed ones
        after "Only the failed ones", and never the solved ones hidden), or those in
        checked_ids (puzzle IDs).
        """
        self.cards = cards
        self.statuses = self.statuses_of(cards)
        self.summary_note = summary
        self.table.setSortingEnabled(False)
        self.table.setUpdatesEnabled(False)
        self.table.blockSignals(True)
        self.table.setRowCount(len(cards))
        for row, card in enumerate(cards):
            status = self.statuses[row]
            if checked_ids is None:
                checked = (
                    status != "same"
                    and not (self.failed_first and card.win is True)
                    and not self.solved_hidden(card)
                )
            else:
                checked = card.puzzle_id in checked_ids and not self.solved_hidden(card)
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            check.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            check.setData(Qt.ItemDataRole.UserRole, row)  # the card, whatever the sort
            self.table.setItem(row, COL_CHECK, check)
            self.table.setItem(row, COL_DATE, SortKeyItem(date_text(card.date), card.date or 0))
            rating = SortKeyItem(str(card.rating), card.rating)
            rating.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, COL_RATING, rating)
            names = theme_names(card.themes)
            subdeck = decks.puzzle_subdeck(card.themes)
            for col, value, tip in (
                (COL_PUZZLE, card.puzzle_id, card.chapter_url),
                (COL_RESULT, result_text(card), ""),
                (COL_STATUS, tr(f"status.{status}"), tr(f"status.{status}_tip")),
                (COL_DECK, subdeck.replace("::", " › "), f"{self.deck_edit.text()}::{subdeck}"),
                (COL_THEMES, names, names),
            ):
                self.table.setItem(row, col, readonly_item(value, tip))
            color = result_color(result_key(card), self.table)
            if color is not None:
                self.table.item(row, COL_RESULT).setForeground(color)
            paint_status(self.table.item(row, COL_STATUS), status, self.table)
        self.table.blockSignals(False)
        self.table.setUpdatesEnabled(True)
        self.table.setSortingEnabled(True)
        self.stack.setCurrentIndex(PAGE_LIST if cards else PAGE_EMPTY)
        self.update_summary()
        self.apply_filter()

    def update_summary(self):
        """How many puzzles are listed and failed, the solved ones hidden, then the note of the last load."""
        text = (
            tr("puzzle.summary", count=len(self.cards), failed=sum(c.win is False for c in self.cards))
            if self.cards else tr("puzzle.no_cards")
        )
        hidden = sum(self.solved_hidden(c) for c in self.cards)
        if hidden:
            text += " " + tr("puzzle.solved_hidden", count=hidden)
        note = self.summary_note
        self.summary.setText(f"{text}<br>{note}" if note else text)

    def solved_hidden(self, card: PuzzleCard) -> bool:
        """A puzzle you solved, while "Include solved" is off (puzzle links have no result: shown)."""
        return card.win is True and not self.show_solved.isChecked()

    def on_show_solved(self, on: bool, *, remember: bool = True):
        """Show or hide the solved puzzles; hidden ones are unchecked, so they aren't imported."""
        if not on:
            self.table.blockSignals(True)
            for i in range(self.table.rowCount()):
                index = self.card_index(i)
                if index is not None and self.cards[index].win is True:
                    self.table.item(i, COL_CHECK).setCheckState(Qt.CheckState.Unchecked)
            self.table.blockSignals(False)
        self.update_summary()
        self.apply_filter()
        if remember:
            self.save_options("puzzle_show_solved")

    def card_index(self, table_row: int) -> int | None:
        item = self.table.item(table_row, COL_CHECK)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def apply_filter(self):
        """
        Puzzles shown: every word of the filter in their id, themes (keys or names), deck
        or result, and not a solved one while "Include solved" is off.
        """
        words = self.filter_edit.text().lower().split()
        for i in range(self.table.rowCount()):
            index = self.card_index(i)
            card = self.cards[index] if index is not None else None
            text = ""
            if card:
                words_of = [card.puzzle_id, *card.themes, theme_names(card.themes), result_text(card)]
                text = " ".join([*words_of, decks.puzzle_subdeck(card.themes)]).lower()
            hidden = card is not None and self.solved_hidden(card)
            self.table.setRowHidden(i, hidden or not all(w in text for w in words))
        self.show_preview(self.table.currentRow())
        self.update_plan()

    def show_preview(self, table_row: int):
        index = self.card_index(table_row) if table_row >= 0 and not self.table.isRowHidden(table_row) else None
        if index is None:
            self.preview.show_game(None)
            return
        card = self.cards[index]
        try:
            game = chess.pgn.read_game(io.StringIO(card.pgn()))  # built now, the first time
        except (KeyError, TypeError, ValueError, AssertionError):
            self.preview.show_game(None)
            return
        white = game.headers.get("Orientation", "white") == "white"
        start = 1 if card.opponent_move_first else 0  # after the opponent's last move
        caption = f"<b>{card.name}</b><br>{theme_names(card.themes)}"
        self.preview.show_game(game, start, white, caption)

    # --- Checking many at once ---

    def set_checks(self, want: Callable[[PuzzleCard], bool]):
        """
        Check the puzzles shown (the filter applies) that want() picks and importing
        changes (not imported yet, or any with "Update"), and uncheck all the others.
        """
        update = self.update_existing.isChecked()
        self.table.blockSignals(True)
        for i in range(self.table.rowCount()):
            index = self.card_index(i)
            on = (
                not self.table.isRowHidden(i)
                and want(self.cards[index])
                and (update or self.statuses[index] != "same")
            )
            self.table.item(i, COL_CHECK).setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
        self.table.blockSignals(False)
        self.update_plan()

    def check_all(self):
        self.failed_first = False
        self.set_checks(lambda card: True)

    def check_failed(self):
        self.failed_first = True
        self.set_checks(lambda card: card.win is False)

    def uncheck_all(self):
        self.set_checks(lambda card: False)

    def toggle_selected(self):
        """Space: check the selected rows, or uncheck them when the first one is checked."""
        rows = sorted({index.row() for index in self.table.selectionModel().selectedRows()})
        if not rows:
            return
        first = self.table.item(rows[0], COL_CHECK).checkState() == Qt.CheckState.Checked
        state = Qt.CheckState.Unchecked if first else Qt.CheckState.Checked
        self.table.blockSignals(True)
        for row in rows:
            self.table.item(row, COL_CHECK).setCheckState(state)
        self.table.blockSignals(False)
        self.update_plan()

    # --- Import ---

    def checked(self) -> list[int]:
        """Indexes of the checked cards, in their loading order."""
        items = (self.table.item(i, COL_CHECK) for i in range(self.table.rowCount()))
        checked = Qt.CheckState.Checked
        return sorted(item.data(Qt.ItemDataRole.UserRole) for item in items if item.checkState() == checked)

    def checked_ids(self) -> set[str]:
        return {self.cards[index].puzzle_id for index in self.checked()}

    def needs_game(self, index: int, fetch_games: bool, update: bool) -> bool:
        """
        Whether importing a card fetches its puzzle's game first: a new one when "Start
        with the opponent's move" is checked, and every imported one that is updated
        (updating never drops the opponent's move from a note).
        """
        card = self.cards[index]
        if card.opponent_move_first or card.puzzle_id not in self.entries:
            return False
        return fetch_games if self.statuses[index] == "new" else update

    def update_plan(self):
        selected = self.checked() if self.cards else []
        if not selected:
            self.import_btn.setText(tr("button.import"))
            self.import_btn.setEnabled(False)
            if self.cards:
                self.plan_label.setText(tr("plan.no_template" if not self.base else "puzzle.plan_none"))
            else:
                self.plan_label.clear()
            return
        self.import_btn.setText(tr("button.import_cards", count=len(selected)))
        self.import_btn.setEnabled(self.base is not None)
        update, fetch_games = self.update_existing.isChecked(), self.fetch_games.isChecked()
        text = plan_text([self.statuses[i] for i in selected], update) if self.base else tr("plan.no_template")
        fetch = sum(self.needs_game(i, fetch_games, update) for i in selected)
        if self.base and fetch:
            minutes = max(1, math.ceil(fetch * SECONDS_PER_PUZZLE / 60))
            text += " · " + tr("puzzle.fetch_estimate", count=fetch, minutes=minutes)
        hidden = sum(
            self.table.isRowHidden(row) and self.table.item(row, COL_CHECK).checkState() == Qt.CheckState.Checked
            for row in range(self.table.rowCount())
        )
        if hidden:
            text += " · " + tr("puzzle.marked_hidden", count=hidden)
        self.plan_label.setText(text)

    def on_import(self):
        selected = self.checked() if self.cards else []
        if not selected or not self.base:
            return
        update, fetch_games = self.update_existing.isChecked(), self.fetch_games.isChecked()
        self.deck_edit.setText(decks.clean_deck_name(self.deck_edit.text()) or self.default_deck)
        self.save_options(
            "puzzle_deck", "puzzle_fetch_games", "puzzle_show_solved", "puzzle_failed_only", "puzzle_update_existing"
        )
        to_fetch = [i for i in selected if self.needs_game(i, fetch_games, update)]
        if not to_fetch:
            self.import_cards(selected)
            return

        def fetched(result):
            cards, error = result
            for index, card in zip(to_fetch, cards):
                self.cards[index] = card
            left = set(to_fetch[len(cards) :])  # not fetched: they stay checked for later
            note = f"{stop_text(error, len(cards), len(to_fetch))} {tr('puzzle.rest_checked')}" if error else ""
            self.import_cards([i for i in selected if i not in left], left, note)

        self.fetch_puzzles(
            [(self.cards[i].puzzle_id, self.cards[i].win, self.entries[self.cards[i].puzzle_id]) for i in to_fetch],
            fetched,
        )

    def import_cards(self, indexes: list[int], left: set[int] = frozenset(), note: str = ""):
        update = self.update_existing.isChecked()
        left_ids = {self.cards[index].puzzle_id for index in left}
        # A card without its game never replaces an imported note: it would lose the opponent's move
        indexes = [
            i for i in indexes if not (update and self.statuses[i] != "new" and not self.cards[i].opponent_move_first)
        ]
        if not indexes:
            self.show_cards(self.cards, note, checked_ids=left_ids)
            return
        selected = [self.cards[i] for i in indexes]
        try:
            models = {mode: anki_ops.ensure_mode_note_type(self.base, mode) for mode in {c.mode for c in selected}}
        except anki_ops.ChessImportError as e:
            showWarning(str(e), parent=self)
            return
        deck = self.deck_edit.text()
        stats = {}

        def op(col):
            # Their PGN is built here, in the background: about 3 ms a puzzle
            ok, stats["unreadable"] = readable(selected)
            rows = [(card, models[card.mode], decks.puzzle_placement(deck, card.themes)) for card in ok]
            return anki_ops.import_chapters(col, rows, update, True, stats, tr("puzzle.undo"))

        def on_success(_changes):
            result = tr("puzzle.result", **stats)
            self.last_nids = stats.get("nids", [])
            tooltip(result, parent=mw)
            browse_link = tr("result.browse") if self.last_nids else ""
            notes = [note] if note else []
            if stats["unreadable"]:
                notes.append(tr("puzzle.unreadable", count=stats["unreadable"]))
            summary = f"<b>{result}</b> {browse_link}" + "".join(f"<br>{n}" for n in notes)
            self.show_cards(self.cards, summary, checked_ids=left_ids)
            self.update_sync_status()

        CollectionOp(parent=self, op=op).success(on_success).run_in_background()
