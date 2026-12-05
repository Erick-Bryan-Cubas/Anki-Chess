"""
Anki collection operations: find/clone AnkiChess note types and add notes.
"""

from __future__ import annotations

import filecmp
import html
import json
import os
import re
import shutil
from copy import deepcopy
from pathlib import Path
from tempfile import NamedTemporaryFile

from anki.collection import AddNoteRequest
from anki.utils import ids2str
from aqt import mw

from . import decks, template_install
from .i18n import STRINGS, tr
from .note_info import chapter_details
from .pgn_field import (
    GLUED_BREAK_SEARCH,
    has_glued_breaks,
    pgn_to_field,
    show_line_breaks,
    space_line_breaks,
)
from .pgn_split import CHAPTER_URL_RE, ID_TAG, MODE_FLIPPED, MODE_PUZZLE, MODE_STUDY, Chapter, unescape_tag_value
from .puzzles import KEY_PREFIX, imported_ids
from .structures import stored_side

# Marker in existing AnkiChess note types.
NOTE_TYPE_TAG = "ankiChessVersion"
CONFIG_RE = re.compile(r"window\.USER_CONFIG\s*=\s*(\{[\s\S]*?\})\s*;")
CONFIG_PLACEHOLDER = "// __USER_CONFIG__"
# The template's script, and the tag its structure cards are found by: a template
# without them opens a structure as a puzzle with no moves (or fails on a FEN without kings)
STRUCTURE_MARKER = b"AnkiChessMode"

MODE_SUFFIX = {MODE_FLIPPED: "Flipped", MODE_STUDY: "Study"}
MODE_CONFIG = {
    MODE_FLIPPED: {"flipBoard": True, "playBothSides": False},
    MODE_STUDY: {"flipBoard": False, "playBothSides": True},
}


class ChessImportError(Exception):
    pass


def is_chess_note_type(m: dict) -> bool:
    if NOTE_TYPE_TAG in m:
        return True
    flds = [f["name"] for f in m["flds"]]
    if flds and flds[0].strip().upper() == "PGN":
        return True
    return any("window.USER_CONFIG" in t["qfmt"] for t in m["tmpls"])


def find_chess_note_types() -> list[dict]:
    return [m for m in mw.col.models.all() if is_chess_note_type(m)]


def show_pgn_line_breaks(text: str, card, kind: str) -> str:
    """card_will_show: PGNs pasted in the editor read correctly before being fixed."""
    if 'id="anki-pgn"' not in text:
        return text
    note = card.note()
    if "PGN" not in note or not has_glued_breaks(note["PGN"]):
        return text
    if not is_chess_note_type(note.note_type()):
        return text
    return show_line_breaks(text, note["PGN"])


def fix_pgn_line_breaks(col) -> int:
    """Space the line breaks of PGNs pasted in the editor, so every device reads them."""
    notes = []
    for nid in col.find_notes(GLUED_BREAK_SEARCH):
        note = col.get_note(nid)
        if is_chess_note_type(note.note_type()):
            note["PGN"] = space_line_breaks(note["PGN"])
            notes.append(note)
    if notes:
        col.update_notes(notes)
    return len(notes)


def mode_note_type_name(base_name: str, mode: str) -> str:
    return base_name if mode == MODE_PUZZLE else f"{base_name} {MODE_SUFFIX[mode]}"


def note_type_mode(m: dict) -> str:
    """Mode a chess note type is set up for, from the USER_CONFIG of its template."""
    for tmpl in m["tmpls"]:
        config = template_config(tmpl["qfmt"])
        if not config:
            continue
        if config.get("playBothSides"):
            return MODE_STUDY
        return MODE_FLIPPED if config.get("flipBoard") else MODE_PUZZLE
    return MODE_PUZZLE


def default_base(preferred: str = "") -> dict | None:
    """
    Note type the Flipped/Study ones are cloned from: base_note_type from the config,
    else AnkiChess, else the first chess note type set up as a puzzle.
    """
    types = find_chess_note_types()
    by_name = {m["name"]: m for m in types}
    for name in (preferred, "AnkiChess"):
        if name in by_name:
            return by_name[name]
    puzzles = [m for m in types if note_type_mode(m) == MODE_PUZZLE]
    return (puzzles or types or [None])[0]


