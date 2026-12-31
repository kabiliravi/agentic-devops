import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import catalog
import skill_ui as ui


class Catalog(unittest.TestCase):
    def test_git_group(self):
        leaves = catalog.catalog()
        names = [catalog.display_name(p) for p in catalog.menu_items(leaves)]
        self.assertEqual(names.count('git'),1)
        self.assertFalse(set(names).intersection(catalog.GIT_SKILLS))
        self.assertIn('jenkins', names)
        detached = [p for p in leaves if p.name != 'github']
        self.assertEqual(catalog.menu_items(detached),detached)

    def test_inventory_and_portability(self):
        leaves = catalog.catalog()
        self.assertEqual(set(leaves), {p.parent for p in catalog.ROOT.rglob("SKILL.md")})
        for folder in leaves:
            for ext in ('sh','bat','ps1'):
                self.assertTrue((folder/('start.'+ext)).is_file())
            self.assertTrue(catalog.command(folder))
            if (folder/"scripts/runtime.py").exists():
                self.assertEqual((folder/"scripts/ui.py").read_text("utf8"),
                                 Path(ui.__file__).read_text("utf8"))

    def test_latest_sort_select_read_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            root.chmod(0o700)
            first = root/"20250101-010000-000000000001.log"
            last = root/"20250102-010000-000000000002.log"
            first.write_text("OLDER")
            last.write_text("LATEST")
            os.utime(first, (100, 100))
            os.utime(last, (200, 200))
            items = [('z', first), ('a', last)]
            self.assertEqual(ui.ordered(items)[0][1], last)
            self.assertEqual(ui.ordered(items, 'N', False)[0][1], last)
            with patch.object(ui, 'created', side_effect=lambda p: 1 if p == first else 2):
                self.assertEqual(ui.ordered(items, 'C', False)[0][1], first)
                self.assertEqual(ui.ordered(items, 'C', True)[0][1], last)
            keys = iter(['F','N','C','M','D','DOWN','ENTER','D','DEL','Q'])
            with contextlib.redirect_stdout(io.StringIO()) as out, patch.object(ui, 'VT', True):
                ui.view_logs([], keys.__next__, lambda: items)
            text = out.getvalue()
            self.assertLess(text.index("LATEST"), text.index("OLDER"))
            self.assertIn('a / ' + last.name, text)
            self.assertIn('z / ' + first.name, text)
            self.assertEqual(text.count('\033[?1049h'), 1)
            self.assertEqual(text.count('\033[?1049l'), 1)
            self.assertEqual(first.read_text(), "OLDER")
            self.assertEqual(last.read_text(), "LATEST")

    def test_guide_returns_without_launch(self):
        with patch.object(ui, 'VT', True), patch.object(ui, 'screen', contextlib.nullcontext), \
                patch.object(ui, 'reader') as reader, patch('subprocess.run') as launch:
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)/'example'
                folder.mkdir()
                (folder/'SKILL.md').write_text('Example guide')
                catalog.open_skill(folder)
            launch.assert_not_called()
            self.assertEqual(reader.call_args.args[0], 'example / SKILL.md')

    def test_scrolling(self):
        lines = [str(i).ljust(120, '-') for i in range(50)]
        keys = iter(['DOWN','PGDN','RIGHT','LEFT','UP','PGUP','END','HOME','Q'])
        with patch.object(ui, 'frame') as frame, patch.object(ui, 'size', return_value=(30, 5)):
            ui.reader('test', lines, keys.__next__)
        self.assertEqual([x.args[4] for x in frame.call_args_list], [0,1,6,6,6,5,0,49,0])
        self.assertIn('Col 2', frame.call_args_list[3].args[2])
        self.assertIn('Col 1', frame.call_args_list[4].args[2])
