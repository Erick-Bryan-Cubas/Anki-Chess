"""
Qt pieces shared by the import pages: config and the saved Lichess token, language,
window and column layout kept in the Anki profile, the wait after a Lichess 429, the
"Paste PGN" dialog, the board preview and the status colours.
"""

from __future__ import annotations

import math
import time
from typing import Callable

import anki.lang
import aqt
from aqt import mw
from aqt.qt import (
    QApplication,
    QByteArray,
    QColor,
    QDialog,
    QFont,
    QFontDatabase,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QIcon,
    QKeySequence,
    QLabel,
    QMenu,
    QPainter,
    QPalette,
    QPixmap,
    QPlainTextEdit,
    QPointF,
    QPolygonF,
    QProgressBar,
    QPushButton,
    QRectF,
    QShortcut,
    Qt,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from aqt.utils import restoreGeom, restoreHeader, saveGeom, saveHeader

from .chess_lib import chess
from .i18n import error_text, resolve_language, set_language, tr  # noqa: F401 (error_text: for the pages)
from .lichess_api import Wait

try:  # Anki ships PyQt6 with the SVG module; without it there is no board preview
    from PyQt6.QtSvgWidgets import QSvgWidget
except ImportError:
    QSvgWidget = None

# Token form with the scopes the add-on uses already checked
TOKEN_URL = (
    "https://lichess.org/account/oauth/token/create"
    "?scopes[]=study:read&scopes[]=puzzle:read&description=AnkiChess%20importer"
)
# Status colours, readable on light and dark themes
STATUS_COLORS = {
    "new": ("#2e7d32", "#81c784"),
    "changed": ("#b26a00", "#ffb74d"),
}


def get_config() -> dict:
    return mw.addonManager.getConfig(__name__) or {}


def update_config(changes: dict) -> dict:
    """Merge the settings changed by one action into the current add-on config."""
    config = get_config()
    config.update(changes)
    mw.addonManager.writeConfig(__name__, config)
    return config


def save_sync_state(since: int, at: int, layout: int) -> None:
    """
    Where the next puzzle sync starts (ms), when this one ran (ms), and the deck and tag
    layout of the puzzles it left in place (puzzle_sync.PUZZLE_LAYOUT).
    """
    update_config(dict(puzzle_sync_since=since, puzzle_sync_at=at, puzzle_sync_layout=layout))


def lichess_token() -> str:
    """The saved Lichess token, read now (pages keep a copy of the config from when they opened)."""
    return str(get_config().get("lichess_token", "")).strip()


def save_token(token: str, user: str) -> None:
    update_config(dict(lichess_token=token.strip(), lichess_token_user=user))


def lichess_waiter(show: Callable[[str], None], cancelled: Callable[[], bool] = lambda: False) -> Wait:
    """
    The wait of a Lichess request after a 429, run in the background: counts the seconds
    down in show(text) on the main thread (show("") when done) and gives up if cancelled().
    """

    def wait(seconds: float, key: str) -> bool:
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if cancelled():
                return False
            text = tr(key, seconds=math.ceil(left))
            mw.taskman.run_on_main(lambda text=text: show(text))
            time.sleep(min(1.0, left))
        mw.taskman.run_on_main(lambda: show(""))
        return not cancelled()

    return wait


class LichessProgress:
    """
    The progress window of a Lichess task run with QueryOp(...).with_progress(): its label
    (and bar), a 429 counted down in it, and Esc. shown=False, for a task run on its own
    without a window: nothing is shown and nothing stops it.
    """

    def __init__(self, shown: bool = True):
        self.shown = shown
        self.label, self.value, self.max = "", None, None

    def set(self, label: str, value: int | None = None, maximum: int | None = None):
        """From the background: the label (and the bar's value and maximum)."""
        self.label, self.value, self.max = label, value, maximum
        if self.shown:
            mw.taskman.run_on_main(self.show)

    def show(self, waiting: str = ""):
        lines = (self.label, waiting, tr("lichess.esc_cancels"))
        mw.progress.update(label="\n".join(line for line in lines if line), value=self.value, max=self.max)

    def wait(self) -> Wait | None:
        """A 429 waited out in the window (Esc gives up); without it, the short quiet waits."""
        return lichess_waiter(self.show, mw.progress.want_cancel) if self.shown else None

    def cancelled(self) -> bool:
        return self.shown and mw.progress.want_cancel()


def apply_language() -> None:
    # "en" (default), "pt-BR", or "auto" to follow Anki's interface language
    setting = get_config().get("language")
    set_language(resolve_language(setting, getattr(anki.lang, "current_lang", None)))


def is_dark(widget: QWidget | None = None) -> bool:
    # Read the app palette rather than a styled child widget's translucent background
    palette = QApplication.palette() if QApplication.instance() else (widget.palette() if widget is not None else QPalette())
    return palette.color(QPalette.ColorRole.Window).lightness() < 128


def link_color(widget: QWidget | None = None) -> str:
    """High-contrast Windows Fluent link colour (WCAG AAA on light and dark themes)."""
    return "#60cdff" if is_dark(widget) else "#005fb8"


def rich_text(body: str, widget: QWidget | None = None) -> str:
    """Wrap rich text with theme-safe link styling so links never drop contrast in dark mode."""
    return f"<style>a {{ color: {link_color(widget)}; text-decoration: none; }}</style>{body}"


def apply_dialog_palette(widget: QWidget) -> None:
    """
    Harmonize native dialogs with Anki's theme: ensure readable link contrast on both
    themes and use compact Windows button padding so multi-button rows never clip.
    """
    palette = widget.palette()
    palette.setColor(QPalette.ColorRole.Link, QColor(link_color(widget)))
    widget.setPalette(palette)
    widget.setStyleSheet("QPushButton { padding-left: 14px; padding-right: 14px; }")


def section_header(text: str) -> QLabel:
    """Windows Body Strong heading: semibold, sentence case, flush-left."""
    label = QLabel(text)
    font = label.font()
    font.setWeight(QFont.Weight.DemiBold)
    label.setFont(font)
    return label


def divider(widget: QWidget | None = None) -> QFrame:
    """Subtle 1px horizontal hairline separating dialog sections without nested boxes."""
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Plain)
    line.setFixedHeight(1)
    color = "rgba(255, 255, 255, 0.11)" if is_dark(widget) else "rgba(0, 0, 0, 0.12)"
    line.setStyleSheet(f"QFrame {{ background: {color}; border: none; }}")
    return line


