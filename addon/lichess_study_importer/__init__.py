"""Anki Chess Companion Addon (Fork)."""

from aqt import gui_hooks, mw

from . import analysis_note, menu_bar, puzzle_sync, template_install, template_manager
from .anki_ops import fix_pgn_line_breaks, show_pgn_line_breaks, update_templates
from .i18n import get_language
from .ui_common import apply_language

gui_hooks.top_toolbar_did_init_links.append(menu_bar.add_toolbar_link)
# The puzzle sync button at the end of the menu bar (like Anki Restart's), and the hourly sync
gui_hooks.main_window_did_init.append(puzzle_sync.setup)
# Beside it, the shortcut to update already imported studies
gui_hooks.main_window_did_init.append(menu_bar.setup_study_buttons)


def on_profile_open():
    fix_pgn_line_breaks(mw.col)
    try:
        if template := template_install.bundled():
            update_templates(mw.col, template)
    except OSError as e:
        print(f"AnkiChess template: {e}")
    # The puzzles you played on Lichess since the last sync, a little later and quietly
    puzzle_sync.schedule_on_open()


# PGNs pasted in the editor with wrapped lines: shown with their line breaks right
# away, and fixed in the collection before syncing so AnkiDroid reads them too
gui_hooks.card_will_show.append(show_pgn_line_breaks)
gui_hooks.profile_did_open.append(on_profile_open)
gui_hooks.sync_will_start.append(lambda: fix_pgn_line_breaks(mw.col))


def on_config_updated(config: dict):
    previous_language = get_language()
    apply_language()
    puzzle_sync.update_button(config)
    menu_bar.update_study_buttons(config)
    if get_language() != previous_language:
        mw.toolbar.redraw()


# Update the shortcuts for both the Settings window and Anki's add-on config editor.
mw.addonManager.setConfigUpdatedAction(__name__, on_config_updated)
mw.addonManager.setWebExports(__name__, template_manager.WEB_ASSETS)

# "New card from this position" on the back of a card: the Add window with that PGN
gui_hooks.webview_will_set_content.append(analysis_note.add_flag)
gui_hooks.webview_will_set_content.append(template_manager.add_reviewer_flag)
gui_hooks.webview_did_receive_js_message.append(analysis_note.on_js_message)
gui_hooks.webview_did_receive_js_message.append(template_manager.on_reviewer_message)
