# SPDX-License-Identifier: GPL-3.0-only
"""Offline checks for a generated CLI, including detached installations."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import run_history as history


class StarterTests(unittest.TestCase):
    def test_navigation(self):
        app, check = Mock(), Mock()
        app.menu.side_effect = ['B', 'R', 'B']
        history.handle(app, 'G', 'Review', check)
        check.assert_not_called()
        history.handle(app, 'G', 'Review', check)
        check.assert_called_once_with(app)

    def test_log_to_assistant(self):
        import skill_ai
        import assistant
        import ai_sources
        app = Mock(slug='sample')
        with tempfile.TemporaryDirectory() as folder, patch('tempfile.tempdir', str(Path(folder).resolve())):
            path = history.record(app, 'example', [('demo', 'failed')])
            with self.assertRaises(ValueError):
                history.record(app, 'example', [('demo', 'raw output')])
            with (patch.object(skill_ai, 'help_session') as chat,
                  patch.object(history.ui, 'VT', True),
                  patch.object(history.ui, 'key', side_effect=['F8', 'F9', 'A', 'Q']),
                  patch.object(history.ui, 'copy_system', return_value='Copied') as copy,
                  patch.object(history.ui, 'frame'), patch.object(history.ui, 'screen'),
                  patch.object(history.ui, 'path_header', return_value=0),
                  patch.object(Path, 'home', return_value=Path(folder))):
                history.browse(app, latest=True)
                self.assertIn('demo | failed', copy.call_args_list[0].args[0])
                copy.assert_called_with(str(path))
                draft = chat.call_args.kwargs['evidence']
                self.assertIn(str(path), draft)
                self.assertIn('demo | failed', draft)
                self.assertIsInstance(chat.call_args.kwargs['attachment'], ai_sources.Source)
