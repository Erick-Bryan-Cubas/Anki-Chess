// The add-on's tests with the project's Python environment: .venv when there is one
// (uv venv .venv && uv pip install anki pytest pytest-benchmark pytest-cov), else the
// python on the PATH.
//   unit: addon/tests, with reports/addon/junit.xml (and coverage when pytest-cov is there)
//   perf: addon/tests/perf against a real collection, reports/addon/benchmark-<PERF_LABEL>.json
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';

const ROOT = path.resolve(import.meta.dirname, '../..');
const LABEL = process.env.PERF_LABEL ?? 'latest';
const [mode = 'unit', ...extra] = process.argv.slice(2);
const venv = [
  path.join(ROOT, '.venv/Scripts/python.exe'),
  path.join(ROOT, '.venv/bin/python'),
].find((p) => fs.existsSync(p));
const python = venv ?? 'python';
const has = (module: string) =>
  spawnSync(python, ['-c', `import ${module}`], { cwd: ROOT }).status === 0;

fs.mkdirSync(path.join(ROOT, 'reports/addon'), { recursive: true });
const args =
  mode === 'perf'
    ? [
        'addon/tests/perf',
        '-m',
        'perf',
        '--benchmark-min-rounds=5',
        '--benchmark-columns=min,median,mean,max,rounds',
        `--benchmark-json=reports/addon/benchmark-${LABEL}.json`,
      ]
    : [
        'addon/tests',
        '--junitxml=reports/addon/junit.xml',
        ...(has('pytest_cov')
          ? [
              '--cov=addon/lichess_study_importer',
              '--cov-report=term:skip-covered',
              '--cov-report=html:reports/addon/coverage',
              '--cov-report=json:reports/addon/coverage.json',
            ]
          : []),
      ];
const run = spawnSync(python, ['-m', 'pytest', '-p', 'no:cacheprovider', ...args, ...extra], {
  cwd: ROOT,
  stdio: 'inherit',
});
process.exit(run.status ?? 1);
