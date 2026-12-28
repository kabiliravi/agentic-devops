# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import io
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
import repair_tunnel as tunnel
import workflow


class RepairTunnel(unittest.TestCase):
    def setUp(self):
        self.output = self.enterContext(redirect_stdout(io.StringIO()))
        self.c = tunnel.Controller("http://ci.example:8080/team")
        self.c.auth = "fixture"
        self.ask = self.enterContext(patch.object(tunnel,"ask"))
        self.ask.side_effect = ["operator","2222","y"]
        self.start = self.enterContext(patch.object(tunnel.subprocess,"Popen"))
        self.proc = self.start.return_value
        self.proc.poll.return_value = None
        self.proc.stdout = io.BytesIO(b"FORWARD_READY")
        self.read = self.enterContext(patch.object(tunnel.Controller,"read",return_value={"authenticated":True}))

    def test_decline(self):
        self.ask.side_effect = ["operator","","N"]
        with tunnel.open_tunnel(self.c) as client:
            self.assertIsNone(client)
        self.start.assert_not_called()

    def test_cleanup_on_escape(self):
        with self.assertRaises(KeyboardInterrupt):
            with tunnel.open_tunnel(self.c) as client:
                self.assertEqual(client.parts.path,"/team")
                self.assertEqual(client.parts.hostname,"127.0.0.1")
                self.assertEqual(client.auth,self.c.auth)
                args = self.start.call_args.args[0]
                self.assertIn(f"127.0.0.1:{client.parts.port}:127.0.0.1:8080",args)
                self.assertNotIn(self.c.auth,args)
                self.assertIn("operator@ci.example",args)
                raise KeyboardInterrupt
        self.proc.terminate.assert_called_once()

    def test_disconnect(self):
        with tunnel.open_tunnel(self.c) as client:
            self.proc.poll.return_value=255
            with self.assertRaises(tunnel.Problem):
                client.request("whoAmI/")

    def test_failed_forward(self):
        self.proc.stdout = io.BytesIO()
        with self.assertRaises(tunnel.Problem), tunnel.open_tunnel(self.c):
            self.fail()
        self.read.assert_not_called()
        self.proc.terminate.assert_called_once()

    def test_invalid_login(self):
        self.read.return_value={"authenticated":False}
        with self.assertRaises(tunnel.Problem), tunnel.open_tunnel(self.c):
            self.fail()
        self.proc.terminate.assert_called_once()

    def test_http_then_ssh(self):
        with patch.object(workflow,"menu",side_effect=["1","2"]), patch.object(
                workflow,"input",return_value=self.c.url):
            self.assertEqual(workflow.secure_address(self.c,repair=True),"SSH")
        self.assertNotIn("Type HTTP",self.output.getvalue())
