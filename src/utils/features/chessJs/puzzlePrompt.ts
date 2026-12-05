/**
 * Classifies a chess puzzle / study line into a tactical, strategic, endgame, or opening
 * motif directly from the starting position and solution moves, returning a natural,
 * spoiler-free coaching prompt prefixed by the side to move.
 */

import { Chess, DEFAULT_POSITION, type Color, type PieceSymbol, type Square } from 'chess.js';
import type { BoardModes, CustomPgnGame, CustomPgnMove } from '$Types/ChessStructs';
import { getTurnFromFen } from './chessFunctions';
import { ROLE_VALUES } from './material';

export type PuzzleCategory =
  | 'mate_in_1'
  | 'back_rank_mate'
  | 'smothered_mate'
  | 'sacrifice_mate'
  | 'king_hunt_mate'
  | 'mate_in_2'
  | 'mate_sequence'
  | 'underpromotion'
  | 'promotion'
  | 'draw_saving'
  | 'escape_check'
  | 'en_passant'
  | 'intermezzo'
  | 'quiet_move'
  | 'double_check'
  | 'discovered_attack'
  | 'trapped_piece'
  | 'hanging_piece'
  | 'win_queen'
  | 'sacrifice_tactic'
  | 'fork_double_attack'
  | 'pin_skewer'
  | 'win_exchange'
  | 'win_material'
  | 'win_pawn'
  | 'defense_counterplay'
  | 'pawn_endgame'
  | 'rook_endgame'
  | 'endgame_technique'
  | 'opening_line'
  | 'kingside_attack'
  | 'king_safety_castle'
  | 'pawn_break'
  | 'positional_plan';

export interface BilingualPhrase {
  en: string;
  pt: string;
}

export interface PuzzlePrompt {
  category: PuzzleCategory;
  side: Color;
  sideLabel: BilingualPhrase;
  prompt: BilingualPhrase;
}

export const SIDE_LABELS: Record<Color, BilingualPhrase> = {
  w: { en: 'White to move', pt: 'Jogam as brancas' },
  b: { en: 'Black to move', pt: 'Jogam as pretas' },
};

/**
 * 87 curated, spoiler-free prompts across 34 chess categories grounded in real study,
 * puzzle, endgame, and opening PGN patterns.
 */
