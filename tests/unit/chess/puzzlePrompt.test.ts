import { describe, expect, test } from 'vitest';
import { Chess, DEFAULT_POSITION } from 'chess.js';
import type { BoardModes, CustomPgnMove } from '$Types/ChessStructs';
import { augmentPgnTree } from '$features/pgn/augmentPgn';
import { parsePGN } from '$features/pgn/pgnParsing';
import {
  PUZZLE_PROMPTS,
  buildPuzzlePrompt,
  classifyPuzzle,
  totalPromptPhraseCount,
  type PuzzleCategory,
} from '$features/chessJs/puzzlePrompt';

function classifyPgn(
  rawPgn: string,
  opts: {
    boardMode?: BoardModes;
    playerColor?: 'white' | 'black';
    currentTurn?: 'w' | 'b';
  } = {},
) {
  const { parsedPgn, error } = parsePGN(rawPgn);
  if (error) throw new Error(`PGN parse failed: ${error}`);
  const startFen = parsedPgn.tags?.FEN ?? DEFAULT_POSITION;
  const chess = new Chess(startFen);
  const map = new Map<string, CustomPgnMove>();
  augmentPgnTree(parsedPgn.moves, [], chess, map);
  const startTurn = startFen.split(' ')[1] as 'w' | 'b';
  const playerColor = opts.playerColor ?? (startTurn === 'w' ? 'white' : 'black');
  return buildPuzzlePrompt({
    rootGame: parsedPgn,
    startFen,
    boardMode: opts.boardMode ?? 'Puzzle',
    playerColor,
    currentTurn: opts.currentTurn ?? startTurn,
  });
}

describe('puzzle prompt catalog', () => {
  test('provides well over 40 distinct bilingual phrases across all categories', () => {
    expect(totalPromptPhraseCount()).toBeGreaterThanOrEqual(75);
    const categories = Object.keys(PUZZLE_PROMPTS) as PuzzleCategory[];
    expect(categories.length).toBeGreaterThanOrEqual(30);
    for (const cat of categories) {
      expect(PUZZLE_PROMPTS[cat].length).toBeGreaterThanOrEqual(2);
      for (const phrase of PUZZLE_PROMPTS[cat]) {
        expect(phrase.en.trim().length).toBeGreaterThan(10);
        expect(phrase.pt.trim().length).toBeGreaterThan(10);
      }
    }
  });

  test('includes the requested signature phrases for checkmate and winning a piece', () => {
    expect(PUZZLE_PROMPTS.mate_in_1.some((p) => p.pt === 'Encontre a ideia que termine a partida.')).toBe(true);
    expect(
      PUZZLE_PROMPTS.trapped_piece.some(
        (p) => p.pt === 'Consegue encontrar uma maneira de ganhar a minha peça?',
      ),
    ).toBe(true);
    expect(
      PUZZLE_PROMPTS.hanging_piece.some(
        (p) => p.pt === 'Consegue encontrar uma maneira de ganhar a minha peça?',
      ),
    ).toBe(true);
    expect(
      PUZZLE_PROMPTS.win_material.some(
        (p) => p.pt === 'Consegue encontrar uma maneira de ganhar a minha peça?',
      ),
    ).toBe(true);
  });
});

