"""
The Lichess token editor, shared by Settings and the importer's Puzzles tab.
The token is checked with Lichess and saved in the add-on config.
Studies don't need it; when one is saved, private studies open too and Lichess counts the
study downloads by account (three at a time) instead of by IP (one).
"""

from __future__ import annotations

from aqt.operations import QueryOp
from aqt.qt import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QObject,
    QPushButton,
    Qt,
    QToolButton,
    QVBoxLayout,
    QWidget,
    pyqtSignal,
    sip,
)
from aqt.utils import openLink

from .i18n import tr
from .lichess_api import TOKEN_SCOPES, check_token, token_scopes
from .ui_common import (
    TOKEN_URL,
    divider,
    error_text,
    footer_button,
    get_config,
    lichess_token,
    muted_label,
    rich_text,
    save_token,
    section_header,
    style_primary,
)


class TokenEvents(QObject):
    changed = pyqtSignal()


# Saving or removing the token: the puzzle sync button and the pages follow it
token_events = TokenEvents()


def token_text(info: dict | None) -> str:
    """What a token check found: the account, or the problem; scopes missing or too many."""
    if info is None:
        return tr("token.invalid")
    missing, extra = token_scopes(info)
    lines = [tr("token.valid", user=info.get("userId", "?"), scopes=", ".join(s for s in TOKEN_SCOPES if s not in missing))]
    if missing:
        lines.append(tr("token.missing_scope", scopes=", ".join(missing)))
    if extra:
        lines.append(tr("token.extra_scopes", scopes=", ".join(extra), needed=", ".join(TOKEN_SCOPES)))
    return "\n".join(lines)