export const PUZZLE_PROMPTS: Record<PuzzleCategory, readonly BilingualPhrase[]> = {
  mate_in_1: [
    {
      en: 'Find the idea that ends the game.',
      pt: 'Encontre a ideia que termine a partida.',
    },
    {
      en: 'There is an immediate checkmate on the board — can you spot it?',
      pt: 'Há um xeque-mate imediato no tabuleiro — consegue enxergá-lo?',
    },
    {
      en: 'One precise move finishes the game right now.',
      pt: 'Um único lance preciso encerra a partida agora mesmo.',
    },
  ],
  back_rank_mate: [
    {
      en: 'The enemy king is boxed in on the back rank — find the finishing blow.',
      pt: 'O rei adversário está preso na última fileira — encontre o golpe decisivo.',
    },
    {
      en: 'The back rank is vulnerable: spot the idea that ends the game.',
      pt: 'A última fileira está vulnerável: encontre a ideia que termina a partida.',
    },
  ],
  smothered_mate: [
    {
      en: 'The opponent’s own pieces hem in their king — find the checkmate.',
      pt: 'As próprias peças do adversário sufocam o rei — encontre o xeque-mate.',
    },
    {
      en: 'The enemy king has no escape squares: close the mating net.',
      pt: 'O rei adversário não tem casas de fuga: feche a rede de mate.',
    },
  ],
  sacrifice_mate: [
    {
      en: 'Material does not matter if the king falls — calculate the mating combination.',
      pt: 'O material não importa se o rei cair — calcule a combinação de mate.',
    },
    {
      en: 'A bold sacrifice clears the way to checkmate. Can you find it?',
      pt: 'Um sacrifício corajoso abre o caminho até o xeque-mate. Consegue encontrá-lo?',
    },
    {
      en: 'Give up material to deliver the decisive blow against the enemy king.',
      pt: 'Abra mão de material para aplicar o golpe final no rei adversário.',
    },
  ],
  king_hunt_mate: [
    {
      en: 'The enemy king is exposed — chase it down with forcing checks to mate.',
      pt: 'O rei adversário está exposto — persiga-o com xeques precisos até o mate.',
    },
    {
      en: 'Do not give the opponent time to breathe: drive the attack home to mate.',
      pt: 'Não dê tempo para o adversário respirar: conduza o ataque até encerrar a partida.',
    },
  ],
  mate_in_2: [
    {
      en: 'Find the idea that ends the game.',
      pt: 'Encontre a ideia que termine a partida.',
    },
    {
      en: 'Two forcing moves end the game — calculate the exact sequence.',
      pt: 'Dois lances forçados encerram o jogo — calcule a sequência exata.',
    },
    {
      en: 'Checkmate is just around the corner: find the forcing continuation.',
      pt: 'O xeque-mate está a poucos lances: encontre a continuação forçada.',
    },
  ],
  mate_sequence: [
    {
      en: 'Find the idea that ends the game.',
      pt: 'Encontre a ideia que termine a partida.',
    },
    {
      en: 'A forced mating net is hidden in this position — calculate it to the end.',
      pt: 'Há uma rede de mate forçada na posição — calcule até o fim.',
    },
    {
      en: 'The enemy king cannot escape: find the winning attacking sequence.',
      pt: 'O rei adversário não escapa: encontre a sequência vencedora de ataque.',
    },
  ],
  underpromotion: [
    {
      en: 'Promoting to a queen is not always best — think outside the box.',
      pt: 'Promover para dama nem sempre é a melhor escolha — pense fora da caixa.',
    },
    {
      en: 'Promotion decides the position, but it calls for a surprising piece.',
      pt: 'A coroação decide a posição, mas exige uma escolha surpreendente.',
    },
  ],
  promotion: [
    {
      en: 'Your passed pawn is the star of the position — clear the path to promotion.',
      pt: 'O seu peão passado é o destaque da posição — abra caminho até a promoção.',
    },
    {
      en: 'Find the precise way to turn your advanced pawn into victory.',
      pt: 'Encontre a maneira precisa de transformar seu peão avançado em vitória.',
    },
    {
      en: 'Can you escort the pawn to the last rank without allowing counterplay?',
      pt: 'Consegue conduzir o peão até a última fileira sem dar contrajogo?',
    },
  ],
  draw_saving: [
    {
      en: 'The position looks lost, yet a tactical resource saves the draw.',
      pt: 'A posição parece perdida, mas existe um recurso tático para salvar o empate.',
    },
    {
      en: 'Look for a drawing motif — perpetual check or stalemate can rescue the game.',
      pt: 'Procure o tema de empate — um xeque perpétuo ou afogamento pode salvar a partida.',
    },
    {
      en: 'Not all is lost: find the exact resource to force a draw.',
      pt: 'Nem tudo está perdido: encontre a ideia precisa para forçar o empate.',
    },
  ],
  escape_check: [
    {
      en: 'Your king is in check — find the exact reply to stay in control.',
      pt: 'Seu rei está em xeque — encontre a resposta exata para manter o controle.',
    },
    {
      en: 'Under check, only a precise response keeps your position solid. Which one?',
      pt: 'Sob xeque, apenas uma resposta precisa mantém sua posição firme. Qual é?',
    },
  ],
  en_passant: [
    {
      en: 'A special pawn rule unlocks the tactic here — look closely at the pawns.',
      pt: 'Uma regra especial dos peões destrava a tática aqui — olhe bem para a estrutura.',
    },
    {
      en: 'Look carefully at the pawn tension — there is a subtle capture available.',
      pt: 'Observe a tensão entre os peões — há uma captura sutil disponível.',
    },
  ],
  intermezzo: [
    {
      en: 'Do not recapture on autopilot — look for a sharp in-between move first.',
      pt: 'Não recapture no piloto automático — procure um lance intermediário forte antes.',
    },
    {
      en: 'An unexpected intermediate move flips the entire tactical sequence.',
      pt: 'Um lance intermediário inesperado muda toda a sequência tática.',
    },
  ],
  quiet_move: [
    {
      en: 'Not every winning blow starts with a check or capture — find the quiet killer move.',
      pt: 'Nem todo golpe começa com xeque ou captura — encontre o lance silencioso decisivo.',
    },
    {
      en: 'A calm, subtle move leaves the opponent with no good defense.',
      pt: 'Um lance calmo e preciso deixa o adversário sem defesa satisfatória.',
    },
  ],
  double_check: [
    {
      en: 'Attacking the king from two directions forces it to move — find the blow.',
      pt: 'Atacar o rei por duas frentes obriga o adversário a movê-lo — encontre o golpe.',
    },
    {
      en: 'Unleash a simultaneous check from two pieces to break the position open.',
      pt: 'Explore um ataque simultâneo ao rei com duas peças para decidir a posição.',
    },
  ],
  discovered_attack: [
    {
      en: 'A hidden threat lurks behind one of your pieces — unleash it now.',
      pt: 'Há uma ameaça escondida atrás de uma das suas peças — liberte-a agora.',
    },
    {
      en: 'Moving one piece at the right moment uncovers a decisive threat.',
      pt: 'Ao mover uma peça no momento certo, você revela um ataque decisivo.',
    },
    {
      en: 'Check the hidden alignments on the board: a discovered attack wins the day.',
      pt: 'Observe os alinhamentos no tabuleiro: um ataque descoberto decide a tática.',
    },
  ],
  trapped_piece: [
    {
      en: 'Can you find a way to win my piece?',
      pt: 'Consegue encontrar uma maneira de ganhar a minha peça?',
    },
    {
      en: 'An enemy piece has almost no mobility — spring the trap and win it.',
      pt: 'Uma peça adversária tem pouquíssima mobilidade — feche a armadilha e ganhe-a.',
    },
    {
      en: 'Cut off the escape squares and trap the enemy piece with nowhere to run.',
      pt: 'Corte as casas de fuga e prenda a peça inimiga sem saída.',
    },
  ],
  hanging_piece: [
    {
      en: 'Can you find a way to win my piece?',
      pt: 'Consegue encontrar uma maneira de ganhar a minha peça?',
    },
    {
      en: 'An opponent’s piece is left unprotected — punish the oversight.',
      pt: 'Há uma peça desprotegida no tabuleiro — puna o descuido do adversário.',
    },
    {
      en: 'Spot the undefended piece and seize the immediate material gain.',
      pt: 'Identifique a peça sem defesa e aproveite o ganho material imediato.',
    },
  ],
  win_queen: [
    {
      en: 'The enemy queen is vulnerable — find the forcing sequence to win her.',
      pt: 'A dama adversária está vulnerável — encontre a sequência para conquistá-la.',
    },
    {
      en: 'Can you spot the tactical blow that wins the opponent’s queen?',
      pt: 'Consegue encontrar o golpe tático que ganha a dama adversária?',
    },
  ],
  sacrifice_tactic: [
    {
      en: 'A temporary sacrifice opens the path to a decisive advantage — calculate it.',
      pt: 'Um sacrifício temporário abre caminho para uma vantagem decisiva — calcule.',
    },
    {
      en: 'Sometimes you must give up material first to collect it back with interest.',
      pt: 'Às vezes é preciso entregar material primeiro para recuperar com juros.',
    },
    {
      en: 'Find the tactical sacrifice that shatters the opponent’s coordination.',
      pt: 'Encontre o sacrifício tático que desmantela a coordenação adversária.',
    },
  ],
  fork_double_attack: [
    {
      en: 'Look for a move that creates two simultaneous threats the opponent cannot both meet.',
      pt: 'Procure um lance que crie duas ameaças simultâneas impossíveis de defender.',
    },
    {
      en: 'The opponent left two targets vulnerable — find the double attack.',
      pt: 'O adversário deixou dois alvos vulneráveis — encontre o ataque duplo.',
    },
    {
      en: 'Can you spot the fork hitting two key points at once?',
      pt: 'Consegue encontrar o golpe que ataca dois pontos importantes ao mesmo tempo?',
    },
  ],
  pin_skewer: [
    {
      en: 'Aligned pieces invite tactics — exploit the pin or skewer.',
      pt: 'Peças alinhadas são um convite à tática — explore a cravada ou o espeto.',
    },
    {
      en: 'Take advantage of the enemy alignment to win material by force.',
      pt: 'Use o alinhamento das peças inimigas para ganhar material de forma forçada.',
    },
    {
      en: 'An enemy piece is tied to defending a bigger target — punish it.',
      pt: 'Uma peça está presa à defesa de um alvo mais valioso — aproveite o tema.',
    },
  ],
  win_exchange: [
    {
      en: 'Can you find the forcing sequence to win the exchange?',
      pt: 'Consegue encontrar a sequência forçada para ganhar a qualidade?',
    },
    {
      en: 'Find the tactic that trades a minor piece for an enemy rook.',
      pt: 'Explore a tática para trocar uma peça menor por uma torre adversária.',
    },
  ],
  win_material: [
    {
      en: 'Can you find a way to win my piece?',
      pt: 'Consegue encontrar uma maneira de ganhar a minha peça?',
    },
    {
      en: 'Calculate the exchange sequence that leaves you ahead in material and position.',
      pt: 'Calcule a sequência de trocas que deixa você com vantagem de pontos e posição.',
    },
    {
      en: 'There is a forced material gain here — find the accurate continuation.',
      pt: 'Há um ganho material forçado na posição — encontre a continuação precisa.',
    },
  ],
  win_pawn: [
    {
      en: 'A vulnerable pawn can be won with accurate calculation.',
      pt: 'Existe um peão vulnerável que você pode conquistar com cálculo preciso.',
    },
    {
      en: 'Find the tactical continuation that nets a concrete material edge.',
      pt: 'Encontre a continuação tática para garantir uma vantagem concreta de material.',
    },
  ],
  defense_counterplay: [
    {
      en: 'Your position is under pressure — find the accurate defensive resource.',
      pt: 'Sua posição está sob pressão — encontre o lance defensivo exato.',
    },
    {
      en: 'Save the threatened piece without giving up the initiative.',
      pt: 'Salve a peça ameaçada sem perder a iniciativa no tabuleiro.',
    },
    {
      en: 'Neutralize the opponent’s threat and seize active counterplay.',
      pt: 'Neutralize a ameaça adversária e assuma o contrajogo com precisão.',
    },
  ],
  pawn_endgame: [
    {
      en: 'In a pawn endgame every tempo counts — calculate opposition and the pawn race.',
      pt: 'No final de peões cada tempo conta — calcule a oposição e a corrida de peões.',
    },
    {
      en: 'Find the exact king or pawn move to convert this endgame.',
      pt: 'Encontre o lance preciso de rei ou peão para converter este final.',
    },
  ],
  rook_endgame: [
    {
      en: 'In rook endgames activity is everything — find the most active move.',
      pt: 'Nos finais de torres a atividade é tudo — encontre o lance mais ativo.',
    },
    {
      en: 'Coordinate your rook and king to handle this endgame with precision.',
      pt: 'Use sua torre e seu rei em harmonia para conduzir este final com técnica.',
    },
  ],
  endgame_technique: [
    {
      en: 'Show clean endgame technique to consolidate your advantage.',
      pt: 'Mostre precisão técnica neste final para consolidar sua vantagem.',
    },
    {
      en: 'Activate your king and coordinate the remaining pieces to decide the endgame.',
      pt: 'Ative o rei e coordene as peças restantes para decidir o final.',
    },
    {
      en: 'A precise technical move simplifies the path to victory in the endgame.',
      pt: 'Um lance técnico preciso simplifica o caminho para a vitória no final.',
    },
  ],
  opening_line: [
    {
      en: 'What is the accurate continuation in this opening line?',
      pt: 'Qual é a continuação precisa desta linha de abertura?',
    },
    {
      en: 'Keep the initiative in the opening: find the strongest repertoire move.',
      pt: 'Mantenha a iniciativa na abertura: encontre o lance teórico mais forte.',
    },
    {
      en: 'Develop with purpose and fight for the center according to the opening plan.',
      pt: 'Desenvolva com propósito e lute pelo centro conforme o plano da abertura.',
    },
  ],
  kingside_attack: [
    {
      en: 'The enemy king’s shelter is weakened — step up the attack.',
      pt: 'A cobertura do rei adversário está enfraquecida — acelere o ataque.',
    },
    {
      en: 'Launch the offensive against the enemy king before it can regroup.',
      pt: 'Lance a ofensiva contra o rei inimigo antes que ele consiga se reorganizar.',
    },
  ],
  king_safety_castle: [
    {
      en: 'Tuck your king away safely and connect your pieces for the middlegame.',
      pt: 'Proteja seu rei e conecte suas peças para entrar no meio-jogo com segurança.',
    },
    {
      en: 'Before attacking, secure king safety and strengthen your coordination.',
      pt: 'Antes de atacar, garanta a segurança do rei e a harmonia da sua posição.',
    },
  ],
  pawn_break: [
    {
      en: 'Time to open lines — find the timely pawn break or invasion.',
      pt: 'Chegou a hora de abrir linhas — encontre a ruptura ou invasão decisiva.',
    },
    {
      en: 'Challenge the opponent’s pawn structure at the right moment to seize the initiative.',
      pt: 'Desafie a estrutura adversária no momento certo para assumir a iniciativa.',
    },
    {
      en: 'Seize the open lines and build pressure in the opponent’s camp.',
      pt: 'Domine as linhas abertas e aumente a pressão sobre o campo inimigo.',
    },
  ],
  positional_plan: [
    {
      en: 'What is the strongest strategic plan to improve your position right now?',
      pt: 'Qual é o melhor plano estratégico para melhorar sua posição agora?',
    },
    {
      en: 'Find the positional move that maximizes your pieces’ activity.',
      pt: 'Encontre o lance posicional mais forte para aumentar a atividade das suas peças.',
    },
    {
      en: 'Anticipate the opponent’s ideas and tighten your grip on the key squares.',
      pt: 'Antecipe as ideias do adversário e reforce o controle das casas-chave.',
    },
    {
      en: 'A calm, purposeful move consolidates your positional edge — which one?',
      pt: 'Um lance calmo e preciso consolida sua vantagem posicional — qual é?',
    },
  ],
};

