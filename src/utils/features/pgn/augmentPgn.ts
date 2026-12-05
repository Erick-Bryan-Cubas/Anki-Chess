import type { Move } from 'chess.js';
import type {
  SanPromotions,
  CustomPgnMove,
  PgnPath
} from '$Types/ChessStructs';
import { Chess } from 'chess.js';

/*
 * A move's `history` (the game up to it, as chess.pgn() writes it) is only read when a
 * move is added in analysis or an AI game is saved. chess.pgn() replays the whole game,
 * so writing it for every move of the tree cost a replay per move: seconds on a phone for
 * an analysed game. It is written when it is first read instead, from the moves before.
 */
interface Line {
  startFen: string;
  previous: Map<CustomPgnMove, CustomPgnMove | null>;
}

function defineLazyHistory(move: CustomPgnMove, line: Line) {
  let history: string | undefined;
  Object.defineProperty(move, 'history', {
    configurable: true,
    enumerable: true,
    get() {
      if (history === undefined) {
        const sans: string[] = [];
        for (let m: CustomPgnMove | null | undefined = move; m; m = line.previous.get(m)) sans.push(m.san);
        const chess = new Chess(line.startFen);
        for (let i = sans.length - 1; i >= 0; i--) chess.move(sans[i]);
        history = chess.pgn();
      }
      return history;
    },
    set(value: string) {
      history = value;
    },
  });
}

// Reconstructs game state by current path

export function augmentPgnTree(
  moves: CustomPgnMove[],
  path: PgnPath,
  chess: Chess,
  mapToPopulate: Map<string, CustomPgnMove>,
  // The move before this line, and the line's start: kept for the lazy history. The start
  // is the FEN the game was loaded with (its header), as chess.pgn() writes it: fen() can
  // differ from it (an en passant square without a capture is left out)
  before: CustomPgnMove | null = null,
  line: Line = { startFen: chess.getHeaders().FEN ?? chess.fen(), previous: new Map() },
): void {
  if (!moves) return;

  for (let i = 0; i < moves.length; i++) {
    const move = moves[i];
    const currentPath: PgnPath = [...path, i];
    const previous = i > 0 ? moves[i - 1] : before;

    let moveResult;
    try {
      // Catch illegal moves rejected by chess.js
      moveResult = chess.move(move.notation.notation);
      if (!moveResult) throw new Error('Move returned null');
    } catch (e) {
      const errMsg = e instanceof Error ? e.message : 'Invalid move';
      throw new Error(`Move legality error on "${move.notation.notation}": ${errMsg}`);
    }


    // chess.js already computes check / checkmate when formatting SAN ('+' / '#').
    // Stalemate is impossible on non-leaf moves of a legal PGN (a legal move follows it).
    const san = moveResult.san;
    const isCheckmate = san.endsWith('#');
    const isCheck = isCheckmate || san.endsWith('+');
    const isStalemate = i === moves.length - 1 && !isCheck && chess.isStalemate();
    const isThreefoldRepetition = chess.isThreefoldRepetition();
    const isDraw =
      chess.isDrawByFiftyMoves() || isStalemate || chess.isInsufficientMaterial() || isThreefoldRepetition;

    Object.assign(move, {
      pgnPath: currentPath,
      before: moveResult.before,
      after: moveResult.after,
      from: moveResult.from,
      to: moveResult.to,
      flags: moveResult.flags,
      san: moveResult.san,
      promotion:
        (moveResult.promotion?.toUpperCase() as SanPromotions) ?? undefined,

      isCheck,
      isCheckmate,
      isStalemate,
      isThreefoldRepetition,
      isDraw,
    });
    line.previous.set(move, previous);
    defineLazyHistory(move, line);

    // update map
    const key = currentPath.join(',');
    mapToPopulate.set(key, move);

    if (move.variations) {
      move.variations.forEach((variation, varIndex) => {
        const variationPath: PgnPath = [...currentPath, 'v', varIndex];
        chess.undo();
        // Pass the map down recursively; the variation replaces this move
        augmentPgnTree(variation, variationPath, chess, mapToPopulate, previous, line);
        chess.move({ from: moveResult.from, to: moveResult.to, promotion: moveResult.promotion });
      });
    }
  }
  // Backtrack to start of branch
  for (let i = 0; i < moves.length; i++) chess.undo();
}

/** Maps each move of an augmented tree by its path, as augmentPgnTree does. */
export function indexPgnTree(moves: CustomPgnMove[], map: Map<string, CustomPgnMove>): void {
  for (const move of moves) {
    map.set(move.pgnPath.join(','), move);
    for (const variation of move.variations ?? []) indexPgnTree(variation, map);
  }
}