def note_type_choices(base: dict) -> list[tuple[str, str, bool]]:
    """
    (name, mode, exists) for the note types a chapter can use: the Puzzle/Flipped/Study
    variants of the base one (created on import when missing), then the other chess ones.
    """
    existing = {m["name"]: note_type_mode(m) for m in find_chess_note_types()}
    choices = []
    for mode in (MODE_PUZZLE, MODE_FLIPPED, MODE_STUDY):
        name = mode_note_type_name(base["name"], mode)
        if name in existing:
            choices.append((name, existing.pop(name), True))
        else:
            choices.append((name, mode, False))
    choices += [(name, mode, True) for name, mode in sorted(existing.items())]
    return choices


def template_config(qfmt: str) -> dict:
    match = CONFIG_RE.search(qfmt)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    return {}


def set_template_config(qfmt: str, overrides: dict) -> str:
    match = CONFIG_RE.search(qfmt)
    config = {**template_config(qfmt), **overrides}
    encoded = json.dumps(config, indent=2).replace("<", r"\u003c")
    repl = f"window.USER_CONFIG = {encoded};"
    if match:
        return qfmt[: match.start()] + repl + qfmt[match.end() :]
    if CONFIG_PLACEHOLDER in qfmt:
        return qfmt.replace(CONFIG_PLACEHOLDER, repl)
    raise ChessImportError(tr("warn.no_user_config"))


def ensure_mode_note_type(base: dict, mode: str) -> dict:
    """Return the note type for a mode, cloning the base one when missing."""
    if mode == MODE_PUZZLE:
        return base
    mm = mw.col.models
    name = mode_note_type_name(base["name"], mode)
    existing = mm.by_name(name)
    if existing:
        return existing

    clone = mm.copy(base, add=False)
    clone["name"] = name
    for tmpl in clone["tmpls"]:
        tmpl["qfmt"] = set_template_config(tmpl["qfmt"], MODE_CONFIG[mode])
    mm.add(clone)
    return mm.by_name(name)


def install_template_media(col, template: template_install.Template) -> None:
    """Copy media before saving any note type that references it, keeping filename case for sync."""
    folder = Path(col.media.dir())
    for source in template.media:
        target = folder / source.name
        if target.is_file() and filecmp.cmp(source, target, shallow=False):
            continue
        with NamedTemporaryFile(dir=folder, delete=False) as temporary:
            temp_path = Path(temporary.name)
        try:
            shutil.copyfile(source, temp_path)
            temp_path.replace(target)
        finally:
            temp_path.unlink(missing_ok=True)


def install_template(col, template: template_install.Template, name: str = "AnkiChess"):
    """Create a note type using the complete template from the add-on."""
    mm = col.models
    if mm.by_name(name):
        raise ChessImportError(tr("template.duplicate", name=name))
    install_template_media(col, template)
    m = mm.new(name)
    for field_name in ("PGN", "textField"):
        mm.add_field(m, mm.new_field(field_name))
    card = mm.new_template("Card 1")
    card["qfmt"], card["afmt"] = template.front, template.back
    mm.add_template(m, card)
    if template.css:
        m["css"] = template.css
    return mm.add_dict(m)


def update_templates(col, template: template_install.Template) -> int:
    """Update compatible cards without rewriting their HTML, styling or configuration."""
    changed = []
    uses_bundle = False
    for original in col.models.all():
        model = deepcopy(original)
        for tmpl in model["tmpls"]:
            for key in ("qfmt", "afmt"):
                tmpl[key] = template_install.update_script(tmpl[key], template)
                uses_bundle |= template_install.script_of(tmpl[key]) == template.script
        if model != original:
            model.pop(NOTE_TYPE_TAG, None)
            changed.append(model)

    if uses_bundle:
        install_template_media(col, template)
    for model in changed:
        col.models.update_dict(model)
    return len(changed)


def build_note_fields(ch: Chapter, strip_anno: bool) -> tuple[str, str]:
    # Same format as the Companion example note: escaped text with <br> line breaks.
    # A structure's card shows the plans of its comment line by line.
    pgn_field = pgn_to_field(ch.pgn(strip_anno=strip_anno), keep_lines=getattr(ch, "is_structure", False))
    if hasattr(ch, "note_text"):  # a card that lays its text out itself (Lichess puzzles)
        return pgn_field, ch.note_text()

    parts = [f"<h3>{html.escape(ch.name)}</h3>"]
    if ch.study_name:
        parts.append(html.escape(ch.study_name))
    parts += chapter_details(ch) if isinstance(ch, Chapter) else getattr(ch, "details", [])
    if ch.chapter_url:
        parts.append(f'<a href="{html.escape(ch.chapter_url)}">{html.escape(ch.link_label)}</a>')
    return pgn_field, "<br>".join(parts)