const PIECE_VALUE: Record<PieceSymbol, number> = {
  p: ROLE_VALUES.p,
  n: ROLE_VALUES.n,
  b: ROLE_VALUES.b,
  r: ROLE_VALUES.r,
  q: ROLE_VALUES.q,
  k: 0,
};

const FILES = 'abcdefgh';
const RANKS = '12345678';

function opposite(color: Color): Color {
  return color === 'w' ? 'b' : 'w';
}

function squareCoords(sq: Square): [number, number] {
  return [sq.charCodeAt(0) - 97, Number(sq[1]) - 1];
}

function toSquare(file: number, rank: number): Square | null {
  if (file < 0 || file > 7 || rank < 0 || rank > 7) return null;
  return `${FILES[file]}${RANKS[rank]}` as Square;
}

function materialBalance(chess: Chess, side: Color): number {
  let diff = 0;
  for (const row of chess.board()) {
    for (const cell of row) {
      if (!cell || cell.type === 'k') continue;
      const val = PIECE_VALUE[cell.type];
      diff += cell.color === side ? val : -val;
    }
  }
  return diff;
}

function countNonPawnMaterial(chess: Chess): {
  total: number;
  queens: number;
  rooks: number;
  minors: number;
} {
  let total = 0;
  let queens = 0;
  let rooks = 0;
  let minors = 0;
  for (const row of chess.board()) {
    for (const cell of row) {
      if (!cell || cell.type === 'p' || cell.type === 'k') continue;
      total += PIECE_VALUE[cell.type];
      if (cell.type === 'q') queens++;
      else if (cell.type === 'r') rooks++;
      else minors++;
    }
  }
  return { total, queens, rooks, minors };
}

