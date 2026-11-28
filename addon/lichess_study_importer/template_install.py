"""Read the bundled template and recognise the script references in existing cards."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

TEMPLATE_DIR = Path(__file__).with_name("template")
SCRIPT_RE = re.compile(r"""(<script\b[^>]*?\s+src\s*=\s*["'](?:\./)?)(_ankiChess[^"'/]*\.js)(["'])""", re.I)
FORK_RE = re.compile(r"_ankiChessFork(\d+\.\d+\.\d+)\.js")
LEGACY_RE = re.compile(r"_ankiChess1\.3\.00(?:-preview-\d+)?\.js")


@dataclass(frozen=True)
class Template:
    version: str
    front: str
    back: str
    css: str
    media: tuple[Path, ...]

    @property
    def script(self) -> str:
        return f"_ankiChessFork{self.version}.js"


def bundled() -> Template | None:
    """Return the complete template from the add-on, or None in an unbuilt source checkout."""
    if not TEMPLATE_DIR.is_dir():
        return None
    template = Template(
        version=(TEMPLATE_DIR / "version.txt").read_text(encoding="utf-8").strip(),
        front=(TEMPLATE_DIR / "Front.html").read_text(encoding="utf-8"),
        back=(TEMPLATE_DIR / "Back.html").read_text(encoding="utf-8"),
        css=(TEMPLATE_DIR / "style.css").read_text(encoding="utf-8"),
        media=tuple(sorted(path for path in (TEMPLATE_DIR / "collection.media").glob("_*") if path.is_file())),
    )
    names = {path.name for path in template.media}
    if (
        not FORK_RE.fullmatch(template.script)
        or script_of(template.front) != template.script
        or template.script not in names
        or not any(name.startswith("_stockfish-") for name in names)
        or not template.back
    ):
        raise OSError("Incomplete AnkiChess template bundle")
    return template


def script_of(html: str) -> str | None:
    match = SCRIPT_RE.search(html)
    return match.group(2) if match else None


def is_fork(html: str) -> bool:
    return FORK_RE.fullmatch(script_of(html) or "") is not None


def _version(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def update_script(html: str, template: Template) -> str:
    """Migrate the compatible original/preview and advance older fork scripts in place."""
    def replace(match: re.Match) -> str:
        name = match.group(2)
        fork = FORK_RE.fullmatch(name)
        if LEGACY_RE.fullmatch(name) or (fork and _version(fork[1]) < _version(template.version)):
            return f"{match[1]}{template.script}{match[3]}"
        return match[0]

    return SCRIPT_RE.sub(replace, html)
