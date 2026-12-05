"""Capture the AnkiWeb screenshots in a disposable, offline Anki Desktop profile.

Build the add-on first (npm run build:addon). Needs Anki Desktop installed on Windows.
The images are written to docs/ankiweb/.
"""

import importlib
import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "ankiweb"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
sys.path[:0] = [
    str(Path(os.environ["ProgramFiles"]) / "Anki" / "app_packages"),
    str(ROOT / "prototypes" / "usabilidade"),
]

from desktop_preview import ADDON_ID, TEST_PUZZLE, open_profile, setup_addon
from aqt.qt import QEventLoop, QFont, QPoint, Qt, QTimer
from aqt.theme import Theme, theme_manager
from PyQt6.QtTest import QTest


EXAMPLE_STUDY = """
[Event "Queen's Gambit Declined"]
[White "White"]
[Black "Black"]
[Result "*"]

1. d4 d5 2. c4 e6 3. Nc3 Nf6 (3... c6 4. Nf3 Nf6) 4. Bg5 Be7 *

{puzzle}
[Event "Rook endgame technique"]
[SetUp "1"]
[FEN "8/5pk1/p3p1p1/1p1rP2p/1P1R3P/P3K1P1/5P2/8 w - - 0 1"]
[Result "*"]

1. Rxd5 exd5 2. Kd4 *

[Event "English Opening"]
[White "White"]
[Black "Black"]
[Result "*"]

1. c4 e5 2. Nc3 Nf6 3. g3 d5 *
""".format(puzzle=TEST_PUZZLE.format(title="Find the tactic for Black"))


def pause(milliseconds=140):
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def shot(widget, name):
    pause()
    path = OUTPUT / f"{name}.png"
    if not widget.grab().save(str(path)):
        raise RuntimeError(f"Could not save {name}")
    print(f"Captured {widget.width()}x{widget.height()} {name}", flush=True)


def js(web, expression):
    loop = QEventLoop()
    answer = []

    def done(result):
        answer.append(result)
        loop.quit()

    web.evalWithCallback(expression, done)
    QTimer.singleShot(2500, loop.quit)
    loop.exec()
    return answer[0] if answer else None


def wait_for(web, expression):
    for _ in range(15):
        result = js(web, expression)
        if result:
            return result
        pause(150)
    raise RuntimeError(f"Anki did not display {expression}")


def square(web, coord):
    bounds = js(web, "document.querySelector('cg-board').getBoundingClientRect().toJSON()")
    x = 7 - (ord(coord[0]) - ord("a"))
    y = int(coord[1]) - 1
    point = QPoint(
        round(bounds["left"] + (x + 0.5) * bounds["width"] / 8),
        round(bounds["top"] + (y + 0.5) * bounds["height"] / 8),
    )
    QTest.mouseClick(web.focusProxy() or web, Qt.MouseButton.LeftButton, pos=point)
    pause(120)