def status_color(status: str, widget: QWidget) -> QColor | None:
    """Colour of a status (new, changed); imported ones keep the normal text colour."""
    colors = STATUS_COLORS.get(status)
    return QColor(colors[is_dark(widget)]) if colors else None


def paint_status(item: QTableWidgetItem, status: str, widget: QWidget):
    """Colour and weight of a status cell (new and changed stand out)."""
    color = status_color(status, widget)
    if color is not None:
        item.setForeground(color)
        font = item.font()
        font.setWeight(QFont.Weight.DemiBold)
        item.setFont(font)


# Semantic status colours (light theme, dark theme) matching Fluent / Anki contrast targets
RESULT_COLORS = {
    "failed": ("#c42b1c", "#f87171"),
    "solved": ("#15803d", "#4ade80"),
}


def result_color(result: str, widget: QWidget) -> QColor | None:
    colors = RESULT_COLORS.get(result)
    return QColor(colors[is_dark(widget)]) if colors else None


def style_primary(button: QPushButton):
    """
    Primary dialog action harmonized with Anki's native button geometry (5px radius,
    standard desktop cursor, guaranteed contrast on both light and dark themes).
    """
    dark = is_dark(button)
    bg = "#2652cf" if dark else "#2563eb"
    hover = "#2f67e1" if dark else "#3b82f6"
    pressed = "#1e40af" if dark else "#1d4ed8"
    border = "#1e3a8a" if dark else "#1d4ed8"
    dis_bg = "rgba(69, 69, 69, 0.50)" if dark else "rgba(214, 214, 214, 0.50)"
    dis_fg = "#737373" if dark else "#858585"
    dis_border = "#252525" if dark else "#d4d4d4"
    button.setObjectName("ankiChessPrimary")
    button.setMinimumHeight(30)
    button.setStyleSheet(
        f"#ankiChessPrimary {{ background: {bg}; color: #ffffff;"
        f" border: 1px solid {border}; border-radius: 5px; padding: 4px 16px; font-weight: 600; }}"
        f" #ankiChessPrimary:hover {{ background: {hover}; }}"
        f" #ankiChessPrimary:focus {{ border: 2px solid #3b82f6; padding: 3px 15px; }}"
        f" #ankiChessPrimary:pressed {{ background: {pressed}; }}"
        f" #ankiChessPrimary:disabled {{ background: {dis_bg}; color: {dis_fg};"
        f" border: 1px solid {dis_border}; font-weight: 400; }}"
    )