class TokenPanel(QWidget):
    """
    Without a token (or while changing it): how to get it, the field, Check and Save.
    Settings keeps this section visible with the account and token actions. The importer
    already shows the connected account in its overview, so it hides the editor on save.
    """

    dismissed = pyqtSignal()

    def __init__(self, parent=None, *, standalone: bool = False):
        super().__init__(parent)
        self.standalone = standalone
        self.checked: tuple[str, dict | bool | None] | None = None  # (token, what Lichess said)
        self.checking = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        if not standalone:
            layout.addWidget(divider(self))
        layout.addWidget(section_header(tr("token.settings_title" if standalone else "token.section")))

        # Why it was asked for (a private study, the download limit, your puzzles)
        self.reason = QLabel()
        self.reason.setWordWrap(True)
        self.reason.hide()
        layout.addWidget(self.reason)

        self.saved_row = None
        if standalone:
            self.saved_row = QWidget(self)
            saved = QHBoxLayout(self.saved_row)
            saved.setContentsMargins(0, 0, 0, 0)
            saved.setSpacing(8)
            self.saved_label = QLabel()
            self.saved_label.setTextFormat(Qt.TextFormat.PlainText)
            change = footer_button(QPushButton(tr("token.change")))
            change.clicked.connect(self.start_editing)
            remove = footer_button(QPushButton(tr("token.remove")), min_width=0)
            remove.clicked.connect(self.on_remove)
            saved.addWidget(self.saved_label, 1)
            saved.addWidget(change)
            saved.addWidget(remove)
            layout.addWidget(self.saved_row)

        # --- Editing: what it is for, Create on Lichess, the field, Check, Save ---
        self.editor = QWidget()
        editor = QVBoxLayout(self.editor)
        editor.setContentsMargins(0, 0, 0, 0)
        editor.setSpacing(10)
        intro = muted_label(rich_text(tr("token.intro"), self))
        intro.setTextFormat(Qt.TextFormat.RichText)
        intro.setToolTip(tr("token.intro_tip"))
        intro.setWordWrap(True)
        intro.setOpenExternalLinks(True)
        editor.addWidget(intro)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit.setMinimumHeight(30)
        self.edit.setPlaceholderText(tr("token.paste"))
        self.edit.setAccessibleName(tr("token.settings_title"))
        self.edit.textChanged.connect(self.on_edited)
        self.edit.returnPressed.connect(self.on_save)
        self.show_token = QToolButton()
        self.show_token.setText(tr("token.show_text"))
        self.show_token.setMinimumHeight(30)
        self.show_token.setCheckable(True)
        self.show_token.toggled.connect(
            lambda on: self.edit.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password)
        )
        self.verify_btn = footer_button(QPushButton(tr("token.verify")), min_width=0)
        self.verify_btn.clicked.connect(lambda: self.check())
        self.save_btn = footer_button(QPushButton(self.save_label()))
        self.save_btn.clicked.connect(self.on_save)
        self.cancel_btn = footer_button(QPushButton(tr("button.cancel")))
        self.cancel_btn.clicked.connect(self.dismiss)
        create = footer_button(QPushButton(tr("token.create")), min_width=0)
        create.setToolTip(tr("token.create_tip"))
        create.clicked.connect(lambda: openLink(TOKEN_URL))

        label = QLabel(tr("token.label"))
        label.setBuddy(self.edit)
        if not standalone:
            row.addWidget(create)
        row.addWidget(label)
        row.addWidget(self.edit, 1)
        row.addWidget(self.show_token)
        editor.addLayout(row)

        actions = row
        if standalone:
            actions = QHBoxLayout()
            actions.setSpacing(8)
            actions.addWidget(create)
            actions.addStretch(1)
            editor.addLayout(actions)
        for widget in (self.verify_btn, self.save_btn, self.cancel_btn):
            actions.addWidget(widget)
        if standalone:
            style_primary(self.save_btn)

        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.status.hide()
        editor.addWidget(self.status)
        layout.addWidget(self.editor)
        if not standalone:
            layout.addWidget(divider(self))

        token_events.changed.connect(self.refresh)
        self.refresh()

    # --- State ---

    def save_label(self) -> str:
        return tr("token.save_specific" if self.standalone else "token.save")

    def refresh(self):
        """After a save or a removal (here or elsewhere): the account line, or the editor."""
        token = lichess_token()
        if token:
            if self.saved_row is not None:
                user = get_config().get("lichess_token_user", "")
                self.saved_label.setText(tr("token.status_user", user=user) if user else tr("token.status_saved"))
            self.reason.hide()
        self.show_editor(self.standalone and not token)

    def show_editor(self, on: bool):
        has_token = bool(lichess_token())
        if not on:
            self.reason.hide()
        if self.saved_row is not None:
            self.saved_row.setVisible(has_token and not on)
        self.setVisible(self.standalone or on)
        self.editor.setVisible(on)
        self.cancel_btn.setVisible(not self.standalone or has_token)
        self.show_token.setChecked(False)
        self.edit.clear()
        self.on_edited("")

    def ask(self, reason: str):
        """Asked for by a part that needs it: why, and the field ready to paste into."""
        self.reason.setText(f"<b>{reason}</b>")
        self.reason.show()
        self.start_editing()

    def start_editing(self):
        self.show_editor(True)
        self.edit.setFocus()

    def dismiss(self):
        self.show_editor(False)
        self.dismissed.emit()

    def set_status(self, text: str):
        self.status.setText(text)
        self.status.setVisible(bool(text))

    # --- Check and save ---

    def on_edited(self, _text: str):
        self.checked = None
        self.set_status("")
        self.save_btn.setText(self.save_label())
        has_text = bool(self.edit.text().strip()) and not self.checking
        self.save_btn.setEnabled(has_text)
        self.verify_btn.setEnabled(has_text)

    def check(self, then=None):
        """Ask Lichess about the token; then(info) after its answer (None: unknown token, False: no answer)."""
        token = self.edit.text().strip()
        if not token or self.checking:
            return
        self.checking = True
        self.set_status(tr("token.checking"))
        self.save_btn.setEnabled(False)
        self.verify_btn.setEnabled(False)

        def finish(info, message):
            if sip.isdeleted(self):
                return
            self.checking = False
            has_text = bool(self.edit.text().strip())
            self.save_btn.setEnabled(has_text)
            self.verify_btn.setEnabled(has_text)
            if self.editor.isHidden() or not self.window().isVisible() or self.edit.text().strip() != token:
                return
            self.checked = (token, info)
            self.set_status(message)
            if then:
                then(info)

        def done(info):
            finish(info, token_text(info))

        def failed(e: Exception):
            finish(False, tr("token.check_failed", error=error_text(e).replace(token, "••••")))

        QueryOp(parent=self, op=lambda col: check_token(token), success=done).failure(
            failed
        ).without_collection().run_in_background()

    def on_save(self):
        token = self.edit.text().strip()
        if not token or self.checking:
            return
        if self.checked and self.checked[0] == token:
            # Checked, and its status seen: saved as it is (only an unknown token isn't)
            if self.checked[1] is not None:
                self.save(token, self.checked[1])
            return

        def after_check(info):
            if info is None:
                return  # unknown to Lichess: the status says so
            if info is False or any(token_scopes(info)):
                # Not checked (no connection), or scopes missing or too many: seen before
                # saving it anyway
                self.save_btn.setText(tr("token.save_anyway"))
                return
            self.save(token, info)

        self.check(then=after_check)

    def save(self, token: str, info: dict | bool):
        # Without Lichess' answer (no connection) it's saved unchecked, without the account
        save_token(token, info.get("userId", "") if info else "")
        self.checked = None
        token_events.changed.emit()

    def on_remove(self):
        save_token("", "")
        token_events.changed.emit()
