"""Open the real dialogs or a persistent, isolated Anki test profile."""

import argparse
import importlib
import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACKAGE = ROOT / "dist-anki" / "anki_chess_companion_fork.ankiaddon"
STUDY = ROOT / "addon" / "tests" / "fixtures" / "pl05a.pgn"
ADDON_ID = "ankichess_desktop_preview"
PROFILE = "AnkiChess Preview"
TEST_PROFILE = "AnkiChess - Teste"
TEST_DECK = "AnkiChess - Teste"
TEST_COPY_MODEL = "AnkiChess - Modelo de teste"
TEST_PUZZLE = """[Event "{title}"]
[SetUp "1"]
[FEN "3r2k1/pp2ppbp/2n3p1/qr3b2/5B2/2N2N1P/PP2QPP1/2R2RK1 b - - 0 1"]

1... Bd3 (1... Qa4 2. Nxa4) 2. Qe3 Bxf1 (2... h6 3. Qxe7) *
"""


def open_profile(base: Path, name: str = PROFILE, language: str = "en_US"):
    import aqt
    from aqt.profiles import ProfileManager

    with ZipFile(PACKAGE) as package:
        package.extractall(base / "addons21" / ADDON_ID)

    profiles = ProfileManager(base)
    profiles.setupMeta()
    profiles.create(name)
    profiles.load(name)
    profiles.meta.update(firstRun=False, defaultLang=language, updates=False)
    profiles.profile["autoSync"] = False
    profiles.save()
    profiles.db.close()
    # Keep the existing desktop instance on its own profile.
    aqt.AnkiApp.secondInstance = lambda self: False
    app = aqt._run(["anki", "-b", str(base), "-p", name, "-l", language], exec=False)
    return app, aqt.mw


def setup_addon(main_window, *, configure_demo=True):
    importer = importlib.import_module(f"{ADDON_ID}.import_window")
    if configure_demo:
        config = main_window.addonManager.getConfig(ADDON_ID)
        config.update(language="pt-BR", puzzle_sync_on_open=False, puzzle_sync_hourly=False)
        main_window.addonManager.writeConfig(ADDON_ID, config)
    importer.apply_language()
    template = importer.template_install.bundled()
    if not main_window.col.models.by_name("AnkiChess"):
        importer.anki_ops.install_template(main_window.col, template)
    return importer, template


def seed_examples(col, importer):
    if col.get_config("ankichess_test_examples"):
        return
    model = col.models.by_name("AnkiChess")
    card = model["tmpls"][0]
    card["qfmt"] = importer.anki_ops.set_template_config(card["qfmt"], {
        "frontText": True, "pieceTheme": "alpha", "boardTheme": "sepia",
        "boardSize": 684, "timer": 0, "limitErrorsPerCard": True, "errorsPerCard": 1,
        "acceptVariations": False, "muteAudio": True,
    })
    col.models.update_dict(model)
    examples = (
        ("Resolver sem dica", "Jogue com as pretas e encontre a melhor continuação."),
        ("Resolver com dica", "Use o botão Dica ou pressione H e termine o exercício. Confira o resultado ao virar."),
        ("Testar o limite de erros", "Faça um lance incorreto e tente novamente. O cartão tolera um erro nesta configuração."),
    )
    for index, (title, tip) in enumerate(examples, start=1):
        tag = f"ankichess_test_example_{index}"
        if col.find_notes(f"tag:{tag}"):
            continue
        deck_id = col.decks.id(f"{TEST_DECK}::{index}. {title}")
        note = col.new_note(model)
        note["PGN"] = importer.anki_ops.pgn_to_field(TEST_PUZZLE.format(title=title))
        note["textField"] = f"<h3>{title}</h3><p>{tip}</p>"
        note.add_tag(tag)
        col.add_note(note, deck_id)
    col.decks.select(col.decks.id(TEST_DECK))
    col.set_config("ankichess_test_examples", True)


