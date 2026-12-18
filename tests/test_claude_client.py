import argparse
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from clients.claude import installer
from library import profiles
from library.scripts import client_state


class ClaudeInstallTests(unittest.TestCase):
    def setUp(self):
        output = patch('sys.stdout', new_callable=io.StringIO)
        output.start()
        self.addCleanup(output.stop)
        temp = tempfile.TemporaryDirectory(prefix='sage claude ')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.target = self.home / '.claude'
        self.target.mkdir()
        self.memory = self.target / 'CLAUDE.md'
        self.memory.write_text('Personal note.\n')
        self.settings = self.target / 'settings.json'
        self.settings.write_text('{"model": "chosen"}\n')

    def install(self, **options):
        return installer.install(argparse.Namespace(**{
            'home': self.home, 'mcp': [], 'all_skills': False, 'dry_run': False, **options}))

    def hook(self, payload, prompt=False):
        script = self.target / 'skills/sage/route_skills.py'
        result = subprocess.run([sys.executable, script, '--client', 'claude', *(['--prompt'] if prompt else [])],
                                input=json.dumps(payload), capture_output=True, text=True, check=True)
        return json.loads(result.stdout)['hookSpecificOutput']['additionalContext'] if result.stdout else ''

    def test_install_layers_native_skills_catalog_and_plugin_then_restores(self):
        journal = self.install()
        plan = profiles.profile('claude')
        for name in plan['core']:
            self.assertTrue((self.target / 'skills' / name / 'SKILL.md').samefile(
                profiles.ROOT / 'library/skills' / name / 'SKILL.md'))
        self.assertEqual(len(list((self.target / 'skills-catalog').glob('*/SKILL.md'))), len(plan['catalog']))
        self.assertFalse((self.target / 'skills/sage-review').exists())
        plugin = self.target / 'skills/sage'
        self.assertEqual(json.loads((plugin / '.claude-plugin/plugin.json').read_text())['name'], 'sage')
        self.assertFalse((plugin / '.mcp.json').exists())  # MCP servers are opt-ins for Claude Code.
        self.assertEqual(set(json.loads((plugin / '.lsp.json').read_text())), set(plan['lsp']))
        self.assertIn(str(profiles.ROOT), (plugin / 'skills/doctor/SKILL.md').read_text())
        self.assertIn('Personal note.', self.memory.read_text())
        self.assertEqual(self.memory.read_text().count(client_state.START), 1)
        self.assertEqual(self.settings.read_text(), '{"model": "chosen"}\n')
        self.assertFalse((self.home / '.claude.json').exists())
        installer.doctor(argparse.Namespace(home=self.home, native=False))
        client_state.restore(journal)
        self.assertEqual(self.memory.read_text(), 'Personal note.\n')
        self.assertFalse((self.target / 'skills/checkpoint').is_symlink())
        self.assertFalse((plugin / '.mcp.json').exists())

    def test_reinstall_is_idempotent_and_keeps_optional_mcp_choices(self):
        first = self.install(mcp=['context7', 'serena'])
        memory = self.memory.read_bytes()
        second = self.install()
        self.assertEqual(self.memory.read_bytes(), memory)
        servers = json.loads((self.target / 'skills/sage/.mcp.json').read_text())['mcpServers']
        self.assertEqual(list(servers), ['context7', 'serena'])
        self.assertEqual(servers['context7'], {'type': 'http', 'url': 'https://mcp.context7.com/mcp', 'timeout': 60000})
        self.assertIn('claude-code', servers['serena']['args'])
        client_state.restore(second)
        client_state.restore(first)
        self.assertEqual(self.memory.read_bytes(), b'Personal note.\n')

    def test_all_skills_retires_routing_and_returns_on_reinstall(self):
        self.install()
        full = self.install(all_skills=True)
        plugin = self.target / 'skills/sage'
        self.assertTrue((self.target / 'skills/sage-review/SKILL.md').is_file())
        self.assertEqual(list((self.target / 'skills-catalog').iterdir()), [])
        self.assertFalse((plugin / 'hooks').exists())
        self.assertTrue((plugin / '.lsp.json').is_file())
        installer.doctor(argparse.Namespace(home=self.home, native=False))
        self.install()
        self.assertFalse((self.target / 'skills/sage-review').exists())
        self.assertTrue((plugin / 'hooks/hooks.json').is_file())
        self.assertTrue((self.target / 'skills-catalog/sage-review/SKILL.md').is_file())
        self.assertTrue(full.is_file())

    def test_personal_skills_win_and_nothing_is_written(self):
        personal = self.target / 'skills/checkpoint'
        personal.mkdir(parents=True)
        (personal / 'SKILL.md').write_text('mine')
        with self.assertRaisesRegex(ValueError, 'directory'):
            self.install()
        self.assertEqual((personal / 'SKILL.md').read_text(), 'mine')
        self.assertEqual(self.memory.read_text(), 'Personal note.\n')
        self.assertFalse((self.target / 'sage').exists())
        shutil.rmtree(personal)
        (self.target / 'skills/checkpoint').symlink_to(self.home)
        with self.assertRaisesRegex(ValueError, 'Personal skill link'):
            self.install()

    def test_dry_run_and_linked_memory_file(self):
        self.assertIsNone(self.install(dry_run=True))
        self.assertEqual(sorted(p.name for p in self.target.iterdir()), ['CLAUDE.md', 'settings.json'])
        dotfiles = self.home / 'dotfiles/CLAUDE.md'
        dotfiles.parent.mkdir()
        self.memory.rename(dotfiles)
        self.memory.symlink_to(dotfiles)
        self.install()
        self.assertTrue(self.memory.is_symlink())
        self.assertIn(client_state.START, dotfiles.read_text())
        installer.doctor(argparse.Namespace(home=self.home, native=False))

    def test_doctor_reports_drift_and_stale_guidance(self):
        self.install()
        self.memory.write_text(self.memory.read_text() + 'An edit outside the block is fine.\n')
        installer.doctor(argparse.Namespace(home=self.home, native=False))
        self.memory.write_text(self.memory.read_text().replace('Search paths', 'Search'))
        with self.assertRaisesRegex(ValueError, 'out of date'):
            installer.doctor(argparse.Namespace(home=self.home, native=False))
        (self.target / 'skills/sage/.lsp.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'changed or missing'):
            installer.doctor(argparse.Namespace(home=self.home, native=False))

    def test_router_hook_routes_workspace_commands_and_compaction(self):
        self.install()
        project = self.home / 'project'
        project.mkdir()
        (project / 'main.nf').write_text('nextflow.enable.dsl=2\n')
        base = {'session_id': 'one', 'cwd': str(project)}
        start = self.hook({**base, 'hook_event_name': 'SessionStart', 'source': 'startup'})
        self.assertIn('skills-catalog/nextflow/SKILL.md', start)
        self.assertIn('[SAGE On-Demand Catalog]', start)
        command = {**base, 'hook_event_name': 'UserPromptSubmit', 'prompt': '/sage:grill-with-docs the plan'}
        reply = self.hook(command, prompt=True)
        for name in ('grill-with-docs', 'grilling', 'domain-modeling'):
            self.assertIn(f'`{name}`', reply)
        self.assertIn('grill-with-docs', self.hook(command, prompt=True))  # A new prompt is a new turn.
        self.assertEqual(self.hook({**base, 'hook_event_name': 'UserPromptSubmit', 'prompt': 'Fix a typo.'}, True), '')
        compacted = self.hook({**base, 'hook_event_name': 'SessionStart', 'source': 'compact'})
        self.assertIn('nextflow', compacted)


class ClaudeProfileTests(unittest.TestCase):
    def test_lsp_extensions_need_one_server_and_a_language(self):
        catalog = profiles.read(profiles.ROOT / 'library/lsp/servers.json')
        languages = profiles.read(profiles.ROOT / 'clients/claude/languages.json')
        with self.assertRaisesRegex(ValueError, 'one server per extension'):
            profiles.claude_lsp(['typescript', 'tailwind'], catalog, languages)
        with self.assertRaisesRegex(ValueError, 'language ID'):
            profiles.claude_lsp(['pyright'], catalog, {})


@unittest.skipUnless(shutil.which('claude'), 'Claude Code CLI is optional')
class ClaudeNativeTests(unittest.TestCase):
    def test_claude_code_loads_and_validates_the_plugin(self):
        with tempfile.TemporaryDirectory(prefix='sage claude native ') as tmp:
            subprocess.run([sys.executable, profiles.ROOT / 'sage.py', 'install', 'claude', '--home', tmp],
                           check=True, capture_output=True)
            plugin = Path(tmp) / '.claude/skills/sage'
            env = {**os.environ, 'HOME': tmp, 'CLAUDE_CONFIG_DIR': str(Path(tmp) / '.claude')}
            check = subprocess.run(['claude', 'plugin', 'validate', plugin], env=env, capture_output=True,
                                   text=True, timeout=60)
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            details = subprocess.run(['claude', 'plugin', 'details', 'sage@skills-dir'], env=env,
                                     capture_output=True, text=True, timeout=60).stdout
            self.assertIn('Source: sage@skills-dir', details)
            self.assertRegex(details, r'Hooks \(2\)\s+SessionStart, UserPromptSubmit')
            self.assertRegex(details, rf"LSP servers \({len(profiles.profile('claude')['lsp'])}\)")


if __name__ == '__main__':
    unittest.main()
