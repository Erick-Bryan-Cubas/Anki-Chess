"""Named sets of import options, stored in the active Anki profile."""

from __future__ import annotations

from typing import Callable, Protocol

from aqt import mw
from aqt.qt import QInputDialog, QMenu, QPushButton, QWidget
from aqt.utils import askUser, showWarning, tooltip

from .i18n import tr

PROFILE_KEY = "ankiChessImportPresets"


class PresetPage(Protocol):
    def preset_settings(self) -> dict: ...

    def apply_preset(self, settings: dict) -> None: ...


class ImportPresetButton(QPushButton):
    def __init__(self, parent: QWidget, current_page: Callable[[], tuple[str, str, PresetPage]]):
        super().__init__(tr("presets.title"), parent)
        self.setObjectName("ankiChessImportPresets")
        self.setAutoDefault(False)
        self.setMinimumHeight(30)
        self.setStyleSheet("QPushButton { padding-left: 14px; padding-right: 26px; }")
        self.setToolTip(tr("presets.tip"))
        self.current_page = current_page
        self.preset_menu = QMenu(self)
        self.remove_menu = QMenu(tr("presets.remove"), self.preset_menu)
        self.preset_menu.aboutToShow.connect(self.populate_menu)
        self.setMenu(self.preset_menu)

    def presets(self, section: str) -> dict:
        return mw.pm.profile.get(PROFILE_KEY, {}).get(section, {})

    def set_presets(self, section: str, entries: dict) -> None:
        profile = mw.pm.profile
        profile[PROFILE_KEY] = {**profile.get(PROFILE_KEY, {}), section: entries}
        mw.pm.save()

    def populate_menu(self):
        section, title, page = self.current_page()
        entries = self.presets(section)
        menu = self.preset_menu
        menu.clear()
        self.remove_menu.clear()
        menu.addSection(tr("presets.for_tab", tab=title))
        menu.addAction(tr("presets.save"), lambda: self.save_current(section, page))
        menu.addSeparator()
        if not entries:
            menu.addAction(tr("presets.none")).setEnabled(False)
            return
        for name in sorted(entries, key=str.casefold):
            label = name.replace("&", "&&")
            menu.addAction(label, lambda _checked=False, key=name: self.apply(section, page, key))
            self.remove_menu.addAction(label, lambda _checked=False, key=name: self.remove_preset(section, key))
        menu.addSeparator()
        menu.addMenu(self.remove_menu)

    def save_current(self, section: str, page: PresetPage):
        name, accepted = QInputDialog.getText(self.window(), tr("presets.save"), tr("presets.name"))
        if not accepted:
            return
        name = name.strip()
        if not name or len(name) > 64 or any(ord(char) < 32 for char in name):
            showWarning(tr("presets.invalid_name"), parent=self.window())
            return
        entries = self.presets(section)
        existing = next((key for key in entries if key.casefold() == name.casefold()), None)
        if existing and not askUser(tr("presets.replace_ask", name=existing), parent=self.window(), defaultno=True):
            return
        self.set_presets(section, {**entries, existing or name: page.preset_settings()})
        tooltip(tr("presets.saved"), parent=self.window())

    def apply(self, section: str, page: PresetPage, name: str):
        settings = self.presets(section).get(name)
        if settings is not None:
            page.apply_preset(settings)

    def remove_preset(self, section: str, name: str):
        if not askUser(tr("presets.remove_ask", name=name), parent=self.window(), defaultno=True):
            return
        entries = dict(self.presets(section))
        entries.pop(name, None)
        self.set_presets(section, entries)
