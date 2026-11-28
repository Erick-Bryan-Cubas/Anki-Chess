Turn chess studies, puzzles, and games into interactive flashcards you can play through in Anki. **Anki Chess Companion Addon (Fork)** includes the AnkiChess card template, an importer, and a template manager.

## Features

- **Studies and PGN** — Import Lichess studies, open PGN files, or paste PGN. Preview chapters on the board, select what to import, and update chapters already in your collection.
- **Puzzles and games** — Sync your Lichess puzzle history or make training cards from Chess.com and Lichess games. Review opening lines, mistakes, and missed mates.
- **Interactive cards** — Solve tactics, replay annotated lines, rebuild pawn structures, and analyze positions with Stockfish on the answer side.

## What's new compared to the original add-on

- **Works on its own** — The add-on ships the AnkiChess card template and Stockfish, installs them in your collection and keeps your cards up to date, without the original Companion add-on. Anki disables the original when this one is installed, because both change the same note types.
- **Importer** — Lichess studies, PGN files, and pasted PGN with a board preview of each chapter; your Lichess puzzle history; training cards from your Chess.com and Lichess games. Chapters you imported before are found and updated instead of duplicated, quickly even in large collections.
- **Template manager and settings** — Save settings per card template, search for options, and copy settings between templates. Save named **import presets**, create a **custom board theme**, and choose how many mistakes a puzzle card allows before it asks you to retry. The **AnkiChess** button in Anki's top toolbar opens the importer, the template manager, and the settings (language, Lichess token, puzzle sync).
- **English and Brazilian Portuguese** — The importer, template manager, and settings are available in both languages.
- **Clearer cards** — Legal moves show a **soft dot** that darkens the square, as on Chess.com, so they stay visible on any board theme; captures show a ring around the piece. The **puzzle status** ("Solve the position", "Incorrect move", "Solved") stays at the top of the comments while they scroll. A puzzle solved with a hint keeps an **amber result**, so you can tell when to practice it again.
- **Fast from the first card to the last** — Each card cleans up the one shown before it, so memory use stays flat through a long review and the arrow keys respond as on the first card. Stockfish starts once per review and the next cards reuse it, so their analysis shows right away. Games with many variations, such as a game analysed by Lichess, open about ten times faster.

## Screenshots

**Study importer** · Select and preview chapters, then save your import options as a preset.

![Study importer in Anki Desktop showing a chapter list, board preview, and Presets](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/study-importer.png)

**Manage templates** · Set how many mistakes a puzzle card can tolerate.

![Template manager in Anki Desktop showing puzzle hints and the per-card mistake limit](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/template-manager.png)

**Lichess settings** · Check and save your access token from the AnkiChess menu.

![AnkiChess settings with the Lichess tab and an empty token field](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/lichess-settings.png)

## Install and get started

1. In **Anki Desktop**, open **Tools → Add-ons → Get Add-ons** and enter **615602402**, or check for updates if you already have it.
2. Restart Anki, then choose **AnkiChess → Import into AnkiChess**. If prompted, install the bundled AnkiChess template from the importer.
3. After syncing your collection and media, you can review your cards in AnkiDroid or AnkiMobile. Use Anki Desktop to import notes and manage templates.

**Em português:** em **AnkiChess → Settings → General**, selecione **Português (Brasil)** em **AnkiChess language** e salve para usar o importador e o gerenciador de modelos em pt-BR.

Source code, issues and releases: [github.com/Erick-Bryan-Cubas/Anki-Chess](https://github.com/Erick-Bryan-Cubas/Anki-Chess). Based on [TowelSniffer's original Anki-Chess](https://github.com/TowelSniffer/Anki-Chess-2.0).
