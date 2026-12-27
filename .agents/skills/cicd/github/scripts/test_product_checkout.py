"""Exercise local bootstrap against real disposable Git repositories."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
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