def _search_text(text: str) -> str:
    """Text matched literally inside a quoted Anki search ("*", "_" are wildcards)."""
    for char in ("\\", '"', "*", "_"):
        text = text.replace(char, "\\" + char)
    return text


def note_fields(card, strip_anno: bool) -> list[str]:
    """The fields a card fills: PGN and textField."""
    return list(build_note_fields(card, strip_anno))


def builds_structures(col, m: dict | None) -> bool:
    """Whether a note type's template rebuilds structure chapters on the board."""
    for tmpl in m["tmpls"] if m else []:
        script = template_install.script_of(tmpl["qfmt"])
        if script:
            try:
                with open(os.path.join(col.media.dir(), script), "rb") as f:
                    return STRUCTURE_MARKER in f.read()
            except OSError:
                return False
    return False


def structure_side(col, card, nids: list[int] | None = None) -> str | None:
    """The side a structure chapter was imported for (it may have been changed then)."""
    for nid in find_existing(col, card) if nids is None else nids:
        side = stored_side(col.get_note(nid).fields[0])
        if side:
            return side
    return None


def find_existing(col, card) -> list[int]:
    """Notes imported from a card, by the [AnkiChessId] written in their PGN."""
    key = card.dedupe_key
    if not key:
        return []
    exact = col.find_notes(f'"PGN:*{ID_TAG} \\"{_search_text(key)}\\"*"')
    if exact:
        return list(exact)
    # Notes imported before the id was written: the key is in the chapter URL. Notes
    # with an id belong to another card (e.g. a variation of this chapter).
    return list(col.find_notes(f'"PGN:*{_search_text(key)}*" -"PGN:*{ID_TAG}*"'))


# Tags the importers write and replace when updating a note; other tags are kept
MANAGED_TAG_ROOTS = {"lichess", "pgn", "chesscom", "eco"} | {
    strings[key].lower() for strings in STRINGS.values() for key in ("tag.opening", "tag.study")
}


def is_managed_tag(tag: str) -> bool:
    return tag.split("::")[0].lower() in MANAGED_TAG_ROOTS


def merged_tags(current: list[str], new: list[str]) -> list[str]:
    """The note's own tags, then the importer's (replacing the ones it wrote before)."""
    tags = [t for t in current if not is_managed_tag(t)]
    seen = {t.lower() for t in tags}  # Anki ignores case in tags
    for tag in new:
        if tag.lower() not in seen:
            seen.add(tag.lower())
            tags.append(tag)
    return tags


def _same_fields(note, fields: list[str]) -> bool:
    return all(i >= len(note.fields) or note.fields[i] == value for i, value in enumerate(fields))


def _same_note(note, fields: list[str], tags: list[str]) -> bool:
    return _same_fields(note, fields) and {t.lower() for t in note.tags} == {t.lower() for t in tags}


def imported_puzzles(col) -> dict[str, list[int]]:
    """Lichess puzzle id -> its notes, with one search (by the [AnkiChessId] of their PGN)."""
    found: dict[str, list[int]] = {}
    nids = col.find_notes(f'"PGN:*{ID_TAG} \\"{_search_text(KEY_PREFIX)}*"')
    if nids:
        for nid, flds in col.db.all(f"select id, flds from notes where id in {ids2str(nids)}"):
            for puzzle_id in imported_ids(flds):
                found.setdefault(puzzle_id, []).append(nid)
    return found


def puzzle_tag_strings(col) -> list[str]:
    """The tags of the Lichess puzzle notes (for puzzle_themes.puzzle_stats), with one query."""
    return col.db.list("select tags from notes where tags like ?", "%lichess::puzzle%")


def card_status(col, card, strip_anno: bool, nids: list[int] | None = None) -> tuple[str, list[int]]:
    """
    ("new" | "same" | "changed", note ids): how a card compares to its notes (nids: the
    ones already found, to skip the search).
    """
    nids = find_existing(col, card) if nids is None else nids
    if not nids:
        return "new", []
    fields = note_fields(card, strip_anno)
    for nid in nids:
        if not _same_fields(col.get_note(nid), fields):
            return "changed", nids
    return "same", nids


ID_VALUE_RE = re.compile(rf'{ID_TAG} "([^"]*)"', re.IGNORECASE)


def _field_ord(col, mid: int, name: str) -> int | None:
    model = col.models.get(mid)
    for field in model["flds"] if model else []:
        if field["name"].lower() == name.lower():
            return field["ord"]
    return None