def style_danger(button: QPushButton):
    """Stop / destructive button with restrained Fluent critical styling."""
    dark = is_dark(button)
    fg = "#fca5a5" if dark else "#b91c1c"
    bg = "rgba(248, 113, 113, 0.12)" if dark else "rgba(196, 43, 28, 0.08)"
    hover = "rgba(248, 113, 113, 0.20)" if dark else "rgba(196, 43, 28, 0.14)"
    pressed = "rgba(248, 113, 113, 0.28)" if dark else "rgba(196, 43, 28, 0.22)"
    border = "rgba(248, 113, 113, 0.42)" if dark else "rgba(196, 43, 28, 0.45)"
    dis_bg = "rgba(69, 69, 69, 0.50)" if dark else "rgba(214, 214, 214, 0.50)"
    dis_fg = "#737373" if dark else "#858585"
    dis_border = "#252525" if dark else "#d4d4d4"
    button.setObjectName("ankiChessDanger")
    button.setMinimumHeight(30)
    button.setStyleSheet(
        f"#ankiChessDanger {{ background: {bg}; color: {fg};"
        f" border: 1px solid {border}; border-radius: 5px; padding: 4px 16px; font-weight: 600; }}"
        f" #ankiChessDanger:hover {{ background: {hover}; }}"
        f" #ankiChessDanger:pressed {{ background: {pressed}; }}"
        f" #ankiChessDanger:disabled {{ background: {dis_bg}; color: {dis_fg};"
        f" border: 1px solid {dis_border}; font-weight: 400; }}"
    )


def style_progress_bar(bar: QProgressBar):
    """Sleek 6px Windows 11 progress bar (percentage shown cleanly in text above)."""
    dark = is_dark(bar)
    track = "rgba(255, 255, 255, 0.12)" if dark else "rgba(0, 0, 0, 0.10)"
    fill = "#3b82f6" if dark else "#2563eb"
    bar.setTextVisible(False)
    bar.setFixedHeight(6)
    bar.setStyleSheet(
        f"QProgressBar {{ background: {track}; border: none; border-radius: 3px; }}"
        f" QProgressBar::chunk {{ background: {fill}; border-radius: 3px; }}"
    )


def mono_font():
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)


def footer_button(button: QPushButton, min_width: int = 84) -> QPushButton:
    """Consistent native Windows dialog footer button geometry."""
    button.setAutoDefault(False)
    button.setMinimumHeight(30)
    if min_width:
        button.setMinimumWidth(min_width)
    return button


def plan_text(statuses: list[str], update: bool) -> str:
    """What importing these cards does: new, updated, unchanged and skipped notes."""
    new = statuses.count("new")
    existing = len(statuses) - new
    changed = statuses.count("changed")
    return tr(
        "plan.summary_cards",
        new=new,
        update=changed if update else 0,
        same=existing - changed if update else 0,
        skip=0 if update else existing,
    )


def browse(nids: list[int]):
    """Show notes in Anki's Browser."""
    aqt.dialogs.open("Browser", mw, search=(f"nid:{','.join(str(n) for n in nids)}",))


# --- Window and column layout ---


def restore_window(window: QWidget, key: str, size: tuple[int, int]):
    """Maximize button, and the size and position of the last time."""
    window.setWindowFlags(window.windowFlags() | Qt.WindowType.WindowMaximizeButtonHint)
    restoreGeom(window, key, default_size=size)


def save_window(window: QWidget, key: str):
    saveGeom(window, key)


def restore_columns(table: QTableWidget, key: str, hidden: tuple[int, ...] = ()):
    """
    Columns resized by dragging (the last one fills the width) and hidden or shown from
    the header's context menu, kept from the last time; `hidden` ones start hidden.
    """
    table.setWordWrap(False)
    table.verticalHeader().setVisible(False)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    header.setStretchLastSection(True)
    header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    header.customContextMenuRequested.connect(lambda pos: _column_menu(table, pos))
    for col in hidden:
        header.setSectionHidden(col, True)
    restoreHeader(header, key)


