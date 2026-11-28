Turn chess studies, puzzles, and games into interactive flashcards you can play through in Anki. **Anki Chess Companion Addon (Fork)** includes the AnkiChess card template, an importer, and a template manager.

## Features

- **Studies and PGN** — Import Lichess studies, open PGN files, or paste PGN. Preview chapters on the board, select what to import, and update chapters already in your collection.
- **Puzzles and games** — Sync your Lichess puzzle history or make training cards from Chess.com and Lichess games. Review opening lines, mistakes, and missed mates.
- **Interactive cards** — Solve tactics, replay annotated lines, rebuild pawn structures, and analyze positions with Stockfish on the answer side.

## What's new in 1.7.1

- Legal moves show a **soft dot** that darkens the square, as on Chess.com, so they stay visible on any board theme, including green ones. Captures show a ring around the piece.
- The **puzzle status** ("Solve the position", "Incorrect move", "Solved") now sits at the top of the comment box and stays visible while the comments scroll.

## New in 1.7.0

- The **AnkiChess** button in Anki's top toolbar opens the importer, template manager, and add-on settings.
- Save named **import presets** for Studies, Puzzles, and Games. In the template manager, search for options and copy settings between card templates.
- Create a **custom board theme** and preview its colors. Choose how many mistakes a puzzle card allows before it asks you to retry.
- A puzzle solved with a hint keeps an **amber result** when you reveal the answer, so you can tell when to practice it again.
- Set the add-on language, Lichess token, and puzzle sync preferences in **AnkiChess → Settings**. The add-on and template manager are available in English and Brazilian Portuguese.

## Screenshots

**Study importer** · Select and preview chapters, then save your import options as a preset.

![Study importer in Anki Desktop showing a chapter list, board preview, and Presets](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/study-importer.png)

**Manage templates** · Set how many mistakes a puzzle card can tolerate.

![Template manager in Anki Desktop showing puzzle hints and the per-card mistake limit](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/template-manager.png)

**Lichess settings** · Check and save your access token from the AnkiChess menu.

![AnkiChess settings with the Lichess tab and an empty token field](https://raw.githubusercontent.com/Erick-Bryan-Cubas/Anki-Chess/main/docs/ankiweb/lichess-settings.png)

## Install and get started

1. In **Anki Desktop 26.09.3 or later**, open **Tools → Add-ons → Get Add-ons** and enter **615602402**, or check for updates if you already have it.
2. Restart Anki, then choose **AnkiChess → Import into AnkiChess**. If prompted, install the bundled AnkiChess template from the importer.
3. After syncing your collection and media, you can review your cards in AnkiDroid or AnkiMobile. Use Anki Desktop to import notes and manage templates.

**Em português:** em **AnkiChess → Settings → General**, selecione **Português (Brasil)** em **AnkiChess language** e salve para usar o importador e o gerenciador de modelos em pt-BR.

Source code, issues and releases: [github.com/Erick-Bryan-Cubas/Anki-Chess](https://github.com/Erick-Bryan-Cubas/Anki-Chess). Based on the original [Anki-Chess 2.0 by TowelSniffer](https://github.com/TowelSniffer/Anki-Chess-2.0).
