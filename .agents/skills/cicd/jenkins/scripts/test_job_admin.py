# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import Mock, patch
import job_admin as admin

URL="https://bitbucket.org/team/repo.git"
XML=("<flow-definition><definition><scm><userRemoteConfigs><hudson.plugins.git.UserRemoteConfig>"
     "<url>"+URL+"</url><credentialsId>old</credentialsId></hudson.plugins.git.UserRemoteConfig>"
     "</userRemoteConfigs></scm></definition></flow-definition>").encode()
NEW=XML.replace(b">old<",b">new<")
ROW=("domain/","new","Username with password","Git checkout","global")


class Admin(unittest.TestCase):
    def setUp(self):
        self.c=Mock()
        self.data={"fullName":"probe","_class":"org.jenkinsci.plugins.workflow.job.WorkflowJob",
                   "lastBuild":None,"inQueue":False,"builds":[{"building":False}]}

    def test_duplicate_descriptions(self):
        self.c.read.side_effect=[{"credentials":[{"id":key,"description":"Git checkout",
                                  "typeName":"Username with password"}]} for key in ("old","new")]
        rows=admin.stores(self.c,"job/team/")
        self.assertEqual([(r[1],r[4]) for r in rows],[("old","team"),("new","global")])
        self.assertFalse(admin.https(("domain","ssh","SSH Username with private key")))

    @patch("job_admin.approved",return_value=True)
    def test_switch(self,approve):
        self.c.request.side_effect=[(200,{},v) for v in (XML,XML,b"",NEW,NEW)]
        with patch("job_admin.stores",return_value=[ROW]),patch("job_admin.verify_build") as verify:
            admin.checkout(self.c,"job/demo/",Mock(side_effect=["B","A","0"]))
        verify.assert_called_once_with(self.c,"job/demo/","new",URL)
        self.assertEqual(self.c.request.call_args_list[2].kwargs["body"],NEW)

    @patch("scm.store_credential")
    def test_create(self,create):
        self.c.request.return_value=(200,{},XML)
        with patch("job_admin.stores",side_effect=[[],[ROW],[ROW]]),patch("job_admin.ask",return_value="new"),patch("job_admin.bind") as bind:
            admin.checkout(self.c,"job/demo/",Mock(side_effect=["C","0"]))
        create.assert_called_once_with(self.c,"",URL,"new",check_read=True)
        bind.assert_called_once_with(self.c,"job/demo/",XML,"old","new",URL)

    def test_referenced(self):
        self.c.read.return_value={"jobs":[{"name":"demo","_class":"WorkflowJob"}]}
        self.c.request.return_value=(200,{},NEW)
        with patch("job_admin.approved") as approve:
            admin.retire(self.c,"",ROW)
            approve.assert_not_called()

    def test_retire(self):
        self.c.read.return_value={"jobs":[]}
        self.c.request.return_value=(302,{},b"")
        with patch("job_admin.approved",return_value=True),patch("job_admin.ask",return_value="y"),patch("job_admin.stores",side_effect=[[ROW],[]]):
            admin.retire(self.c,"",ROW)
        self.c.request.assert_called_once_with("domain/credential/new/doDelete",body=b"")

    def test_busy_or_folder(self):
        for change in ({"inQueue":True},{"builds":[{"building":True}]},{"_class":"Folder"}):
            self.c.read.return_value={**self.data,**change}
            with self.assertRaises(admin.Problem):
                admin.remove_job(self.c,"probe")
        self.c.request.assert_not_called()

    def test_cancel_and_changed(self):
        self.c.read.return_value=self.data
        self.c.request.side_effect=[(200,{},x) for x in (XML,XML,NEW)]
        with patch("job_admin.ask",side_effect=["","Y"]):
            admin.remove_job(self.c,"probe")
            with self.assertRaises(admin.Problem):
                admin.remove_job(self.c,"probe")
        self.assertFalse(any(call.kwargs for call in self.c.request.call_args_list))

    def test_remove(self):
        self.c.read.side_effect=[self.data,self.data,{"jobs":[]}]
        self.c.request.return_value=(200,{},XML)
        with patch("job_admin.ask",return_value="y"):
            admin.remove_job(self.c,"probe")
        self.c.request.assert_called_with("job/probe/doDelete",body=b"")

    def test_guided_delete_never_builds(self):
        import guided_build
        for result in (True,False,admin.Problem("Busy")):
            menu=Mock(side_effect=["B","D","0"])
            submit=Mock()
            with patch("guided_build.session") as session, patch("guided_build.browse",return_value="team/probe"), patch("job_admin.administration",side_effect=[result]) as delete:
                guided_build.run(self.c,menu,submit)
                delete.assert_called_once_with(self.c,menu,"D","job/team/job/probe/")
                submit.assert_not_called()
                self.assertIn("D",menu.call_args_list[1].args[1])
                self.assertEqual(session.forget_job.called,result is True)
                self.assertIn("Build 2/5" if result is False else "Build 1/5",menu.call_args.args[0])

    def test_approved_http_deletion_defaults_to_no(self):
        self.c.parts.scheme="http"
        self.c.http_opt_in=True
        self.c.url="http://ci.example:8080"
        self.c.read.return_value=self.data
        self.c.request.return_value=(200,{},XML)
        with patch("workflow.secure_address") as secure:
            for answer in ("","n","N","unexpected"):
                with patch("job_admin.ask",return_value=answer) as ask:
                    self.assertFalse(admin.administration(self.c,Mock(),"D","job/probe/"))
                    self.assertIn("probe on http://ci.example:8080? [y/N]",ask.call_args.args[0])
            secure.assert_not_called()
        self.assertTrue(all(call.args==("job/probe/config.xml",) and not call.kwargs
                            for call in self.c.request.call_args_list))

    def test_approved_http_checkout_uses_same_session(self):
        self.c.parts.scheme="http"
        self.c.http_opt_in=True
        with patch("workflow.secure_address") as prompt, patch("job_admin.checkout") as checkout:
            menu=Mock()
            admin.administration(self.c,menu,"C","job/probe/")
            checkout.assert_called_once_with(self.c,"job/probe/",menu)
            prompt.assert_not_called()

    def test_repair_opt_in(self):
        from controller import Controller
        for answer in ("","N","y"):
            c=Controller("http://ci.example")
            c.auth="fixture"
            with patch("workflow.menu",side_effect=["A","0"]), patch("workflow.input",return_value=answer), patch("job_admin.checkout") as checkout:
                admin.administration(c,Mock(),"C","job/probe/")
                self.assertEqual(checkout.called,answer=="y")
                self.assertEqual(c.http_opt_in,answer=="y")

    def test_duplicate_labels_and_branch(self):
        from io import StringIO
        self.c.request.return_value=(200,{},XML.replace(b"</scm>",b"<branches><branch><name>*/master</name></branch></branches></scm><scriptPath>qa.Jenkinsfile</scriptPath>"))
        with patch("job_admin.stores",return_value=[ROW,(ROW[0],"old",*ROW[2:])]),patch("sys.stdout",new_callable=StringIO) as out:
            admin.checkout(self.c,"job/demo/",Mock(return_value="0"))
        for text in ("Duplicate descriptions","*/master","qa.Jenkinsfile","* old |","new |"):
            self.assertIn(text,out.getvalue())
