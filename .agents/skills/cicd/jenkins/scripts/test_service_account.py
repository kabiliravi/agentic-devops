# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
import service_account as sa
import ssh_access
import deployment
from requirements_check import Report


class ServiceAccount(unittest.TestCase):
    def test_portable(self):
        compile(sa.REMOTE,"remote","exec")
        path=Path(sa.__file__).resolve()
        source=path.parents[3]/"onprem/linux-server-admin/scripts/service_account.py"
        if source.exists():
            self.assertEqual(path.read_bytes(),source.read_bytes())

    def test_operator_only(self):
        confirm=Mock()
        with patch.object(ssh_access,"connect") as connect:
            result=sa.provision("test.example","2222",Mock(side_effect=["","","operator",""]),confirm,app="runsys-demo")
        self.assertEqual(result,("runsys-worker-sa@test.example","operator"))
        confirm.assert_called_once_with("CREATE",result[0]+":2222")
        self.assertEqual(connect.call_args.args[0],"operator@test.example")
        self.assertIn("sudo -- /usr/bin/python3 -I",connect.call_args.args[1])

    def test_cancel_and_invalid(self):
        for values in [["-x"],["","../app"],["","",""],["","","operator",""]]:
            with patch.object(ssh_access,"connect") as connect,self.assertRaises(ssh_access.AccessError):
                sa.provision("test.example","22",Mock(side_effect=values),Mock(side_effect=ssh_access.AccessError()))
            connect.assert_not_called()

    def test_reselect_after_setup(self):
        report=Report(bindings={"stage_key"})
        report.groovy=[("demo", "file(credentialsId: 'stage_key', variable: 'KEY') ssh -i $KEY deploy@test.example date", None)]
        client=Mock(auth=True)
        client.parts.scheme="https"
        menu=Mock(side_effect=["L","0","0"])
        with patch.object(deployment,"inspect_ids",return_value=set()), patch.object(
                sa,"provision",return_value=("runsys-worker-sa@test.example","operator")) as provision:
            deployment.wizard(client,"job/qa-runsys-host-crud-api/",report,menu,guided=True)
        self.assertEqual(provision.call_args.args[-1],"runsys-host-crud-api")
        self.assertIn("runsys-worker-sa@test.example",menu.call_args_list[1].args[0])
        client.request.assert_not_called()
