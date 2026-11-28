"""Render the same AnkiChess template for the add-on and the example deck."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "anki_templates"
DIST = ROOT / "dist-anki"
PACKAGE = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
VERSION = PACKAGE["version"]
STOCKFISH_VERSION = PACKAGE["dependencies"]["stockfish"].lstrip("^~")


def render_templates() -> dict[str, str]:
    config = json.loads((SOURCE / "default_config.json").read_text(encoding="utf-8"))
    front = (SOURCE / "front.html").read_text(encoding="utf-8")
    return {
        "Front.html": front.replace("// __USER_CONFIG__", f"window.USER_CONFIG = {json.dumps(config, indent=2)};")
        .replace("__VERSION__", VERSION),
        "Back.html": (SOURCE / "back.html").read_text(encoding="utf-8"),
        "style.css": (SOURCE / "style.css").read_text(encoding="utf-8"),
    }


def built_media() -> list[Path]:
    folder = DIST / "collection.media"
    for name in (f"_ankiChessFork{VERSION}.js", f"_stockfish-{STOCKFISH_VERSION}-asm.js"):
        if not (folder / name).is_file():
            raise SystemExit(f"Missing {name}. Run npm run build:anki-media first.")
    return sorted(path for path in folder.glob("_*") if path.is_file())
