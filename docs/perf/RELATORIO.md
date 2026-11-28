# Relatório de performance (novembro de 2026)

Medição da versão 1.7.1 (*baseline*) e das correções feitas a partir dela (*latest*). Como medir
de novo: [docs/testes.md](../testes.md). Os números saem de `npm run report` (`reports/summary.md`).

**Ambiente**: Windows 11, Chromium do Playwright, Node 26, Python 3.13 com `anki` 26.09.4.
Perfil *mobile* = CPU 4x mais lenta. Medianas de 5 execuções (baseline) e 7 (latest).
**Ruído**: duas medições do mesmo build variam até 20–30%; diferenças menores que isso não contam.

## O que foi encontrado

| # | Problema | Onde | Evidência |
|---|---|---|---|
| 1 | Cada cartão deixava para trás o app do cartão anterior: listeners (setas), timers, `ResizeObserver`, o DOM e a análise do Stockfish continuavam vivos | `src/main.ts` | 40 cartões: 4 007 listeners, 194 515 nós do DOM, 183 MB; tecla → de 24 para 180 ms |
| 2 | Um Stockfish novo a cada cartão analisado, e o anterior seguia rodando: o cache do worker ficava no módulo, que o Anki roda de novo a cada lado | `src/stores/engineStore.svelte.ts` | 8 workers após 40 cartões; 1ª linha no cartão seguinte: 1,5 s |
| 3 | A árvore de lances gerava o PGN da partida inteira (`chess.pgn()`) para cada lance, e os lances legais até duas vezes por lance; tudo através dos proxies do `$state` | `augmentPgn.ts`, `gameStore.svelte.ts` | Partida analisada: 2 982 ms em Node, 13,2 s no verso (mobile) |
| 4 | O importador fazia 1–2 buscas no campo PGN de toda a coleção por capítulo, na thread da interface | `anki_ops.find_existing` e chamadores | 64 capítulos em 25 mil notas: 1,19 s para listar, 0,86 s para atualizar |

Achado durante a medição: com o problema 1, o Stockfish do cartão anterior continuava analisando
(até `analysisTime`, 10 s) depois que o cartão saía da tela.

## O que foi corrigido

1. **Desmontar o cartão anterior** (`main.ts`): ao montar um cartão, o anterior, que já saiu da
   página, é desmontado pelo script e pelo Svelte que o montaram. Um app ainda na página não é tocado.
2. **Um Stockfish por sessão** (`engineStore`): o worker fica na página (`globalThis`, por versão do
   Stockfish), e não no módulo. Ao sair, o cartão solta os handlers do worker, para que o worker não
   o mantenha na memória. A análise sempre pede força total (`UCI_LimitStrength false`), porque um
   cartão de jogo contra o Stockfish pode ter saído com a força limitada.
3. **Árvore de lances** (`augmentPgn`): `history` passa a ser calculado quando é lido (só ao
   adicionar um lance na análise ou num jogo contra a IA), a partir dos lances anteriores e do FEN
   de início do cabeçalho; xeque-mate, afogamento e empate saem de uma única geração de lances. No
   `gameStore`, a árvore é aumentada antes de virar `$state`, e o mapa de lances guarda os proxies.
   Um teste de caracterização (impressão digital de todos os campos de todos os lances, `history`
   incluído) confirma que o resultado é idêntico ao de antes nos três PGNs de teste.
4. **`ExistingNotes`** (`anki_ops`): duas buscas para a lista toda de cartões, com o mesmo
   resultado de `find_existing` (comparado em 14 casos numa coleção real: id, maiúsculas,
   notas antigas sem id, curingas `_`/`*`, outros campos e tipos de nota). Usado na aba
   Estudos, na aba Partidas, na atualização de estudos e na importação.

## Resultados

### Sessão de revisão de 40 cartões (desktop)

