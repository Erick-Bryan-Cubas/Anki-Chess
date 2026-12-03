"""The fork's note type manager and reviewer settings bridge."""

from __future__ import annotations

import json
from copy import deepcopy

from aqt import mw
from aqt.qt import QDialog, QVBoxLayout
from aqt.reviewer import Reviewer
from aqt.utils import showWarning
from aqt.webview import AnkiWebView

from . import anki_ops, board_themes, template_install
from .i18n import error_text, get_language, tr
from .ui_common import apply_language, restore_window, save_window

WINDOW_KEY = "ankiChessTemplateManager"

PREFIX = "ankiChessFork:"
WEB_ASSETS = r"template/collection\.media/_ankiChessFork[\d.]+\.js"


def _managed(model: dict) -> bool:
    return bool(model["tmpls"]) and all(template_install.is_fork(card["qfmt"]) for card in model["tmpls"])


def _model(col, name: str) -> dict:
    model = col.models.by_name(name)
    if not model or not _managed(model):
        raise anki_ops.ChessImportError(tr("warn.base_missing"))
    return model


def _card(model: dict, name: str) -> dict:
    for card in model["tmpls"]:
        if card["name"] == name:
            return card
    raise anki_ops.ChessImportError(tr("template.card_missing", name=name))


def _apply_config(card: dict, config: dict) -> None:
    card["qfmt"] = anki_ops.set_template_config(card["qfmt"], config)


def theme_settings() -> str:
    themes = json.dumps(board_themes.library()).replace("<", r"\u003c")
    return (
        f"window.ANKI_CHESS_LANGUAGE = {json.dumps(get_language())};"
        f"window.ANKI_CHESS_BOARD_THEMES = {themes};"
    )


def add_reviewer_flag(web_content, context) -> None:
    if isinstance(context, Reviewer):
        apply_language()
        web_content.head += f"<script>window.ANKI_CHESS_FORK_REVIEWER = true;{theme_settings()}</script>"


def on_reviewer_message(handled, message, context):
    if handled[0] or not isinstance(context, Reviewer) or not message.startswith(PREFIX):
        return handled
    action, _, payload = message[len(PREFIX):].partition(":")
    if action not in ("saveConfig", "saveBoardTheme"):
        return handled
    col, card = mw.col, context.card
    if not col or not card:
        return handled
    model = deepcopy(card.note().note_type())
    tmpl = model["tmpls"][card.ord]
    if not template_install.is_fork(tmpl["qfmt"]):
        return handled
    try:
        data = json.loads(payload)
        if action == "saveBoardTheme":
            board_themes.add_theme(data)
            return True, {}
        if data["modelName"] != model["name"] or data["cardName"] != tmpl["name"]:
            raise anki_ops.ChessImportError(tr("template.reviewer_changed"))
        _apply_config(tmpl, data["config"])
        col.models.update_dict(model)
        return True, {}
    except Exception as e:
        return True, {"error": error_text(e)}


class TemplateManager(QDialog):
    def __init__(self, template: template_install.Template):
        super().__init__(mw)
        apply_language()
        self.col = mw.col
        self.template = template
        self.defaults = anki_ops.template_config(template.front)
        self.setWindowTitle(tr("menu.manage_templates").rstrip("…"))
        restore_window(self, WINDOW_KEY, (900, 680))
        self.web = AnkiWebView(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.web)
        self.web.set_bridge_command(self.on_message, self)
        package = mw.addonManager.addonFromModule(__name__)
        script = f"/_addons/{package}/template/collection.media/{template.script}"
        state = json.dumps(self.state()).replace("<", r"\u003c")
        self.web.stdHtml(
            '<div id="chessRs-root" data-mode="addon-settings"></div>'
            f"<script>window.__ADDON_STATE__ = {state};{theme_settings()}"
            "document.documentElement.lang = window.ANKI_CHESS_LANGUAGE;</script>"
            f'<script src="{script}"></script>',
            context=self,
        )

    def state(self) -> list[dict]:
        return [
            {
                "modelName": model["name"],
                "cards": [
                    {"cardName": card["name"], "config": {**self.defaults, **anki_ops.template_config(card["qfmt"])}}
                    for card in model["tmpls"]
                ],
            }
            for model in self.col.models.all() if _managed(model)
        ]

    def on_message(self, message: str):
        if not message.startswith(PREFIX) or self.col != mw.col:
            return None
        action, _, payload = message[len(PREFIX):].partition(":")
        try:
            data = json.loads(payload)
            if action == "saveAll":
                self.save_all(data)
            elif action == "saveBoardTheme":
                board_themes.add_theme(data)
            elif action == "createNoteType":
                name = self.name(data["modelName"])
                anki_ops.install_template(self.col, self.template, name)
            else:
                self.edit_model(action, data)
            return {}
        except Exception as e:
            return {"error": error_text(e)}

    def save_all(self, state: list[dict]) -> None:
        changed = []
        for entry in state:
            original = _model(self.col, entry["modelName"])
            model = deepcopy(original)
            for item in entry["cards"]:
                card = _card(model, item["cardName"])
                current = {**self.defaults, **anki_ops.template_config(card["qfmt"])}
                overrides = {key: value for key, value in item["config"].items() if value != current.get(key)}
                if overrides:
                    _apply_config(card, overrides)
            if model != original:
                changed.append(model)
        for model in changed:
            self.col.models.update_dict(model)

    def edit_model(self, action: str, data: dict) -> None:
        models = self.col.models
        model = deepcopy(_model(self.col, data["modelName"]))
        if action == "deleteModel":
            models.remove(model["id"])
            return
        name = self.name(data["cardName"])
        if action == "addCard":
            if any(card["name"].casefold() == name.casefold() for card in model["tmpls"]):
                raise anki_ops.ChessImportError(tr("template.duplicate", name=name))
            anki_ops.install_template_media(self.col, self.template)
            card = models.new_template(name)
            card["qfmt"] = anki_ops.set_template_config(self.template.front, data["config"])
            card["afmt"] = self.template.back
            models.add_template(model, card)
        elif action == "deleteCard" and len(model["tmpls"]) > 1:
            models.remove_template(model, _card(model, name))
        else:
            raise anki_ops.ChessImportError(tr("template.invalid_action"))
        models.update_dict(model)

    @staticmethod
    def name(value: str) -> str:
        if not (name := value.strip()):
            raise anki_ops.ChessImportError(tr("template.empty_name"))
        return name

    def done(self, result: int):
        save_window(self, WINDOW_KEY)
        self.web.cleanup()
        super().done(result)


def show_manager():
    if not mw.col:
        return
    try:
        template = template_install.bundled()
    except OSError as e:
        showWarning(tr("template.load_failed", reason=e))
        return
    if template is None:
        showWarning(tr("template.unbundled"))
        return
    dialog = TemplateManager(template)
    dialog.exec()
