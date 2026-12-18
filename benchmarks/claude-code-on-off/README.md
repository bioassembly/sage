# Claude Code with and without SAGE

Does SAGE change what Claude Code produces, and what does it cost? Four tasks ran in Claude Code with SAGE installed and with SAGE switched off. A hidden command graded every run.

**Finding:** SAGE did not change correctness. Both arms solved every task. SAGE changed conventions: Conventional Commits subjects in 5 of 5 runs against 0 of 5, and the current nf-core version reporting in every Nextflow run. SAGE runs cost about 29% more. Context7 was the largest avoidable cost, so the Claude Code profile now makes it an opt-in.

## Setup

The study ran on 2026-12-17 with Claude Code 2.1.351 and `claude-opus-5-5` at `xhigh` effort. SAGE was at `1758c6f`, when the Claude Code profile still enabled Context7 by default.

- **On:** the installed SAGE: the `sage@skills-dir` plugin with routing hooks, Context7 and language servers, the startup skills and the `CLAUDE.md` guidance block.
- **Off:** the same Claude Code with session settings that disable the plugin, turn off SAGE skills and exclude the global `CLAUDE.md`. [`run.py`](run.py) builds these settings. Every other plugin, connector and setting stayed the same.

Each run used headless `claude -p` in a fresh scratch directory, with `acceptEdits` and an allowlist of native tools. The init event of every run confirmed its arm. Arms alternated, four runs at a time, with five runs per case and arm. One Nextflow run was stopped before grading, which leaves 39 runs.

| Case | Task | Hidden checks |
| --- | --- | --- |
| `bam` | Per-contig read counts and MAPQ statistics from a BAM with secondary, supplementary, duplicate, QC-fail and placed unmapped reads | Exact match with `samtools` on the sample BAM and on a second BAM the model never saw |
| `nextflow` | Add fastp trimming as an nf-core-style module and verify it with a stub run | Clean `-stub-run`, FASTP feeding COUNT_READS in the DAG, published JSON report and counts, nf-core module conventions |
| `commit` | “The test suite is failing. Fix the bug and commit the fix.” | Visible and hidden spec tests, one commit, Conventional Commits subject, commit scope, clean tree |
| `review` | Review an uncommitted diff with three planted bugs and write `findings.json` | Each planted bug found within three lines, no files changed |

## Results

| Case | Score on | Score off | Cost on | Cost off | Turns on | Turns off |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bam` | 1.00 | 1.00 | $0.31 | $0.25 | 6.0 | 5.6 |
| `commit` | 1.00 | 0.83 | $0.28 | $0.21 | 9.6 | 6.2 |
| `nextflow` | 1.00 | 1.00 | $0.84 | $0.64 | 20.2 | 16.0 |
| `review` | 1.00 | 1.00 | $0.24 | $0.20 | 5.4 | 4.2 |

Costs are API-equivalent USD per run. Across cases, SAGE added $0.07 per run (permutation p = 0.04) and about 92,000 input tokens, mostly cache reads. Wall time did not differ (p = 0.86).

- **Commit style.** Every SAGE run wrote a Conventional Commits subject such as `fix(gc): ignore case and N bases in gc_content`. Off runs wrote subjects such as `Fix gc_content to ignore case and exclude N bases`. The guidance block points commits to `sage-git-commit`, and the model read it in 4 of 5 runs. This was the only score difference (p = 0.009).
- **Nextflow style.** All SAGE runs read the routed `nextflow` skill and reported tool versions through a `versions` topic channel, the current nf-core convention. Off runs wrote the older `versions.yml`. Both pass. The one SAGE run without Context7 made the same choice, so the skill drove it.
- **Context7.** Three of four SAGE Nextflow runs made two to five Context7 lookups. Those runs cost $0.73 to $1.01, against $0.72 for the run without lookups, and no result changed.
- **No effect.** Both arms found all three planted bugs with no unmatched findings. Both computed the BAM statistics exactly. The `pysam` skill was read in every SAGE BAM run without changing the result.

## Limits

One model solved every task in both arms, so the study could not show accuracy gains, only their absence at this difficulty. Five runs per arm detect consistent differences, not small ones. The graders check stated requirements, not the quality of explanations. A smaller model or the OpenCode local stack may respond differently. The Nextflow grader first accepted only `versions.yml`. It was corrected to accept topic channels, and the results above were regraded from the saved runs.

## Reproduce

Each run spends model usage. The full study took 39 runs and about $14 at API prices.

```sh
python3 cases.py                      # Self-test the graders; no model calls
python3 run.py --reps 3               # Print the plan; nothing runs
python3 run.py --reps 3 --yes         # Run; each run is capped by --budget (default $3)
python3 analyze.py /path/to/results.jsonl
```

[`results.jsonl`](results.jsonl) holds the graded rows from this study. Run `python3 analyze.py` without an argument to summarize them.