| Medida | baseline | latest | Δ |
| --- | --- | --- | --- |
| Memória JS após o 40º cartão | 182,8 MB | 7,6 MB | −96% |
| Listeners de eventos após o 40º cartão | 4 007 | 108 | −97% |
| Nós do DOM após o 40º cartão | 194 515 | 3 626 | −98% |
| Workers do Stockfish após o 40º cartão | 8 | 1 | −88% |
| Tecla →, últimos 5 cartões | 179,5 ms | 14,1 ms | −92% |
| Frente, últimos 5 cartões | 563,4 ms | 64,7 ms | −89% |
| Verso, últimos 5 cartões | 417,4 ms | 79,1 ms | −81% |

### Cartões e Stockfish

| Medida | desktop: baseline → latest | mobile: baseline → latest |
| --- | --- | --- |
| Verso da partida analisada (52 variantes) | 2 231 → 228 ms (−90%) | 13 205 → 1 207 ms (−91%) |
| Frente do cartão seguinte (revisão do Chess.com) | 265 → 76 ms (−71%) | 1 480 → 450 ms (−70%) |
| Verso do cartão seguinte: bloqueio da página | 194 → 24 ms (−88%) | 1 522 → 376 ms (−75%) |
| 1ª linha da análise no cartão seguinte | 1 525 → 20 ms (−99%) | 1 302 → 87 ms (−93%) |
| Frente do 1º cartão (puzzle) | 165 → 146 ms (dentro do ruído) | 915 → 686 ms (−25%, no limite do ruído) |

### Árvore de lances em Node (antes e depois no mesmo processo, 20 iterações)

| PGN | antes | depois |
| --- | --- | --- |
| Revisão do Chess.com | 206,7 ms | 27,6 ms (7,5x) |
| Partida analisada pelo Lichess | 2 982 ms | 125,6 ms (23,7x) |

### Add-on (coleção de 20 mil notas de xadrez e 5 mil outras)

| Operação | baseline | latest | Δ |
| --- | --- | --- | --- |
| Status dos 64 capítulos de um estudo (aba Estudos) | 1 185,6 ms | 189,9 ms | −84% |
| Atualizar um estudo já importado | 859,1 ms | 175,7 ms | −80% |

### Testes

| Suíte | Resultado | Cobertura |
| --- | --- | --- |
| Unitários do card (Vitest) | 55 passaram | 22% das linhas de `src/utils` e `src/stores` |
| Unitários do add-on (pytest, com `anki`) | 198 passaram | 34% (os diálogos Qt não têm testes) |
| End-to-end do card (Playwright, Chromium) | 168 passaram, 1 ignorado | – |
| Performance do card (Playwright) | 7 cenários passaram | – |

## Decisões tomadas pelos números

- **Os temas de peças continuam embutidos no script.** São 67% dos 1 444 KB do script (34 temas
  em webp). Um build com só dois temas (593 KB) não abriu os cartões mais rápido: a diferença
  ficou dentro do ruído, menor que a de duas medições do mesmo build. O V8 guarda o código
  compilado entre os cartões, e o perfil de CPU do 1º cartão mostra o custo no layout inicial
  (o chessground mede o tabuleiro), não no script. O orçamento de tamanho (`bundle-report.ts
  --check`, no CI) passou a ser o tamanho atual com margem, para pegar crescimento.
- **O índice do add-on não foi além de duas buscas.** Os ~180 ms restantes são uma passada pelas
  notas com PGN (regex, SQL e as duas buscas), não importa quantos capítulos o estudo tenha.

## Próximos passos possíveis

1. **Layout do 1º cartão no celular** (~190 ms de 1,4 s no perfil): o chessground mede o
   tabuleiro (`getBoundingClientRect`) durante a montagem, o que força o layout do cartão
   inteiro. Vale estudar se a medida pode esperar o primeiro quadro.
2. **Tamanho da mídia**: o script (1,4 MB) e o Stockfish asm.js (10 MB) pesam na sincronização
   e no armazenamento, não na velocidade. Temas de peças em arquivos `_pieces-<tema>.webp`
   reduziriam o script em ~60%.
3. **Medir em aparelhos reais**: AnkiDroid (`chrome://inspect`) e Anki desktop
   (`QTWEBENGINE_REMOTE_DEBUGGING`), com os marks `ankichess:*`.
4. **Firefox e WebKit**: a suíte end-to-end completa roda no CI; localmente só o Chromium estava
   instalado.
