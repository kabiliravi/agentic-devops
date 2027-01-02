# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import base64
import tempfile
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import Mock, patch
from types import SimpleNamespace
import deployment as d

SOURCE = """withCredentials([file(credentialsId: 'qa_key', variable: 'KEY')]) {
  sh 'ssh -i $KEY root@qa.example hostname'
}"""


class Deployment(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))/"key"
        self.path.write_bytes(b"fixture")
        self.enterContext(patch.object(d,"location",return_value=self.path))
        self.report = SimpleNamespace(groovy=[("Jenkinsfile", SOURCE, None)], bindings={"qa_key"}, findings=[])
        self.c = Mock(auth=True,url="https://ci.example")
        self.c.parts.scheme = "https"
        self.c.request.return_value = (200,{},b"")
        self.c.read.return_value = {"credentials":[{"id":"qa_key","_class":d.KIND,"description":"SSH deployment | root@qa.example | qa_key | fp"}]}
        self.ids = self.enterContext(patch.object(d,"inspect_ids",return_value=set()))
        self.enterContext(patch.object(d,"confirm"))
        self.connect = self.enterContext(patch.object(d,"connect"))
        self.enterContext(patch.object(d,"identity",return_value=(b"fixture","public","fp")))
        self.enterContext(patch.object(d,"ask",side_effect=["","n"]))

    def guided(self):
        d.wizard(self.c,"job/team/job/demo/",self.report,Mock(side_effect=["W","I","0"]))

    def test_b_only_from_failed_job(self):
        import requirements_check as check
        report=check.Report()
        report.bindings={"qa_key"}
        report.status="Build #13 FAILURE"
        menu=Mock(return_value="B")
        with patch.object(check,"inspect",return_value=report), patch.object(d,"wizard") as wizard:
            check.review(self.c,"job/team/job/demo/",menu,build="13")
            wizard.assert_called_once_with(self.c,"job/team/job/demo/",report,menu,guided=True)
            title,options=menu.call_args.args
            self.assertIn("team/demo",title)
            self.assertIn("Build #13",title)
            self.assertNotIn("E",options)

    def test_partial_ssh_setup(self):
        self.report.groovy=[]
        menu=Mock(return_value="0")
        d.offer(self.report,menu)
        self.assertEqual(next(iter(menu.call_args.args[1])),"B")
        self.assertNotIn("E",menu.call_args.args[1])
        with patch.object(d,"ask",side_effect=["y","deploy@server.example"]), patch.object(
                d,"inspect_ids",return_value=set()) as ids:
            d.wizard(self.c,"job/demo/",self.report,menu,guided=True)
            ids.assert_called_once()
            self.assertIn("qa_key",menu.call_args.args[0])
        self.c.request.assert_not_called()

    def test_unknown_binding_requires_confirmation(self):
        self.report.groovy=[]
        with patch.object(d,"ask",return_value=""):
            d.wizard(self.c,"job/demo/",self.report,Mock(),guided=True)
        self.ids.assert_not_called()

    def test_wrong_type_no_ssh_offer(self):
        self.report.groovy=[("file",SOURCE.replace("file(","string("),None)]
        menu=Mock()
        d.offer(self.report,menu)
        self.assertNotIn("E",menu.call_args.args[1])

    def test_secure_recheck(self):
        import requirements_check as check
        self.c.parts.scheme="http"
        self.c.parts.hostname="ci.example"
        self.report.status="Build #13 FAILURE"
        with patch("workflow.secure_address",return_value="https://ci.example"), patch(
                "controller.Controller") as client, patch.object(check,"inspect") as scan, patch.object(d,"wizard") as wizard:
            client.return_value.parts.scheme="https"
            scan.return_value=SimpleNamespace(bindings=set())
            check.guided_ssh(self.c,"job/demo/",self.report,Mock(),None,"13")
            wizard.assert_not_called()
            scan.return_value=self.report
            check.guided_ssh(self.c,"job/demo/",self.report,Mock(),None,"13")
            self.assertIs(wizard.call_args.args[0],client.return_value)

    def test_file_binding_only(self):
        self.assertEqual(list(d.discover(self.report)),[("qa_key","root@qa.example")])
        self.report.groovy=[("file",SOURCE.replace("file(","string("),None)]
        self.assertFalse(d.discover(self.report))

    def test_shared_deployment_user(self):
        source = SOURCE.replace('root@qa.example','"${RUNSYS_DEPLOY_USER}"@qa.example')
        self.report.groovy = [("qa.Jenkinsfile",source,None)]
        self.assertEqual(list(d.discover(self.report)),[("qa_key",'"${RUNSYS_DEPLOY_USER}"@qa.example')])
        with patch.object(d,"ask",return_value="") as prompt:
            d.wizard(self.c,"job/demo/",self.report,Mock(),guided=True)
            self.assertEqual(prompt.call_args.kwargs["completion"],"runsys-worker-sa")
            self.connect.assert_not_called()
        with patch.object(d,"ask",return_value="deploy-sa"):
            menu = Mock(return_value="0")
            d.wizard(self.c,"job/demo/",self.report,menu)
            self.assertIn("deploy-sa@qa.example",menu.call_args.args[0])

    def test_key_discovery(self):
        choices,fp = d.key_choices(self.path)
        self.assertEqual((next(iter(choices)),fp),("I","fp"))
        self.assertNotIn("G",choices)
        with patch.object(d,"identity",side_effect=PermissionError):
            choices,fp = d.key_choices(self.path)
            self.assertFalse({"I","G"} & choices.keys())
        self.path.unlink()
        self.assertEqual(next(iter(d.key_choices(self.path)[0])),"G")
        self.path.with_suffix(".pub").write_bytes(b"public")
        self.assertNotIn("G",d.key_choices(self.path)[0])

    def test_test_before_install(self):
        self.connect.side_effect=[d.access.AccessError("login failed"),None]
        with patch.object(d,"authorize") as install:
            d.wizard(self.c,"job/demo/",self.report,Mock(side_effect=["W","I","A","0"]))
        install.assert_called_once()
        self.assertEqual(self.connect.call_count,2)
        self.c.request.assert_called_once()

    def test_back_after_failed_test(self):
        self.connect.side_effect=d.access.AccessError("no access")
        with patch.object(d,"authorize") as install:
            d.wizard(self.c,"job/demo/",self.report,Mock(side_effect=["W","I","0","0"]))
        install.assert_not_called()
        self.c.request.assert_not_called()

    def test_changed_since_preview(self):
        with patch.object(d,"identity",side_effect=[(b"a","pub","one"),(b"b","pub","two")]):
            self.guided()
        self.connect.assert_not_called()
        self.c.request.assert_not_called()

    def test_standalone_result_stays_visible(self):
        menu=Mock(side_effect=["I","T","0","0"])
        d.wizard(self.c,"job/demo/",self.report,menu)
        title,choices=menu.call_args_list[2].args
        self.assertIn("PASS",title)
        self.assertIn("qa_key",choices["C"])
        self.assertIn("SSH PASSED",menu.call_args.args[0])
        self.assertIn("Destination machine",self.connect.call_args.args[1])
        self.c.request.assert_not_called()

    def test_continue_after_test(self):
        menu=Mock(side_effect=["I","T","C","0"])
        d.wizard(self.c,"job/demo/",self.report,menu)
        self.connect.assert_called_once()
        d.confirm.assert_any_call("STORE","qa_key IN controller-wide")
        self.c.request.assert_called_once()
        self.assertIn("credential stored",menu.call_args.args[0])

    def test_standalone_failure(self):
        self.connect.side_effect=d.access.AccessError("denied")
        menu=Mock(side_effect=["I","T","0"])
        d.wizard(self.c,"job/demo/",self.report,menu)
        self.assertIn("SSH TEST FAILED",menu.call_args.args[0])
        self.c.request.assert_not_called()

    def test_resume_visible(self):
        self.ids.return_value={"qa_key"}
        menu=Mock(side_effect=["N","0"])
        with patch("ssh_probe.run",return_value="SUCCESS") as run:
            d.wizard(self.c,"job/demo/",self.report,menu,guided=True)
        self.assertEqual(next(iter(menu.call_args_list[0].args[1])),"N")
        self.assertIn("PASS | Jenkins",menu.call_args.args[0])
        run.assert_called_once_with(self.c,"","qa_key","root@qa.example","22",self.report)
        d.identity.assert_not_called()
        self.c.request.assert_not_called()

    def test_resume_local(self):
        menu=Mock(side_effect=["T","I","0","0"])
        d.wizard(self.c,"job/demo/",self.report,menu)
        self.connect.assert_called_once()
        self.c.request.assert_not_called()

    def test_resume_manual_target(self):
        from session import session
        self.report.groovy=[]
        self.ids.return_value={"qa_key"}
        saved=d.resume_id("job/demo/","qa_key")+"deploy@host.example:2222"
        menu=Mock(side_effect=["N","0"])
        with patch.object(session,"scope",{"deployment_target":saved}), patch.object(
                d,"ask",side_effect=["y","y"]), patch("ssh_probe.run",return_value="FAILURE") as run:
            d.wizard(self.c,"job/demo/",self.report,menu,guided=True)
        run.assert_called_once_with(self.c,"","qa_key","deploy@host.example","2222",self.report)
        self.assertIn("unverified",menu.call_args.args[0])

    def test_guided_folder(self):
        self.guided()
        self.connect.assert_called_once()
        args,kwargs = self.c.request.call_args
        self.assertEqual(args[0],"job/team/credentials/store/folder/domain/_/createCredentials")
        xml=ET.fromstring(kwargs["body"])
        self.assertEqual(xml.tag,d.KIND)
        self.assertEqual(base64.b64decode(xml.findtext("secretBytes")),b"fixture")
        self.c.read.assert_called_once()

    def test_failed_ssh(self):
        self.connect.side_effect=d.Problem("denied")
        self.guided()
        self.c.request.assert_not_called()

    def test_remote_http(self):
        self.c.parts.scheme="http"
        self.c.parts.hostname="ci.example"
        with self.assertRaises(d.Problem):
            d.publish(self.c,"","qa_key",b"fixture","fp")
        self.c.request.assert_not_called()

    def test_duplicate(self):
        self.ids.return_value={"qa_key"}
        with self.assertRaises(d.Problem):
            d.publish(self.c,"","qa_key",b"fixture","fp")
        self.c.request.assert_not_called()

    def test_unverified_write(self):
        self.c.read.return_value={"credentials":[]}
        with self.assertRaises(d.Problem):
            d.publish(self.c,"","qa_key",b"fixture","fp")
        self.c.request.assert_called_once()

    def test_guidance_after_source(self):
        import requirements_check as check
        before, after = check.Report(), check.Report()
        before.bindings = after.bindings = {"qa_key"}
        after.groovy = self.report.groovy
        menu = Mock(side_effect=["W","B","0"])
        with patch.object(check,"inspect",side_effect=[before,after]), patch.object(
                check,"inventory",return_value=(set(),set(),{})), patch.object(d,"wizard") as wizard:
            check.review(self.c,"job/demo/",menu,standalone=True)
            wizard.assert_called_once_with(self.c,"job/demo/",after,menu,guided=True)
            self.assertIn("root@qa.example", menu.call_args_list[1].args[0])
