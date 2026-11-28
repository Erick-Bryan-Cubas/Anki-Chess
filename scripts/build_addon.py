"""Package the add-on with the complete template and its card media."""

import zipfile

from anki_template import DIST, ROOT, VERSION, built_media, render_templates

ADDON_DIR = ROOT / "addon" / "lichess_study_importer"
OUT = DIST / "anki_chess_companion_fork.ankiaddon"
EXCLUDED = {"__pycache__", "user_files", "preview", "template"}


def main() -> None:
    media = built_media()
    templates = render_templates()
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as package:
        for path in sorted(ADDON_DIR.rglob("*")):
            relative = path.relative_to(ADDON_DIR)
            if any(part.startswith(".") or part in EXCLUDED for part in relative.parts):
                continue
            if not path.is_file() or path.name == "meta.json" or path.suffix == ".pyc":
                continue
            package.write(path, relative.as_posix())
        package.writestr("template/version.txt", VERSION)
        for name, content in templates.items():
            package.writestr(f"template/{name}", content)
        for path in media:
            package.write(path, f"template/collection.media/{path.name}")
        package.write(ROOT / "node_modules" / "stockfish" / "Copying.txt", "template/Stockfish-COPYING.txt")
    print(f"Built {OUT.relative_to(ROOT)} with AnkiChess template {VERSION}.")


if __name__ == "__main__":
    main()