def run_test_profile():
    from aqt.qt import QLockFile, QTimer

    base = Path(os.environ["LOCALAPPDATA"]) / "AnkiChess-Companion-Test"
    base.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(base / "active.lock"))
    if not lock.tryLock():
        raise RuntimeError("O AnkiChess de teste já está aberto.")
    app, main_window = open_profile(base, TEST_PROFILE, "pt_BR")
    if app is None:
        raise RuntimeError("O Anki não iniciou o perfil de teste.")
    error = None
    deadline = time.monotonic() + 20

    def prepare():
        nonlocal error
        if not main_window.col and time.monotonic() < deadline:
            QTimer.singleShot(100, prepare)
            return
        try:
            if not main_window.col:
                raise RuntimeError("O Anki não abriu a coleção de teste.")
            importer, template = setup_addon(
                main_window, configure_demo=not main_window.col.get_config("ankichess_test_examples")
            )
            seed_examples(main_window.col, importer)
            col = main_window.col
            if not col.get_config("ankichess_copy_test_example"):
                if not col.models.by_name(TEST_COPY_MODEL):
                    importer.anki_ops.install_template(col, template, TEST_COPY_MODEL)
                col.set_config("ankichess_copy_test_example", True)
            main_window.reset()
            main_window.moveToState("deckBrowser")
            main_window.raise_()
            main_window.activateWindow()
            print(f"{TEST_PROFILE} pronto ({base}).", flush=True)
        except Exception as exc:
            error = exc
            if main_window.col:
                main_window.unloadProfileAndExit()
            else:
                main_window.cleanupAndExit()

    QTimer.singleShot(0, prepare)
    app.exec()
    if error:
        raise error


def capture(window, app):
    output = HERE / "desktop"
    output.mkdir(exist_ok=True)
    window.show()

    def save(name):
        app.processEvents()
        if not window.grab().save(str(output / f"{name}.png")):
            raise RuntimeError(f"Could not save {name}.png")

    save("estudos")
    window.studies.load_files([str(STUDY)])
    window.studies.table.selectRow(0)
    window.studies.show_preview(0)
    save("capitulos")
    for index, name in ((1, "puzzles"), (2, "partidas")):
        window.tabs.setCurrentIndex(index)
        save(name)
    window.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dialog", nargs="?", choices=["importador", "templates", "capturas", "teste"], default="importador")
    parser.add_argument("--anki-dir", type=Path, default=Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Anki")
    args = parser.parse_args()
    if not PACKAGE.is_file():
        parser.error("Execute npm run build:addon para gerar o pacote local.")
    if (args.anki_dir / "app_packages").is_dir():
        sys.path.insert(0, str(args.anki_dir / "app_packages"))
    if args.dialog == "teste":
        run_test_profile()
        return
    if args.dialog == "capturas":
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))
        os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")

    from aqt.qt import QFont, QTimer

    with TemporaryDirectory(prefix="ankichess-preview-", ignore_cleanup_errors=True) as folder:
        app, main_window = open_profile(Path(folder))
        if app is None:
            raise RuntimeError("O Anki não iniciou o perfil de prévia.")
        error = None
        deadline = time.monotonic() + 15

        def preview():
            nonlocal error
            if not main_window.col and time.monotonic() < deadline:
                QTimer.singleShot(100, preview)
                return
            try:
                if not main_window.col:
                    raise RuntimeError("O Anki não abriu a coleção de prévia.")
                importer, template = setup_addon(main_window)

                if args.dialog == "templates":
                    manager = importlib.import_module(f"{ADDON_ID}.template_manager")
                    manager.TemplateManager(template).exec()
                elif args.dialog == "capturas":
                    if sys.platform == "win32":
                        app.setFont(QFont("Segoe UI", 9))
                    capture(importer.ImportWindow(), app)
                else:
                    importer.show_import_window()
            except Exception as exc:
                error = exc
            finally:
                if main_window.col:
                    main_window.unloadProfileAndExit()
                else:
                    main_window.cleanupAndExit()

        QTimer.singleShot(0, preview)
        app.exec()
        if error:
            raise error


if __name__ == "__main__":
    main()
