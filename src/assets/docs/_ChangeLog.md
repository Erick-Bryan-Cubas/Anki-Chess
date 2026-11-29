## Changelog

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
