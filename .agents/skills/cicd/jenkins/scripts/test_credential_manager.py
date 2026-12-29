# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

import credential_manager as manager
import requirements_check as check
import workflow
from controller import Problem

JOB = "job/team/job/staging/job/api/"
FOLDER = "job/team/job/staging/"


class Manager(unittest.TestCase):
    def setUp(self):
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.c = Mock(auth=True,url="https://jenkins.example")
        self.c.parts.scheme="https"
        self.lookup=self.enterContext(patch.object(manager,"inspect_ids",return_value=set()))
        self.enterContext(patch.object(manager,"secret",return_value="fixture<&>"))
        self.c.request.return_value=(200,{},b"")
        self.confirm=Mock()

    def test_literal_types(self):
        report=check.Report()
        report.groovy=[("test", """
            // string(credentialsId: 'ignored')
            withCredentials([string(credentialsId: 'token'), file(credentialsId: "binary"),
                usernamePassword(credentialsId:'login'),sshUserPrivateKey(credentialsId:'ssh'),
                file(credentialsId: dynamic), file(credentialsId: "prefix" + env), string(/* credentialsId: "comment" */ variable:"V"),string(credentialsId: "$variable")]) {}
            environment { API = credentials('untyped') }
        """, None)]
        self.assertEqual(manager.references(report),{"token":{"string"},"binary":{"file"},
            "login":{"usernamePassword"},"ssh":{"sshUserPrivateKey"},"untyped":set()})

    def test_payloads(self):
        for kind, field in [("usernamePassword","password"),("string","secret")]:
            root = manager.payload(kind,"demo","test")
            self.assertEqual(ET.fromstring(ET.tostring(root)).findtext(field),"fixture<&>")
        with patch.object(manager,"select_file"), patch("deployment.identity",return_value=(b"fixture","pub","fp")):
            root=manager.payload("sshUserPrivateKey","demo","test")
            self.assertEqual(root.findtext("privateKeySource/privateKey"),"fixture")
        self.assertNotIn("fixture",self.out.getvalue())

    def test_refuse_conflict(self):
        report=check.Report()
        report.groovy=[("test","file(credentialsId:'same'); string(credentialsId:'same')",None)]
        with patch.object(manager,"ask",return_value="same"):
            manager.manage(self.c,JOB,report,Mock())
        self.c.request.assert_not_called()

    def test_approval_cancel(self):
        self.confirm.side_effect=Problem("cancel")
        with self.assertRaises(Problem):
            manager.create(self.c,FOLDER,"demo","string","test",self.confirm)
        self.c.request.assert_not_called()

    def test_race(self):
        self.lookup.side_effect=[set(),{"demo"}]
        with self.assertRaises(Problem):
            manager.create(self.c,FOLDER,"demo","string","test",self.confirm)
        self.c.request.assert_not_called()

    def test_provision_ends_pending_build(self):
        report = check.Report()
        report.bindings.add("staging_token")
        report.findings.append("Release risk. Tests failed.")
        report.groovy=[("test","string(credentialsId:'staging_token')",None)]
        self.c.health.return_value={}
        self.c.read.side_effect=[{"name":"api","buildable":True},
            {"credentials":[{"id":"staging_token","_class":manager.KINDS["string"][1],
                             "description":"Pipeline string | team/staging/api | staging_token"}]}]
        with patch.object(check,"inspect",return_value=report),patch.object(workflow,"input",return_value="J"), \
             patch.object(workflow,"menu",side_effect=["B","C"]),patch.object(manager,"ask",return_value="1"), \
             patch("deployment.confirm",self.confirm):
            workflow.change(self.c,"Build","team/staging/api",JOB,check=True)
        self.confirm.assert_called_once()
        self.c.request.assert_called_once()
        self.assertEqual(self.c.request.call_args.args[0],FOLDER+"credentials/store/folder/domain/_/createCredentials")
        self.assertIn("Release risk",self.out.getvalue())
        self.assertNotIn("fixture",self.out.getvalue())
