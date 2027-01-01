# SPDX-License-Identifier: GPL-3.0-only
"""Offline navigation and portable runtime checks."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import skill_ui as ui


class RunHistory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for change in (patch.object(Path, 'home', return_value=self.root),
                       patch('tempfile.tempdir', str(self.root)), patch.object(ui, 'TTY', False),
                       patch.object(ui, 'VT', False), contextlib.redirect_stdout(io.StringIO())):
            change.__enter__()
            self.addCleanup(change.__exit__, None, None, None)
        self.app = ui.UI('example')
        self.actions = [('A', '>', 'Review'), ('W', '>', 'Write')]

    def test_guided_cancel_resume_and_history(self):
        with patch('builtins.input', side_effect=['7', 'W', 'B', '7', 'A', 'C']):
            self.assertEqual(self.app.workflow('Test', self.actions, transient=('W',)), 'A')
        self.app.prerequisites(['git', 'aws'], ['aws', 'private-input'])
        self.app.event('checked')
        first = self.app.run_log
        self.assertEqual(list(first.parent.iterdir()), [first])
        self.assertIn('checked', first.read_text())
        self.assertIn('aws | missing', first.read_text())
        self.assertNotIn('private-input', first.read_text())
        with patch('builtins.input', side_effect=['9', '8', '1', 'R']):
            self.assertEqual(self.app.workflow('Test', self.actions), 'A')
        self.assertNotEqual(first, self.app.run_log)
        self.assertEqual(self.app.data['action'], 'A')
        with self.assertRaises(ValueError):
            self.app.event('raw command output')
        self.assertNotIn('raw command', self.app.run_log.read_text())

    def test_viewer_handoff(self):
        import skill_ai
        self.app.begin_run('D')
        self.app.event('discovery')
        with (patch.object(ui, 'VT', True), patch.object(ui, 'screen'),
              patch.object(ui, 'frame'), patch.object(ui, 'path_header', return_value=0),
              patch.object(ui, 'key', side_effect=['A', 'Q']),
              patch.object(skill_ai, 'help_session') as ask):
            self.app.history(latest=True)
        draft = ask.call_args.kwargs['evidence']
        self.assertIn('discovery', draft)
        self.assertIn(str(self.app.run_log), draft)

    def test_plain_assistant(self):
        import skill_ai
        with (patch.object(ui,'TTY',True),patch('builtins.input',return_value='@'),
              patch.object(skill_ai,'help_session') as ask):
            ui.plain_log_ai('mongodb',Path('test.log'),['mongodb://demo:private@host','"serverKey": "private"'])
            draft = ask.call_args.kwargs['evidence']
            self.assertIn('Explain this log',draft)
            self.assertNotIn('private',draft)

    def test_standalone_copies(self):
        common = Path(__file__).resolve().parent
        for guide in common.parent.rglob('SKILL.md'):
            scripts = guide.parent/'scripts'
            for name in ('skill_ui', 'skill_ai', 'assistant', 'ai_sources', 'text_editor',
                         'enterprise_ai', 'skill_vault'):
                source = common/(name + '.py')
                copy = scripts/('ui.py' if name == 'skill_ui' else source.name)
                self.assertTrue(copy.read_text('utf8') == source.read_text('utf8'), str(copy))