def capture(app, mw, base):
    app.setFont(QFont("Segoe UI", 10))
    mw.pm.set_theme(Theme.DARK)
    theme_manager.set_night_mode(True)
    theme_manager.apply_style()
    mw.resize(1220, 780)
    mw.reset()
    importer, bundle = setup_addon(mw, configure_demo=False)
    config = mw.addonManager.getConfig(ADDON_ID)
    config.update(language="en", puzzle_sync_on_open=False, puzzle_sync_hourly=False)
    mw.addonManager.writeConfig(ADDON_ID, config)
    importer.apply_language()

    pgn = base / "Training repertoire.pgn"
    pgn.write_text(EXAMPLE_STUDY, encoding="utf-8")
    window = importer.ImportWindow()
    window.resize(1180, 650)
    window.show()
    pause(300)
    window.studies.load_files([str(pgn)])
    window.studies.table.selectRow(1)
    window.studies.show_preview(1)
    shot(window, "study-importer")
    window.close()

    batch_mod = importlib.import_module(f"{ADDON_ID}.batch_dialog")
    batch_import = importlib.import_module(f"{ADDON_ID}.batch_import")
    sample_items = [
        batch_import.BatchItem(
            study_id=f"demo{idx:04d}",
            label=f"demo{idx:04d}",
        )
        for idx in range(1, 31)
    ]
    batch_dlg = batch_mod.BatchImportDialog(mw, items=sample_items)
    batch_dlg.resize(700, 580)
    batch_dlg.concurrency_label.setText("Lichess token saved: downloading up to 3 studies in parallel.")
    batch_dlg.token_btn.hide()
    batch_dlg.totals.update(done=15, total=30, created=94, updated=6, unchanged=12, skipped_studies=0, errors=0)
    batch_dlg.progress.setRange(0, 30)
    batch_dlg.progress.setValue(15)
    batch_dlg.pct_label.setText("50%")
    batch_dlg.status_label.setText("Batch 2/2: downloading 15 studies (up to 3 in parallel)…")
    batch_dlg.start_btn.setText("Stop")
    batch_mod.style_danger(batch_dlg.start_btn)
    batch_dlg.copy_log_btn.setEnabled(True)
    batch_dlg._update_counts()
    batch_dlg._append_log("Loaded 30 studies from deck list (2 batches of 15).")
    batch_dlg._append_log("Batch 1/2: 15 studies saved (+94 new, 6 updated, 12 up to date).")
    batch_dlg._append_log("Downloading batch 2/2 (studies 16–30)…")
    batch_dlg.show()
    shot(batch_dlg, "batch-importer")
    batch_dlg.close()

    settings = importlib.import_module(f"{ADDON_ID}.settings")
    dialog = settings.SettingsDialog(mw)
    dialog.tabs.setCurrentIndex(dialog.account_tab)
    dialog.resize(710, 360)
    dialog.show()
    shot(dialog, "lichess-settings")
    dialog.close()

    config = mw.addonManager.getConfig(ADDON_ID)
    config["language"] = "pt-BR"
    mw.addonManager.writeConfig(ADDON_ID, config)
    importer.apply_language()
    dialog = settings.SettingsDialog(mw)
    dialog.resize(710, 365)
    dialog.show()
    shot(dialog, "language-settings")
    dialog.close()

    config = mw.addonManager.getConfig(ADDON_ID)
    config["language"] = "en"
    mw.addonManager.writeConfig(ADDON_ID, config)
    importer.apply_language()
    model = mw.col.models.by_name("AnkiChess")
    card = model["tmpls"][0]
    card["qfmt"] = importer.anki_ops.set_template_config(card["qfmt"], {
        "limitErrorsPerCard": True,
        "errorsPerCard": 1,
        "frontText": True,
        "pieceTheme": "alpha",
        "boardTheme": "sepia",
        "boardSize": 590,
        "timer": 0,
        "acceptVariations": False,
        "muteAudio": True,
    })
    mw.col.models.update_dict(model)
    templates = importlib.import_module(f"{ADDON_ID}.template_manager")
    manager = templates.TemplateManager(bundle)
    manager.resize(955, 650)
    manager.show()
    pause(900)
    wait_for(manager.web, "Boolean(document.querySelector('input[type=search]'))")
    js(manager.web, """
        (() => {
            const search = document.querySelector('input[type=search]');
            search.value = 'mistakes per card';
            search.dispatchEvent(new Event('input', { bubbles: true }));
        })()
    """)
    wait_for(manager.web, "document.body.innerText.includes('Allowed mistakes per card')")
    shot(manager, "template-manager")
    manager.close()

    deck = mw.col.decks.id("Chess::Tactics")
    note = mw.col.new_note(model)
    note["PGN"] = importer.anki_ops.pgn_to_field(TEST_PUZZLE.format(title="Tactical Motif · Exchange"))
    note["textField"] = "<h3>Sicilian Defense · Tactical Motif</h3><p>Middlegame exercise from an annotated game.</p>"
    mw.col.add_note(note, deck)
    mw.col.decks.select(deck)
    mw.reset()
    mw.moveToState("review")
    web = mw.web
    wait_for(web, "Boolean(document.querySelector('cg-board piece')) && Boolean(document.querySelector('.review-status p.prompt'))")
    pause(350)
    shot(mw, "puzzle-prompts")
    js(web, "document.querySelector('#hint-button').click()")
    square(web, "f5")
    square(web, "d3")
    pause(800)
    square(web, "d3")
    square(web, "f1")
    wait_for(web, "Boolean(document.querySelector('[data-score=assisted]'))")
    mw.reviewer._showAnswer()
    wait_for(web, "Boolean(document.querySelector('#pgnViewer')) && Boolean(document.querySelector('[data-score=assisted]'))")
    pause(600)
    shot(mw, "assisted-review")


def main():
    with TemporaryDirectory(prefix="ankichess-release-", ignore_cleanup_errors=True) as folder:
        base = Path(folder)
        app, mw = open_profile(base)
        if app is None:
            raise RuntimeError("Anki Desktop could not start.")
        errors = []
        deadline = time.monotonic() + 20

        def on_open():
            if not mw.col and time.monotonic() < deadline:
                QTimer.singleShot(100, on_open)
                return
            try:
                if not mw.col:
                    raise RuntimeError("Anki did not open the temporary collection.")
                capture(app, mw, base)
            except Exception as error:
                errors.append(error)
            finally:
                if mw.col:
                    mw.unloadProfileAndExit()
                else:
                    mw.cleanupAndExit()

        QTimer.singleShot(0, on_open)
        app.exec()
        if errors:
            raise errors[0]


if __name__ == "__main__":
    main()
