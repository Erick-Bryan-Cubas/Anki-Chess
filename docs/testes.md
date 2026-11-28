# Testes e medição de performance

## Estrutura

```
tests/
  unit/        Vitest: lógica do card em Node (PGN, árvore de lances, xadrez, estruturas)
  e2e/         Playwright: o card no navegador, servido pelo Vite (npm run dev)
  perf/        Playwright: performance do build de produção num revisor que imita o do Anki
    harness/   revisor de mentira (reviewer.html/js) e o servidor da mídia do card
  bench/       Vitest bench: micro-benchmarks do que o card faz com o PGN
  fixtures/    PGNs compartilhados por unit e e2e
addon/tests/
  test_*.py    pytest: o add-on (com stand-ins de anki/aqt)
  test_existing_notes.py   contra uma coleção real (precisa do pacote anki)
  perf/        pytest-benchmark contra uma coleção real de 25 mil notas
scripts/test/
  addon.ts          roda o pytest com o .venv (unit ou perf)
  bundle-report.ts  tamanho da mídia do card e orçamento do script
  report.ts         junta tudo em reports/summary.md, comparando com o baseline
```

Tudo o que os testes geram vai para `reports/` (fora do git).

## Comandos

| Comando | O que faz | Relatório |
|---|---|---|
| `npm run test:unit` | testes unitários do card | `reports/unit/junit.xml` |
| `npm run test:unit:coverage` | idem, com cobertura | `reports/unit/coverage/index.html` |
| `npm run test:web` | end-to-end do card (todos os navegadores do `playwright.config.ts`) | `reports/e2e/html/index.html` |
| `npm run test:addon` | testes do add-on (Python do PATH) | – |
| `npm run test:addon:report` | idem, com o `.venv`, JUnit e cobertura | `reports/addon/coverage/index.html` |
| `npm run test:addon:perf` | benchmarks do add-on numa coleção real | `reports/addon/benchmark-<label>.json` |
| `npm run test:bench` | micro-benchmarks do PGN | `reports/bench/*.json` |
| `npm run test:perf` | build do card + cenários de performance | `reports/perf/raw/<label>/` |
| `npm run report:bundle` | build com o treemap do script e os tamanhos | `reports/bundle/treemap.html` |
| `npm run report` | página com todos os resultados, baseline × atual | `reports/summary.md` |
| `npm run test:all` | unitários (card e add-on) e end-to-end | – |

`PERF_LABEL` dá nome a uma medição (padrão `latest`); `report` compara `baseline` com `latest`, ou os
nomes passados: `npx tsx scripts/test/report.ts antes depois`. Para comparar uma mudança, meça com
`PERF_LABEL=baseline` antes e de novo depois.

Outras variáveis: `PERF_RUNS` (execuções por cenário, 5), `PERF_SESSION_CARDS` (cartões da
sessão, 40), `PERF_CHESS_NOTES` e `PERF_OTHER_NOTES` (tamanho da coleção do add-on, 20 000 e 5 000).

## Preparar o ambiente

```sh
npm ci
npx playwright install chromium          # firefox e webkit para a suíte completa
uv venv .venv
uv pip install --python .venv anki pytest pytest-benchmark pytest-cov
```

Sem o pacote `anki`, os testes contra a coleção real são ignorados (o CI instala o pacote).

## O que os cenários de performance medem

O Anki desktop mantém a mesma página durante toda a revisão e roda de novo o script do card a cada
lado de cada cartão. O revisor de `tests/perf/harness` faz o mesmo: troca o HTML de `#qa` e
recria os `<script>`, na ordem, como o `ts/reviewer` do Anki.

- **Abrir cartões**: frente e verso do 1º cartão e do seguinte; tempo até o tabuleiro, até a
  página ficar livre e o bloqueio da thread principal (tarefas acima de 50 ms).
- **Stockfish**: inicialização e tempo até a 1ª linha da análise, no 1º cartão e no seguinte.
- **Partida grande**: verso de uma partida analisada pelo Lichess (52 variantes) e o próximo lance.
- **Sessão**: 40 cartões seguidos, com memória, nós do DOM, listeners e workers depois de cada 10.
  O teste falha se os cartões anteriores deixarem algo para trás.

Dois perfis de CPU: *desktop* (sem limite) e *mobile* (4x mais lenta, como no DevTools).

**Ruído**: duas medições do mesmo build variam até 20–30% (mais no perfil mobile). Só conte com
diferenças maiores que isso, ou aumente `PERF_RUNS`.

## Medir no Anki de verdade

O card marca as etapas com a User Timing API (`ankichess:mount-start`, `mount-end`,
`board-ready`, `engine-boot`, `engine-ready`, `engine-first-line`), que aparecem na aba
Performance do DevTools.

- **Anki desktop**: abra o Anki com `QTWEBENGINE_REMOTE_DEBUGGING=8080` e acesse
  `http://localhost:8080` no Chrome. No console: `performance.getEntriesByType('mark')`.
- **AnkiDroid**: ative a depuração do WebView nas configurações do AnkiDroid (opções avançadas
  ou de desenvolvedor, conforme a versão) e abra `chrome://inspect` no computador, com o
  celular conectado por USB.
- **Add-on**: `cProfile` funciona no Python do próprio Anki (console de depuração,
  Ctrl+Shift+;); o arquivo `.prof` pode ser aberto fora dele com o `snakeviz`.
