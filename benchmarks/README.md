# Benchmarks

A benchmark measures whether a SAGE change helps, with real model runs. Each study has its own folder with a README, the harness and the graded results. Routing replays and the manual model-run protocol live in [evals](../evals/README.md).

| Study | Date | Question | Finding |
| --- | --- | --- | --- |
| [Claude Code with and without SAGE](claude-code-on-off/README.md) | 2026-12-17 | Does SAGE change what Claude Code on Opus produces, and at what cost? | Same correctness. SAGE enforced commit and nf-core conventions for about 29% more cost. Context7 became an opt-in. |

## Adding a study

Create `benchmarks/<study>/` with a README that states the question, setup, results, limits and spend.

- Compare arms on the same tasks, model and settings. Alternate arm order and confirm each run's arm from its own output.
- Grade with commands the model cannot see. Before spending usage, check that every grader fails the untouched setup and passes a reference solution.
- Print the number of runs and the spending cap, and start only with an explicit flag such as `--yes`.
- Commit graded result rows without local paths or private data. Keep raw transcripts out of the repository.
- Report null results and limits alongside the gains.
