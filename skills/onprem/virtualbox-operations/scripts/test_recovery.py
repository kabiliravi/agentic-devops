import unittest
from unittest.mock import patch
import tempfile, uuid, os
from pathlib import Path
from types import SimpleNamespace
import automate as a
import lifecycle as ctl


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.cfg=self.folder/'guest.vbox'
        self.cfg.write_text('test config')
        self.uid=str(uuid.uuid4())
        self.account=SimpleNamespace(pw_uid=os.getuid())
        self.data=dict(VMState='aborted',cpus='2',name=self.uid,UUID=self.uid,CfgFile=str(self.cfg))

    def test_explicit_only(self):
        raw='\n'.join(f'{k}="{v}"' for k,v in self.data.items())
        with patch.object(ctl,'command',side_effect=[raw,raw,'',raw,self.uid]),patch.object(Path,'glob',return_value=[]):
            with self.assertRaisesRegex(ValueError,'Unexpected state'):
                ctl.check_state(self.uid)
            self.assertEqual(ctl.check_state(self.uid,allow_aborted=True)['VMState'],'aborted')
            with self.assertRaisesRegex(ValueError,'mismatch'):
                ctl.check_state(self.uid,allow_aborted=True)

    def test_cancel(self):
        with patch('builtins.input',return_value=''),patch.object(ctl,'operate') as start:
            a.recover(self.uid,self.cfg,self.account,self.folder,self.data)
            start.assert_not_called()

    def test_busy_disk(self):
        with patch('builtins.input',return_value='RECOVER'),patch.object(a,'service_check',return_value=None),patch.object(a,'check_config',return_value=self.data),patch.object(a,'disk_check',side_effect=ValueError('busy')),patch.object(ctl,'operate') as start:
            with self.assertRaisesRegex(ValueError,'busy'):
                a.recover(self.uid,self.cfg,self.account,self.folder,self.data)
            start.assert_not_called()

    def test_single_start(self):
        running=dict(self.data,VMState='running')
        with patch('builtins.input',side_effect=['RECOVER','n']),patch.object(a,'service_check',return_value=None),patch.object(a,'check_config',side_effect=[self.data,self.data,running]),patch.object(a,'disk_check'),patch.object(ctl,'operate') as start,patch.object(a.v,'report'):
            a.workflow(self.uid,self.cfg,self.account,self.folder)
            start.assert_called_once_with(self.uid,'start',str(self.cfg),recovery=True)
            self.assertEqual(next(self.folder.glob('*.backup')).read_bytes(),self.cfg.read_bytes())