class ExistingNotes:
    """
    find_existing for a list of cards (the importer's rows, a study being imported again):
    two searches for all of them instead of one or two per card. Each search reads the PGN
    field of every note, so a study of 64 chapters took over a second to list in a
    collection of 25 000 notes. It finds the same notes: by the [AnkiChessId] written in
    their PGN, else, for notes imported before the id was written, by the key anywhere in
    the PGN (both, as Anki's search, ignore case). A snapshot: notes added after it was
    made aren't in it.
    """

    def __init__(self, col):
        self._by_id: dict[str, list[int]] = {}
        self._expanded: dict[str, set[str]] = {}  # "/var/" or "/move/" -> base dedupe_keys (lowercase)
        self._legacy: list[tuple[int, str]] = []  # (note, its PGN in lowercase): no id in it
        with_id = col.find_notes(f'"PGN:*{ID_TAG}*"')
        legacy = col.find_notes(f'"PGN:_*" -"PGN:*{ID_TAG}*"')
        nids = sorted({*with_id, *legacy})
        if not nids:
            return
        tagged = set(with_id)
        ords: dict[int, int | None] = {}
        for nid, mid, flds in col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)} order by id"):
            if mid not in ords:
                ords[mid] = _field_ord(col, mid, "PGN")
            fields = flds.split("\x1f")
            if ords[mid] is None or ords[mid] >= len(fields):
                continue
            pgn = fields[ords[mid]]
            if nid in tagged:
                for key in {k.lower() for k in ID_VALUE_RE.findall(pgn)}:
                    self._by_id.setdefault(key, []).append(nid)
                    for marker in ("/var/", "/move/"):
                        if marker in key:
                            self._expanded.setdefault(marker, set()).add(key.rsplit(marker, 1)[0])
            else:
                self._legacy.append((nid, pgn.lower()))

    def has_expanded(self, card, kind: str) -> bool:
        """Whether the collection has expanded cards ('var' or 'move') of this chapter."""
        key = card.dedupe_key
        return bool(key and key.lower() in self._expanded.get(f"/{kind}/", ()))

    def find(self, card) -> list[int]:
        """The notes imported from a card, as find_existing finds them."""
        key = card.dedupe_key
        if not key:
            return []
        key = key.lower()
        if key in self._by_id:
            return list(self._by_id[key])
        return [nid for nid, pgn in self._legacy if key in pgn]


def card_statuses(col, cards, strip_anno: bool) -> list[tuple[str, list[int]]]:
    """card_status of each card of a list (the importer's rows), with one ExistingNotes."""
    existing = ExistingNotes(col)
    return [card_status(col, card, strip_anno, existing.find(card)) for card in cards]


def _tagged_studies(tags: str) -> set[str]:
    """The study ids (in lowercase) of a note's tags lichess::study::<id>, or tags under them."""
    return {
        tag[len(STUDY_TAG):].split("::")[0].lower() for tag in tags.split() if tag.lower().startswith(STUDY_TAG)
    }


def removed_chapter_notes_of(col, chapters: dict[str, set[str]]) -> dict[str, list[int]]:
    """
    {study id: its notes whose chapter is no longer in it} for several studies (chapters:
    {study id: the ids of its chapters}), with one query over the notes tagged with a study
    instead of a search and a note read per study: a thousand studies take a second, not
    a minute. A note counts for a study when it has the study's tag (as Anki's tag search
    finds it, ignoring case) and its first chapter link is to the study.
    """
    removed: dict[str, list[int]] = {}
    if not chapters:
        return removed
    rows = col.db.all("select id, tags, flds from notes where tags like ? order by id", f"%{STUDY_TAG}%")
    for nid, tags, flds in rows:
        m = CHAPTER_URL_RE.search(flds.replace("\x1f", " "))
        if not m or m.group(1) not in chapters:
            continue
        study_id, chapter_id = m.groups()
        if chapter_id not in chapters[study_id] and study_id.lower() in _tagged_studies(tags):
            removed.setdefault(study_id, []).append(nid)
    return removed


def removed_chapter_notes(col, study_id: str, chapter_ids: set[str]) -> list[int]:
    """Notes of a study whose chapter is no longer in it."""
    return removed_chapter_notes_of(col, {study_id: chapter_ids}).get(study_id, [])


