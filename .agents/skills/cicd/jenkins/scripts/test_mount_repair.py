# SPDX-License-Identifier: GPL-3.0-only
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
import mount_repair as m


class Incident(unittest.TestCase):
    def test_incident_export(self):
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder).resolve()
            src=dest/"demo.Jenkinsfile"
            src.write_text("args '--mount src=/etc/ssh/ssh_known_hosts'\nssh target")
            self.assertEqual(len(m.audit(dest)),1)
            path=m.export("demo",30,"FAILURE",["masked"],["failed"],"You | sample\nDemo / model\nresult\npassword=fixture",root=dest)
            self.assertEqual(len(list(path.iterdir())),8)
            self.assertEqual(json.loads(next(path.glob("*.json")).read_text())["build"],30)
            self.assertNotIn("fixture",next(path.glob("03*")).read_text())
            self.assertIn("sample",next(path.glob("02*")).read_text())
            self.assertIn("result",next(path.glob("03*")).read_text())

    def test_cancel_export(self):
        with patch("terminal.ask",side_effect=["",""]),patch.object(m,"export") as save:
            m.repair("demo",30,"FAILURE",["masked"],[],Mock(side_effect=["E","0"]))
            save.assert_not_called()

    def test_wrong_build_report(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"report.md"
            f.write_text("# AI session | jenkins\nBuild #29")
            with patch("terminal.ask",return_value=str(f)),patch.object(m,"export") as save:
                m.repair("demo",30,"FAILURE",["masked"],[],Mock(side_effect=["E","0"]))
                save.assert_not_called()