function findKingSquare(chess: Chess, color: Color): Square | null {
  for (const row of chess.board()) {
    for (const cell of row) {
      if (cell && cell.type === 'k' && cell.color === color) return cell.square;
    }
  }
  return null;
}

function setFenTurn(fen: string, color: Color): string {
  const parts = fen.split(' ');
  parts[1] = color;
  parts[3] = '-'; // clear en passant when probing hypothetical turn
  return parts.join(' ');
}

function isPieceTrapped(chess: Chess, sq: Square, color: Color): boolean {
  const piece = chess.get(sq);
  if (!piece || piece.color !== color || piece.type === 'p' || piece.type === 'k') return false;

  const opp = opposite(color);
  let probe: Chess;
  try {
    probe = chess.turn() === color ? new Chess(chess.fen()) : new Chess(setFenTurn(chess.fen(), color));
  } catch {
    return false;
  }

  // A side in check has restricted moves for non-king pieces because of the check, not a trap
  if (probe.inCheck()) return false;

  const moves = probe.moves({ square: sq, verbose: true });
  for (const mv of moves) {
    const capVal = mv.captured ? PIECE_VALUE[mv.captured] : 0;
    const after = new Chess(mv.after);
    const safe = !after.isAttacked(mv.to, opp) || capVal >= PIECE_VALUE[piece.type];
    if (safe) return false;
  }
  return true;
}