def save_columns(table: QTableWidget, key: str):
    saveHeader(table.horizontalHeader(), key)


def _column_menu(table: QTableWidget, pos):
    header = table.horizontalHeader()
    menu = QMenu(table)
    for col in range(1, table.columnCount()):  # the check column always stays
        action = menu.addAction(table.horizontalHeaderItem(col).text())
        action.setCheckable(True)
        action.setChecked(not header.isSectionHidden(col))
        action.toggled.connect(lambda shown, c=col: header.setSectionHidden(c, not shown))
    menu.exec(header.mapToGlobal(pos))


def nav_icon(kind: str, color: QColor, size: int = 16) -> QIcon:
    """
    A step button's icon (first, back, forward), drawn in the given colour: the style's
    media icons vanish on Anki's dark theme, and not every font has the glyphs.
    """
    ratio = 2  # sharp on high-DPI screens
    pixmap = QPixmap(size * ratio, size * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    top, bottom, middle = size * 0.22, size * 0.78, size / 2
    if kind == "forward":
        painter.drawPolygon(QPolygonF([QPointF(size * 0.3, top), QPointF(size * 0.76, middle), QPointF(size * 0.3, bottom)]))
    else:
        painter.drawPolygon(QPolygonF([QPointF(size * 0.7, top), QPointF(size * 0.24, middle), QPointF(size * 0.7, bottom)]))
        if kind == "first":
            painter.drawRect(QRectF(size * 0.14, top, size * 0.1, bottom - top))
    painter.end()
    return QIcon(pixmap)


class StatusLabel(QLabel):
    """A status line that takes no room while it has nothing to say."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self.setText(text)

    def setText(self, text: str) -> None:
        if text and "<a " in text and "<style>" not in text:
            text = rich_text(text, self)
        super().setText(text)
        self.setVisible(bool(text))


def muted_label(text: str) -> QLabel:
    """A secondary line (hints, an empty state), in the theme's placeholder colour."""
    label = QLabel(text)
    label.setForegroundRole(QPalette.ColorRole.PlaceholderText)
    return label


def readonly_item(text: str, tip: str = "") -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
    if tip:
        item.setToolTip(tip)
    return item


class SortKeyItem(QTableWidgetItem):
    """Read-only cell sorted by the number in its UserRole (rating, date, count), not as text."""

    def __init__(self, text: str, key: float):
        super().__init__(text)
        self.setData(Qt.ItemDataRole.UserRole, key)
        self.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)

    def __lt__(self, other):
        return (self.data(Qt.ItemDataRole.UserRole) or 0) < (other.data(Qt.ItemDataRole.UserRole) or 0)


# --- Dialogs and widgets ---


def menu_button(label: str) -> QPushButton:
    """Native push button with a dropdown menu, visually matching sibling buttons."""
    button = QPushButton(label)
    button.setAutoDefault(False)
    button.setAccessibleName(label)
    button.setMinimumHeight(30)
    button.setStyleSheet("QPushButton { padding-left: 14px; padding-right: 26px; }")
    button.setMenu(QMenu(button))
    return button


