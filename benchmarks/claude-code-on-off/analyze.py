#!/usr/bin/env python3
"""Summarize a results.jsonl: per-case scores, checks, cost and a within-case permutation test. No model calls."""
import json
import random
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('results.jsonl')
rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
by = defaultdict(list)
for r in rows:
    by[(r['case'], r['arm'])].append(r)
cases = sorted({r['case'] for r in rows})


def mean(values):
    values = [v for v in values if v is not None]
    return st.mean(values) if values else float('nan')


def perm_p(groups, metric, trials=20000):
    """Two-sided p for mean(on) - mean(off), shuffling arm labels within each case."""
    def diff(assign):
        on = [metric(r) for arms in assign.values() for r in arms['on']]
        off = [metric(r) for arms in assign.values() for r in arms['off']]
        return mean(on) - mean(off)
    observed, rng, extreme = diff(groups), random.Random(1), 0
    for _ in range(trials):
        shuffled = {}
        for case, arms in groups.items():
            pool = arms['on'] + arms['off']
            rng.shuffle(pool)
            shuffled[case] = {'on': pool[:len(arms['on'])], 'off': pool[len(arms['on']):]}
        extreme += abs(diff(shuffled)) >= abs(observed) - 1e-12
    return observed, extreme / trials


wrong_arm = [f"{r['case']}-{r['arm']}-{r['rep']}" for r in rows
             if r.get('sage_loaded') is not None and r['sage_loaded'] != (r['arm'] == 'on')]
print(f"runs: {len(rows)}  failed runs: {sum(1 for r in rows if r.get('error') or r['exit'] != 0)}  "
      f"models: {sorted({str(r.get('model')) for r in rows})}")
if wrong_arm:
    print('WARNING: SAGE state did not match the arm in: ' + ', '.join(wrong_arm))
print(f"\n{'case':9} {'arm':3} {'n':>2} {'score':>6} {'cost$':>6} {'tok_in':>8} {'tok_out':>7} {'turns':>5} "
      f"{'wall_s':>6}  read a skill")
for case in cases:
    for arm in ('on', 'off'):
        g = by[(case, arm)]
        print(f"{case:9} {arm:3} {len(g):>2} {mean([r['score'] for r in g]):6.2f} {mean([r.get('cost') for r in g]):6.2f} "
              f"{mean([r.get('tokens_in') for r in g]):8.0f} {mean([r.get('tokens_out') for r in g]):7.0f} "
              f"{mean([r.get('turns') for r in g]):5.1f} {mean([r['wall_s'] for r in g]):6.0f}  "
              f"{sum(1 for r in g if r['skills_read'])}/{len(g)}")
print('\nper-check pass rate (on / off):')
for case in cases:
    keys = [k for k in by[(case, 'on')][0]['checks'] if not k.startswith('_')]
    print(f'  {case:9} ' + '  '.join(
        f"{k}={mean([r['checks'][k] for r in by[(case, 'on')]]):.2f}/{mean([r['checks'][k] for r in by[(case, 'off')]]):.2f}"
        for k in keys))
counts = defaultdict(int)
for r in rows:
    if r['arm'] == 'on':
        for skill in r['skills_read']:
            counts[skill] += 1
print('\nskills read in the on arm (runs): ' + (', '.join(f'{k} {v}' for k, v in sorted(counts.items(), key=lambda kv: -kv[1])) or 'none'))
print(f"Context7 calls in the on arm: {sum(r['context7_calls'] for r in rows if r['arm'] == 'on')}")
groups = {c: {'on': by[(c, 'on')], 'off': by[(c, 'off')]} for c in cases}
print('\non minus off, permutation test within case:')
for label, metric in (('score', lambda r: r['score']), ('cost $', lambda r: r.get('cost') or 0),
                      ('wall s', lambda r: r['wall_s']), ('tokens in', lambda r: r.get('tokens_in') or 0)):
    d, p = perm_p(groups, metric)
    print(f'  all cases {label:9} diff={d:+.3f}  p={p:.3f}')
for c in cases:
    d, p = perm_p({c: groups[c]}, lambda r: r['score'])
    print(f'  {c:9} score     diff={d:+.3f}  p={p:.3f}')