function attackedSquaresFrom(chess: Chess, sq: Square, piece: PieceSymbol, color: Color): Square[] {
  const [f0, r0] = squareCoords(sq);
  const res: Square[] = [];

  if (piece === 'p') {
    const dr = color === 'w' ? 1 : -1;
    for (const df of [-1, 1]) {
      const target = toSquare(f0 + df, r0 + dr);
      if (target) res.push(target);
    }
    return res;
  }

  if (piece === 'n') {
    const jumps = [
      [-2, -1], [-2, 1], [-1, -2], [-1, 2],
      [1, -2], [1, 2], [2, -1], [2, 1],
    ];
    for (const [df, dr] of jumps) {
      const target = toSquare(f0 + df, r0 + dr);
      if (target) res.push(target);
    }
    return res;
  }

  if (piece === 'k') {
    for (let df = -1; df <= 1; df++) {
      for (let dr = -1; dr <= 1; dr++) {
        if (!df && !dr) continue;
        const target = toSquare(f0 + df, r0 + dr);
        if (target) res.push(target);
      }
    }
    return res;
  }

  const dirs: [number, number][] = [];
  if (piece === 'b' || piece === 'q') dirs.push([-1, -1], [-1, 1], [1, -1], [1, 1]);
  if (piece === 'r' || piece === 'q') dirs.push([-1, 0], [1, 0], [0, -1], [0, 1]);

  for (const [df, dr] of dirs) {
    let f = f0 + df;
    let r = r0 + dr;
    while (f >= 0 && f < 8 && r >= 0 && r < 8) {
      const target = toSquare(f, r)!;
      res.push(target);
      if (chess.get(target)) break;
      f += df;
      r += dr;
    }
  }
  return res;
}

function createsForkOrDoubleAttack(chessAfter: Chess, movedSq: Square, mover: Color): boolean {
  const piece = chessAfter.get(movedSq);
  if (!piece || piece.color !== mover) return false;
  const opp = opposite(mover);
  const attacked = attackedSquaresFrom(chessAfter, movedSq, piece.type, mover);
  let highTargets = 0;

  for (const sq of attacked) {
    const target = chessAfter.get(sq);
    if (!target || target.color !== opp) continue;
    const isKing = target.type === 'k';
    const higherValue = PIECE_VALUE[target.type] > PIECE_VALUE[piece.type];
    const undefendedPiece = target.type !== 'p' && !chessAfter.isAttacked(sq, opp);
    if (isKing || higherValue || undefendedPiece) highTargets++;
  }
  return highTargets >= 2;
}

function createsPinOrSkewer(chessAfter: Chess, movedSq: Square, mover: Color): boolean {
  const piece = chessAfter.get(movedSq);
  if (!piece || piece.color !== mover || (piece.type !== 'b' && piece.type !== 'r' && piece.type !== 'q')) {
    return false;
  }
  const opp = opposite(mover);
  const [f0, r0] = squareCoords(movedSq);
  const dirs: [number, number][] = [];
  if (piece.type === 'b' || piece.type === 'q') dirs.push([-1, -1], [-1, 1], [1, -1], [1, 1]);
  if (piece.type === 'r' || piece.type === 'q') dirs.push([-1, 0], [1, 0], [0, -1], [0, 1]);

  for (const [df, dr] of dirs) {
    const found: PieceSymbol[] = [];
    let f = f0 + df;
    let r = r0 + dr;
    while (f >= 0 && f < 8 && r >= 0 && r < 8) {
      const sq = toSquare(f, r)!;
      const occ = chessAfter.get(sq);
      if (occ) {
        if (occ.color !== opp) break;
        found.push(occ.type);
        if (found.length === 2) break;
      }
      f += df;
      r += dr;
    }
    if (found.length === 2) {
      const frontVal = found[0] === 'k' ? 100 : PIECE_VALUE[found[0]];
      const backVal = found[1] === 'k' ? 100 : PIECE_VALUE[found[1]];
      // Absolute/relative pin or skewer against a valuable target
      if (frontVal < backVal && frontVal >= 3) return true;
      if (frontVal > backVal && backVal >= 3 && frontVal >= 5) return true;
    }
  }
  return false;
}

