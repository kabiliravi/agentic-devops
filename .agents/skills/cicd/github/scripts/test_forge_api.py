from unittest import TestCase
from unittest.mock import Mock, patch
import forge_api as api


class ApiTests(TestCase):
    def test_token_origins(self):
        with patch("http.client.HTTPSConnection") as conn:
            res = conn.return_value.getresponse.return_value
            res.status, res.read.return_value = 200, b"{}"
            for flag, host in [(False, "api.github.com"), (True, "gitlab.com")]:
                api.fetch(flag,"fixture","/user")
                conn.assert_called_with(host, timeout=20)
                headers = conn.return_value.request.call_args.kwargs["headers"]
                self.assertEqual("PRIVATE-TOKEN" in headers, flag)
                self.assertEqual("Authorization" in headers, not flag)
            res.status = 302
            with self.assertRaises(api.Problem):
                api.fetch(False, "fixture", "/user")

    def test_gitlab_pagination(self):
        ui = Mock(data={})
        ui.ask.return_value = "team/sub/demo"
        ui.menu.side_effect = ["W","N","T","T"]
        with patch.object(api,"Vault") as vault, patch.object(api,"fetch") as get:
            vault.return_value.choose.return_value = ("user","fixture")
            get.side_effect = [{"username":"user"}, [{}]*10, []]
            api.browse(ui,True)
            self.assertEqual(get.call_args.args[2], "/projects/team%2Fsub%2Fdemo/pipelines?per_page=10&page=2")
            vault.return_value.verified.assert_called_once()

    def test_publication_requires_exact_approval(self):
        import cli
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            ui = Mock(data={})
            ui.ask.side_effect = ["team", "demo", tmp, "private", ""]
            with patch.object(cli, "output", side_effect=["operator", "Preview only."]) as call:
                self.assertIn("Cancelled", cli.publish(ui)[0])
                self.assertFalse(any("--yes" in row.args for row in call.call_args_list))

    def test_wiki_preview_verify(self):
        import cli
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            ui = Mock(data={})
            ui.ask.side_effect = ["team", "demo", tmp, "PUBLISH WIKI team/demo"]
            with patch.object(cli, "output", side_effect=["https://github.com/team/demo.git", "",
                    "Preview only.", "Preview only.", "Published", "Wiki is already up to date"]) as call:
                self.assertIn("Verified", cli.publish(ui, wiki=True)[0])
                self.assertEqual(sum("--yes" in row.args for row in call.call_args_list), 1)
                ui.remember.assert_called_with("pending", "")
