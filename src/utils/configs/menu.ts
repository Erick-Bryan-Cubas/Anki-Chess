import IconDevBoard from '~icons/material-symbols/developer-board-sharp';
import IconKidStar from '~icons/material-symbols/kid-star-sharp';
import IconSave from '~icons/material-symbols/save-sharp';
import IconCopy from '~icons/material-symbols/content-copy-sharp';
import IconChessKnight from '~icons/material-symbols/chess-knight';
import IconBackgroundGridSmall from '~icons/material-symbols/background-grid-small';
import IconBugReport from '~icons/material-symbols/bug-report';
import IconDelete from '~icons/material-symbols/delete';
import IconRobot from '~icons/material-symbols/robot-2';
import IconInfo from '~icons/material-symbols/info';
import IconPalette from '~icons/material-symbols/palette-sharp';

import { availableBoardThemes, boardThemes, selectBoardTheme } from '$stores/boardThemes.svelte';
import { uiText } from '$utils/configs/language';
import { pieceSprites } from '$utils/toolkit/pieceSprites';

import { userConfig } from '$stores/userConfig.svelte';
import type { GameStore } from '$stores/gameStore.svelte';
import type { UserConfigOpts } from '$Types/UserConfig';
import type { MenuItem } from '$components/uiUtility/Dropdown.svelte';

const boardThemeNames: Record<string, [string, string]> = {
  wood: ['Wood', 'Madeira'],
  sepia: ['Sepia', 'Sépia'],
  green: ['Green', 'Verde'],
  blue: ['Blue', 'Azul'],
  ocean: ['Ocean', 'Oceano'],
  mono: ['Mono', 'Monocromático'],
  gruvbox: ['Gruvbox', 'Gruvbox'],
  nord: ['Nord', 'Nord'],
  catppuccin: ['Catppuccin', 'Catppuccin'],
  dracula: ['Dracula', 'Dracula'],
};

type BooleanKeys<T> = {
  [K in keyof T]: T[K] extends boolean ? K : never;
}[keyof T];

function setConfigBoolean(key: BooleanKeys<UserConfigOpts>) {
  userConfig.opts[key] = !userConfig.opts[key];
}

