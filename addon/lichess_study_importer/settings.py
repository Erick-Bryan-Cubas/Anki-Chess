"""AnkiChess preferences opened from Anki's top toolbar."""

from __future__ import annotations

from aqt import mw
from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    Qt,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import anki_ops, decks
from .i18n import resolve_language, tr
from .token_panel import TokenPanel
from .ui_common import (
    apply_dialog_palette,
    apply_language,
    divider,
    footer_button,
    get_config,
    restore_window,
    save_window,
    section_header,
    style_primary,
    update_config,
)

WINDOW_KEY = "ankiChessSettings"


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent or mw)
        apply_language()
        apply_dialog_palette(self)
        self.setWindowTitle(tr("settings.title"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        config = get_config()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.general_page(config), tr("settings.general"))
        account = QWidget()
        account_layout = QVBoxLayout(account)
        account_layout.setContentsMargins(16, 16, 16, 16)
        account_layout.setSpacing(12)
        self.token_panel = TokenPanel(account, standalone=True)
        account_layout.addWidget(self.token_panel)
        account_layout.addStretch(1)
        self.account_tab = self.tabs.addTab(account, "Lichess")
        self.tabs.addTab(self.sync_page(config), tr("settings.sync"))
        layout.addWidget(self.tabs, 1)

        layout.addWidget(divider(self))

        self.save_btn = footer_button(QPushButton(tr("settings.save")))
        self.save_btn.clicked.connect(self.save_preferences)
        style_primary(self.save_btn)
        close = footer_button(QPushButton(tr("button.close")))
        close.clicked.connect(self.reject)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch(1)
        actions.addWidget(self.save_btn)
        actions.addWidget(close)
        layout.addLayout(actions)

        self.initial = self.preferences()
        for combo in (self.language, self.base_type, self.sync_mode):
            combo.currentIndexChanged.connect(self.refresh_footer)
        self.deck_root.textChanged.connect(self.refresh_footer)
        for checkbox in (self.study_shortcut, *self.sync_checks.values()):
            checkbox.toggled.connect(self.refresh_footer)
        self.tabs.currentChanged.connect(self.refresh_footer)
        self.refresh_footer()
        restore_window(self, WINDOW_KEY, (600, 360))

    def done(self, result: int):
        save_window(self, WINDOW_KEY)
        super().done(result)

    def general_page(self, config: dict) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        form.addRow(section_header(tr("settings.interface")))
        self.language = QComboBox()
        self.language.setMinimumHeight(30)
        for title, value in (
            (tr("settings.follow_anki"), "auto"), ("Português (Brasil)", "pt-BR"), ("English", "en"),
        ):
            self.language.addItem(title, value)
        setting = str(config.get("language") or "").strip()
        self.language.setCurrentIndex(self.language.findData(
            "auto" if setting.lower() == "auto" else resolve_language(setting)
        ))
        form.addRow(tr("settings.language"), self.language)
        self.study_shortcut = QCheckBox(tr("settings.study_shortcut"))
        self.study_shortcut.setChecked(bool(config.get("study_buttons", True)))
        form.addRow("", self.study_shortcut)

        form.addRow(divider(page))
        form.addRow(section_header(tr("settings.import_defaults")))
        self.deck_root = QLineEdit(config.get("deck_root") or "")
        self.deck_root.setMinimumHeight(30)
        self.deck_root.setPlaceholderText(decks.root_name(""))
        self.deck_root.setToolTip(tr("settings.deck_root_tip"))
        form.addRow(tr("settings.deck_root"), self.deck_root)
        self.base_type = QComboBox()
        self.base_type.setMinimumHeight(30)
        self.base_type.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.base_type.setMinimumContentsLength(18)
        self.base_type.addItem(tr("settings.base_auto"), "")
        for name in sorted((m["name"] for m in anki_ops.find_chess_note_types()), key=str.casefold):
            self.base_type.addItem(name, name)
        preferred = config.get("base_note_type") or ""
        index = self.base_type.findData(preferred)
        if index < 0:
            self.base_type.addItem(tr("settings.base_missing", name=preferred), preferred)
            index = self.base_type.count() - 1
        self.base_type.setCurrentIndex(index)
        self.base_type.setToolTip(tr("settings.base_tip"))
        form.addRow(tr("settings.base_type"), self.base_type)

        layout.addLayout(form)
        layout.addStretch(1)
        return page

    def sync_page(self, config: dict) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        layout.addWidget(section_header(tr("puzzle.section_settings")))
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.sync_mode = QComboBox()
        self.sync_mode.setMinimumHeight(30)
        self.sync_mode.addItem(tr("puzzle.failed_only"), False)
        self.sync_mode.addItem(tr("puzzle.sync_all"), True)
        self.sync_mode.setCurrentIndex(int(bool(config.get("puzzle_sync_solved", False))))
        self.sync_mode.setToolTip(tr("puzzle.sync_mode_tip"))
        form.addRow(tr("settings.sync_selection"), self.sync_mode)
        self.sync_checks = {}
        for key, label, tip in (
            ("puzzle_sync_on_open", "puzzle.sync_on_open", "puzzle.sync_on_open_tip"),
            ("puzzle_sync_hourly", "puzzle.sync_hourly", "puzzle.sync_hourly_tip"),
            ("puzzle_sync_button", "puzzle.sync_button_check", "puzzle.sync_button_tip"),
        ):
            check = QCheckBox(tr(label))
            check.setToolTip(tr(tip))
            check.setChecked(bool(config.get(key, True)))
            self.sync_checks[key] = check
            form.addRow("", check)
        layout.addLayout(form)
        layout.addStretch(1)
        return page

    def preferences(self) -> dict:
        return {
            "language": self.language.currentData(),
            "deck_root": decks.deck_part(self.deck_root.text()),
            "base_note_type": self.base_type.currentData(),
            "study_buttons": self.study_shortcut.isChecked(),
            "puzzle_sync_solved": self.sync_mode.currentData(),
            **{key: check.isChecked() for key, check in self.sync_checks.items()},
        }

    def refresh_footer(self):
        account_open = self.tabs.currentIndex() == self.account_tab
        self.save_btn.setVisible(not account_open)
        self.save_btn.setEnabled(self.preferences() != self.initial)

    def save_preferences(self):
        from . import on_config_updated

        config = update_config({
            key: value for key, value in self.preferences().items() if value != self.initial[key]
        })
        on_config_updated(config)
        self.accept()


def show_settings():
    if mw.col:
        SettingsDialog(mw).exec()
