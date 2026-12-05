# Anki Chess Companion Addon (Fork)

Turn chess studies, puzzles and games into interactive Anki flashcards. This add-on bundles the AnkiChess card template, an importer for Lichess studies, PGN, Lichess puzzles and Chess.com/Lichess games, and a template manager, so it works on its own without the original Companion add-on.

It is an independent continuation of [TowelSniffer's Anki-Chess 2.0](https://github.com/TowelSniffer/Anki-Chess-2.0).

- **AnkiWeb:** [add-on 615602402](https://ankiweb.net/shared/info/615602402)
- **Issues and support:** [GitHub issues](https://github.com/Erick-Bryan-Cubas/Anki-Chess/issues)

![Demo](docs/images/demo.gif)

## Features

- Works on Anki Desktop, AnkiDroid and AnkiMobile (import and template management need Anki Desktop).
- PGN support with variations, comments, arrows and highlighted squares.
- Card modes: puzzles, studies (play both sides), gamebook chapters, pawn structures to rebuild, and positions to play against Stockfish.
- Local Stockfish analysis on the back of the card.
- Importer for Lichess studies, PGN files, your Lichess puzzle history and analysed Chess.com/Lichess games.
- Template manager with per-card settings, import presets and a custom board theme.
- Interface in English and Brazilian Portuguese.

| Study importer | Batch importer |
|---|---|
| ![Study importer](docs/ankiweb/study-importer.png) | ![Batch importer](docs/ankiweb/batch-importer.png) |

| Contextual puzzle prompts | Template manager |
|---|---|
| ![Contextual puzzle prompts](docs/ankiweb/puzzle-prompts.png) | ![Template manager](docs/ankiweb/template-manager.png) |

## Installation

1. In **Anki Desktop 26.09.3 or later**, open **Tools > Add-ons > Get Add-ons** and enter `615602402`. To install a local build instead, use **Tools > Add-ons > Install from file…** with `anki_chess_companion_fork.ankiaddon`.
2. Restart Anki.
3. Open **AnkiChess** in the top toolbar and choose **Import into AnkiChess…**. In a new collection, choose **Install the AnkiChess template**.

The package contains the card HTML, CSS, script and Stockfish. Once your collection and media are synced, the cards also run on AnkiDroid and AnkiMobile.

Anki disables the original Companion add-on (`1300975327`) when this one is installed, because both modify the same note types.

## Usage

- **AnkiChess > Import into AnkiChess…** opens the **Studies**, **Puzzles** and **Games** tabs. Use **Presets** to save a tab's settings by name and apply them to a later import.
- **AnkiChess > Manage AnkiChess templates…** saves settings per card template, creates note types and adds or removes card templates. Choose a source card and **Copy settings…** to copy its settings to another card, then **Save**. You can also save settings from the reviewer's Settings menu.
- **AnkiChess > Settings…** holds the add-on language, import defaults and puzzle sync preferences. The **Lichess** tab checks, saves, changes or removes your access token.

Hover over the options in the card's configuration menu, or open its **About** page, for help on each setting.

![Configuration tooltips](docs/images/tooltips.png)

### Updating

When you open a profile after an add-on update, the add-on applies its bundled template version. Cards using the original `1.3.00` script, or this add-on's `1.3.00` previews, are migrated with their templates, custom styles, settings and review history kept.

For collections on other original template versions, **Manage AnkiChess templates** can create a fork note type. Move existing notes to it with **Notes > Change Note Type** in the Browser, and set `base_note_type` in the add-on config to use it for future imports.

### Card documentation

- [Companion add-on](src/assets/docs/_CompanionAddon.md)
- [Board modes](src/assets/docs/_BoardModes.md)
- [Config options](src/assets/docs/_ConfigOptions.md)
- [Keybinds](src/assets/docs/_Keybinds.md)
- [Support](src/assets/docs/_Support.md)
- [Changelog](src/assets/docs/_ChangeLog.md)

## Reference

### Importer

- **AnkiChess > Import into AnkiChess…** opens the **Studies**, **Puzzles** and **Games** tabs. Open or paste PGN from the Studies toolbar. The **Puzzles** tab contains your **Lichess token** settings. **Update imported Lichess studies** is in Studies, under the studies you already imported and in **More sources**. Anki's menu bar has shortcuts for updating existing studies and syncing puzzles. The window retains its size and column layouts, and the pages stay open after importing.
- Interface in English (default) or Brazilian Portuguese: choose it in **AnkiChess > Settings… > General**, or set `"language"` to `"en"`, `"pt-BR"` or `"auto"` (follow Anki's language) in `Tools > Add-ons > Config`.

#### Lichess token

A personal API access token of your Lichess account (Preferences › API access tokens), set once at the top of the **Puzzles** tab. Only your puzzle activity needs it (the sync and **Load my puzzles**); studies, games and puzzle links don't.

- Without one, the Puzzles tab shows its field: **Create a token on Lichess** opens Lichess' form with the `study:read` and `puzzle:read` scopes checked; click Create there and paste the token (`lip_…`). **Check** asks Lichess whose token it is and which scopes it has: it warns when one of the two is missing, or when the token allows more than the add-on needs (it is stored as plain text in the add-on config).
- Once saved, its account shows on the sync line, with **Change…** and **Remove token**, and the sync button appears in Anki's menu bar.
- Studies can use it too: it opens your private studies, and Lichess sends study downloads three at a time per account instead of one at a time per IP. When a private study or that limit stops a download, the add-on offers to add it: the Puzzles tab opens with its field and why, and once it is saved the studies load again (or the update goes on).

Without a token, when Lichess answers "too many requests" (HTTP 429), the add-on waits and tries again by itself, counting down in the progress window (Esc stops and keeps what was downloaded). Study downloads go one at a time, a second apart without a token, or up to three in parallel with a token.

### Studies

The **Studies** tab creates **one note per chapter**.

- Sources: study or chapter links (several at once, separated by spaces; **Stop** ends the download and keeps the studies already downloaded; when some of several links open a single chapter, the add-on asks whether to load their whole studies); in **More sources**, **User's studies…** (lists the studies of a Lichess user to pick from, with a filter and **Check all**), **Batch import…**, `.pgn` files (several at once), and **Paste PGN…**. **Deck names from a list…** (also in **More sources**, or by dropping the file on the page) reads a JSON object of deck names and study links, such as `{"Course::Module::Lesson": "https://lichess.org/study/…"}` (a list of links for a lesson of several studies), and names those studies' decks `<root>::Course::Module::Lesson`, for the studies loaded now and the ones loaded later by link or `.pgn` file; with none loaded, it offers to download or batch-import them. A private study needs the [Lichess token](#lichess-token): the add-on offers to add it when one can't be downloaded. Files and links can also be dropped on the page. Before anything is loaded, the page lists the studies already in your collection, to load them again in one click.
- **Batch import (bulk mode)**: importing 10 or more studies at once (by links, `.pgn` files, or a JSON deck list — or anytime via **More sources → Batch import…**) uses a dedicated batch pipeline instead of loading every chapter into the interactive preview table. Studies are downloaded up to **3 in parallel with a Lichess token** (1 at a time without), saved to Anki in configurable batches (default 15 for links, 30 for local files) with their `Last-Modified` versions recorded per batch, and can skip studies already in your collection before calling Lichess, stop safely between batches, resume the remaining queue, and retry only failed studies.
- Every chapter shows its **Status** in your collection (new, imported, changed on Lichess), the side you play (**You play**) and its **Note type**, all at a glance before importing:
  - The side is the chapter's orientation on Lichess (studies loaded by link). For exported files it is guessed from the comments ("Jogam as brancas") or the result; opening lines and games without it are played on both sides.
  - The note type follows the side: `AnkiChess` when you make the first move, `AnkiChess Flipped` when the first move is the opponent's (played automatically, the board turned to your side), `AnkiChess Study` to play both sides. Missing ones are cloned from `AnkiChess` (or `base_note_type` in the add-on config) with `flipBoard`/`playBothSides` set; any other chess note type can also be picked.
  - New and changed chapters are selected; full games only with **Include full games**. Chapters of other chess variants (Chess960…) can't be imported.
- **Structures**: a chapter with a `[FEN]` and no moves (a pawn structure, often without kings, with the plans of each side in its comment) becomes an `AnkiChess` note in the study's **Structures** subdeck, whose card has you **rebuild your side on the board**:
  - The board is seen from your side (**You play**, the chapter's orientation on Lichess) and shows the opponent's pieces.
  - A palette has your pieces, each with how many are placed and how many the structure has (pawn 4/6). Tap a piece, then the squares; or drag it onto the board. Tap one of yours with the same piece to remove it, or with another to change it; the eraser removes, and a piece dragged off the board too. **Clear** starts over.
  - **Check** marks your pieces in green (right square) or red (wrong), and shows faded the ones still missing. You can fix them and check again.
  - The back shows the whole structure with your mistakes circled in red, the annotator's highlighted squares and arrows, and the plans.
  - The PGN keeps the chapter with `[AnkiChessMode "structure"]` and your side as `[Orientation]`; importing again keeps the side chosen for it. A structure PGN pasted by hand (a FEN without kings and no moves) opens the same way.
  - The card needs an AnkiChess template that rebuilds structures. With an older one in the collection (its `_ankiChess….js` doesn't know `AnkiChessMode`), structures are listed but not imported, and the window says why.
- **Gamebook** chapters work as on Lichess: only the main line is the answer, a variation you play is a wrong move that shows its comment, and the opponent keeps to the main line. The template reads `[ChapterMode "gamebook"]` from the PGN.
- Options:
  - **One note per variation**: each branch of an opening line becomes its own note, to drill every variation of a repertoire.
  - **Exercises from the ! and !! moves**: besides each full game, a "find the move" note for every move marked ! or !!, in the study's **Key moves** subdeck (a gamebook card: the other tries the author analysed are wrong answers with their comment).
- The table: a click on **Type**, **You play** or **Note type** opens its list; right-click selected chapters for the same choices, renaming their subdeck, opening them on Lichess or showing their notes in the Browser; Space checks or unchecks the selected chapters. A filter box (Ctrl+F) and a quick filter (new, changed, imported, by type), sorting by clicking a column title, statuses in colour, columns resized by dragging and shown or hidden by right-clicking the titles (Moves starts hidden), and a double-click opens a chapter on Lichess.
- The board preview shows where you start playing the selected chapter, with buttons to step through its main line (and the list of its variations when they become notes).
- Above the **Import** button (Ctrl+Enter), the plan: how many notes the checked chapters make, how many are new, updated, up to date or skipped, and which note types will be created. After importing, a link shows the new notes in the Browser (`Edit > Undo` takes the import back).
- Notes keep an `[AnkiChessId]` in their PGN, so importing again finds them: it skips them, or updates them with **Update notes already imported** (only the ones that changed; your own tags are kept). PGNs from other sources (ChessBase, pasted…) are identified by the game itself, so they aren't duplicated either. Chapters deleted on Lichess are listed, with a link to see their notes in the Browser.
- Chapters imported before keep their note type when imported again (changing it needs a full sync): the importer lists them and offers to open them in the Browser, for `Notes > Change Note Type`.
- **Update imported Lichess studies** downloads again the studies already in the collection that changed on Lichess since the last update (a quick request asks Lichess when each study last changed, so a thousand imported studies are checked in minutes; the first update downloads them all) and updates the notes whose chapter changed (they keep their note type and deck). The chapters added to a study on Lichess since you imported it (Lichess dates each chapter it creates) are imported as the import window would check them: exercises, opening lines and structures, full games only with **Include full games**, with the options and the study deck of your last import. The other chapters without notes (left out when you imported the study, or games from a PGN, which Lichess doesn't date) are only listed, with a button to open them in the import window. If Lichess still limits the downloads after the waits (or you stop with Esc), the studies left are listed by name with **Try again** (only those) and, without a token, **Add a token…**.
- Two buttons at the end of Anki's menu bar (after Help), beside the puzzle sync's, do this in one click: **Import Lichess studies** (blue) opens the import window at Studies, and **Update imported Lichess studies** (purple) updates them and imports the exercises added to them since you imported them. `study_buttons` hides them.
- The note's text field shows the chapter and study names, the opening (ECO and name), the players and event of games, the author and a link to the original Lichess game when the PGN has them.
- Some studies write the replies to a move as its variations, as annotated books do: `20. Qh6!! (20. gxh6 Rg3#)` means 20... gxh6 21. Rg3#. They are read as Lichess shows them, and the note gets them written that way, which the card can play (the original would make it fail). A variation that is illegal either way is left out, not the chapter.
- PGNs pasted in the editor with wrapped lines (Chess.com exports) are fixed without touching the note template: `{{text:PGN}}` drops `<br>` without a space, gluing moves and comments together (`Qg3<br>b5` → `Qg3b5`). The add-on shows those cards with their line breaks, and adds a space before each line break of the `PGN` field when the profile opens and before every sync, so AnkiDroid reads them too.

### Cards from your analysis

On the back of an AnkiChess card, the export button (next to **Copy FEN**) has:

- **Copy PGN**: the whole game with the moves and lines you added while analysing, by hand or from Stockfish, with the comments, arrows and evaluations kept.
- **Copy PGN from this position**: a new game that starts from the position on the board (as its `[FEN]`), with the moves that follow on that line and their variations.
- **New card with this PGN** (Anki desktop with this add-on): Anki's Add window opens with the PGN of **Copy PGN**, with the note type, deck and tags of the card being reviewed, and its text marked "With your analysis".

These PGNs get their own `[AnkiChessId "analysis/…"]` instead of the card's, so a card made from them is a card of its own: importing or updating the study never takes it for the chapter it comes from (nor updates both with the chapter).

### Deck layout and tags

All the importers file cards under one root deck, set in the add-on config (`deck_root`, default `Chess`, or `Xadrez` in pt-BR):

```
<root>::<study>::Opening lines       Lichess opening lines
<root>::<study>::Tactics             Lichess chapters set up from a position
<root>::<study>::Annotated games     Lichess full games (a result such as 1-0)
<root>::<study>::Key moves           "find the move" notes from the games' ! and !! moves
<root>::<study>::Structures          Lichess structures (a FEN with no moves), rebuilt on the board
<root>::Openings::<family>           opening, book moves and book lines of your games
<root>::My games::<error type>       blunders, mistakes, misses, inaccuracies, missed mates of your games
<root>::Lichess puzzles              Lichess puzzles
```

- Each Lichess study gets its own deck, named after the study (`StudyName`; the file name for PGNs without it). Once loaded, its deck can be typed (with suggestions from your decks) or picked with **Choose…** (Anki's deck list, as in the Add window) in the **Study deck** field; a list picks the study when several are loaded. The deck is linked to the study at once: the next import uses it while it exists, else the deck the study's notes are in now (decks renamed or moved in Anki are followed). Each chapter's subdeck can be renamed too (double-click a **Deck** cell or press F2; with several rows selected, F2 renames them all). `::` creates levels, e.g. `Chess::Courses::Sicilian`; spaces around each level are trimmed and empty levels dropped, as Anki would otherwise name them `blank`. An empty subdeck files the chapter in the study deck itself. Renamed decks are kept for the next import of the same study (`study_decks` / `chapter_decks` in the config).
- Lichess chapters are classified automatically: from a `[FEN]` → tactics, unless the position is in the opening catalog; a `[FEN]` and no moves → structure; no FEN and no result (`*`) → opening line; no FEN with a result → annotated game. The type can be changed per chapter, except for structures.
- Tags are hierarchical (`::` separates the levels, `_` replaces spaces): `<study>::<study name>::<chapter name>` (e.g. `estudo::#C105_-_Siciliana_O'Kelly:_Outras_opções::Capítulo_1`), `<opening>::<family>::<variation>` (e.g. `opening::Slav_Defense::Czech_Variation`, from the opening Lichess writes in the chapter or the catalog), `eco::<code>`, and the source (`lichess::study::<id>`, `lichess::puzzle::theme::<theme>`…). When updating a note, the importer replaces the tags it wrote before and keeps yours.

### Games (Chess.com and Lichess)

The **Games** tab turns one of your games into cards:

| Card | When | Mode |
|---|---|---|
| Opening | The game's book moves (Lichess opening catalog, bundled offline) | Study |
| Book move | You left theory while the catalog had a continuation; any book move is accepted | Flipped |
| Book lines | Every named catalog line from where the game left theory (any move order), even lines not played; the line name is the prompt and you play your side. Keyed by the line, so other games in the same opening don't duplicate them | Flipped |
| Blunder / Mistake / Miss / Inaccuracy | Position before your error; the solution is the best move (from the analysis), close alternatives are also accepted | Flipped |
| Missed mate | You had a forced mate and did not play it; the whole mating line, any final mate accepted | Flipped |

- Sources: the PGN exported from the Chess.com analysis board (`Share > PGN`) keeps the **Game Review** labels, which decide which moves become cards; a Chess.com game link also works (public API), with errors classified by Stockfish (Lichess thresholds on the drop of the win chance).
- **My games…** lists your latest games on Chess.com and Lichess (only losses, or only the ones analysed on Lichess) to load one.
- A **Lichess game** brings the server analysis when it was requested on Lichess: its `?`/`??`/`?!` marks, "X was best" comments and best lines give the errors and their solutions, **without Stockfish** (its settings, under **Stockfish ▸**, are hidden then).
- The cards show their status in your collection and the plan above **Import**.
- Your game move stays in the card marked as bad (`$4`, `$2`...), so repeating it fails the puzzle and shows its evaluation.
- Stockfish is downloaded on first use into `user_files/stockfish` (official release, ~80 MB), or set `stockfish_path`.

### Lichess puzzles

The **Puzzles** tab imports puzzles as cards: the opponent's last move is played first, then you play the solution (any mate is accepted on the last move). The text above the board is a small panel: the puzzle's name with a red or green dot for your result on Lichess and its rating, then a grid with your result and the day you played it ("✗ Failed · Oct 2, 2026"), the themes by name as chips ("Mate in 2", "Back rank mate") and the link to the puzzle. **Details** folds the grid away; the card remembers it on that device. Your puzzle activity needs your [Lichess token](#lichess-token) with the `puzzle:read` scope, set at the top of the tab (without one, the buttons point to its field; **More › Change Lichess token…** changes it); puzzle links don't. Then come three parts.

**Your Lichess puzzles in Anki**: how many there are, failed and solved, the last sync and your Lichess account, with **Themes and training…**, **Sync now** and **More** (the token, and **Remove solved puzzles from Anki…**).
- **Sync now** imports the puzzles you played on Lichess that aren't in Anki yet, only the failed ones (the default) or the solved ones too (**Import:**): your whole history the first time, then only the ones played since the last sync (seconds). Esc stops: the puzzles fetched are imported, the rest at the next sync.
- Once a first sync was made it also runs quietly, with a tooltip when something changed: **When Anki opens**, and **Every hour** while Anki is open (never while you review: once you leave the reviewer).
- The green knight button at the end of Anki's menu bar (after Help), like Anki Restart's, syncs in one click; its tooltip shows the last sync. It shows once a token is saved; **Button in Anki's menu bar** (`puzzle_sync_button`) hides it.
- **Themes and training…** lists your puzzles by theme (puzzles, failed, % failed; the themes you fail most first) and opens Anki's filtered deck window with a theme's search (only the ones you failed, if you like): name it and click Build. The import window closes first, as Anki's window can't open above it.
- **More › Remove solved puzzles from Anki…** deletes the puzzles you solved (`lichess::puzzle::result::solved`), with their cards and reviews, for solved puzzles imported by mistake. It asks first, and Edit › Undo brings them back; the sync leaves them out afterwards unless it imports the solved ones too.
- The sync also moves the imported puzzles it reads to their main theme's deck with the current tags and text above the board (their PGN and reviews stay). After an update that changes this layout, the next sync goes through your whole history once, so every imported puzzle gets it.

**Sync and cards**: what the sync imports (**Import:** only the failed ones, or the solved ones too) and when (**Automatically:**), the deck (`puzzle_deck`) and **Start with the opponent's move (slower)**, used by the sync and by importing here. A puzzle has several themes and a note lives in one deck, so each puzzle goes into the subdeck of its main theme, the most specific one: a named mate (`Mates::Back rank mate`), else its tactic, the most specific first (`Tactics::Fork`), else a mate in N (`Mates::Mate in 2`), else its endgame (`Endgames::Rook endgame`), else `Other` (phase, goal, length and origin never make a deck). Failed and solved puzzles share it; the result is a tag. Starting with the opponent's move fetches each puzzle's game, about 0.6 s per puzzle; unchecked, the puzzles of your activity are imported at once and start at the puzzle position. Updating an imported puzzle always fetches its game.

**Pick from your history**
- **Load my puzzles**: your latest puzzles, or **All** of your puzzle history. Your activity is kept in the add-on's `user_files` (one file per Lichess account): Lichess sends the whole history once, about 20 puzzles a second (10,000 in about 8 minutes), then only the new puzzles are read. Esc stops and keeps what came; loading again goes on from there. The reload button reads it all again from Lichess (Lichess gives your last result, so a puzzle you failed and then solved again counts as solved).
- Or puzzle links (`lichess.org/training/…`) or ids.
- Only the puzzles you failed are listed (and puzzle links); **Include solved** (`puzzle_show_solved`) lists the solved ones too.
- Before anything is loaded, the list says what it is for. Each puzzle shows its result (red ✗, green ✓), its status and the **Deck** it goes to (its main theme's subdeck).
- Filter by theme (key or name), deck, id or result, sort by date or rating, and a board preview. **Check: All · Failed · None** checks many puzzles at once, among the ones shown. Loading checks the new failed ones, or every new one after **All**. The estimate of the games to fetch is shown next to the Import button; Esc stops and imports the ones fetched (the others stay checked). Keys: Ctrl+F filters, Space checks or unchecks the selected rows, Ctrl+Enter imports.

Tags: `lichess::puzzle`, one per theme (`lichess::puzzle::theme::mateIn3`…) and your result, `lichess::puzzle::result::failed` or `lichess::puzzle::result::solved`. Every theme is a tag, not only the main one: a filtered deck on `tag:lichess::puzzle::theme::fork` drills one theme without duplicating notes.

## Development

### Project layout

```
addon/lichess_study_importer/   Python add-on: importer, template manager, settings, puzzle sync
addon/tests/                    Add-on unit tests (pytest), PGN/JSON fixtures, perf/ benchmarks
src/                            Svelte card app (the AnkiChess template's script)
src/anki_templates/             Card front/back HTML, CSS and default config
src/assets/docs/                Card help pages shown in the About menu
tests/unit/                     Card unit tests (Vitest)
tests/e2e/                      Card tests in the browser (Playwright)
tests/perf/                     Card performance in a stand-in for Anki's reviewer (Playwright)
tests/bench/                    Micro-benchmarks of the card's PGN handling (Vitest)
prototypes/usabilidade/         Usability previews of the card and an offline Anki Desktop preview
scripts/                        Build, packaging and screenshot scripts
docs/                           README images and the AnkiWeb listing (description and screenshots)
.github/workflows/ci.yml        CI: tests, checks, package build and releases
```

### Requirements

- Node.js (LTS) and npm
- Python 3.13 with `pytest` for the add-on tests (and `anki`, `pytest-benchmark` in `.venv` for the tests against a real collection)
- [uv](https://docs.astral.sh/uv/) only for the example deck (`npm run build:anki`)

```bash
npm install
```

### Commands

| Command | What it does |
|---|---|
| `npm run dev` | Card app in the browser with Vite |
| `npm run check` | Svelte, TypeScript and dependency checks |
| `npm run test:addon` | Add-on unit tests (pytest) |
| `npm run test:unit` | Card unit tests (Vitest; `test:unit:coverage` with coverage) |
| `npm run test:web` | Card tests (Playwright; run `npx playwright install` once) |
| `npm run test:perf` | Card performance on the production build (`PERF_LABEL` names the run) |
| `npm run test:addon:perf` | Add-on benchmarks against a collection of 25,000 notes |
| `npm run anki:teste` | Anki Desktop on a test folder of its own, without add-ons, for manual tests (`scripts/anki_teste.py`) |
| `npm run report` | `reports/summary.md`: every result, and the performance against the baseline |
| `npm run build:anki-media` | Card script and Stockfish into `dist-anki/collection.media/` |
| `npm run build:addon` | `dist-anki/anki_chess_companion_fork.ankiaddon` |
| `npm run build:anki` | Example deck `dist-anki/ankichess.apkg` (uses uv) |
| `npm run capture:ankiweb` | Screenshots for the AnkiWeb listing into `docs/ankiweb/` (Windows, needs Anki Desktop and a built add-on) |

Tests, reports and how to measure inside Anki: [docs/testes.md](docs/testes.md) (Portuguese).

To develop the add-on in a live Anki, link the folder into `addons21` (PowerShell):

```powershell
New-Item -ItemType Junction -Path "$env:APPDATA\Anki2\addons21\lichess_study_importer" -Target "$PWD\addon\lichess_study_importer"
```

### Releasing

1. Bump `version` in `package.json` and `package-lock.json`. The card script is versioned (`_ankiChessFork<version>.js`), so existing cards switch to the new one.
2. Update `src/assets/docs/_ChangeLog.md` and `docs/ankiweb/description.md`.
3. Push a tag such as `v1.7.1`. CI runs the tests, builds the `.ankiaddon` and attaches it to a GitHub release.
4. Upload the `.ankiaddon` and the description to [AnkiWeb](https://ankiweb.net/shared/upload?id=615602402).

## Credits and license

- Based on [Anki-Chess 2.0](https://github.com/TowelSniffer/Anki-Chess-2.0) by TowelSniffer.
- Bundles [python-chess](https://github.com/niklasf/python-chess) (GPL-3.0) in `vendor/` and the [Lichess opening catalog](https://github.com/lichess-org/chess-openings) (CC0) in `data/openings/`.
- Card analysis uses [Stockfish.js](https://github.com/nmrugg/stockfish.js) (GPL-3.0). Game imports that need local analysis download the native [Stockfish](https://github.com/official-stockfish/Stockfish) or use `stockfish_path`.
- The add-on is licensed GPL-3.0-or-later, as python-chess requires ([LICENSE.txt](addon/lichess_study_importer/LICENSE.txt)).
