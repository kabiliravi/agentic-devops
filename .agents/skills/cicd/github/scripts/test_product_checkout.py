"""Exercise local bootstrap against real disposable Git repositories."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import subprocess
import sys
import product_draft as draft
import product_github as api
from product_checkout import attach, git, initialize, setup


class Checkout(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.folder = base/'example'
        self.folder.mkdir()
        self.path = self.folder/'product.json'
        self.path.write_text('private')
        self.remote = base/'upstream'
        self.remote.mkdir()
        self.url = self.remote.as_uri()
        git(self.remote,'init','-b','main')
        (self.remote/'README.md').write_text('hello')
        git(self.remote,'add','README.md')
        git(self.remote,'-c','user.name=Example','-c','user.email=example@example.org',
            '-c','commit.gpgsign=false','commit','-m','initial')

    def test_offline_and_attach(self):
        ui = Mock()
        ui.ask.return_value = ''
        setup(ui,self.path,{'product':'example'})
        self.assertFalse((self.folder/'.git').exists())
        ui.ask.return_value = 'INIT example'
        setup(ui,self.path,{'product':'example'})
        self.assertEqual(git(self.folder,'status','--porcelain'),'')
        for _ in range(2):
            attach(self.folder,self.url,'main')
        self.assertEqual(git(self.folder,'status','--porcelain'),'')
        self.assertEqual(self.path.read_text(),'private')
        self.assertEqual((self.folder/'README.md').read_text(),'hello')
        self.assertEqual(git(self.folder,'ls-files'),'README.md')

    @patch.object(draft.console,'show_help')
    def test_publish_and_retry(self, viewer):
        plan = dict(product='example',owner='demo',visibility='private',project='MVP 1',
                    stack={'Feature tracking':'GitHub Issues','Issue tracking':'None'})
        paths = draft.scaffold(plan,[],api.files(plan))
        bare = self.remote.parent/'remote.git'
        git(self.remote,'clone','--bare',str(self.remote),str(bare))
        url = bare.as_uri()
        initialize(self.folder)
        attach(self.folder,url,'main')
        for k,v in [('user.name','Example'),('user.email','example@example.org'),('commit.gpgsign','false')]:
            git(self.folder,'config',k,v)
        ui = Mock()
        ui.ask.side_effect=lambda label,default='': default or 'PUSH demo/example'
        ui.edit.side_effect=lambda label,body,limit:body
        def fail_push(root,*args):
            if args[0]=='push':
                raise ValueError('simulated failure')
            return git(root,*args)
        with patch.object(draft,'git',side_effect=fail_push), self.assertRaisesRegex(ValueError,'simulated'):
            draft.publish(ui,self.folder,plan,paths,url,'main')
        for _ in range(2):
            self.assertTrue(draft.publish(ui,self.folder,plan,paths,url,'main'))
        self.assertEqual(git(bare,'rev-list','--count','HEAD'),'2')
        self.assertNotIn('product.json',git(bare,'ls-tree','-r','--name-only','HEAD'))
        self.assertIn('bootstrap example',git(bare,'log','-1','--format=%s'))
        subprocess.run([sys.executable,'-B',str(self.folder/'.agents/skills/example/scripts/cli.py'),'--check'],check=True)

    def test_conflict(self):
        (self.folder/'README.md').write_text('local')
        initialize(self.folder)
        with self.assertRaisesRegex(ValueError,'overlap'):
            attach(self.folder,self.url,'main')
        self.assertEqual((self.folder/'README.md').read_text(),'local')
        with self.assertRaisesRegex(ValueError,'origin differs'):
            attach(self.folder,self.url+'-other','main')


if __name__ == '__main__':
    unittest.main()