function isPawnBreak(chessBefore: Chess, from: Square, to: Square, mover: Color): boolean {
  const piece = chessBefore.get(from);
  if (!piece || piece.type !== 'p' || chessBefore.get(to)) return false;
  const [f, r] = squareCoords(to);
  if (f < 1 || f > 6) return false;
  const opp = opposite(mover);
  const attackRank = r + (mover === 'w' ? 1 : -1);
  for (const df of [-1, 1]) {
    const adj = toSquare(f + df, attackRank);
    const occ = adj ? chessBefore.get(adj) : null;
    if (occ && occ.color === opp && occ.type === 'p') return true;
  }
  return false;
}

function hashSeed(input: string): number {
  let h = 2166136261;
  for (let i = 0; i < input.length; i++) {
    h ^= input.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

export function pickPromptPhrase(category: PuzzleCategory, seed: string): BilingualPhrase {
  const bucket = PUZZLE_PROMPTS[category];
  return bucket[hashSeed(seed) % bucket.length];
}

function detectCategory(startFen: string, moves: CustomPgnMove[], mover: Color): PuzzleCategory {
  if (!moves.length) return 'positional_plan';

  const startBoard = new Chess(startFen);
  const opp = opposite(mover);
  const isFromStartpos = startFen.split(' ')[0] === DEFAULT_POSITION.split(' ')[0];
  const fullmove = Number(startFen.split(' ')[5] ?? '1') || 1;
  const startMatDiff = materialBalance(startBoard, mover);
  const startInCheck = startBoard.inCheck();
  const npInfo = countNonPawnMaterial(startBoard);
  const startEndgame = npInfo.total <= 24;

  // Check if mover starts with an undefended valuable piece under attack
  let ownHanging = false;
  for (const row of startBoard.board()) {
    for (const cell of row) {
      if (
        cell &&
        cell.color === mover &&
        cell.type !== 'p' &&
        cell.type !== 'k' &&
        startBoard.isAttacked(cell.square, opp) &&
        !startBoard.isAttacked(cell.square, mover)
      ) {
        ownHanging = true;
        break;
      }
    }
    if (ownHanging) break;
  }

  const first = moves[0];
  const firstPiece = startBoard.get(first.from);
  const firstCaptured = startBoard.get(first.to);
  const firstCapUndef = !!(firstCaptured && !startBoard.isAttacked(first.to, opp));
  const firstCapTrapped = !!(firstCaptured && isPieceTrapped(startBoard, first.to, opp));
  const firstIsQuiet = !firstCaptured && !first.isCheck && !first.promotion && !first.flags.includes('e');
  const firstIsEnPassant = first.flags.includes('e');
  const firstIsCastle = first.flags.includes('k') || first.flags.includes('q');
  const firstIsPawnBreak = isPawnBreak(startBoard, first.from, first.to, mover);
  const firstIsRook7th =
    firstPiece?.type === 'r' &&
    ((mover === 'w' && first.to[1] === '7') || (mover === 'b' && first.to[1] === '2'));

  // Games/studies starting from the initial chess position are opening lines unless
  // they are a very short checkmate trap (<= 10 plies, e.g. Fool's / Scholar's / Legal's mate).
  if (isFromStartpos && moves.length > 10) {
    return 'opening_line';
  }

  // For FEN exercises/puzzles up to 24 plies (12 full moves), inspect the full line so
  // windmills, king hunts, and long forcing combinations resolve cleanly.
  const baseHorizon = isFromStartpos ? 10 : moves.length <= 24 ? moves.length : 16;
  let horizon = Math.min(moves.length, baseHorizon);
  const seenPositions = new Map<string, number>();
  const posKey = (fen: string) => fen.split(' ').slice(0, 4).join(' ');
  seenPositions.set(posKey(startFen), 1);

  let matePly: number | null = null;
  let matePiece: PieceSymbol | null = null;
  let mateBackRank = false;
  let mateSmothered = false;
  let hasPromotion = false;
  let hasUnderpromotion = false;
  let hasDoubleCheck = false;
  let hasDiscoveredCheck = false;
  let hasIntermezzo = false;
  let hasFork = false;
  let hasPinSkewer = false;
  let trappedCreated = false;
  let stalemateSaving = false;
  let threefoldDraw = false;
  let repeatedWithChecks = false;
  let drawEnd = false;
  let consecutiveChecks = 0;
  let maxConsecChecks = 0;
  let minMatDrop = 0;
  let endMatGain = 0;
  let earlyMatGain = 0;
  let capturedQueenWithoutLosingOwn = false;
  let oppCapturedOnPrev = false;

  for (let i = 0; i < horizon; i++) {
    const mv = moves[i];
    const isMover = mv.turn === mover;
    const before = new Chess(mv.before);
    const after = new Chess(mv.after);
    const movedPiece = before.get(mv.from);
    const capturedPiece = before.get(mv.to);

    const key = posKey(mv.after);
    const posCount = (seenPositions.get(key) ?? 0) + 1;
    seenPositions.set(key, posCount);

    if (mv.isStalemate) {
      if (startMatDiff <= 1) stalemateSaving = true;
      break;
    }
    if (mv.isThreefoldRepetition) {
      threefoldDraw = true;
      break;
    }
    if (mv.isDraw && startMatDiff <= -2) {
      drawEnd = true;
      break;
    }

    if (isMover) {
      if (mv.promotion) {
        hasPromotion = true;
        if (mv.promotion !== 'Q') hasUnderpromotion = true;
      }

      // Zwischenzug: opponent just captured something, and mover throws in an in-between check elsewhere
      if (i >= 2 && oppCapturedOnPrev && mv.isCheck && !capturedPiece) {
        hasIntermezzo = true;
      }

      if (mv.isCheck) {
        consecutiveChecks++;
        maxConsecChecks = Math.max(maxConsecChecks, consecutiveChecks);
        if (posCount >= 2) repeatedWithChecks = true;
        const oppKing = findKingSquare(after, opp);
        if (oppKing) {
          const attackers = after.attackers(oppKing, mover);
          if (attackers.length >= 2) hasDoubleCheck = true;
          else if (attackers.length === 1 && attackers[0] !== mv.to) hasDiscoveredCheck = true;
        }
      } else {
        consecutiveChecks = 0;
      }

      if (mv.isCheckmate) {
        matePly = i + 1;
        matePiece = movedPiece?.type ?? null;
        const oppKing = findKingSquare(after, opp);
        if (oppKing) {
          const backRank = opp === 'b' ? '8' : '1';
          if (oppKing[1] === backRank && mv.to[1] === backRank && (matePiece === 'r' || matePiece === 'q')) {
            mateBackRank = true;
          }
          if (matePiece === 'n') mateSmothered = true;
        }
        break;
      }

      if (capturedPiece?.type === 'q') {
        capturedQueenWithoutLosingOwn = true;
      }

      // Check concrete tactical motifs on mover's first two moves
      if (i <= 2) {
        if (!hasFork && createsForkOrDoubleAttack(after, mv.to, mover)) hasFork = true;
        if (!hasPinSkewer && createsPinOrSkewer(after, mv.to, mover)) hasPinSkewer = true;
        if (!trappedCreated) {
          for (const row of after.board()) {
            for (const cell of row) {
              if (
                cell &&
                cell.color === opp &&
                cell.type !== 'p' &&
                cell.type !== 'k' &&
                after.isAttacked(cell.square, mover) &&
                isPieceTrapped(after, cell.square, opp)
              ) {
                trappedCreated = true;
                break;
              }
            }
            if (trappedCreated) break;
          }
        }
      }
      oppCapturedOnPrev = false;
    } else {
      if (posCount >= 2 && consecutiveChecks >= 2) repeatedWithChecks = true;
      oppCapturedOnPrev = !!capturedPiece;
      const diff = materialBalance(after, mover) - startMatDiff;
      if (diff < minMatDrop) minMatDrop = diff;
    }

    // Do not stop mid-check-chain on longer fragments
    if (i === horizon - 1 && horizon < moves.length && horizon < 24 && consecutiveChecks >= 2) {
      horizon = Math.min(moves.length, horizon + 2);
    }

    if (!isMover || i === horizon - 1) {
      endMatGain = materialBalance(after, mover) - startMatDiff;
      if (i <= 5) {
        earlyMatGain = endMatGain;
      }
    }
  }

  // From the initial position, only genuine short checkmate traps override opening_line
  if (isFromStartpos && matePly === null) {
    return 'opening_line';
  }

  // 1. Checkmates (highest priority — clear winning goal)
  if (matePly !== null) {
    if (mateBackRank) return 'back_rank_mate';
    if (mateSmothered) return 'smothered_mate';
    if (minMatDrop <= -3) return 'sacrifice_mate';
    if (maxConsecChecks >= 3) return 'king_hunt_mate';
    if (matePly === 1) return 'mate_in_1';
    if (matePly <= 3) return 'mate_in_2';
    return 'mate_sequence';
  }

  // 2. Saving / Drawing resources (stalemate, real perpetual repetition, or draw when down/equal)
  const endsInPerpetual = repeatedWithChecks && consecutiveChecks >= 2 && endMatGain <= 0;
  if (
    (stalemateSaving || threefoldDraw || drawEnd || endsInPerpetual) &&
    endMatGain <= 0 &&
    !hasPromotion
  ) {
    return 'draw_saving';
  }

  // 3. Promotions
  if (hasUnderpromotion) return 'underpromotion';
  if (hasPromotion) return 'promotion';

  // 4. Special tactical mechanisms
  if (firstIsEnPassant && endMatGain >= 1) return 'en_passant';
  if (hasIntermezzo && endMatGain >= 1) return 'intermezzo';
  if (hasDoubleCheck && endMatGain >= 1) return 'double_check';
  if (hasDiscoveredCheck && endMatGain >= 1) return 'discovered_attack';

  // 5. Concrete material-winning tactics
  if (minMatDrop <= -3 && endMatGain >= 1) return 'sacrifice_tactic';
  if (hasFork && endMatGain >= 2) return 'fork_double_attack';
  if (hasPinSkewer && endMatGain >= 2) return 'pin_skewer';
  if (firstCapTrapped || (trappedCreated && endMatGain >= 2)) return 'trapped_piece';
  if (firstCapUndef && firstCaptured && PIECE_VALUE[firstCaptured.type] >= 3 && endMatGain >= 2) {
    return 'hanging_piece';
  }
  if (endMatGain >= 7 || (capturedQueenWithoutLosingOwn && endMatGain >= 5)) return 'win_queen';
  if (firstIsQuiet && moves.length <= 8 && earlyMatGain >= 3) return 'quiet_move';
  if (endMatGain >= 3) return 'win_material';
  if (endMatGain === 2) return 'win_exchange';
  if (endMatGain === 1) return 'win_pawn';

  // 6. Quiet / strategic trap (e.g. trapping a low-mobility piece even if line stops before capture)
  if (trappedCreated) return 'trapped_piece';

  // 6b. Relentless non-repeating check attack (line stops at winning attack before mate)
  if (maxConsecChecks >= 3 && !startEndgame) return 'kingside_attack';

  // 7. Defensive precision
  if (startInCheck) return 'escape_check';
  if (ownHanging) return 'defense_counterplay';

  // 8. Opening repertoire lines
  if (isFromStartpos || (fullmove <= 10 && moves.length >= 4 && !startEndgame)) {
    return firstIsCastle ? 'king_safety_castle' : 'opening_line';
  }

  // 9. Endgames
  if (startEndgame) {
    if (npInfo.total === 0) return 'pawn_endgame';
    if (npInfo.rooks > 0 && npInfo.queens === 0) return 'rook_endgame';
    return 'endgame_technique';
  }

  // 10. Active middlegame / strategic plans
  if (maxConsecChecks >= 2) return 'kingside_attack';
  if (firstIsCastle) return 'king_safety_castle';
  if (firstIsPawnBreak || firstIsRook7th) return 'pawn_break';

  return 'positional_plan';
}

export interface PuzzleClassification {
  category: PuzzleCategory;
  prompt: BilingualPhrase;
}

export function classifyPuzzle(params: {
  rootGame: CustomPgnGame | undefined;
  startFen: string;
  boardMode: BoardModes;
  playerColor: 'white' | 'black';
}): PuzzleClassification {
  const { rootGame, startFen, boardMode, playerColor } = params;
  const playerSide: Color = playerColor === 'white' ? 'w' : 'b';

  const fallback = (category: PuzzleCategory = 'positional_plan'): PuzzleClassification => ({
    category,
    prompt: pickPromptPhrase(category, `${startFen}:${category}`),
  });

  const allMoves = rootGame?.moves ?? [];
  if (!allMoves.length) return fallback();

  // In flipped puzzles (opponent plays move 0 automatically), classify from the player's first move
  const skipFirst =
    boardMode === 'Puzzle' && allMoves.length > 1 && allMoves[0].turn !== playerSide;
  const effectiveMoves = skipFirst ? allMoves.slice(1) : allMoves;
  const effectiveStartFen = skipFirst ? allMoves[0].after : startFen;
  const mover: Color =
    boardMode === 'Study' ? getTurnFromFen(effectiveStartFen) : playerSide;

  try {
    const category = detectCategory(effectiveStartFen, effectiveMoves, mover);
    const seed = `${effectiveStartFen}|${effectiveMoves.slice(0, 4).map((m) => m.san).join(' ')}`;
    return {
      category,
      prompt: pickPromptPhrase(category, seed),
    };
  } catch {
    return fallback();
  }
}

export function buildPuzzlePrompt(params: {
  rootGame: CustomPgnGame | undefined;
  startFen: string;
  boardMode: BoardModes;
  playerColor: 'white' | 'black';
  currentTurn: Color;
}): PuzzlePrompt {
  const { rootGame, startFen, boardMode, playerColor, currentTurn } = params;
  const playerSide: Color = playerColor === 'white' ? 'w' : 'b';
  const activeSide: Color = boardMode === 'Study' ? currentTurn : playerSide;
  const { category, prompt } = classifyPuzzle({ rootGame, startFen, boardMode, playerColor });
  return {
    category,
    side: activeSide,
    sideLabel: SIDE_LABELS[activeSide],
    prompt,
  };
}

export function totalPromptPhraseCount(): number {
  return Object.values(PUZZLE_PROMPTS).reduce((sum, list) => sum + list.length, 0);
}
