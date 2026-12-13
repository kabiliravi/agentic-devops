import unittest
import os
from unittest.mock import patch
from pathlib import Path
import automate as a


class PreReboot(unittest.TestCase):
    def setUp(self):
        self.args=("uuid",Path("test.vbox"),object())
        for target in ("boot_check","check_config","transition","disk_check","ctl.check_state","ctl.command","Path.glob"):
            mock=patch("automate."+target)
            setattr(self,target.split(".")[-1],mock.start())
            self.addCleanup(mock.stop)
        self.check_config.return_value={"VMState":"running"}
        self.check_state.return_value={"VMState":"poweroff"}
        self.boot_check.return_value="inactive"
        self.command.return_value=""
        self.glob.return_value=[]

    @patch("builtins.input",return_value="SHUTDOWN")
    def test_managed_and_manual(self,prompt):
        for mode in ("active","inactive"):
            self.boot_check.side_effect=[mode,"inactive"]
            a.pre_reboot(*self.args)
            self.transition.assert_called_once_with(*self.args,"stop")
            self.transition.reset_mock()

    def test_already_off(self):
        self.check_config.return_value={"VMState":"poweroff"}
        a.pre_reboot(*self.args)
        self.transition.assert_not_called()
        self.disk_check.assert_called_once()

    @patch("builtins.input",return_value="")
    def test_cancel(self,prompt):
        with self.assertRaisesRegex(ValueError,"Cancelled"):
            a.pre_reboot(*self.args)
        self.transition.assert_not_called()

    def test_missing_boot_service(self):
        self.boot_check.side_effect=ValueError("disabled")
        with self.assertRaisesRegex(ValueError,"disabled"):
            a.pre_reboot(*self.args)
        self.transition.assert_not_called()

    @patch("builtins.input",return_value="SHUTDOWN")
    def test_failed_stop(self,prompt):
        self.check_state.return_value={"VMState":"running"}
        with self.assertRaisesRegex(ValueError,"Power-off"):
            a.pre_reboot(*self.args)
        self.disk_check.assert_not_called()

    def test_another_guest(self):
        self.check_config.return_value={"VMState":"poweroff"}
        self.command.return_value="another guest"
        with self.assertRaisesRegex(ValueError,"Other guests"):
            a.pre_reboot(*self.args)


class BootUnit(unittest.TestCase):
    def test_effective_identity(self):
        from types import SimpleNamespace
        account=SimpleNamespace(pw_name=str(os.getuid()),pw_uid=1234,pw_dir=str(Path.home()))
        props="LoadState=loaded\nActiveState=inactive\nUser=1234\nNeedDaemonReload=no"
        with patch.object(a,"service_check",return_value=Path("trial.service")), \
             patch.object(a.ctl,"paths",return_value=(None,Path("/usr/bin/python3").resolve())), \
             patch.object(a.ctl,"command",side_effect=["","enabled",props,"","enabled",props.replace("1234","4321")]):
            self.assertEqual(a.boot_check("id",account),"inactive")
            with self.assertRaisesRegex(ValueError,"effective user"):
                a.boot_check("id",account)