def import_chapters(
    col,
    rows,
    update_existing: bool,
    strip_anno: bool,
    stats: dict,
    undo_label: str = "",
    move_cards: bool = True,
    organize: list[tuple[list[int], str, list[str], str | None]] = (),
):
    """
    rows: list of (card, note type dict, decks.Placement), where a card is a
    pgn_split.Chapter, a game_analysis.GameCard or a puzzles.PuzzleCard. Runs inside a
    CollectionOp; `stats` is filled with created/updated/unchanged/skipped counts, and
    stats["nids"] with the notes created or updated (to show them in the Browser).

    Updating replaces the importer's tags (the note's own tags stay) and, with
    move_cards, moves the note's cards to the card's deck, so re-importing with
    "update" reorganises older imports into the current deck layout. Notes that are
    already up to date aren't rewritten. Notes imported before in another note type
    keep it, and are listed in stats["other_type"].

    organize: (note ids, deck, tags, text) of notes already imported that only change
    place (the puzzle sync): their cards move to the deck (not the ones in a filtered
    deck), the importer's tags are replaced and, when text isn't None, the text field
    under the board too; the PGN field stays. stats["organized"] counts the items that
    changed.
    """
    undo_pos = col.add_custom_undo_entry(undo_label or tr("undo.import"))
    deck_ids: dict[str, int] = {}

    def deck_id(name: str) -> int:
        if name not in deck_ids:
            existed = hasattr(col.decks, "by_name") and col.decks.by_name(name) is not None
            deck_ids[name] = col.decks.id(name)
            if not existed:
                # Creating many nested decks adds an undo entry per level and can push
                # undo_pos out of Anki's ~30-op undo queue ("target undo op not found")
                col.merge_undo_entries(undo_pos)
        return deck_ids[name]

    for key in ("created", "updated", "unchanged", "skipped"):
        stats.setdefault(key, 0)
    nids = stats.setdefault("nids", [])
    to_add, to_update = [], []
    moves: dict[int, list[int]] = {}  # deck id -> card ids
    # The notes are only added at the end: one snapshot finds the existing ones of every row
    found = ExistingNotes(col) if rows else None
    for ch, model, placement in rows:
        fields = note_fields(ch, strip_anno)
        tags = [*ch.note_tags, *placement.tags]

        existing = [col.get_note(nid) for nid in found.find(ch)]
        if existing:
            # Changing the note type needs a full sync, so it is only reported:
            # stats["other_type"] = {chosen note type: [note ids]}
            for note in existing:
                if note.mid != model["id"]:
                    stats.setdefault("other_type", {}).setdefault(model["name"], []).append(note.id)
            if not update_existing:
                stats["skipped"] += 1
                continue
            changed = False
            for note in existing:
                new_tags = merged_tags(note.tags, tags)
                if not _same_note(note, fields, new_tags):
                    for i, value in enumerate(fields[: len(note.fields)]):
                        note.fields[i] = value
                    note.tags = new_tags
                    to_update.append(note)
                    nids.append(note.id)
                    changed = True
                if move_cards:
                    did = deck_id(placement.deck)
                    cids = col.db.list("select id from cards where nid = ? and did != ?", note.id, did)
                    moves.setdefault(did, []).extend(cids)
            stats["updated" if changed else "unchanged"] += 1
            continue

        note = col.new_note(model)
        for i, value in enumerate(fields[: len(note.fields)]):
            note.fields[i] = value
        note.tags = tags
        to_add.append(AddNoteRequest(note=note, deck_id=deck_id(placement.deck)))
        stats["created"] += 1

    if organize:
        stats.setdefault("organized", 0)
    for note_ids, deck, tags, text in organize:
        did = deck_id(deck)
        cids = col.db.list(f"select id from cards where nid in {ids2str(note_ids)} and did != ? and odid = 0", did)
        changed = False
        for nid in note_ids:
            note = col.get_note(nid)
            new_tags = merged_tags(note.tags, tags)
            new_text = text is not None and len(note.fields) > 1 and note.fields[1] != text
            if new_text or {t.lower() for t in new_tags} != {t.lower() for t in note.tags}:
                note.tags = new_tags
                if new_text:
                    note.fields[1] = text
                to_update.append(note)
                changed = True
        if cids:
            moves.setdefault(did, []).extend(cids)
        if changed or cids:
            stats["organized"] += 1

    # Batched, so the import is a few undo steps: one per note would push the
    # custom entry out of Anki's undo queue on large imports
    if to_update:
        col.update_notes(to_update)
    for i, (did, card_ids) in enumerate(moves.items(), 1):
        if card_ids:
            col.set_deck(card_ids, did)
            if i % 8 == 0:
                col.merge_undo_entries(undo_pos)
    if to_add:
        col.add_notes(to_add)  # sets the ids of the new notes
        nids += [request.note.id for request in to_add]
    return col.merge_undo_entries(undo_pos)


