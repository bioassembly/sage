#!/usr/bin/env python3
"""Install SAGE in Claude Code as native skills, a routed catalog and a local plugin, with rollback."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import uuid

CLIENT = Path(__file__).resolve().parent
ROOT = CLIENT.parents[1]
LIBRARY = ROOT / 'library'
sys.path.insert(0, str(ROOT))
from library import profiles
from library.lsp.provision import native_command
from library.scripts.client_state import (END, START, apply_state, file_state, fingerprint, merge_instructions,
                                          restore, snapshot)

PLUGIN = 'sage'  # Claude Code loads ~/.claude/skills/sage/ as sage@skills-dir.


def claude_home(home: Path | None = None) -> Path:
    if home:
        return Path(home).expanduser().resolve() / '.claude'
    return Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude').expanduser().resolve()


def json_file(value) -> dict:
    return file_state(json.dumps(value, indent=2) + '\n', 0o644)


def plugin_files(plugin: Path, plan: dict, mcp: list[str], routed: bool) -> dict:
    """Router hooks, MCP and LSP registrations and /sage:<name> commands, as one native plugin."""
    config = profiles.native_config('claude', {**plan, 'mcp': mcp})
    files = {plugin / '.claude-plugin/plugin.json': json_file({
        'name': PLUGIN, 'version': '1.0.0', 'license': 'MIT',
        'description': 'SAGE skill routing, MCP services and language servers for Claude Code.'})}
    if config['mcpServers']:
        files[plugin / '.mcp.json'] = json_file({'mcpServers': config['mcpServers']})
    if config['lspServers']:
        for entry in config['lspServers'].values():
            command = native_command([entry['command'], *entry['args']])
            entry['command'], entry['args'] = command[0], command[1:]
        files[plugin / '.lsp.json'] = json_file(config['lspServers'])
    if routed:
        command = 'python3 "${CLAUDE_PLUGIN_ROOT}/route_skills.py" --client claude'
        files[plugin / 'hooks/hooks.json'] = json_file({'hooks': {
            'SessionStart': [{'hooks': [{'type': 'command', 'command': command, 'timeout': 10}]}],
            'UserPromptSubmit': [{'hooks': [{'type': 'command', 'command': command + ' --prompt', 'timeout': 10}]}],
        }})
        files[plugin / 'route_skills.py'] = file_state(
            (LIBRARY / 'runtime/skill_router/route_skills.py').read_text(), 0o755)
    for source in sorted((CLIENT / 'commands').glob('*/SKILL.md')):
        text = source.read_text().replace('__SAGE_ROOT__', str(ROOT))
        files[plugin / 'skills' / source.parent.name / 'SKILL.md'] = file_state(text, 0o644)
    return files


def install(args: argparse.Namespace) -> Path | None:
    profiles.validate(['claude'])
    subprocess.run([sys.executable, str(LIBRARY / 'scripts/validate-skills.py')], check=True,
                   stdout=subprocess.DEVNULL)
    target = claude_home(args.home)
    plan = profiles.profile('claude')
    latest = target / 'sage/latest.json'
    previous = json.loads(latest.read_text()) if latest.exists() else {}
    selection = target / 'sage/mcp-selection.json'
    prior = set(json.loads(selection.read_text())['explicit']) if selection.is_file() else set()
    explicit = (prior | set(args.mcp)) & set(plan['mcp'] + plan['optional_mcp'])
    mcp = [name for name in plan['mcp'] + plan['optional_mcp'] if name in explicit or name in plan['mcp']]
    routing = None if args.all_skills else profiles.routing(plan, LIBRARY)
    overlays = {p.parent.name: p.parent for p in (CLIENT / 'skills.local').glob('*/SKILL.md')}
    native = set(plan['core'] + plan['catalog'] if args.all_skills else plan['core']) | overlays.keys()

    plans = {}
    for name in sorted(set(plan['core'] + plan['catalog']) | overlays.keys()):
        source = overlays.get(name, LIBRARY / 'skills' / name).resolve()
        dest = target / ('skills' if name in native else 'skills-catalog') / name
        if (dest.is_symlink() and dest.resolve() != source
                and previous.get(str(dest)) != fingerprint(snapshot(dest))):
            raise ValueError(f'Personal skill link preserved: {dest}')
        plans[dest] = {'kind': 'symlink', 'target': str(source)}
    if routing is not None:
        plans[target / 'skills-catalog/routing.json'] = json_file(routing)
    plans.update(plugin_files(target / 'skills' / PLUGIN, plan, mcp, routing is not None))
    plans[selection] = json_file({'explicit': sorted(explicit), 'selected': mcp})
    memory = target / 'CLAUDE.md'
    if memory.is_symlink():
        memory = memory.resolve()  # Keep a dotfiles link; update the file it points to.
    current = memory.read_text() if memory.exists() else ''
    mode = memory.stat().st_mode & 0o777 if memory.exists() else 0o644
    plans[memory] = file_state(merge_instructions(current, (LIBRARY / 'guidance.md').read_text()), mode)

    # Retire entries an earlier install created that are unchanged and no longer selected.
    for name, digest in previous.items():
        path = Path(name)
        if path in plans or not path.is_relative_to(target) or (path.is_dir() and not path.is_symlink()):
            continue
        if fingerprint(snapshot(path)) == digest:
            plans[path] = {'kind': 'absent'}

    entries = [{'path': str(p), 'before': snapshot(p), 'after': state} for p, state in plans.items()]
    if args.dry_run:
        for entry in entries:
            if entry['before'] != entry['after']:
                action = 'remove' if entry['after']['kind'] == 'absent' else 'install'
                print(f"Would {action}: {entry['path']}")
        print(f'Validated {len(entries)} Claude Code entries; dry run made no changes.')
        return None
    entries.append({'path': str(latest), 'before': snapshot(latest), 'after': file_state(json.dumps({
        str(p): fingerprint(state) for p, state in plans.items() if state['kind'] != 'absent' and p != memory
    }, indent=2) + '\n')})
    backup = target / 'sage/backups' / f'{uuid.uuid4().hex}.json'
    backup.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    apply_state(backup, file_state(json.dumps({'entries': entries}, indent=2) + '\n'))
    applied = []
    try:
        for entry in entries:
            apply_state(Path(entry['path']), entry['after'])
            applied.append(entry)
    except Exception:
        for entry in reversed(applied):
            apply_state(Path(entry['path']), entry['before'])
        raise
    keep = {target, target / 'skills', target / 'skills-catalog'}
    for entry in applied:
        parent = Path(entry['path']).parent
        while (entry['after']['kind'] == 'absent' and parent not in keep and parent.is_relative_to(target)
               and parent.is_dir() and not parent.is_symlink() and not any(parent.iterdir())):
            parent.rmdir()
            parent = parent.parent
    print(f'Installed {len(plans)} Claude Code entries. Restart Claude Code or run /reload-plugins.')
    print(f"Restore with python3 {shlex.quote(str(ROOT / 'sage.py'))} restore {shlex.quote(str(backup))}")
    return backup


def doctor(args: argparse.Namespace) -> None:
    profiles.validate(['claude'])
    target = claude_home(args.home)
    latest = json.loads((target / 'sage/latest.json').read_text())
    drift = [p for p, digest in latest.items() if fingerprint(snapshot(Path(p))) != digest]
    if drift:
        raise ValueError('Installed entries changed or missing: ' + ', '.join(drift))
    memory = (target / 'CLAUDE.md').resolve()
    block = START + '\n' + (LIBRARY / 'guidance.md').read_text().rstrip() + '\n' + END
    if block not in (memory.read_text() if memory.is_file() else ''):
        raise ValueError(f'SAGE guidance block is missing or out of date in {memory}; rerun install')
    counts = {}
    for directory in ('skills', 'skills-catalog'):
        found = list((target / directory).iterdir()) if (target / directory).is_dir() else []
        broken = [path for path in found if path.is_symlink() and not path.exists()]
        if broken:
            raise ValueError('Broken skill links: ' + ', '.join(map(str, broken)))
        counts[directory] = sum(1 for path in found if (path / 'SKILL.md').is_file())
    plugin = target / 'skills' / PLUGIN
    servers = {}
    for name, key in (('.mcp.json', 'mcpServers'), ('.lsp.json', None)):
        path = plugin / name
        data = json.loads(path.read_text()) if path.is_file() else {}
        servers[name] = list(data.get(key, {}) if key else data)
    if (plugin / 'hooks/hooks.json').is_file():
        hook = subprocess.run(['python3', str(plugin / 'route_skills.py'), '--client', 'claude', '--prompt'],
                              input='{}', capture_output=True, text=True, timeout=15)
        if hook.returncode:
            raise ValueError('The router hook failed under python3 on PATH: ' + hook.stderr.strip()[-300:])
    settings = target / 'settings.json'
    enabled = json.loads(settings.read_text()).get('enabledPlugins', {}) if settings.is_file() else {}
    if enabled.get(f'{PLUGIN}@skills-dir') is False:
        print(f'Notice: {PLUGIN}@skills-dir is disabled in {settings}; its hooks, MCP and LSP are inactive.')
    print(f"Installation intact. Native skills: {counts['skills']}; catalog skills: {counts['skills-catalog']}")
    print(f"Plugin {PLUGIN}@skills-dir MCP servers: {', '.join(servers['.mcp.json']) or 'none'}")
    print(f"Plugin {PLUGIN}@skills-dir LSP servers: {', '.join(servers['.lsp.json']) or 'none'}")
    if args.native:
        binary = shutil.which('claude')
        if not binary:
            raise ValueError('Claude Code CLI not found on PATH')
        result = subprocess.run([binary, 'plugin', 'details', f'{PLUGIN}@skills-dir'], capture_output=True, text=True,
                                timeout=60, env={**os.environ, 'CLAUDE_CONFIG_DIR': str(target)})
        if result.returncode or f'Source: {PLUGIN}@skills-dir' not in result.stdout:
            raise ValueError('Claude Code did not load the plugin: ' + (result.stderr or result.stdout).strip()[-300:])
        print(f'Claude Code loaded {PLUGIN}@skills-dir.')


def main() -> int:
    plan = profiles.profile('claude')
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('install', 'doctor'):
        command = sub.add_parser(name)
        command.add_argument('--home', type=Path, help='Use HOME/.claude instead of the user configuration')
        if name == 'install':
            command.add_argument('--mcp', action='append', default=[], choices=plan['mcp'] + plan['optional_mcp'],
                                 help='Enable an optional MCP server from the profile; the choice persists')
            command.add_argument('--all-skills', action='store_true', help='Register every skill natively')
            command.add_argument('--dry-run', action='store_true')
        else:
            command.add_argument('--native', action='store_true', help='Also ask Claude Code to load the plugin')
    sub.add_parser('restore').add_argument('journal', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'install':
            install(args)
        elif args.command == 'doctor':
            doctor(args)
        else:
            restore(args.journal)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
