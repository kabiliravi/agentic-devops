# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs
from build_parameters import prepare, Problem
import job_admin


def field(name,kind,value=None,**extra):
    return dict(name=name,type=kind+"ParameterDefinition",defaultParameterValue={"value":value},**extra)


def form(*fields):
    return {"property":[{"parameterDefinitions":list(fields)}]}


class BuildForm(unittest.TestCase):
    def test_standard(self):
        ask=Mock()
        self.assertEqual(prepare(form(),ask)[:2],("build",b""))
        ask.assert_not_called()

    def test_defaults(self):
        ask=Mock(return_value="y")
        result=prepare(form(field("debug","Boolean",False),field("retries","Integer",0)),ask)
        self.assertEqual(result[:2],("buildWithParameters",b"debug=false&retries=0"))
        self.assertEqual(ask.call_count,1)

    def test_override(self):
        ask=Mock(side_effect=["","", "y","0","2","1,3"])
        state=form(field("label","String","a & b"),field("debug","Boolean",False),
                   field("env","Choice","qa",choices=["qa","dev"]),
                   field("zones","MultiChoice",["a"],choices=["a","b","c"]))
        self.assertEqual(prepare(state,ask)[1],b"label=a+%26+b&debug=true&env=dev&zones=a%2Cc")

    def test_required_and_dates(self):
        state=form(field("day","Date"),field("start","Time"),field("end","Timestamp"),
                   field("count","Integer"),field("custom","Date",format="dd/MM/yyyy"))
        ask=Mock(side_effect=["2026-02-30","2026-02-28","24:50","23:50","2026-02-28T23:55:00Z","a","12","03/03/2026"])
        self.assertEqual(parse_qs(prepare(state,ask)[1])[b"count"],[b"12"])
        self.assertIn("2026-12-29",ask.call_args_list[0].args[0])

    def test_cancel_and_unknown(self):
        for kind in ("String","Password","CustomPlugin"):
            with self.assertRaises(Problem):
                prepare(form(field("entry",kind)),Mock(return_value="!"))

    def test_file(self):
        with patch("explorer.read_file",return_value=("demo.txt",b"sample")):
            route,body,mime=prepare(form(field("INPUT","File")),Mock())
            self.assertIn(b'name="INPUT"',body)
            self.assertIn("multipart",mime)

    def test_verify_only_on_yes(self):
        c=Mock()
        with patch("job_admin.ask",side_effect=["","y"]),patch("job_admin.config"),patch("job_admin.job_remote",return_value="repo"),patch("workflow.change") as run:
            job_admin.verify_build(c,"job/demo/","git","repo")
            run.assert_not_called()
            job_admin.verify_build(c,"job/demo/","git","repo")
            run.assert_called_once_with(c,"Build","demo","job/demo/",check=True)
