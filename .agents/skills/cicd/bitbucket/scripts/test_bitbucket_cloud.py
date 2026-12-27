# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import unittest
from unittest.mock import Mock, patch
import bitbucket_cloud as api


class CloudTests(unittest.TestCase):
    def setUp(self):
        self.client = api.Cloud("team/demo", "example@example.org", "fixture")
        self.public = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI" + "A"*43
        self.ui = Mock()

    def test_ssh_clone_url(self):
        self.assertEqual(api.repository("git@ssh.bitbucket.org:team/demo.git"), "team/demo")
        with self.assertRaises(api.KeyProblem):
            api.repository("git@ssh.bitbucket.org.example:team/demo.git")

    def test_api(self):
        with patch("http.client.HTTPSConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"values":[]}'
            self.assertEqual(self.client.keys(), [])
            connection.assert_called_once_with("api.bitbucket.org", timeout=20)
            call = connection.return_value.request.call_args.args
            self.assertEqual(call[:2], ("GET","/2.0/repositories/team/demo/deploy-keys"))
            self.assertTrue(call[3]["Authorization"].startswith("Basic "))
            response.status = 302
            with self.assertRaises(api.KeyProblem):
                self.client.keys()

    def test_pagination(self):
        with patch.object(self.client,"request",return_value={
                "values":[], "next":"https://other.example/steal"}) as request:
            with self.assertRaises(api.KeyProblem):
                self.client.keys()
            request.assert_called_once()

    def test_existing(self):
        with patch.object(self.client,"keys",return_value=[dict(label="jenkins-creds",key=self.public)]), patch.object(
                self.client,"request") as request:
            self.assertTrue(api.publish(self.ui,self.client,"jenkins-creds",self.public))
            with self.assertRaises(api.KeyProblem):
                api.publish(self.ui,self.client,"jenkins-creds",self.public[:-1]+"B")
            request.assert_not_called()

    def test_invalid_public(self):
        for data in ("PRIVATE KEY", "ssh-ed25519 xxx", "ssh-ed25519 YWJj"):
            with self.assertRaises(api.KeyProblem):
                api.fingerprint(data)

    def test_cancel(self):
        self.ui.ask.return_value = ""
        with patch.object(self.client,"keys",return_value=[]), patch.object(self.client,"request") as request:
            self.assertFalse(api.publish(self.ui,self.client,"jenkins-creds",self.public))
            request.assert_not_called()

    def test_other_label_and_racing_upload(self):
        rows = [dict(label="older", key=self.public + " old-comment")]
        self.ui.ask.return_value = "ADD team/demo"
        for pages in ([rows], [[], rows]):
            with patch.object(self.client, "keys", side_effect=pages), patch.object(
                    self.client, "request", side_effect=api.UploadRejected("400")) as request:
                self.assertTrue(api.publish(self.ui, self.client, "new", self.public))
                self.assertEqual(request.call_count, len(pages)-1)

    def test_rejection_is_classified_without_echoing_response(self):
        self.ui.ask.return_value = "ADD team/demo"
        with patch.object(self.client, "keys", return_value=[]) as inventory, patch(
                "http.client.HTTPSConnection") as conn:
            response = conn.return_value.getresponse.return_value
            response.status = 400
            response.read.return_value = b'{"error":{"fields":{"key":["must be unique sensitive-value"]}}}'
            with self.assertRaisesRegex(api.UploadRejected, "duplicate key") as error:
                api.publish(self.ui, self.client, "new", self.public)
            self.assertNotIn("sensitive-value", str(error.exception))
            self.assertEqual(inventory.call_count, 2)
            conn.return_value.request.assert_called_once()
            self.ui.remember.assert_called_with("pending", "")