export function addMoveToPgn(
  move: Move,
  currentPath: PgnPath,
  moveMap: Map<string, CustomPgnMove>,
  rootMoves: CustomPgnMove[],
  chess: Chess,
): PgnPath {

  chess.move(move);
  const moveNumber = chess.moveNumber();

  // calculate the "Candidate" move
  let nextPathCandidate: PgnPath;
  if (currentPath.length === 0) {
    nextPathCandidate = [0];
  } else {
    const last = currentPath.at(-1) as number;
    nextPathCandidate = currentPath.with(-1, last + 1);
  }

  // check for Collision (ergo. new variation)
  const collisionMove = moveMap.get(nextPathCandidate.join(','));
  const isVariation = collisionMove && collisionMove.turn === move.color;

  let nextMovePath: PgnPath;

  if (isVariation) {
    if (!collisionMove.variations) collisionMove.variations = [];
    const newVarIndex = collisionMove.variations.length;
    nextMovePath = [...nextPathCandidate, 'v', newVarIndex, 0];
  } else {
    nextMovePath = nextPathCandidate;
  }

  // create the Move Object (raw object)
  const promotionCheck = move.san.match(/=([QRBN])/);
  const newCustomPgnMove: CustomPgnMove = {
    moveNumber,
    notation: {
      check: move.san.includes('+') ? '+' : undefined,
      notation: move.san,
      fig: move.piece,
      strike: move.san.includes('x') ? 'x' : null,
      col: move.to[0],
      row: move.to[1],
      promotion: promotionCheck ? promotionCheck[0] : null,
    },
    turn: move.color,
    before: move.before,
    after: move.after,
    from: move.from,
    to: move.to,
    flags: move.flags,
    san: move.san,
    promotion: (move.promotion?.toUpperCase() as SanPromotions) ?? undefined,
    variations: [],
    nag: [],
    pgnPath: nextMovePath,

    history: chess.pgn(),
    isCheck: chess.inCheck(),
    isCheckmate: chess.isCheckmate(),
    isStalemate: chess.isStalemate(),
    isThreefoldRepetition: chess.isThreefoldRepetition(),
    isDraw: chess.isDraw()
  };

  // update the tree AND update map with proxy
  // must push to the store first, then retrieve the PROXY from the store to put in the map.

  if (isVariation) {
    // add as new Variation
    // push a new array containing the move
    collisionMove!.variations.push([newCustomPgnMove]);

    // retrieve the proxy: last variation array -> first move in that array
    const newVarLine = collisionMove!.variations.at(-1);
    const addedMoveProxy = newVarLine![0];

    moveMap.set(nextMovePath.join(','), addedMoveProxy);
  } else if (nextMovePath.length === 1) {
    // mainline move (e.g. 1. e4)
    rootMoves.push(newCustomPgnMove);

    // retrieve the proxy after to ensure moveMap is consistent with rootMoves $state rune
    const addedMoveProxy = rootMoves.at(-1)!;

    moveMap.set(nextMovePath.join(','), addedMoveProxy);
  } else {
    // appending to an existing line
    const variationRootPath = nextMovePath.slice(0, -3);

    if (
      variationRootPath.length === 0 &&
      nextMovePath.length > 1 &&
      typeof nextMovePath[1] === 'number'
    ) {
      // extending root main line
      rootMoves.push(newCustomPgnMove);
      const addedMoveProxy = rootMoves.at(-1)!;
      moveMap.set(nextMovePath.join(','), addedMoveProxy);
    } else if (variationRootPath.length > 0) {
      // extending a variation
      const lineParent = moveMap.get(variationRootPath.join(','));
      const varIndex = nextMovePath.at(-2) as number;

      if (lineParent && lineParent.variations[varIndex]) {
        lineParent.variations[varIndex].push(newCustomPgnMove);

        // retrieve proxy
        const addedMoveProxy = lineParent.variations[varIndex].at(-1)!;
        moveMap.set(nextMovePath.join(','), addedMoveProxy);
      }
    } else if (nextMovePath.every((x) => typeof x === 'number')) {
      // fallback for simple numeric path extension
      rootMoves.push(newCustomPgnMove);
      const addedMoveProxy = rootMoves.at(-1)!;
      moveMap.set(nextMovePath.join(','), addedMoveProxy);
    }
  }

  return nextMovePath;
}