def source_row(field: QWidget, *buttons: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(8)
    for control in (field, *buttons):
        control.setMinimumHeight(30)
        if isinstance(control, QPushButton):
            control.setAutoDefault(False)
        row.addWidget(control, 1 if control is field else 0)
    return row


class PasteDialog(QDialog):
    WINDOW_KEY = "ankiChessPastePgn"

    def __init__(self, parent):
        super().__init__(parent)
        apply_dialog_palette(self)
        self.setWindowTitle(tr("cc.paste_title"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        label = QLabel(tr("cc.paste_label"))
        label.setWordWrap(True)
        layout.addWidget(label)

        self.edit = QPlainTextEdit()
        self.edit.setFont(mono_font())
        self.edit.setPlaceholderText(tr("cc.paste_placeholder"))
        self.edit.textChanged.connect(self._update_load)
        layout.addWidget(self.edit, 1)

        layout.addWidget(divider(self))

        footer = QHBoxLayout()
        footer.setSpacing(8)
        footer.addStretch(1)
        self.ok_btn = footer_button(QPushButton(tr("cc.paste_load")))
        self.ok_btn.clicked.connect(self.accept)
        style_primary(self.ok_btn)
        cancel = footer_button(QPushButton(tr("button.cancel")))
        cancel.clicked.connect(self.reject)
        footer.addWidget(self.ok_btn)
        footer.addWidget(cancel)
        layout.addLayout(footer)

        QShortcut(QKeySequence("Ctrl+Return"), self, self._accept_if_ready)
        QShortcut(QKeySequence("Ctrl+Enter"), self, self._accept_if_ready)
        self._update_load()
        restore_window(self, self.WINDOW_KEY, (640, 420))

    def _update_load(self):
        self.ok_btn.setEnabled(bool(self.edit.toPlainText().strip()))

    def _accept_if_ready(self):
        if self.ok_btn.isEnabled():
            self.accept()

    def done(self, result: int):
        save_window(self, self.WINDOW_KEY)
        super().done(result)


def ask_pgn(parent) -> str:
    """PGN pasted by the user, or "" if cancelled."""
    dialog = PasteDialog(parent)
    return dialog.edit.toPlainText().strip() if dialog.exec() else ""


class BoardPreview(QWidget):
    """
    The board where you start playing a card, with buttons to step through its main
    line and a caption under it.
    """

    SIZE = 220

    def __init__(self, parent=None, none_text: str = ""):
        super().__init__(parent)
        self.none_text = none_text or tr("preview.none")  # the caption with nothing selected
        self.nodes: list = []  # the game and its main line moves
        self.index = 0
        self.white_below = True
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 0, 0, 0)
        layout.setSpacing(6)
        self.board = QSvgWidget() if QSvgWidget else None
        if self.board:
            self.board.setFixedSize(self.SIZE, self.SIZE)
            layout.addWidget(self.board, 0, Qt.AlignmentFlag.AlignHCenter)

        nav = QHBoxLayout()
        nav.setSpacing(4)
        self.buttons = []
        color = self.palette().color(QPalette.ColorRole.ButtonText)
        for kind, tip, step in (
            ("first", "preview.first", None),
            ("back", "preview.back", -1),
            ("forward", "preview.forward", 1),
        ):
            button = QToolButton()
            button.setIcon(nav_icon(kind, color))
            button.setToolTip(tr(tip))
            button.clicked.connect(lambda _, s=step: self.step(s))
            nav.addWidget(button)
            self.buttons.append(button)
        self.move_label = QLabel()
        nav.addWidget(self.move_label, 1)
        layout.addLayout(nav)

        self.caption = QLabel(self.none_text)
        self.caption.setWordWrap(True)
        self.caption.setMaximumWidth(self.SIZE + 20)
        self.caption.setMinimumHeight(0)
        self.caption.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.caption, 1)
        self.show_game(None)

    def show_game(self, game, start: int = 0, white_below: bool = True, caption: str = ""):
        """game: a chess.pgn.Game (or None); start: the ply shown first."""
        self.nodes = [game, *game.mainline()] if game is not None else []
        self.index = min(start, max(0, len(self.nodes) - 1))
        self.white_below = white_below
        self.caption.setText(caption or self.none_text)
        self.start = self.index
        self.render()

    def step(self, step: int | None):
        if not self.nodes:
            return
        self.index = self.start if step is None else max(0, min(len(self.nodes) - 1, self.index + step))
        self.render()

    def render(self):
        node = self.nodes[self.index] if self.nodes else None
        for button in self.buttons:
            button.setEnabled(bool(self.nodes))
        if node is None:
            self.move_label.setText("")
        elif self.index == 0:
            self.move_label.setText(tr("preview.start", total=len(self.nodes) - 1))
        else:
            board = node.parent.board()
            number = f"{board.fullmove_number}{'.' if board.turn == chess.WHITE else '...'}"
            text = f"{number} {board.san(node.move)}"
            self.move_label.setText(tr("preview.move", move=text, done=self.index, total=len(self.nodes) - 1))
        if self.board:
            svg = chess.svg.board(
                node.board() if node is not None else chess.Board(None),
                orientation=chess.WHITE if self.white_below else chess.BLACK,
                lastmove=node.move if node is not None and self.index > 0 else None,
                size=self.SIZE,
            )
            self.board.load(QByteArray(svg.encode("utf-8")))
