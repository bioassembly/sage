#!/usr/bin/env python3
"""Run each case in Claude Code with SAGE on and off. Every run spends model usage: see --help and README.md."""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
import cases as C
from library import profiles

TOOLS = ('Bash,Edit,Write,Read,Glob,Grep,Skill,WebFetch,WebSearch,TodoWrite,Agent,Task,'
         'mcp__plugin_sage_context7')
LOCK = threading.Lock()


def off_settings(path: Path) -> Path:
    """Session settings that hide every part of SAGE: plugin, startup skills and the CLAUDE.md block."""
    config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    plan = profiles.profile('claude')
    local = [p.parent.name for p in (ROOT / 'clients/claude/skills.local').glob('*/SKILL.md')]
    path.write_text(json.dumps({
        'enabledPlugins': {'sage@skills-dir': False},
        'skillOverrides': {name: 'off' for name in plan['core'] + plan['catalog'] + local},
        'claudeMdExcludes': [str(config / 'CLAUDE.md')],
    }, indent=2) + '\n')
    return path


def parse(stream: Path) -> dict:
    info = {'tools': {}, 'skills_read': [], 'context7_calls': 0, 'sage_loaded': None}
    core = set(profiles.profile('claude')['core'])
    for line in stream.read_text().splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get('type') == 'system' and m.get('subtype') == 'init':
            plugins = [p.get('name') if isinstance(p, dict) else p for p in m.get('plugins', [])]
            info['model'] = m.get('model')
            info['sage_loaded'] = 'sage' in plugins or bool(core & set(map(str, m.get('skills') or [])))
        if m.get('type') == 'assistant':
            for block in m.get('message', {}).get('content', []):
                if block.get('type') != 'tool_use':
                    continue
                name, args = block.get('name', ''), block.get('input', {})
                info['tools'][name] = info['tools'].get(name, 0) + 1
                text = json.dumps(args)
                info['skills_read'] += re.findall(r'skills-catalog/([a-z0-9-]+)/', text)
                if name == 'Skill':
                    info['skills_read'].append(str(args.get('skill') or args.get('command')))
                if 'context7' in name:
                    info['context7_calls'] += 1
        if m.get('type') == 'result':
            usage = m.get('usage', {})
            info.update(cost=m.get('total_cost_usd'), turns=m.get('num_turns'), error=m.get('is_error'),
                        tokens_in=usage.get('input_tokens', 0) + usage.get('cache_read_input_tokens', 0)
                        + usage.get('cache_creation_input_tokens', 0),
                        tokens_out=usage.get('output_tokens', 0))
    info['skills_read'] = sorted(set(info['skills_read']))
    return info


def one(case: str, arm: str, rep: int, out: Path, budget: float) -> dict:
    task, setup, grade, _ = C.CASES[case]
    run_dir = out / f'{case}-{arm}-{rep}'
    repo = run_dir / 'repo'
    repo.mkdir(parents=True)
    setup(repo)
    cmd = ['claude', '-p', task, '--output-format', 'stream-json', '--verbose', '--permission-mode', 'acceptEdits',
           '--allowedTools', TOOLS, '--no-session-persistence', '--max-budget-usd', str(budget)]
    if arm == 'off':
        cmd += ['--settings', str(out / 'off-settings.json')]
    start = time.time()
    with open(run_dir / 'stream.jsonl', 'w') as stream, open(run_dir / 'stderr.txt', 'w') as err:
        try:
            code = subprocess.run(cmd, cwd=repo, stdout=stream, stderr=err, timeout=1800,
                                  env={**os.environ, 'NXF_OFFLINE': 'true'}).returncode
        except subprocess.TimeoutExpired:
            code = 'timeout'
    record = {'case': case, 'arm': arm, 'rep': rep, 'exit': code, 'wall_s': round(time.time() - start),
              **parse(run_dir / 'stream.jsonl')}
    record['checks'] = grade(repo)
    record['score'] = C.score(record['checks'])
    with LOCK:
        with open(out / 'results.jsonl', 'a') as handle:
            handle.write(json.dumps(record) + '\n')
        print(f"{case:9} {arm:3} #{rep} score={record['score']:.2f} cost={record.get('cost')} "
              f"wall={record['wall_s']}s skills={record['skills_read']}", flush=True)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', default=','.join(C.CASES), help='Comma-separated cases (default: all)')
    parser.add_argument('--reps', type=int, default=3, help='Runs per case and arm (default: 3)')
    parser.add_argument('--jobs', type=int, default=2, help='Concurrent runs (default: 2)')
    parser.add_argument('--budget', type=float, default=3.0, help='Per-run spending cap in USD (default: 3)')
    parser.add_argument('--out', type=Path, default=Path(tempfile.gettempdir()) / 'sage-benchmarks/claude-code-on-off')
    parser.add_argument('--tag', default=time.strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--yes', action='store_true', help='Start the runs; without it, only print the plan')
    args = parser.parse_args()
    names = args.cases.split(',')
    plan = []
    for rep in range(1, args.reps + 1):
        for i, case in enumerate(names):
            arms = ('on', 'off') if (rep + i) % 2 else ('off', 'on')  # Alternate which arm starts.
            plan += [(case, arm, rep) for arm in arms]
    print(f'{len(plan)} Claude Code runs ({len(names)} cases x 2 arms x {args.reps}), {args.jobs} at a time, '
          f'up to ${args.budget:g} each. The 2026-12-17 study averaged $0.20-0.85 per run on Opus.')
    if not args.yes:
        print('Nothing ran. Add --yes to start.')
        return
    out = args.out / args.tag
    out.mkdir(parents=True)
    off_settings(out / 'off-settings.json')
    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(lambda job: one(*job, out, args.budget), plan))
    print(f"Results: {out / 'results.jsonl'}\nSummarize with: python3 {HERE / 'analyze.py'} {out / 'results.jsonl'}")


if __name__ == '__main__':
    main()
