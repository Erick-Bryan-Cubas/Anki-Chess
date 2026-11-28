"""The desktop palette library, kept in the add-on's config."""

from __future__ import annotations

import re

from aqt import mw

from .i18n import tr
from .ui_common import get_config

COLOR = re.compile(r"#[0-9a-fA-F]{6}")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
BUILT_INS = {"wood", "sepia", "green", "gruvbox", "blue", "nord", "ocean", "mono", "catppuccin", "dracula"}
RESERVED = {"__proto__", "constructor", "prototype"}


def library(config: dict | None = None) -> dict:
    themes = (get_config() if config is None else config).get("board_themes")
    return themes if isinstance(themes, dict) else {}


def add_theme(data: dict) -> None:
    name, light, dark = data.get("name"), data.get("light"), data.get("dark")
    if not isinstance(name, str) or not (name := name.strip()) or len(name) > 32 or CONTROL.search(name) or name in RESERVED:
        raise ValueError(tr("theme.invalid_name"))
    if not all(isinstance(color, str) and COLOR.fullmatch(color) for color in (light, dark)) or light.lower() == dark.lower():
        raise ValueError(tr("theme.invalid_colors"))

    config = get_config()
    themes = library(config)
    if name.casefold() in BUILT_INS or any(key.casefold() == name.casefold() for key in themes):
        raise ValueError(tr("theme.duplicate"))
    config["board_themes"] = {**themes, name: {"light": light.lower(), "dark": dark.lower()}}
    mw.addonManager.writeConfig(__name__, config)
