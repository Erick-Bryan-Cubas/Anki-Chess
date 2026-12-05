## Changelog

### Version 1.7.7 (Fork)

* **Faster card transitions and navigation**: the card bundle and stylesheet now initialize once per Anki review session (eliminating duplicate `<style>` injections and full script re-evaluation on every flip), Front → Back flips reuse the already-augmented PGN tree, `PgnViewer` delegates events and auto-scrolls once instead of per variation, legal destinations are cached and decoupled from Stockfish arrow ticks, and `card_will_show` skips non-chess cards immediately.
* **Refined desktop reviewer UI**: unified Fluent-inspired surfaces, subtle borders, flat CommandBar toolbars, cleaner board frame and player bars, readable upright PGN comments clearly distinguished from variations, and wrong-move feedback that keeps the tactical prompt visible.
* **Improved Stockfish analysis & keyboard ergonomics**: fixed per-line MultiPV evaluation colors, clickable engine lines to explore moves on the board, search depth display (`dN`), Last move button (`End`/`↑`), `F` (flip), `S` (Stockfish), `Esc` (close menus/promotion), standard `Q-R-B-N` promotion picker, and full Brazilian Portuguese labels in the reviewer toolbar.

### Version 1.7.6 (Fork)

* **Contextual puzzle prompts**: instead of a generic "Solve the position" label, the review status card shows the side to move (**White to move** / **Black to move**) and a tailored, spoiler-free coaching prompt selected from 87 curated phrases across 34 chess categories (checkmates, trapped and hanging pieces, forks, pins, sacrifices, intermezzos, draw-saving resources, endgames, opening lines, and strategic plans) in English and Brazilian Portuguese. Works automatically on existing cards too.
* **Refreshed desktop dialogs**: unified native styling across the importer, batch importer, template manager, settings, puzzle sync, and recent-games dialogs, with drag-and-drop support, one-click log copy, and persisted window sizes.

### Version 1.7.5 (Fork)

* **Bulk batch importer**: importing 10 or more studies at once (from links, `.pgn` files, or a JSON deck list — or anytime from **More sources → Batch import…**) now uses a dedicated batch pipeline instead of the interactive chapter table. Downloads run up to **3 in parallel with a Lichess token** (1 without), commit to Anki in configurable batches while saving `Last-Modified` versions, skip already-imported studies before downloading, and support **Stop**, **Resume**, and **Retry failed**.
* The link field holds over a thousand study links at once (previously truncated near 930), can stop small downloads and keep what arrived, and asks whether to load whole studies when links point to single chapters.
* **Deck names from a list…** names study decks after a JSON list of deck names and study links, such as course, module and lesson.
* **Update imported Lichess studies** only downloads studies that changed on Lichess since the last update, skips unnecessary variation/key-move expansion on chapters without expanded notes, and keeps its summary short with hundreds of studies.
* Eliminated collection freezes and quadratic table refreshes with hundreds of imported studies (single-query lookups for removed chapters, import dates, and study decks).
* **User's studies…** has a filter, **Check all** and **Uncheck all**.

### Version 1.7.4 (Fork)

* The import dialog uses a clearer dropdown chevron for its source menus.

### Version 1.7.3 (Fork)

* The import dialog has consistent source menus, a search for imported studies, and a board preview for cards generated from games.
* Game cards can be imported only with the analysis options that generated them. Puzzle selections survive sync, and the import summary counts checked puzzles hidden by a filter.
* Installing the AnkiChess note type keeps the sources and selections already loaded in the dialog.

### Version 1.7.2 (Fork)

* Reviews stay fast from the first card to the last. Each card now cleans up the one shown before it, which kept its keys, timers, board and analysis running in the background: over a long review, memory use stays flat and the arrow keys respond as on the first card.
* Stockfish starts once per review and the next cards reuse it, so turning on the analysis of the next card shows its first line right away.
* Games with many variations, such as a game analysed by Lichess, open about ten times faster.
* The importer lists and updates studies several times faster in large collections.

### Version 1.7.1 (Fork)

* Legal move destinations use a soft dot that darkens the square, as on Chess.com, so they stay visible on any board theme. Captures show a ring around the piece.
* The puzzle status ("Solve the position", "Incorrect move", "Solved") sits at the top of the comment box, above the comments, and stays visible while they scroll.

### Version 1.4.0 (Fork)

* The add-on ships its own AnkiChess template and Stockfish, and updates existing compatible cards on profile open.
* Added the fork's template manager and settings save from the Anki desktop reviewer.

### Version 1.2.23

* Fixed render issues for anki mobile which could cause misaligned piece when trying to select.

### Version 1.2.22

* Updated Stockfish to stockfish 18
* Separate stockish into it's own zip file to make updating faster with addon (Stockfish typically isn't updated but was downloading every time).
* Added UI feedback when updating in the addon.
* New addon now cleans old unused files in the media folder after updating. 

### Version 1.2.20
* Fixed a bug when trying to navigate backwards by clicking on the first move.
* Added board and piece themes under new appearance config section
* Added a light mode option.

### Version 1.2.11
* Fixed a Bug with border colour when mirror is enabled (Thanks Leugim).
* Fixed player colour with random Orientation.
* Redesigned setting menu button. Now positioned as a subtle hamburger menu top left of the board. This solves the issue of accessing from front side, while being less intrusive than the previous button approach. 
* Improved the documentation styling. 
* Added embedded shapes to mirroring logic.
* Improved the help menu styling, especially for mobile. 

### Version 1.2.10
* Fixed PGN and FEN validation breaking some PGNs, and added a popup when trying to load bad PGNs.
* Fixed broken Game comments.
* Viewer now loads the same position as Puzzle. Set `Save Position` to false to default to the starting position.
* Backside now uses Anki's `{{FrontSide}}` field to avoid having to save config options for both sides.
* Added a method to control settings on the Front Side (Toggle with `Anki Template > Front Settings`). *Note: I will probably add an option in the future to instead use touch gestures and keyboard shortcuts.*
* Added a help menu to show documentation and interactive examples.
* Some performance improvements.

### Version 1.2.04
* Some changes to the look of the border that I like.
* Changed the scoring colors to ones that will work better with dark and light themes (Light theme coming soon). Customizing these will be allowed eventually. *Perfect* color is now magenta. Gold looked like yellow, and blue wasn't great as it's already used for alt line arrows.
* Added colors to some NAGs in the Viewer.
* Fixed crash with sequential comments on PGN.
* Added support for different config options on multi-sided note templates.

### Version 1.2.03
* Fixed a bug with last update's engine buffer preventing multi-PV lines from rendering.
* Fixed gestures activating on board interactions. *(Note: On AnkiDroid, gestures can't be prevented unless you switch to the new study screen, but this currently doesn't support the JS API, so auto-advance won't work).*
* Fixed out-of-time logic triggering when the timer is disabled. No more red flash on load.
* User can now set handicap to `0` to disable it.
* Fixed perfect vs. correct scoring logic. **Perfect (Magenta):** No mistakes and timer not out of time. **Correct (Green):** Mistakes were under handicap value, or timer ran out. If both timer and handicap are disabled, it will just be green or red on any mistake.
