# SPDX-License-Identifier: GPL-3.0-only
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from sync_wiki import git, guides, reconcile


class WikiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.remote = Path(tmp.name)/'remote'
        self.local = Path(tmp.name)/'wiki'
        self.remote.mkdir()
        git(self.remote,'init','-b','master')
        self.commit(self.remote,'base')
        git(self.remote,'clone',str(self.remote),str(self.local))
        self.commit(self.local,'local')
        self.commit(self.remote,'upstream')

    def commit(self,folder,text):
        (folder/'Guide-demo.md').write_bytes((text+'\n').encode())
        git(folder,'add','Guide-demo.md')
        git(folder,'-c','user.name=Test','-c','user.email=test@example.invalid','-c','commit.gpgsign=false','commit','-m','fixture')

    def test_manual_conflict_preserved(self):
        with patch('sync_wiki.git',side_effect=lambda folder,*args: '' if folder is None else git(folder,*args)), patch.object(guides,'guides',return_value={}):
            with self.assertRaises(ValueError):
                reconcile(self.local,None,'demo')
        self.assertEqual(git(self.local,'status','--porcelain'),'')
        self.assertEqual((self.local/'Guide-demo.md').read_text(),'local\n')
        self.assertEqual((self.remote/'Guide-demo.md').read_text(),'upstream\n')

    def test_generated_conflict(self):
        git(self.local,'config','user.name','Test')
        git(self.local,'config','user.email','test@example.invalid')
        git(self.local,'config','commit.gpgsign','false')
        with patch('sync_wiki.git',side_effect=lambda folder,*args: 'upstream' if folder is None else git(folder,*args)), patch.object(guides,'guides',return_value={'README.md':'Guide-demo'}), patch.object(guides,'render',side_effect=['local\n','upstream\n']):
            reconcile(self.local,None,'demo')
        self.assertEqual(git(self.local,'rev-parse','HEAD^2'),git(self.remote,'rev-parse','HEAD'))
        self.assertEqual((self.local/'Guide-demo.md').read_text(),'local\n')
        self.assertEqual(git(self.local,'status','--porcelain'),'')
