import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import uuid
import automate as a


class OwnerWorkflow(unittest.TestCase):
    def setUp(self):
        self.uid=str(uuid.uuid4())
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.cfg=self.folder/'vm.vbox'
        self.owner=SimpleNamespace(pw_dir=str(self.folder),pw_uid=os.getuid(),pw_name=self.uid)
        self.data=dict(name=self.uid,VMState='poweroff',cpus='2')
        self.cfg.write_text(f'<VirtualBox><Machine uuid="{{{self.uid}}}" name="{self.uid}"><Hardware><Platform><CPU count="2"/></Platform></Hardware></Machine></VirtualBox>')

    def test_registry_and_saved_cpu(self):
        reg=self.folder/'.config/VirtualBox/VirtualBox.xml'
        reg.parent.mkdir(parents=True)
        reg.write_text(f'<VirtualBox><Global><MachineRegistry><MachineEntry uuid="{{{self.uid}}}" src="{self.cfg}"/></MachineRegistry></Global></VirtualBox>')
        self.assertEqual(a.registry(self.owner),{self.uid:self.cfg})
        Path(str(self.cfg)+'-prev').write_text(self.cfg.read_text().replace('count="2"','count="8"'))
        self.assertEqual(a.prior(self.cfg,self.uid),'8')
        with patch.object(a.ctl,'check_state',return_value=self.data),patch.object(Path,'is_char_device',return_value=True):
            self.assertEqual(a.check_config(self.uid,self.cfg,self.owner)['cpus'],'2')
            with self.assertRaisesRegex(ValueError,'disagree'):
                self.data['cpus']='8'
                a.check_config(self.uid,self.cfg,self.owner)

    def test_host_owner_separation(self):
        self.owner.pw_uid=os.getuid()+1
        with patch.object(a.ctl,'owner',self.owner),patch.object(a.ctl.subprocess,'run',return_value=SimpleNamespace(stdout='',stderr='',returncode=0)) as mock:
            a.ctl.command(a.ctl.VBOX,'list','vms')
            self.assertIn(self.owner.pw_name,mock.call_args.args[0])
            self.assertIn('HOME='+str(self.folder),mock.call_args.args[0])
            a.ctl.command(a.ctl.CTL,'daemon-reload')
            self.assertEqual(mock.call_args.args[0][0],a.ctl.CTL)
        unit=a.ctl.unit_text(self.uid,str(self.cfg),str(self.folder),self.owner.pw_uid)
        self.assertIn('User='+str(self.owner.pw_uid),unit.splitlines())

    def test_mismatch_blocks_start(self):
        self.owner.pw_uid+=1
        with patch.object(a.ctl,'check_state') as state,self.assertRaisesRegex(ValueError,'owner differs'):
            a.check_config(self.uid,self.cfg,self.owner)
        state.assert_not_called()

    def test_correct_cpu_skips_edit(self):
        with patch.object(a,'check_config',return_value=self.data),patch.object(a,'service_check'), \
             patch.object(a,'transition',return_value=dict(self.data,VMState='running')) as start, \
             patch.object(a.v,'change') as edit,patch.object(a.v,'report'),patch.object(a.v,'compare') as compare, \
             patch.object(a.ctl,'install') as install,patch('builtins.input',side_effect=['t','2','START','','n']):
            a.workflow(self.uid,self.cfg,self.owner,self.folder)
            edit.assert_not_called()
            start.assert_called_once_with(self.uid,self.cfg,self.owner,'start')
            compare.assert_called_once()
            install.assert_not_called()

    def test_cancel_does_not_boot(self):
        with patch.object(a,'check_config',return_value=self.data),patch.object(a,'service_check'), \
             patch.object(a,'transition') as transition,patch('builtins.input',side_effect=['t','2','']):
            a.workflow(self.uid,self.cfg,self.owner,self.folder)
            transition.assert_not_called()


if __name__=='__main__':
    unittest.main()
