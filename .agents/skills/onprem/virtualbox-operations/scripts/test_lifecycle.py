import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
import lifecycle as vm


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.uid=str(uuid4())
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.cfg=str(self.folder/'test space.vbox')
        self.data=dict(name=self.uid,VMState='poweroff',CfgFile=self.cfg,UUID=self.uid)
        for key in ('HELPERS','UNITS'):
            m=patch.object(vm,key,self.folder)
            m.start()
            self.addCleanup(m.stop)

    def test_start_and_shutdown(self):
        for action,before,after,cmd in (
            ('start','poweroff','running',('startvm',self.uid,'--type','headless')),
            ('stop','running','poweroff',('controlvm',self.uid,'acpipowerbutton'))):
            with patch.object(vm,'check_state',side_effect=[{'VMState':before},{'VMState':after}]), \
                 patch.object(vm,'command',side_effect=['','VMState="'+after+'"']) as c, patch.object(vm.time,'sleep'):
                vm.operate(self.uid,action,self.cfg)
                self.assertEqual(c.call_args_list[0].args,(vm.VBOX,*cmd))

    def test_stop_retries_console_race_once_without_resending_acpi(self):
        states = [{"VMState": "running"}, {"VMState": "poweroff"}]
        replies = ["", ValueError("VBOX_E_INVALID_OBJECT_STATE"), 'VMState="poweroff"']
        with (patch.object(vm, "check_state", side_effect=states),
              patch.object(vm, "command", side_effect=replies) as command,
              patch.object(vm.time, "sleep")):
            vm.operate(self.uid, "stop", self.cfg)
            self.assertEqual([c.args[1] for c in command.call_args_list],
                             ["controlvm", "showvminfo", "showvminfo"])

    def test_console_race_respects_stop_deadline(self):
        with (patch.object(vm, "check_state", return_value={"VMState": "running"}),
              patch.object(vm, "command", side_effect=["", ValueError("VBOX_E_INVALID_OBJECT_STATE")]),
              patch.object(vm.time, "sleep"),
              patch.object(vm.time, "monotonic", side_effect=[0, 1, 181])):
            with self.assertRaisesRegex(ValueError, "No forced"):
                vm.operate(self.uid, "stop", self.cfg)

    def test_stop_poll_preserves_other_errors(self):
        with (patch.object(vm, "check_state", return_value={"VMState": "running"}),
              patch.object(vm, "command", side_effect=["", ValueError("access denied")]),
              patch.object(vm.time, "sleep")):
            with self.assertRaisesRegex(ValueError, "access denied"):
                vm.operate(self.uid, "stop", self.cfg)

    def test_timeout_no_force(self):
        with patch.object(vm,'check_state',return_value={'VMState':'running'}), \
             patch.object(vm,'command') as c, patch.object(vm.time,'monotonic',side_effect=[0,181]):
            with self.assertRaisesRegex(ValueError,'No forced'):
                vm.operate(self.uid,'stop',self.cfg)
            c.assert_called_once_with(vm.VBOX,'controlvm',self.uid,'acpipowerbutton')

    def test_repeated_start(self):
        with patch.object(vm,'check_state',return_value={'VMState':'running'}),patch.object(vm,'command') as c:
            vm.operate(self.uid,'start',self.cfg)
            c.assert_not_called()

    def test_reject_stale_session(self):
        Path(self.cfg).touch()
        data='\n'.join(f'{k}="{v}"' for k,v in self.data.items())
        with patch.object(vm,'command',side_effect=[data,self.uid]):
            with self.assertRaisesRegex(ValueError,'mismatch'):
                vm.check_state(self.uid)

    def test_default_skip_and_pending(self):
        with patch('builtins.input',return_value='') as prompt,patch.object(vm,'install') as install:
            vm.offer(self.uid,self.folder)
            (self.folder/'pending.json').touch()
            vm.offer(self.uid,self.folder)
            self.assertEqual(prompt.call_count,1)
            install.assert_not_called()

    def test_unit(self):
        text=vm.unit_text(self.uid,self.cfg,str(self.folder))
        for part in ('User=0','ExecStart=','ExecStop=','RemainAfterExit=yes','RequiresMountsFor=',self.uid):
            self.assertIn(part,text)
        with self.assertRaises(ValueError):
            vm.unit_text(self.uid,'/tmp/%n',str(self.folder))

    def test_service_install_and_revert_on_failure(self):
        for fail in (True,False):
            def fake(*args,**kwargs):
                if 'LoadState' in args:return 'not-found'
                if 'is-enabled' in args:return 'disabled' if fail else 'enabled'
                return ''
            with patch.object(vm,'check_state'),patch('builtins.input',return_value='ENABLE'), \
                 patch.object(vm,'command',side_effect=fake) as c,patch.object(vm,'secure_directory'):
                if fail:
                    with self.assertRaisesRegex(ValueError,'verification'):
                        vm.install(self.uid,self.data,str(self.folder))
                else:
                    vm.install(self.uid,self.data,str(self.folder))
                for path in vm.paths(self.uid):
                    self.assertEqual(path.exists(),not fail)
                self.assertTrue(all('start' not in call.args and '--now' not in call.args for call in c.call_args_list))

    def test_decline_shutdown(self):
        with patch.object(vm,'root_owner'),patch.object(vm,'check_state',return_value=dict(self.data,VMState='running')), \
             patch('builtins.input',return_value=''),patch.object(vm,'operate') as op:
            vm.lifecycle(self.uid,self.folder,'s')
            op.assert_not_called()


if __name__=='__main__':
    unittest.main()