export function getMenuData(
  setHelpOpen: (val: boolean) => void,
  gameStore?: GameStore,
): MenuItem[] {
  return [
    {
      id: 'stockfish',
      label: 'Stockfish',
      icon: IconDevBoard,
      children: [
        {
          type: 'number',
          label: uiText('Thinking Time (s)', 'Tempo de análise (s)'),
          tooltip: uiText('Default Thinking time for analysis', 'Tempo padrão que o Stockfish usa para analisar a posição.'),
          min: 1,
          max: 300,
          value: userConfig.opts.analysisTime,
          onChange: (val: number) => (userConfig.opts.analysisTime = val),
        },
        {
          type: 'number',
          label: uiText('Engine Lines', 'Linhas de análise'),
          tooltip: uiText('How many lines Stockfish shows when analysing', 'Quantidade de variantes que o Stockfish exibe durante a análise.'),
          min: 1,
          max: 5,
          value: userConfig.opts.analysisLines,
          onChange: (val: number) => (userConfig.opts.analysisLines = val),
        },
      ],
    },
    {
      id: 'board',
      label: uiText('Board', 'Tabuleiro'),
      icon: IconBackgroundGridSmall,
      children: [
        {
          type: 'toggle',
          label: uiText('Single Click Move', 'Mover com um clique'),
          tooltip: uiText(
            'If enabled, clicking on destination with only one valid move will make that move.',
            'Quando apenas um lance legal leva à casa clicada, executa esse lance.',
          ),
          checked: userConfig.opts.singleClickMove,
          onToggle: () => setConfigBoolean('singleClickMove'),
        },
        {
          type: 'toggle',
          label: uiText('Show Legal Moves', 'Mostrar lances legais'),
          tooltip: uiText('Show legal moves for selected piece', 'Mostra as casas para as quais a peça selecionada pode se mover.'),
          checked: userConfig.opts.showDests,
          onToggle: () => setConfigBoolean('showDests'),
        },
        {
          type: 'number',
          label: uiText('Animation Time (ms)', 'Duração da animação (ms)'),
          tooltip: uiText('Set time for piece movement animations', 'Define a duração da animação ao mover uma peça.'),
          min: 100,
          max: 1000,
          step: 100,
          value: userConfig.opts.animationTime,
          onChange: (val: number) => (userConfig.opts.animationTime = val),
        },
        {
          type: 'number',
          label: uiText('Board Size (px)', 'Tamanho do tabuleiro (px)'),
          tooltip: uiText(
            'Maximum board size. The board always stays square and never grows past the screen, so phones in portrait are not affected',
            'Tamanho máximo do tabuleiro. Ele continua quadrado e se ajusta ao espaço disponível na tela.',
          ),
          min: 400,
          max: 1200,
          step: 50,
          value: userConfig.opts.boardSize,
          onChange: (val: number) => (userConfig.opts.boardSize = val),
        },
        {
          type: 'toggle',
          label: uiText('Player Bars', 'Barras dos jogadores'),
          tooltip: uiText(
            'Show the players above and below the board, as on Lichess: title, name (NN when the PGN has none), rating, the result (on the back, so puzzles are not given away), and the pieces each side has more of with its points ahead. The material is counted from the pieces on the board, so it also works for puzzles.',
            'Mostra os dados dos jogadores e a vantagem material acima e abaixo do tabuleiro. O nome aparece como NN quando o PGN não o informa. O resultado aparece no verso durante a revisão.',
          ),
          checked: userConfig.opts.playerBars,
          onToggle: () => setConfigBoolean('playerBars'),
        },
      ],
    },
    {
      id: 'puzzle',
      label: uiText('Puzzle', 'Exercícios'),
      icon: IconChessKnight,
      children: [
        {
          type: 'toggle',
          label: uiText('Accept Variations', 'Aceitar variantes'),
          tooltip: uiText(
            'Allows pgn variations for puzzle solution. Note: If this is enabled, you can mark a move as a mistake/blunder (?, ??, ?!) to mark a line as a mistake when played.',
            'Aceita variantes do PGN como solução. Lances marcados com ?, ?? ou ?! contam como erro.',
          ),
          checked: userConfig.opts.acceptVariations,
          onToggle: () => setConfigBoolean('acceptVariations'),
        },
        {
          type: 'toggle',
          label: uiText('Disable Arrows', 'Ocultar setas de variantes'),
          tooltip: uiText('Disables alternate line arrows for Puzzle mode.', 'Oculta as setas que indicam variantes durante o exercício.'),
          checked: userConfig.opts.disableArrows,
          onToggle: () => setConfigBoolean('disableArrows'),
        },
        {
          type: 'toggle',
          label: uiText('Hints', 'Dicas'),
          tooltip: uiText(
            'Press H or use the hint button. A hint marks the piece, shows the move, or plays it. A solved puzzle with hints is marked as assisted.',
            'Pressione H ou use o botão Dica. A primeira dica indica a peça, a segunda mostra o lance e a terceira joga por você. Ao resolver com dicas, o resultado indica que houve ajuda.',
          ),
          checked: userConfig.opts.hints,
          onToggle: () => setConfigBoolean('hints'),
        },
        {
          type: 'toggle',
          label: uiText('Show Refutation', 'Mostrar refutação'),
          tooltip: uiText(
            "After a wrong move, briefly shows the reply that punishes it (the PGN's variation when there is one, else Stockfish's), then takes the move back.",
            'Após um erro, mostra por alguns instantes a resposta que pune o lance e depois desfaz a jogada. Usa a variante do PGN, se houver, ou a resposta do Stockfish.',
          ),
          checked: userConfig.opts.refutation,
          onToggle: () => setConfigBoolean('refutation'),
        },
        {
          type: 'toggle',
          label: uiText('Show Eval on Front', 'Mostrar avaliação na frente'),
          tooltip: uiText(
            "While solving, the board's border is Stockfish's eval bar, as on the back. It shows no arrows or lines, so it doesn't give the move away. Stockfish runs on each position, which takes some battery on a phone. Not with Random Orientation, which hides the side.",
            'Mostra a avaliação do Stockfish na borda durante o exercício, sem revelar os melhores lances. A análise de cada posição consome bateria em dispositivos móveis. Disponível com a orientação aleatória desativada.',
          ),
          checked: userConfig.opts.frontEval,
          onToggle: () => setConfigBoolean('frontEval'),
        },
        {
          type: 'toggle',
          label: uiText('Stockfish Button on Front', 'Botão do Stockfish na frente'),
          tooltip: uiText(
            "While solving, a Stockfish button next to the hint turns the eval bar (Show Eval on Front) on or off, without opening this menu.",
            'Adiciona um botão ao lado de Dica para ligar ou desligar a barra de avaliação durante o exercício.',
          ),
          checked: userConfig.opts.frontEvalButton,
          onToggle: () => setConfigBoolean('frontEvalButton'),
        },
        {
          type: 'separator',
        },
        {
          type: 'toggle',
          label: uiText('Limit mistakes per card', 'Limitar erros por cartão'),
          tooltip: uiText(
            'Count wrong moves across the whole puzzle.',
            'Conta os lances incorretos durante todo o exercício.',
          ),
          checked: userConfig.opts.limitErrorsPerCard,
          onToggle: () => setConfigBoolean('limitErrorsPerCard'),
        },
        userConfig.opts.limitErrorsPerCard && {
          type: 'number',
          label: uiText('Allowed mistakes per card', 'Erros permitidos por cartão'),
          tooltip: uiText(
            'Once this total is exceeded, mark the card for repeat. Set to 0 for no wrong moves.',
            'Se passar do total, a revisão sugere repetir. Com 0, o primeiro erro já indica repetição.',
          ),
          min: 0,
          max: 99,
          value: userConfig.opts.errorsPerCard,
          onChange: (value: number) => (userConfig.opts.errorsPerCard = Math.trunc(value)),
          indent: true,
        },
        !userConfig.opts.limitErrorsPerCard && {
          type: 'number',
          label: uiText('Handicap', 'Erros permitidos por lance'),
          tooltip: uiText(
            'Number of allowed mistakes before auto playing',
            'Ao ultrapassar este limite no mesmo lance, o AnkiChess joga a resposta no tabuleiro.',
          ),
          min: 0,
          max: 10,
          value: userConfig.opts.handicap,
          onChange: (val: number) => (userConfig.opts.handicap = val),
        },
        !userConfig.opts.limitErrorsPerCard && {
          type: 'toggle',
          label: uiText('Strict Scoring', 'Pontuação estrita'),
          tooltip: uiText(
            'Always mark fail when solved if any mistake is made (despite handicap value), or timer runs out',
            'Marca o exercício como incorreto se houver qualquer erro ou se o tempo acabar.',
          ),
          checked: userConfig.opts.strictScoring,
          onToggle: () => setConfigBoolean('strictScoring'),
        },
        {
          type: 'separator',
        },
        {
          type: 'number',
          label: uiText('Timer (s)', 'Cronômetro (s)'),
          tooltip: uiText('Initial time for Puzzle. set to 0 to disable', 'Tempo inicial para resolver o exercício. Use 0 para desativar o cronômetro.'),
          min: 0,
          max: 600,
          value: userConfig.opts.timer / 1000,
          onChange: (val: number) => (userConfig.opts.timer = val * 1000),
        },
        userConfig.opts.timer && {
          type: 'number',
          label: uiText('Increment (s)', 'Incremento (s)'),
          tooltip: uiText('Add time with each correct move', 'Tempo acrescentado a cada lance correto.'),
          min: 0,
          max: 60,
          value: userConfig.opts.increment / 1000,
          onChange: (val: number) => (userConfig.opts.increment = val * 1000),
          indent: true,
        },
        userConfig.opts.timer && {
          type: 'toggle',
          label: uiText('Digital Clock', 'Relógio digital'),
          tooltip: uiText(
            "Shows the time left as minutes and seconds with a chess clock, in the bottom player bar (or next to the card's tools without the bars), instead of on the board's border.",
            'Mostra o tempo restante em minutos e segundos na barra inferior do jogador ou ao lado dos controles do cartão.',
          ),
          checked: userConfig.opts.timerClock,
          onToggle: () => setConfigBoolean('timerClock'),
          indent: true,
        },
      ],
    },
    {
      id: 'ai',
      label: uiText('AI Settings', 'Configurações da IA'),
      icon: IconRobot,
      children: [
        {
          type: 'number',
          label: uiText('AI Move Time (s)', 'Tempo por lance da IA (s)'),
          tooltip: uiText(
            'Default move time time for stockfish AI. Note on weaker harware, setting too low will result in weaker than intended play. (Min 0.3, max 5)',
            'Tempo que o Stockfish tem para escolher cada lance. Tempos muito curtos podem enfraquecer o jogo em aparelhos mais lentos. Use de 0,3 a 5 segundos.',
          ),
          min: 0.3,
          max: 5,
          step: 0.1,
          value: userConfig.opts.aiMoveTime,
          onChange: (val: number) => (userConfig.opts.aiMoveTime = Math.round(val * 10) / 10),
        },
        {
          type: 'number',
          label: uiText('AI Elo', 'Força da IA (Elo)'),
          tooltip: uiText(
            'Default UCI_Elo target for stockfish AI. (Min 1320, max 3190)',
            'Força de jogo desejada para o Stockfish, de 1320 a 3190 pontos Elo.',
          ),
          min: 1320,
          max: 3190,
          step: 100,
          value: userConfig.opts.aiElo,
          onChange: (val: number) => (userConfig.opts.aiElo = val),
        },
        {
          type: 'separator',
        },
        {
          type: 'toggle',
          label: uiText('Show Eval', 'Mostrar avaliação'),
          tooltip: uiText('Toggle whether to show AI evaluation for AI mode.', 'Exibe a avaliação da posição ao jogar contra a IA.'),
          checked: userConfig.opts.aiEval,
          onToggle: () => setConfigBoolean('aiEval'),
        },
      ],
    },
    {
      id: 'template',
      label: uiText('Template', 'Modelo de cartão'),
      icon: IconKidStar,
      children: [
        {
          type: 'toggle',
          label: uiText('User Text on Front', 'Texto na frente'),
          tooltip: uiText('Show textField on front side of note', 'Mostra o texto do campo textField na frente do cartão.'),
          checked: userConfig.opts.frontText,
          onToggle: () => setConfigBoolean('frontText'),
        },
        {
          type: 'toggle',
          label: uiText('Comments on Front', 'Comentários na frente'),
          tooltip: uiText(
            'Show PGN comments while solving: the intro comment, comments of played moves, and the comment of a wrong move when it matches a commented variation. Useful for Lichess gamebook studies.',
            'Durante o exercício, mostra o comentário inicial do PGN, os comentários dos lances jogados e os de variantes anotadas que correspondam a um lance incorreto. Útil para estudos interativos do Lichess.',
          ),
          checked: userConfig.opts.frontComments,
          onToggle: () => setConfigBoolean('frontComments'),
        },
        {
          type: 'separator',
        },
        {
          type: 'toggle',
          label: uiText('Play Both Sides', 'Jogar com os dois lados'),
          tooltip: uiText(
            'Enables "Study" mode which disables auto response and requires user to play both sides of PGN. Useful for learning games.',
            'Ativa o modo Estudo. Você joga os lances dos dois lados em vez de receber uma resposta automática.',
          ),
          checked: userConfig.opts.playBothSides,
          onToggle: () => setConfigBoolean('playBothSides'),
        },
        {
          type: 'toggle',
          label: uiText('Opponent Moves First', 'Adversário joga primeiro'),
          tooltip: uiText(
            "Plays the PGN's first move for the opponent, and you solve from the second (as in Lichess puzzles). Off, you solve from the first move.",
            'Joga o primeiro lance do PGN pelo adversário. Você começa a resolver a partir do segundo lance, como nos exercícios do Lichess. Com a opção desativada, você joga desde o primeiro lance.',
          ),
          checked: userConfig.opts.flipBoard,
          onToggle: () => setConfigBoolean('flipBoard'),
        },
        {
          type: 'toggle',
          label: uiText('Mirror', 'Espelhar posição'),
          tooltip: uiText(
            'Randomises orientation and colour for PGNs with no castle rights',
            'Varia aleatoriamente a orientação e as cores em posições do PGN sem direito a roque.',
          ),
          checked: userConfig.opts.mirror,
          onToggle: () => setConfigBoolean('mirror'),
        },
        {
          type: 'toggle',
          label: uiText('Random Orientation', 'Orientação aleatória'),
          tooltip: uiText(
            'Randomises orientation, and greys border to prevent knowing which colour has the solution for puzzle.',
            'Sorteia a orientação do tabuleiro e usa uma borda cinza para ocultar a cor que tem a solução.',
          ),
          checked: userConfig.opts.randomOrientation,
          onToggle: () => setConfigBoolean('randomOrientation'),
        },
        {
          type: 'separator',
        },
        {
          type: 'toggle',
          label: uiText('Auto Advance', 'Mostrar resposta automaticamente'),
          tooltip: uiText(
            'Uses anki API to automatically show answer when puzzle is solved. Note: Does not work on anki mobile.',
            'Vira o cartão no Anki quando o exercício é resolvido. Indisponível no AnkiMobile.',
          ),
          checked: userConfig.opts.autoAdvance,
          onToggle: () => setConfigBoolean('autoAdvance'),
        },
        userConfig.opts.autoAdvance &&
          userConfig.opts.timer && {
            type: 'toggle',
            label: uiText('Timer Advance', 'Mostrar resposta ao fim do tempo'),
            tooltip: uiText('Flip card when timer runs out', 'Vira o cartão quando o cronômetro chega a zero.'),
            checked: userConfig.opts.timerAdvance,
            onToggle: () => setConfigBoolean('timerAdvance'),
            indent: true,
          },
        {
          type: 'toggle',
          label: uiText('Save Position', 'Manter a posição ao virar'),
          tooltip: uiText(
            'Disable this if you want The Backside Viewer to load form the start position instead of the last play move in the Front Side.',
            'O verso abre na última posição jogada na frente. Desative para abrir na posição inicial.',
          ),
          checked: userConfig.opts.storePgnPath,
          onToggle: () => setConfigBoolean('storePgnPath'),
        },
        {
          type: 'separator',
        },
        {
          type: 'toggle',
          label: uiText('Mute Audio', 'Silenciar sons'),
          checked: userConfig.opts.muteAudio,
          onToggle: () => setConfigBoolean('muteAudio'),
        },
      ],
    },
    {
      id: 'appearance',
      label: uiText('Appearance', 'Aparência'),
      icon: IconPalette,
      children: [
        {
          type: 'toggle',
          label: uiText('Light Mode', 'Modo claro'),
          checked: userConfig.opts.lightMode,
          onToggle: () => setConfigBoolean('lightMode'),
        },
        {
          type: 'select',
          label: uiText('Board Theme', 'Tema do tabuleiro'),
          value: userConfig.opts.boardTheme,
          onChange: (name: string) => selectBoardTheme(userConfig.opts, name),
          options: [
            ...Object.entries(availableBoardThemes(userConfig.opts)).map(([key, colors]) => ({
              label: Object.hasOwn(boardThemeNames, key) ? uiText(...boardThemeNames[key]) : key,
              value: key,
              color1: colors.light,
              color2: colors.dark,
            })),
            { type: 'separator' },
            {
              type: 'action',
              label: uiText('Create board theme…', 'Criar tema de tabuleiro…'),
              action: () => (boardThemes.editorOpen = true),
            },
          ],
        },
        {
          type: 'select',
          label: uiText('Piece Theme', 'Tema das peças'),
          value: userConfig.opts.pieceTheme,
          onChange: (val: string) => (userConfig.opts.pieceTheme = val),
          options: Object.keys(pieceSprites).map((theme) => ({
            label: theme,
            value: theme,
            sprite: pieceSprites[theme], // Pass the sprite instead of icon
          })),
        },
      ],
    },

    // Developer tools
    ...(import.meta.env.DEV && gameStore
      ? [
          {
            label: 'Dev Tools',
            icon: IconBugReport,
            tooltip: '...dev shite',
            children: [
              {
                type: 'action',
                label: 'Simulate Layout Shift (100px)',
                icon: IconBackgroundGridSmall,
                action: () => {
                  const spacer = document.createElement('div');
                  spacer.style.height = '100px';
                  spacer.style.background = 'rgba(255, 0, 0, 0.2)';
                  spacer.textContent = 'DEV SPACER';
                  document.body.prepend(spacer);
                  console.log('Layout Shift Simulated.');
                },
              },
              {
                type: 'action',
                label: 'Test TemplateConfig UI',
                icon: IconDevBoard,
                action: () => {
                  window.dispatchEvent(new CustomEvent('dev:toggleTemplateConfig'));
                },
              },
              {
                type: 'action',
                icon: IconDelete,
                label: 'Clear sessionStorage',
                action: () => sessionStorage.clear(),
              },
              {
                type: 'action',
                label: 'log gameStore.cg',
                action: () => console.log(gameStore.cg),
              },
              {
                type: 'action',
                label: 'cg.stop',
                action: () => gameStore.cg?.newPiece({ role: 'pawn', color: 'black' }, 'h8'),
              },
              {
                type: 'select',
                label: 'Board Mode',
                options: ['Viewer', 'Puzzle', 'AI', 'Study'],
                value: gameStore.boardMode,
                onChange: (val: any) => {
                  // Ping the Svelte App directly (Desktop / iOS / Dev)
                  if ((window as any).updateChessMode) {
                    (window as any).updateChessMode(val);
                  }

                  // Update the DOM attribute to keep everything perfectly in sync
                  const rootEl = document.getElementById('chessRs-root');
                  if (rootEl) {
                    rootEl.setAttribute('data-boardMode', val);
                  }
                },
              },
              {
                type: 'action',
                icon: IconCopy,
                label: 'Paste PGN',
                action: () => {
                  const newPgn = prompt('Paste new PGN string:');
                  if (newPgn && (window as any).updateRawPgn) {
                    (window as any).updateRawPgn(newPgn);
                  }
                },
              },
            ],
          } as MenuItem,
        ]
      : []),
    {
      type: 'action',
      icon: IconInfo,
      label: uiText('Help Menu', 'Ajuda'),
      action: () => {
        setHelpOpen(true);
      },
    },
    // Save/Copy button
    ...getSaveMenuItemData(),
  ].filter((item): item is MenuItem => !!item);
}

function getSaveMenuItemData(): MenuItem[] {
  const canSave = userConfig.hasAddon || userConfig.isAnkiConnect;
  if (canSave) {
    return [
      {
        type: 'separator',
      },
      {
        type: 'action',
        disabled: !userConfig.saveDue,
        tooltip: uiText(
          'Save these settings to the current Anki card template.',
          'Salva estas configurações no modelo de cartão atual do Anki.',
        ),
        label: uiText('Save Config', 'Salvar configurações'),
        icon: IconSave,
        danger: userConfig.saveDue,
        action: () => userConfig.save(),
      },
    ];
  } else if (window.CARD_CONFIG) {
    // Fallback for Mobile/Web/No-Addon
    return [
      {
        type: 'separator',
      },
      {
        type: 'action',
        tooltip: uiText(
          'Copy the HTML for the Front Template, including the current settings.',
          'Copia o HTML do modelo da frente com as configurações atuais.',
        ),
        label: uiText('Copy Config', 'Copiar configurações'),
        icon: IconCopy,
        danger: userConfig.saveDue,
        action: () => userConfig.save(),
      },
    ];
  }
  return [];
}