STUDY_TAG = "lichess::study::"
STUDY_NAME_RE = re.compile(r'\[StudyName "((?:[^"\\]|\\.)*)"\]')


def study_deck_in_collection(col, study_id: str) -> str | None:
    """The deck a study's notes are in now (cards of filtered decks count at home)."""
    cids = col.find_cards(f'"tag:{STUDY_TAG}{_search_text(study_id)}"')
    if not cids:
        return None
    dids = col.db.list(f"select case when odid then odid else did end from cards where id in {ids2str(cids)}")
    return decks.study_deck_of([col.decks.name(did) for did in dids])


def study_decks_in_collection(col) -> dict[str, str]:
    """study_deck_in_collection of every study, with one query: {study id in lowercase: deck}."""
    by_study: dict[str, list[str]] = {}
    names_by_did: dict[int, str] = {}
    rows = col.db.all(
        "select n.tags, case when c.odid then c.odid else c.did end "
        "from cards c join notes n on c.nid = n.id where n.tags like ? order by c.id",
        f"%{STUDY_TAG}%",
    )
    for tags, did in rows:
        studies = _tagged_studies(tags)
        if not studies:
            continue
        if did not in names_by_did:
            names_by_did[did] = col.decks.name(did)
        name = names_by_did[did]
        for study_id in studies:
            by_study.setdefault(study_id, []).append(name)
    return {
        study_id: deck
        for study_id, names in by_study.items()
        if (deck := decks.study_deck_of(names)) is not None
    }


def linked_study_deck(
    col,
    study_id: str | None,
    study_decks: dict,
    in_collection: dict[str, str] | None = None,
) -> str | None:
    """
    A study's deck: the one chosen for it (study_decks, from the config) while it still
    exists, else the deck its notes are in now (decks renamed or moved in Anki are
    followed), else the one chosen (to be created).
    """
    if not study_id:
        return None
    chosen = study_decks.get(study_id)
    if chosen and col.decks.by_name(chosen):
        return chosen
    existing = (
        study_deck_in_collection(col, study_id)
        if in_collection is None
        else in_collection.get(study_id.lower())
    )
    return existing or chosen


def study_imported_at(col, study_id: str) -> int:
    """
    When the study's newest note was created (ms, its id; 0 without notes): the last time
    chapters of it were imported. Chapters created on Lichess after it are new to you;
    the ones before it were left out.
    """
    return max(col.find_notes(f'"tag:{STUDY_TAG}{_search_text(study_id)}"'), default=0)


def studies_imported_at(col) -> dict[str, int]:
    """study_imported_at of every study, with one query: {study id in lowercase: ms}."""
    newest: dict[str, int] = {}
    for nid, tags in col.db.all("select id, tags from notes where tags like ?", f"%{STUDY_TAG}%"):
        for study_id in _tagged_studies(tags):
            newest[study_id] = max(newest.get(study_id, 0), nid)
    return newest


def deck_names(col) -> list[str]:
    """The collection's decks, for the study deck list (filtered decks left out)."""
    return [d.name for d in col.decks.all_names_and_ids(include_filtered=False, skip_empty_default=True)]


def imported_studies(col) -> list[tuple[str, str, int]]:
    """
    (study id, name, note count) of the Lichess studies in the collection, by name. One
    query over the notes' tags (a tag lichess::study::<id>, or one under it), instead of
    a search per study; the name is the StudyName of the study's first note that has one.
    """
    counts: dict[str, int] = {}
    names: dict[str, str] = {}
    rows = col.db.all("select tags, flds from notes where tags like ? order by id", f"%{STUDY_TAG}%")
    for tags, flds in rows:
        ids = set()
        for tag in tags.split():
            if tag.lower().startswith(STUDY_TAG):
                study_id = tag[len(STUDY_TAG):].split("::")[0]
                if re.fullmatch(r"[A-Za-z0-9]{8}", study_id):
                    ids.add(study_id)
        for study_id in ids:
            counts[study_id] = counts.get(study_id, 0) + 1
            if study_id not in names:
                m = STUDY_NAME_RE.search(flds.split("\x1f", 1)[0])
                if m:
                    names[study_id] = unescape_tag_value(html.unescape(m.group(1)))
    studies = [(i, names.get(i, i), n) for i, n in counts.items()]
    return sorted(studies, key=lambda s: s[1].lower())
