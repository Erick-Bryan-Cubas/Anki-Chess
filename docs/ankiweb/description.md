Turn chess studies, puzzles, and games into interactive flashcards you can play through in Anki. **Anki Chess Companion Addon (Fork)** includes the AnkiChess card template, an importer, and a template manager.

## Features

- **Studies and PGN** — Import Lichess studies, open PGN files, or paste PGN. Preview chapters on the board, select what to import, and update chapters already in your collection.
- **Puzzles and games** — Sync your Lichess puzzle history or make training cards from Chess.com and Lichess games. Review opening lines, mistakes, and missed mates.
- **Interactive cards** — Solve tactics, replay annotated lines, rebuild pawn structures, and analyze positions with Stockfish on the answer side.

## What's new compared to the original add-on

- **Works on its own** — The add-on ships the AnkiChess card template and Stockfish, installs them in your collection and keeps your cards up to date, without the original Companion add-on. Anki disables the original when this one is installed, because both change the same note types.
- **Importer and batch import** — Lichess studies, PGN files, and pasted PGN with a board preview of each chapter; your Lichess puzzle history; training cards from your Chess.com and Lichess games. Importing many studies at once (links, `.pgn` files, or a JSON course/deck list) switches to a dedicated **batch importer** that downloads up to 3 studies in parallel with a Lichess token, commits incrementally, skips already-imported studies, and supports **Stop**, **Resume**, and **Retry failed**. Updating imported studies checks `Last-Modified` timestamps so only changed studies are downloaded again.
- **Template manager and settings** — Save settings per card template, search for options, and copy settings between templates. Save named **import presets**, create a **custom board theme**, and choose how many mistakes a puzzle card allows before it asks you to retry. The **AnkiChess** button in Anki's top toolbar opens the importer, the template manager, and the settings (language, Lichess token, puzzle sync).
- **English and Brazilian Portuguese** — The importer, batch importer, template manager, settings, card controls, tooltips, menus, and in-card puzzle prompts are available in both languages.
- **Clearer cards, contextual prompts, and interactive Stockfish** — Instead of a generic "Solve the position" label, each card shows the **side to move** (*White to move* / *Black to move*) and a **spoiler-free coaching prompt** matched to the position's motif (checkmate nets, trapped or hanging pieces, forks, pins, sacrifices, intermezzos, draw-saving resources, endgames, opening lines, and strategic plans — working automatically on existing cards too). Wrong moves keep the coaching prompt visible alongside the warning, legal moves show a **soft dot** on any board theme, and puzzles solved with a hint keep an **amber result**. On the answer side, the toolbar includes jump-to-last-move and keyboard shortcuts (`Home`, `End`/`↑`, `F` to flip, `S` for Stockfish, `Esc` to close menus/promotion), and **Stockfish** displays depth and speed (`d · kN/s`) with clickable MultiPV lines to play variations directly on the board. Both Dark and Light modes stay consistent across card flips.
- **Fast from the first card to the last** — The card script initializes once per review session (reusing a single stylesheet and cached PGN between front and back), decouples Stockfish/hint arrows from legal-move recalculation, and uses event delegation for long PGN trees. Analysed games flip up to **60% faster on desktop** and **53% faster on mobile**, with flat DOM listeners and memory usage across long review sessions, and Stockfish stays warm between cards.

## Screenshots

**Contextual puzzle prompts** · Side to move and a motif-aware coaching prompt right above the board during review.

![AnkiChess card review showing the side to move and contextual tactical coaching prompt](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/puzzle-prompts.png)

**Study importer** · Select and preview chapters on the board, then save your import options as a preset.

![Study importer in Anki Desktop showing a chapter list, board preview, and Presets](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/study-importer.png)

**Batch study importer** · Import dozens or hundreds of Lichess studies in parallel batches with live progress, activity log, Pause/Resume, and Retry failed.

![Batch study importer in Anki Desktop showing bulk options, progress bar, and batch log](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/batch-importer.png)

**Manage templates** · Set how many mistakes a puzzle card can tolerate and customize each card template.

![Template manager in Anki Desktop showing puzzle hints and the per-card mistake limit](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/template-manager.png)

**Lichess settings** · Check and save your access token from the AnkiChess menu.

![AnkiChess settings with the Lichess tab and an empty token field](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/lichess-settings.png)

## Install and get started

1. In **Anki Desktop**, open **Tools → Add-ons → Get Add-ons** and enter **615602402**, or check for updates if you already have it.
2. Restart Anki, then choose **AnkiChess → Import into AnkiChess**. If prompted, install the bundled AnkiChess template from the importer.
3. After syncing your collection and media, you can review your cards in AnkiDroid or AnkiMobile. Use Anki Desktop to import notes and manage templates.

**Em português:** em **AnkiChess → Settings → General**, selecione **Português (Brasil)** em **AnkiChess language** e salve para usar o importador e o gerenciador de modelos em pt-BR.

Source code, issues and releases: [github.com/Erick-Bryan-Cubas/Anki-Chess](https://github.com/Erick-Bryan-Cubas/Anki-Chess). Based on [TowelSniffer's original Anki-Chess](https://github.com/TowelSniffer/Anki-Chess-2.0).