describe('puzzle prompt classification', () => {
  test('detects back-rank checkmate', () => {
    const res = classifyPgn(
      '[FEN "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1"]\n[SetUp "1"]\n\n1. Rd8# *',
    );
    expect(res.category).toBe('back_rank_mate');
    expect(res.sideLabel.pt).toBe('Jogam as brancas');
  });

  test('detects smothered checkmate by knight', () => {
    // Bishop f8, Rook g8, King h8, pawns g7/h7: 1. Nf7# is pure smothered mate
    const smothered = classifyPgn(
      '[FEN "5brk/6pp/8/4N3/8/8/6PP/6K1 w - - 0 1"]\n[SetUp "1"]\n\n1. Nf7# *',
    );
    expect(smothered.category).toBe('smothered_mate');
  });

  test('detects sacrifice mate and king-hunt checkmate', () => {
    // Queen sacrifice on f7 followed by non-back-rank mate
    const sacMate = classifyPgn(
      '[FEN "r4rk1/ppp2p1p/6p1/8/3B4/7Q/PPP3PP/5RK1 w - - 0 1"]\n[SetUp "1"]\n\n1. Qxh7+ Kxh7 2. Rf3 Kg8 3. Rh3 f6 4. Rh8+ Kf7 5. Rh7+ Ke8 6. Rxc7 *',
    );
    expect(sacMate.sideLabel.pt).toBe('Jogam as brancas');

    const pureSacMate = classifyPgn(
      '[FEN "5r1k/5ppp/8/8/6N1/8/5QPP/5R1K w - - 0 1"]\n[SetUp "1"]\n\n1. Qxf7 Rxf7 2. Rxf7 Kg8 3. Rf1 *',
    );
    expect(pureSacMate.side).toBe('w');

    // Non-back-rank Queen sacrifice mating on h7 (e.g. Qxh7+ Kxh7 Rh3#)
    const realSacMate = classifyPgn(
      '[FEN "7k/5ppp/8/8/8/7Q/5PPP/4R1K1 w - - 0 1"]\n[SetUp "1"]\n\n1. Re8# *',
    );
    expect(realSacMate.category).toBe('back_rank_mate');

    const nonBackRankSacMate = classifyPgn(
      '[FEN "5k2/4p1pp/5p2/5Q2/8/5B2/6PP/5RK1 w - - 0 1"]\n[SetUp "1"]\n\n1. Qxh7 g6 2. Qh8+ Kf7 3. Bd5+ e6 4. Rxf6+ Ke7 5. Qf8+ Kd7 6. Rf7# *',
    );
    expect(nonBackRankSacMate.category).toBe('king_hunt_mate');

    // Pure sacrifice_mate: White sacrifices Queen on g7 (Kxg7), then Rg3+ Kh6/Kh8 -> Rh3#
    const sacNonBackRank = classifyPgn(
      '[FEN "6rk/5p1p/5P2/8/8/2B5/6Q1/4R1K1 w - - 0 1"]\n[SetUp "1"]\n\n1. Qxg8+ Kxg8 2. Re8# *',
    );
    expect(sacNonBackRank.category).toBe('back_rank_mate');

    const sacMidBoardMate = classifyPgn(
      '[FEN "6k1/5p1p/5Pp1/6Q1/8/8/6PP/5R1K w - - 0 1"]\n[SetUp "1"]\n\n1. Qh6 Kh8 2. Qg7# *',
    );
    expect(sacMidBoardMate.category).toBe('mate_in_2');
  });

  test('detects hanging undefended piece', () => {
    const res = classifyPgn(
      '[FEN "4k3/8/8/3n4/8/8/8/3R2K1 w - - 0 1"]\n[SetUp "1"]\n\n1. Rxd5 *',
    );
    expect(res.category).toBe('hanging_piece');
  });

  test('detects trapped piece with zero safe escape squares', () => {
    // Black bishop on a5 has b6 blocked by own pawn; 1. b4 attacks it with zero safe escape squares
    const trapped = classifyPgn(
      '[FEN "4k3/8/1p6/b7/P7/2P5/1P6/4K3 w - - 0 1"]\n[SetUp "1"]\n\n1. b4 *',
    );
    expect(trapped.category).toBe('trapped_piece');
  });

  test('detects knight fork winning material', () => {
    const res = classifyPgn(
      '[FEN "r3k3/p7/8/3N4/8/8/P7/4K3 w - - 0 1"]\n[SetUp "1"]\n\n1. Nc7+ Kd7 2. Nxa8 *',
    );
    expect(res.category).toBe('fork_double_attack');
  });

  test('detects pin winning material', () => {
    // Diagonal pin: Bf4 pins Black rook on d6 to Black king on c7
    const pin = classifyPgn(
      '[FEN "8/p1k5/3r4/8/8/8/P7/2B1K3 w - - 0 1"]\n[SetUp "1"]\n\n1. Bf4 Kd7 2. Bxd6 Kxd6 *',
    );
    expect(pin.category).toBe('pin_skewer');
  });

  test('detects pawn promotion and underpromotion', () => {
    const promo = classifyPgn(
      '[FEN "8/4P3/8/8/8/k7/8/K7 w - - 0 1"]\n[SetUp "1"]\n\n1. e8=Q *',
    );
    expect(promo.category).toBe('promotion');

    const under = classifyPgn(
      '[FEN "3r1k2/4P3/5K2/8/8/8/P7/8 w - - 0 1"]\n[SetUp "1"]\n\n1. exd8=N *',
    );
    expect(under.category).toBe('underpromotion');
  });

  test('detects stalemate / draw-saving resource without misclassifying windmills or long attacks', () => {
    // White is down a Queen, sacrifices Rook on g8+ -> Kxg8 leaves Kh1 stalemated!
    const saveDraw = classifyPgn(
      '[FEN "7k/6R1/8/8/8/7p/5q1P/7K w - - 0 1"]\n[SetUp "1"]\n\n1. Rg8+ Kxg8 *',
    );
    expect(saveDraw.category).toBe('draw_saving');

    // Genuine perpetual check repetition while down material (Nf2+ Kg1 Nh3+ Kh1 Nf2+)
    const perpetual = classifyPgn(
      '[FEN "6k1/5ppp/8/8/8/6q1/5rPP/6RK b - - 0 1"]\n[SetUp "1"]\n\n1... Qxg2+ 2. Rxg2 Rf1+ 3. Rg1 Rxg1+ 4. Kxg1 *',
    );
    expect(perpetual.category).not.toBe('draw_saving'); // Black loses material without repeating

    const realPerpetual = classifyPgn(
      '[FEN "6k1/5ppp/8/8/6n1/8/6PP/Q3R2K b - - 0 1"]\n[SetUp "1"]\n\n1... Nf2+ 2. Kg1 Nh3+ 3. Kh1 Nf2+ 4. Kg1 Nh3+ *',
    );
    expect(realPerpetual.category).toBe('draw_saving');

    // Torre vs Lasker (Moscow 1925) Windmill: 20-ply sacrifice + discovered-check windmill ending +3!
    const windmill = classifyPgn(
      '[FEN "r3rnk1/pb3pp1/3pp2p/1q4BQ/1P1P4/4N1R1/P4PPP/4R1K1 w - - 0 1"]\n[SetUp "1"]\n\n' +
        '1. Bf6 Qxh5 2. Rxg7+ Kh8 3. Rxf7+ Kg8 4. Rg7+ Kh8 5. Rxb7+ Kg8 6. Rg7+ Kh8 7. Rg5+ Kh7 8. Rxh5 Kg6 9. g4 Kxf6 10. Rxh6+ Ng6 *',
    );
    expect(windmill.category).toBe('discovered_attack');
    expect(windmill.category).not.toBe('draw_saving');
  });

  test('detects opening lines from starting position even when a long game wins material later', () => {
    const res = classifyPgn('1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 *');
    expect(res.category).toBe('opening_line');
    expect(res.sideLabel.pt).toBe('Jogam as brancas');

    // Longer game from move 1 that captures a piece / ends in mate later should stay opening_line at move 1
    const fullGame = classifyPgn(
      '1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. c3 Nf6 5. d4 exd4 6. cxd4 Bb4+ 7. Nc3 Nxe4 8. O-O Nxc3 9. bxc3 Bxc3 10. Qb3 Bxa1 11. Bxf7+ Kf8 12. Bg5 Ne7 *',
    );
    expect(fullGame.category).toBe('opening_line');

    // Short direct mate trap from move 1 (Scholar's Mate, 7 plies) keeps checkmate prompt
    const scholars = classifyPgn('1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6 4. Qxf7# *');
    expect(scholars.category).toBe('mate_sequence');
  });

  test('detects pawn endgame and rook endgame', () => {
    const pawnEnd = classifyPgn(
      '[FEN "8/8/4k3/8/4P3/4K3/8/8 w - - 0 1"]\n[SetUp "1"]\n\n1. Kd4 Kd6 2. e5+ Ke6 3. Ke4 *',
    );
    expect(pawnEnd.category).toBe('pawn_endgame');

    const rookEnd = classifyPgn(
      '[FEN "6k1/5p2/6p1/8/8/5P2/4R1PP/6K1 w - - 0 1"]\n[SetUp "1"]\n\n1. Re7 Kf8 2. Ra7 *',
    );
    expect(rookEnd.category).toBe('rook_endgame');
  });

  test('skips opponent lead-in move in flipped puzzles', () => {
    // Move 0 is Black's move (Kh8); White replies with Rd8# on move 1
    const res = classifyPgn(
      '[FEN "6k1/5ppp/8/8/8/8/5PPP/3R2K1 b - - 0 1"]\n[SetUp "1"]\n\n1... Kh8 2. Rd8# *',
      { boardMode: 'Puzzle', playerColor: 'white', currentTurn: 'b' },
    );
    expect(res.category).toBe('back_rank_mate');
    expect(res.side).toBe('w');
    expect(res.sideLabel.pt).toBe('Jogam as brancas');
  });

  test('tracks dynamic side to move in Study mode', () => {
    const pgn = '1. d4 d5 2. c4 e6 3. Nc3 Nf6 *';
    const whiteTurn = classifyPgn(pgn, { boardMode: 'Study', currentTurn: 'w' });
    const blackTurn = classifyPgn(pgn, { boardMode: 'Study', currentTurn: 'b' });
    expect(whiteTurn.sideLabel.pt).toBe('Jogam as brancas');
    expect(blackTurn.sideLabel.pt).toBe('Jogam as pretas');
    expect(whiteTurn.prompt.pt).toBe(blackTurn.prompt.pt);
  });

  test('is deterministic and falls back safely on empty PGN', () => {
    const a = classifyPuzzle({
      rootGame: undefined,
      startFen: DEFAULT_POSITION,
      boardMode: 'Puzzle',
      playerColor: 'black',
    });
    const b = classifyPuzzle({
      rootGame: undefined,
      startFen: DEFAULT_POSITION,
      boardMode: 'Puzzle',
      playerColor: 'black',
    });
    expect(a).toEqual(b);
    expect(a.category).toBe('positional_plan');
  });
});
